# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Prefixos de cada AS nos PTTs do IX.br: como os prefixos que o AS origina na tabela global aparecem no route server de cada PTT.

Saídas em `published/{date}/prefixos_ptt/`:

  meta.json             cabeçalho: data, PTTs e famílias com leitura, parâmetros e o que não é coletado
  asns/{asn}.json.gz    um por AS que aparece em algum PTT (como vizinho, como origem ou com sessão no route server)

Universo ("todos os prefixos do AS"): os prefixos que o AS origina na tabela global (RouteViews/RIS, `summary/origin-prefixes-{afi}`), não as alocações do
Registro.br. Por PTT e família, cada prefixo do universo cai em um estado, nesta ordem:

  direto                 rota recebida pelo route server com o próprio AS como vizinho (primeiro AS do AS_PATH) e só dele;
  direto_e_terceiros     além da rota direta, o mesmo prefixo, com o AS como origem, também chega por outros vizinhos (`via`);
  so_terceiros           o prefixo, com o AS como origem, só chega por outros vizinhos (`via`);
  coberto_por_agregado   o prefixo exato não aparece, mas um menos específico aparece no PTT (`agregado`, com a origem dele): conta como coberto;
  rejeitado              não aparece e está na amostra de rotas rejeitadas pelo route server (`rejeicao`, códigos dos motivos); a amostra é parcial;
  ausente                não aparece, não é coberto e não está na amostra de rejeitados;
  sem_dado               a leitura do looking glass daquele PTT e família faltou na data: nada se afirma.

Prefixos vistos no PTT com o AS como origem e fora do universo entram na lista com `fora_universo: true` e não contam no "de N".

Fontes: as rotas do looking glass de cada PTT (`normalized/{date}/{ptt}/routes-{afi}.json.gz`, do `bgp_ixp`, leitura completa da tabela do route
server; a família sem arquivo é `sem_dado`), as sessões do Alice (`summary/rs_sessions.json.gz`: rotas filtradas por sessão, exatas) e o
`rs_policy` já publicado (motivos das rejeições com amostra de prefixos e o perfil por communities, INFERIDO, de quem foi coletado no rodízio;
quem não foi coletado fica `sem_dado`). As communities por prefixo não são coletadas (o Alice só dá a contagem por vizinho): o bloco de
communities é por AS e PTT.

Uso (snapshots já publicados; aditivo, não toca no manifesto):

    python -m products.prefixos_ptt.build --date 2026-11-22 [--force]
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from collections import defaultdict
from ipaddress import ip_network
from pathlib import Path
from typing import Iterable, Optional

from core.common import configure_logging, data_dir, load_ixps, normalized_path, now_iso, published_path, today_str
from core.jsonio import carregar_json_gz, gravar_json_gz

AFIS = ("v6", "v4")                 # IPv6 antes de IPv4 em toda saída
TOP_ALVOS = 5                       # alvos por classe de ação de communities, no bloco do AS
ESTADOS = ("direto", "direto_e_terceiros", "so_terceiros", "coberto_por_agregado", "rejeitado", "ausente", "sem_dado")


def _bits(afi: str) -> int:
    return 128 if afi == "v6" else 32


class _Ptt:
    """Rotas de um PTT numa família, indexadas por origem e por prefixo (para achar o menos específico que cobre um prefixo)."""

    def __init__(self, afi: str, rotas: Iterable[tuple[str, list[int]]]):
        self.afi = afi
        self.por_origem: dict[int, dict[str, set[int]]] = defaultdict(lambda: defaultdict(set))
        self.origens_do: dict[str, set[int]] = defaultdict(set)
        self.vizinhos: set[int] = set()
        for p, path in rotas:
            if not path:
                continue
            self.por_origem[path[-1]][p].add(path[0])
            self.origens_do[p].add(path[-1])
            self.vizinhos.add(path[0])
        self._por_len: dict[int, dict[int, str]] = defaultdict(dict)
        for p in self.origens_do:
            try:
                n = ip_network(p, strict=False)
            except ValueError:
                continue
            self._por_len[n.prefixlen][int(n.network_address)] = p
        self._lens = sorted(self._por_len, reverse=True)

    def cobertor(self, prefixo: str) -> Optional[tuple[str, int]]:
        """Menos específico mais longo visto no PTT que contém `prefixo` (e a menor origem dele), ou None."""
        try:
            n = ip_network(prefixo, strict=False)
        except ValueError:
            return None
        bits, base = _bits(self.afi), int(n.network_address)
        for L in self._lens:
            if L >= n.prefixlen:
                continue
            chave = (base >> (bits - L)) << (bits - L) if L else 0
            q = self._por_len[L].get(chave)
            if q is not None:
                return q, min(self.origens_do[q])
        return None


def _chave_prefixo(p: str) -> tuple:
    try:
        n = ip_network(p, strict=False)
        return (0 if n.version == 6 else 1, int(n.network_address), n.prefixlen)
    except ValueError:
        return (2, 0, 0)


def _sessoes(rs_doc: Optional[dict]) -> dict[tuple[str, int], dict]:
    """(PTT, ASN) → {estado por família, rotas filtradas por família}. Os dois route servers recebem as mesmas rotas do membro: vale o maior
    número entre eles, não a soma."""
    out: dict[tuple[str, int], dict] = {}
    for s in (rs_doc or {}).get("sessoes") or []:
        if s.get("asn") is None or not s.get("ixp") or s.get("afi") not in AFIS:
            continue
        e = out.setdefault((s["ixp"], int(s["asn"])), {"estado": {}, "filtradas": {}})
        afi = s["afi"]
        if s.get("estado") == "up" or e["estado"].get(afi) != "up":
            e["estado"][afi] = s.get("estado") or "desconhecido"
        f = ((s.get("rotas") or {}).get("filtradas"))
        if isinstance(f, int):
            e["filtradas"][afi] = max(e["filtradas"].get(afi, 0), f)
    return out


def _communities(pol: Optional[dict]) -> Optional[dict]:
    if not pol:
        return None
    acoes = {}
    for classe, a in (pol.get("acoes") or {}).items():
        acoes[classe] = {"fracao_max": a.get("fracao_max"), "alvos_total": a.get("alvos_total"),
                         "alvos": [{"alvo": x.get("alvo"), "rotulo": x.get("rotulo"), "fracao": x.get("fracao")} for x in (a.get("alvos") or [])[:TOP_ALVOS]]}
    return {"status": "ok", "perfil": pol.get("perfil"), "perfil_criterio": pol.get("perfil_criterio"), "perfil_inferido": True, "rotas": pol.get("rotas"),
            "acoes": acoes, "coletado_ate": pol.get("coletado_ate"), "herdado": bool(pol.get("herdado"))}


def _rejeicoes(ses: Optional[dict], rej: Optional[dict]) -> Optional[dict]:
    if ses is None and rej is None:
        return None
    por_familia = {afi: (ses or {}).get("filtradas", {}).get(afi) for afi in AFIS}
    r = {"rotas": por_familia, "motivos": None, "motivos_status": "sem_dado"}
    if rej:
        r["motivos"] = [{"codigo": m.get("codigo"), "rotulo": m.get("rotulo"), "rotas": m.get("rotas")} for m in rej.get("motivos") or []]
        r["sem_motivo"] = rej.get("sem_motivo") or 0
        r["motivos_status"] = "ok"
        r["contagem"] = rej.get("contagem")
        r["coletado_ate"] = rej.get("coletado_ate")
        if all(v is None for v in por_familia.values()):
            r["rotas_total"] = rej.get("rotas")
    elif not any(por_familia.values()):
        r["motivos_status"] = "sem_rejeicao"           # nenhuma rota filtrada nas sessões: não há motivo a ler
    return r


def _amostra_rejeitados(rej: Optional[dict], asn: int) -> dict[str, list[str]]:
    out: dict[str, list[str]] = defaultdict(list)
    for m in (rej or {}).get("motivos") or []:
        for a in m.get("amostra") or []:
            if a.get("p") and (a.get("o") in (None, asn)) and m.get("codigo") not in out[a["p"]]:
                out[a["p"]].append(m["codigo"])
    return out


def _familia(asn: int, universo: list[str], ptt: Optional[_Ptt], rejeitados: dict[str, list[str]]) -> tuple[dict, list[dict]]:
    """Contagens e lista de prefixos de um AS num PTT e família."""
    cont = {e: 0 for e in ESTADOS}
    cont["universo"] = len(universo)
    cont["fora_universo"] = 0
    if ptt is None:
        cont["sem_dado"] = len(universo)
        return {"status": "sem_dado", **cont, "vizinhos_terceiros": []}, [{"p": p, "e": "sem_dado"} for p in universo]
    vistos = ptt.por_origem.get(asn, {})
    uni = set(universo)
    via_cont: dict[int, int] = defaultdict(int)
    lista: list[dict] = []
    for p in sorted(uni | set(vistos), key=_chave_prefixo):
        viz = vistos.get(p)
        item: dict = {"p": p}
        if viz:
            outros = sorted(v for v in viz if v != asn)
            item["e"] = ("direto_e_terceiros" if outros else "direto") if asn in viz else "so_terceiros"
            if outros:
                item["via"] = outros
                for v in outros:
                    via_cont[v] += 1
            if p not in uni:
                item["fora_universo"] = True
                cont["fora_universo"] += 1
                lista.append(item)
                continue
        else:
            cob = ptt.cobertor(p)
            if cob:
                item["e"], item["agregado"], item["agregado_origem"] = "coberto_por_agregado", cob[0], cob[1]
            elif p in rejeitados:
                item["e"], item["rejeicao"] = "rejeitado", rejeitados[p]
            else:
                item["e"] = "ausente"
        cont[item["e"]] += 1
        lista.append(item)
    viz = [{"asn": a, "prefixos": n} for a, n in sorted(via_cont.items(), key=lambda kv: (-kv[1], kv[0]))]
    return {"status": "ok", **cont, "vizinhos_terceiros": viz}, lista


def calcular(rotas: dict[str, dict[str, Optional[Iterable[tuple[str, list[int]]]]]], universo: dict[str, dict[str, list[str]]],
             rs_doc: Optional[dict], pol_doc: Optional[dict], nomes_ptt: dict[str, str]) -> dict[int, list[dict]]:
    """ASN → linhas por PTT (cada uma com `prefixos`). `rotas[ptt][afi]` é None quando a leitura daquela família faltou."""
    sess = _sessoes(rs_doc)
    pol_asns = (pol_doc or {}).get("asns") or {}
    out: dict[int, list[dict]] = defaultdict(list)
    for code in sorted(rotas):
        r = rotas[code]
        idx = {afi: (_Ptt(afi, r[afi]) if r.get(afi) is not None else None) for afi in AFIS}
        del r
        asns: set[int] = {a for (c, a) in sess if c == code}
        for p in idx.values():
            if p is not None:
                asns |= set(p.por_origem) | p.vizinhos
        for a, d in pol_asns.items():
            if code in (d.get("ixps") or {}):
                asns.add(int(a))
        for asn in sorted(asns):
            pol = (pol_asns.get(str(asn)) or {}).get("ixps", {}).get(code) or {}
            rej = pol.get("rejeicoes")
            amostra = _amostra_rejeitados(rej, asn)
            ses = sess.get((code, asn))
            familias, prefixos = {}, []
            for afi in AFIS:
                uni = sorted(set(universo.get(afi, {}).get(str(asn)) or []), key=_chave_prefixo)
                f, lst = _familia(asn, uni, idx[afi], amostra)
                f["sessao"] = (ses or {}).get("estado", {}).get(afi)
                f["vizinho_direto"] = idx[afi] is not None and asn in idx[afi].vizinhos
                familias[afi] = f
                prefixos += [{**x, "f": afi} for x in lst]
            com = _communities(pol.get("politica"))
            if com is None and ses is not None:
                com = {"status": "sem_dado"}               # tem sessão, mas as rotas recebidas não foram lidas no rodízio
            out[asn].append({"ixp": code, "nome": nomes_ptt.get(code, code), "familias": familias, "rejeicoes": _rejeicoes(ses, rej), "communities": com,
                             "prefixos": prefixos})
    return out


def _rotas_do_ptt(base: Path, date_str: str, code: str, afi: str) -> Optional[list[tuple[str, list[int]]]]:
    doc = carregar_json_gz(normalized_path(base, date_str, code) / f"routes-{afi}.json.gz")
    if not doc or not isinstance(doc.get("routes"), list):
        return None
    return [(r["prefix"], r.get("aspath") or []) for r in doc["routes"] if r.get("prefix")]


class _Rotas(dict):
    """Carrega as rotas de um PTT só quando `calcular` chega nele (um PTT por vez na memória)."""

    def __init__(self, base: Path, date_str: str, codes: list[str]):
        super().__init__({c: None for c in codes})
        self._base, self._date = base, date_str

    def __getitem__(self, code):
        return {afi: _rotas_do_ptt(self._base, self._date, code, afi) for afi in AFIS}


def publicar_prefixos_ptt(base: Path, date_str: str, log, ixps_cfg: Optional[list[dict]] = None, force: bool = True) -> dict:
    destino = published_path(base, date_str) / "prefixos_ptt"
    if not force and (destino / "meta.json").exists():
        log.info("prefixos_ptt já existe; use --force para refazer", date=date_str)
        return {"pulado": True}
    cfg = ixps_cfg if ixps_cfg is not None else load_ixps()
    nomes = {i["code"]: i.get("name") or i["code"] for i in cfg}
    codes = sorted(c for c in nomes if normalized_path(base, date_str, c).is_dir())
    resumo = normalized_path(base, date_str, "summary")
    universo = {afi: carregar_json_gz(resumo / f"origin-prefixes-{afi}.json.gz") or {} for afi in AFIS}
    if not any(universo.values()):
        log.info("tabela global ausente: prefixos_ptt não gerado", date=date_str)
        return {}
    leitura = {c: [afi for afi in AFIS if (normalized_path(base, date_str, c) / f"routes-{afi}.json.gz").exists()] for c in codes}
    out = calcular(_Rotas(base, date_str, codes), universo, carregar_json_gz(resumo / "rs_sessions.json.gz"),
                   carregar_json_gz(published_path(base, date_str) / "rs_policy" / "asns.json.gz"), nomes)
    del universo
    tmp = destino.with_name(f"prefixos_ptt.tmp-{os.getpid()}")
    if tmp.exists():
        shutil.rmtree(tmp)
    (tmp / "asns").mkdir(parents=True)
    gerado = now_iso()
    for asn, linhas in out.items():
        gravar_json_gz(tmp / "asns" / f"{asn}.json.gz", {"asn": asn, "snapshot_date": date_str, "generated_at": gerado, "ptts": linhas})
    meta = {"snapshot_date": date_str, "generated_at": gerado, "asns": len(out), "ptts_com_leitura": leitura, "estados": list(ESTADOS),
            "universo": "prefixos originados pelo AS na tabela global (RouteViews/RIS)", "communities_por_prefixo": "nao_coletado",
            "rejeitados_por_prefixo": "amostra do rs_policy (contagens exatas por sessão)"}
    (tmp / "meta.json").write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
    velho = destino.with_name(f"prefixos_ptt.old-{os.getpid()}")
    if destino.exists():
        os.replace(destino, velho)
    os.replace(tmp, destino)                     # troca atômica do diretório: quem lê vê o conjunto velho ou o novo, nunca metade
    if velho.exists():
        shutil.rmtree(velho)
    log.info("prefixos_ptt published", date=date_str, asns=len(out), ptts=len(codes))
    return {"asns": len(out), "ptts": len(codes)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Prefixos de cada AS nos PTTs do IX.br (published/{data}/prefixos_ptt/)")
    p.add_argument("--date", action="append", help="data do snapshot (pode repetir); padrão: hoje")
    p.add_argument("--force", action="store_true", help="refaz mesmo se já existir")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    for d in a.date or [today_str()]:
        if not published_path(base, d).is_dir():
            log.error("snapshot não publicado", date=d)
            return 1
        try:
            publicar_prefixos_ptt(base, d, log, force=a.force)
        except Exception:
            log.exception("falha no prefixos_ptt", date=d)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
