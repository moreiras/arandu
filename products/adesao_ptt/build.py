# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Grupos com sessão própria em cada PTT do IX.br, por distância: a que distância estão os grupos econômicos com sessão própria e os que não têm.

Responde, por PTT, a duas perguntas: a que distância estão os provedores de acesso diretamente conectados, e quantos provedores há
a cada distância que ainda não têm sessão própria. Só contagens medidas: o produto não estima quantos vão aderir.

  * **unidade**: o grupo econômico (`grupos_societarios`, membros fortes e prováveis) das operadoras com acessos de banda larga
    fixa no SICI; quem não tem grupo é a própria raiz de CNPJ. O grupo tem sessão num PTT se algum dos seus ASNs é vizinho direto
    do route server ali. As mesmas contagens só com vínculo de fato e de grau forte saem em `fortes`;
  * **distância**, em linha reta do centroide do município ao PIX mais próximo do PTT, em duas medidas: a do **município atendido
    mais próximo** (entre os que têm pelo menos `parcela_minima_municipio` dos acessos do grupo) e a **mediana dos acessos** do grupo;
  * **situação** de cada grupo em cada PTT: com sessão própria; sem sessão, mas com prefixo que chega ao PTT por outro participante;
    sem nada naquele PTT, mas com sessão própria em outro; em nenhum PTT; e sem ASN (não tem como abrir sessão);
  * **fora do SICI**: os ASNs com sessão no PTT que não pertencem a grupo com acessos declarados (conteúdo, trânsito, redes
    corporativas e acadêmicas) são contados à parte, para a soma fechar com o total de sessões.

Entradas, todas de `published/{date}/`: `sici_municipios.json.gz`, `grupos_societarios.json.gz`, os documentos de ASN (`cnpj`),
`ixps/index.json`, `ixps/{code}.json` (`asn_direct`, `br_asns_origin`) e `cdns.json`. Saídas: `territorio/adesao_ptt.json.gz`
(contagens, sem nome de ninguém) e `territorio/adesao_ptt_grupos.json.gz` (por PTT, os grupos sem sessão mais próximos, cada um
com `cnpj` e `empresa`, para a regra de pessoa natural os alcançar). Parâmetros fixos em `config/adesao_ptt.yaml`.

Uso:
    python -m products.adesao_ptt.build --date 2026-12-01
    python -m products.adesao_ptt.build --retropreencher        # todas as datas publicadas que têm os insumos e não têm o arquivo
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

import numpy as np
import yaml

from core.common import configure_logging, data_dir, now_iso, published_path, today_str
from core.geoip import normaliza
from core.jsonio import carregar_json_gz
from products.area_influencia_ptt.build import _gravar_atomico, carregar_centroides, carregar_pix, carregar_referencia, posicionar_pix
from products.influencia_ptt.build import _documentos_asn, _haversine, vinculos

_CONFIG = Path(__file__).resolve().parent.parent.parent / "config"
ARQUIVO = "territorio/adesao_ptt.json.gz"
ARQUIVO_GRUPOS = "territorio/adesao_ptt_grupos.json.gz"
SITUACOES = ("com_sessao", "por_terceiros", "sessao_em_outro_ptt", "em_nenhum_ptt", "sem_asn")
_COM_SESSAO, _TERCEIROS, _OUTRO, _NENHUM, _SEM_ASN = range(5)
LIMITES = (
    "Só entram como grupo as operadoras com acessos de banda larga fixa declarados ao SICI; os demais participantes do PTT são contados à parte, sem distância.",
    "O grupo econômico é inferido e tem grau; as contagens só com vínculo de fato e de grau forte saem ao lado.",
    "Sessão própria é a vista no route server: acordo bilateral sem sessão com o route server não aparece.",
    "Distância em linha reta entre o centroide do município e o PIX mais próximo; não é distância de rede. Em município extenso o centroide fica longe da sede.",
    "As contagens descrevem a data do snapshot. O produto não estima quantos grupos vão abrir sessão.",
    "PTT próximo de outro maior recebe nas faixas de distância os grupos da região vizinha.",
)
METODO = {
    "unidade": "Grupo econômico das operadoras com acessos de banda larga fixa no SICI (membros fortes e prováveis); operadora sem grupo é a própria raiz de CNPJ. Cada grupo conta 1.",
    "sessao": "O grupo tem sessão própria no PTT quando algum dos seus ASNs é vizinho direto do route server (IPv6 ou IPv4).",
    "distancia": "Do centroide do município ao PIX mais próximo do PTT, em linha reta. Duas medidas por grupo: o município atendido mais próximo (com a parcela mínima dos acessos do grupo) e a mediana dos acessos.",
    "situacoes": "com_sessao; por_terceiros (sem sessão, com prefixo que chega ao PTT por outro participante); sessao_em_outro_ptt (nada neste PTT, sessão própria em outro); em_nenhum_ptt; sem_asn.",
    "faixas": "Cada grupo entra na faixa da distância do município atendido mais próximo.",
}


def carregar_parametros(caminho: Optional[Path] = None) -> dict:
    cfg = yaml.safe_load((caminho or _CONFIG / "adesao_ptt.yaml").read_text(encoding="utf-8")) or {}
    if cfg.get("vinculo") not in ("grupo", "forte"):
        raise ValueError(f"config/adesao_ptt.yaml: vinculo inválido ({cfg.get('vinculo')!r})")
    return cfg


def unidades(pares: list[tuple[str, str, int]], vinc: dict[str, dict[str, set[int]]], grupos_doc: Optional[dict], nivel: str) -> dict[str, dict]:
    """{unidade: {"asns", "mun": {ibge: acessos}, "cnpjs": {cnpj: acessos}, "provavel"}} no nível `grupo` ou `forte`.

    A unidade é o `grupo_id` quando a raiz do CNPJ é membro do grupo (no nível `forte`, só membro de grau forte); senão, a raiz."""
    grupo_de: dict[str, tuple[str, str]] = {}
    for g in (grupos_doc or {}).get("grupos") or []:
        for m in g.get("membros") or []:
            if m.get("cnpj_basico") and g.get("grupo_id"):
                grupo_de[m["cnpj_basico"]] = (g["grupo_id"], m.get("grau") or "")
    out: dict[str, dict] = {}
    for ibge, cnpj, ac in pares:
        gid, grau = grupo_de.get(cnpj[:8], (None, ""))
        no_grupo = bool(gid) and (nivel == "grupo" or grau == "forte")
        u = out.setdefault(gid if no_grupo else cnpj[:8], {"asns": set(), "mun": Counter(), "cnpjs": Counter(), "provavel": False})
        u["asns"] |= vinc[cnpj][nivel]
        u["mun"][ibge] += ac
        u["cnpjs"][cnpj] += ac
        u["provavel"] = u["provavel"] or (no_grupo and grau != "forte")
    return out


def _mediana(valores: np.ndarray, pesos: np.ndarray) -> np.ndarray:
    """Mediana ponderada de cada coluna de `valores` (linhas: municípios; colunas: PTTs)."""
    o = np.argsort(valores, axis=0, kind="stable")
    c = np.cumsum(pesos[o], axis=0)
    k = np.minimum((c < 0.5 * c[-1]).sum(0), len(pesos) - 1)
    return np.take_along_axis(valores, np.take_along_axis(o, k[None, :], 0), 0)[0]


def _percentis(v: np.ndarray) -> dict:
    return {f"p{q}_km": (int(round(float(np.percentile(v, q)))) if len(v) else None) for q in (50, 80, 90)}


def calcular(un: dict[str, dict], diretos: dict[str, set[int]], origem: dict[str, set[int]], centroides: dict, pix: dict, par: dict) -> dict:
    """Situação e distância de cada unidade em cada PTT, e o resumo por PTT. `diretos` e `origem`: {ptt: ASNs}."""
    codes = sorted(c for c in pix if c in diretos)
    P = len(codes)
    ibges = sorted({i for u in un.values() for i in u["mun"] if i in centroides})
    pos = {i: k for k, i in enumerate(ibges)}
    lat, lon = np.array([centroides[i][1] for i in ibges]), np.array([centroides[i][0] for i in ibges])
    D = np.zeros((len(ibges), P))
    for j, c in enumerate(codes):
        D[:, j] = _haversine(lat, lon, np.array([x[0] for x in pix[c]]), np.array([x[1] for x in pix[c]])).min(1) if len(ibges) else 0.0
    ids = sorted(k for k, u in un.items() if any(i in pos for i in u["mun"]))
    N = len(ids)
    dmin, dmed, sit, acessos = np.zeros((N, P)), np.zeros((N, P)), np.full((N, P), _NENHUM), np.zeros(N)
    minimo = float(par.get("parcela_minima_municipio") or 0)
    for i, k in enumerate(ids):
        u = un[k]
        ms = [m for m in u["mun"] if m in pos]
        w = np.array([u["mun"][m] for m in ms], float)
        M = D[[pos[m] for m in ms]]
        acessos[i] = w.sum()
        rel = w >= minimo * w.sum()
        dmin[i] = M[rel].min(0) if rel.any() else M.min(0)
        dmed[i] = M[0] if len(ms) == 1 else _mediana(M, w)
        if not u["asns"]:
            sit[i] = _SEM_ASN
            continue
        tem = np.array([bool(u["asns"] & diretos[c]) for c in codes])
        visto = np.array([bool(u["asns"] & origem.get(c, set())) for c in codes])
        sit[i] = np.where(tem, _COM_SESSAO, np.where(visto, _TERCEIROS, _OUTRO if tem.any() else _NENHUM))
    limites = [0.0, *[float(x) for x in par["faixas_km"]], float("inf")]
    perfil = [float(x) for x in par["perfil_km"]]
    com_asn = {a for u in un.values() for a in u["asns"]}
    ptts, listas = {}, {}
    for j, c in enumerate(codes):
        s = sit[:, j]
        d = s == _COM_SESSAO
        faixas = []
        for a, b in zip(limites[:-1], limites[1:]):
            m = (dmin[:, j] >= a) & (dmin[:, j] < b)
            f = {"de_km": int(a), "ate_km": None if b == float("inf") else int(b), "grupos": int((m & (s != _SEM_ASN)).sum())}
            f.update({nome: int((m & (s == v)).sum()) for v, nome in enumerate(SITUACOES)})
            faixas.append(f)
        n = int(d.sum())
        ptts[c] = {
            "sessoes": {"asns": len(diretos[c]), "asns_de_grupos_com_acessos": len(diretos[c] & com_asn), "asns_sem_acessos_declarados": len(diretos[c] - com_asn), "grupos": n},
            "distancia": {"mais_proximo": _percentis(dmin[d, j]), "mediana": _percentis(dmed[d, j])},
            "perfil": {"km": [int(x) for x in perfil], "mais_proximo": [round(float((dmin[d, j] <= x).mean()), 4) if n else None for x in perfil],
                       "mediana": [round(float((dmed[d, j] <= x).mean()), 4) if n else None for x in perfil]},
            "faixas": faixas,
        }
        fora = np.where((s == _TERCEIROS) | (s == _OUTRO) | (s == _NENHUM))[0]
        ordem = fora[np.lexsort((-acessos[fora], np.round(dmin[fora, j])))]
        linhas = []
        for i in ordem[: int(par.get("lista_max") or 300)]:
            u = un[ids[i]]
            cnpj = max(sorted(u["cnpjs"]), key=lambda x: u["cnpjs"][x])
            linhas.append({"cnpj": cnpj, "empresas": len(u["cnpjs"]), "asns": sorted(u["asns"])[:20], "acessos": int(acessos[i]), "km_mais_proximo": int(round(dmin[i, j])),
                           "km_mediana": int(round(dmed[i, j])), "situacao": SITUACOES[s[i]], "vinculo_provavel": bool(u["provavel"])})
        listas[c] = {"total": int(len(fora)), "grupos": linhas}
    sem = sit[:, 0] == _SEM_ASN if P else np.zeros(N, bool)
    totais = {"grupos": int((~sem).sum()), "acessos": int(acessos[~sem].sum()), "grupos_sem_asn": int(sem.sum()), "acessos_sem_asn": int(acessos[sem].sum()),
              "grupos_com_sessao_em_algum_ptt": int((sit == _COM_SESSAO).any(1).sum()) if P else 0,
              "acessos_sem_centroide": int(sum(a for u in un.values() for m, a in u["mun"].items() if m not in pos))}
    return {"codes": codes, "ptts": ptts, "listas": listas, "totais": totais}


def publicar_adesao(base: Path, date_str: str, log, par: Optional[dict] = None) -> dict:
    par = par or carregar_parametros()
    pub = published_path(base, date_str)
    sici = carregar_json_gz(pub / "sici_municipios.json.gz") or {}
    idx_p = pub / "ixps" / "index.json"
    if not sici.get("municipios") or not idx_p.exists():
        log.info("sici_municipios ou índice de PTTs ausentes: adesao_ptt não gerada", date=date_str)
        return {}
    municipios = sici["municipios"]
    ptts = {e["code"]: e for e in json.loads(idx_p.read_text(encoding="utf-8")) if e.get("code")}
    ops = [(ibge, op) for ibge, m in municipios.items() for op in m.get("operadores") or [] if int(op.get("acessos") or 0) > 0 and op.get("cnpj")]
    pares = [(ibge, str(op["cnpj"]), int(op["acessos"])) for ibge, op in ops]
    nome_de = {str(op["cnpj"]): op.get("empresa") for _, op in ops}
    do_sici = {int(a): str(op["cnpj"]) for _, op in ops for a in op.get("asns") or []}
    cnpj_de = {int(a): str(doc["cnpj"]) for a, doc in _documentos_asn(base, date_str, set(do_sici)) if doc.get("cnpj")}
    for a, c in do_sici.items():                                       # o vínculo por CNPJ do SICI vale mesmo se o documento do ASN não trouxer o CNPJ
        cnpj_de.setdefault(a, c)
    grupos_doc = carregar_json_gz(pub / "grupos_societarios.json.gz")
    vinc = vinculos({c for _, c, _ in pares}, cnpj_de, grupos_doc)

    diretos, origem = {}, {}
    for code in ptts:
        doc = json.loads(p.read_text(encoding="utf-8")) if (p := pub / "ixps" / f"{code}.json").exists() else {}
        fam = [doc.get(f) or {} for f in ("v6", "v4")]
        if any("asn_direct" in f for f in fam):
            diretos[code] = {int(a) for f in fam for a in f.get("asn_direct") or []}
            origem[code] = {int(a) for f in fam for a in f.get("br_asns_origin") or []}
    cdns_p = pub / "cdns.json"
    cdns = (json.loads(cdns_p.read_text(encoding="utf-8")) if cdns_p.exists() else {}).get("cdns") or []

    centroides, referencia = carregar_centroides(), carregar_referencia()
    por_nome: dict[tuple[str, str], str] = {(normaliza(n), uf): i for i, (n, uf) in referencia.items()}
    for ibge, m in municipios.items():
        por_nome[(normaliza(m.get("nome") or ""), m.get("uf") or "")] = ibge
    pix = posicionar_pix(carregar_pix(), ptts, centroides, por_nome)

    nivel = par["vinculo"]
    r = calcular(unidades(pares, vinc, grupos_doc, nivel), diretos, origem, centroides, pix, par)
    forte = r if nivel == "forte" else calcular(unidades(pares, vinc, grupos_doc, "forte"), diretos, origem, centroides, pix, par)
    saida = {}
    for code in r["codes"]:
        f = forte["ptts"][code]
        saida[code] = {"nome": ptts[code].get("name") or code, "uf": ptts[code].get("uf"), "membros": int(ptts[code].get("ixbr_members_count") or 0),
                       "cdns": sum(1 for c in cdns if code in (c.get("ixbr") or [])), **r["ptts"][code],
                       "fortes": {"grupos": f["sessoes"]["grupos"], "distancia": f["distancia"], "faixas": f["faixas"]}}
        for g in r["listas"][code]["grupos"]:
            g["empresa"] = nome_de.get(g["cnpj"])
    insumos = {"grupos_societarios": bool((grupos_doc or {}).get("grupos")), "cdns": bool(cdns), "ptts_com_sessoes": len(diretos)}
    comum = {"snapshot_date": date_str, "generated_at": now_iso(), "natureza": "inferido", "metodo_versao": par.get("metodo_versao")}
    doc = {**comum, "limites": LIMITES, "metodo": METODO, "situacoes": list(SITUACOES),
           "parametros": {k: par[k] for k in ("vinculo", "parcela_minima_municipio", "faixas_km", "perfil_km", "lista_max")},
           "fontes": {"sici": sici.get("mes_referencia"), "grupos": "grupos_societarios", "sessoes": "route servers do IX.br (ixps/{code}.json)", "cdns": "cdns",
                      "pix": "cadastro de PIX do IX.br (config/pix.yaml)", "centroides": "IBGE"},
           "insumos": insumos, "totais": {**r["totais"], "fortes": {k: forte["totais"][k] for k in ("grupos", "grupos_sem_asn", "grupos_com_sessao_em_algum_ptt")}}, "ptts": saida}
    _gravar_atomico(pub / ARQUIVO, doc)
    _gravar_atomico(pub / ARQUIVO_GRUPOS, {**comum, "situacoes": list(SITUACOES[1:4]), "lista_max": par.get("lista_max"), "ptts": r["listas"]})
    log.info("adesao_ptt written", date=date_str, ptts=len(saida), **r["totais"], **{f"insumo_{k}": v for k, v in insumos.items()})
    return {"ptts": len(saida), "grupos": r["totais"]["grupos"]}


def datas_para_retropreencher(base: Path) -> list[str]:
    """Datas publicadas que têm `sici_municipios` e o índice de PTTs e ainda não têm o arquivo. Aditivo: nada do que já existe é tocado."""
    raiz = base / "published"
    return sorted(d.name for d in raiz.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "ixps" / "index.json").exists()
                  and (d / "sici_municipios.json.gz").exists() and not (d / ARQUIVO).exists()) if raiz.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Grupos com sessão própria nos PTTs do IX.br, por distância")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produto é sempre recalculado")
    p.add_argument("--retropreencher", action="store_true", help="gera o arquivo nas datas já publicadas que têm os insumos e ainda não o têm (aditivo)")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    datas = datas_para_retropreencher(base) if a.retropreencher and not a.date else [a.date or today_str()]
    falhou = False
    for d in datas:
        try:
            publicar_adesao(base, d, log)
        except Exception:
            log.exception("falha no cálculo dos grupos com sessão própria por distância", date=d)
            falhou = True
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
