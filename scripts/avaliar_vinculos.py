#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Avalia o vínculo entre empresas e ASNs nos grupos econômicos (plano-melhoria-vinculos.md, seções 7 e 9).

    python3 scripts/avaliar_vinculos.py --date AAAA-MM-DD [--base DIR] [--saida ARQ] [--anterior AAAA-MM-DD]
                                        [--amostra N --semente S] [--referencia ARQ] [--revisao ARQ ...] [--falhar-abaixo]

Só lê `{base}/normalized/{date}/summary/` (sici_acessos, registro_br, grupos_societarios, vinculos_*.json.gz e, para decidir o nome que
a amostra pode mostrar, receita_cnpj) e a tabela curada. Se o normalizado do agrupamento não existe, usa
`{base}/published/{date}/grupos_societarios.json.gz`. Grava `{base}/ops/vinculos/{date}.json` (interno; não é publicado).

Dois formatos de `grupos_societarios` são aceitos: o antigo (sem `membros`: todo membro conta como forte) e o do contrato
(docs/vinculos-contrato.md, seção 3: `membros` com `grau`). Todas as métricas são por raiz de CNPJ (8 dígitos), com os acessos fixos do SICI.

  cobertura    raízes e acessos com ASN pelo vínculo atual (Registro.br, marca curada, rede de terceiro), pelo grupo (outro membro tem
               ASN, em grau forte ou provável) e sem ASN; também nas faixas de 1.000 e 5.000 acessos; CNPJs com 5.000 acessos ou mais sem ASN
  referencia   cada par de `tests/fixtures/vinculos/referencia.yaml` está no mesmo grupo? em que grau? revocação e falso positivo forte
  integridade  maior grupo, tamanhos, parcela vinda de membros prováveis, fusões bloqueadas
  estabilidade Jaccard das arestas fortes entre `--date` e `--anterior`
  produtores   arestas por produtor, tipo e grau

`--amostra N` grava, ao lado da saída, um CSV com N pares por (tipo, grau) para a revisão humana (só raízes, nome de empresa, tipo, grau e
tipo/fonte/data das evidências; nenhum contato, nome de pessoa física nem CPF; empresário individual sai como "Empresário individual").
A coluna `revisao` (correto/incorreto) preenchida e devolvida em `--revisao` entra na precisão anotada.

`--falhar-abaixo` sai com código 1 se a revocação dos `vinculado` (sem o controle da tabela curada) ficar abaixo de 0,80, se houver falso
positivo forte nos `nao_vinculado` ou se a precisão anotada ficar abaixo de 0,95 (forte) ou 0,85 (provável).
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import structlog
import yaml

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import marcas, pessoa_natural, vinculos  # noqa: E402
from core.common import configure_logging, data_dir, normalized_path, published_path, read_json_gz  # noqa: E402

log = structlog.get_logger("avaliar_vinculos")

REFERENCIA = ROOT / "tests" / "fixtures" / "vinculos" / "referencia.yaml"
META_REVOCACAO = 0.80
META_PRECISAO = {"forte": 0.95, "provavel": 0.85}
FAIXAS = {"todas": 1, "ge_1000": 1000, "ge_5000": 5000}
ROTULOS = ("vinculado", "provavel_relatorio", "incerto", "nao_vinculado")
FONTE_CURADA = "tabela curada"
EI_ROTULO = pessoa_natural.ROTULO
_BUCKETS = (("2", 2, 2), ("3", 3, 3), ("4", 4, 4), ("5", 5, 5), ("6-10", 6, 10), ("11-20", 11, 20), ("21-50", 21, 50), (">50", 51, 10**9))


def _digitos(x) -> str:
    return re.sub(r"\D", "", str(x or ""))


def _ler(base: Path, date: str, nome: str):
    p = normalized_path(base, date, "summary", nome)
    return read_json_gz(p) if p.exists() else None


# ---------------------------------------------------------------------------
# Entradas
# ---------------------------------------------------------------------------

def carregar_referencia(caminho: Path) -> list[dict]:
    """Itens da referência, validados. Cada um ganha `grupo_raiz` e `asn_raiz` (8 dígitos). Falha alto em item malformado."""
    doc = yaml.safe_load(caminho.read_text(encoding="utf-8")) or {}
    itens = []
    for i, it in enumerate(doc.get("itens") or []):
        gr = str(it.get("grupo_raiz") or _digitos(it.get("grupo_cnpj"))[:8])
        ar = str(it.get("asn_raiz") or _digitos(it.get("asn_cnpj"))[:8])
        if not re.fullmatch(r"\d{8}", gr) or not re.fullmatch(r"\d{8}", ar) or it.get("rotulo") not in ROTULOS or not it.get("fonte"):
            raise ValueError(f"referência: item {i} ({it.get('grupo')!r}) inválido: raízes de 8 dígitos, rótulo de {ROTULOS} e fonte são obrigatórios")
        itens.append({**it, "grupo_raiz": gr, "asn_raiz": ar})
    return itens


class Dados:
    """O que a avaliação lê de uma data."""

    def __init__(self, base: Path, date: str):
        self.base, self.date = base, date
        sici = _ler(base, date, "sici_acessos.json.gz") or {}
        self.acessos_cnpj: dict[str, int] = {c: int(v.get("acessos") or 0) for c, v in (sici.get("cnpjs") or {}).items() if len(_digitos(c)) == 14}
        self.acessos_raiz: dict[str, int] = defaultdict(int)
        nome_sici: dict[str, tuple[int, str]] = {}
        for c, v in (sici.get("cnpjs") or {}).items():
            r = _digitos(c)[:8]
            self.acessos_raiz[r] += int(v.get("acessos") or 0)
            if v.get("empresa") and (r not in nome_sici or int(v.get("acessos") or 0) > nome_sici[r][0]):
                nome_sici[r] = (int(v.get("acessos") or 0), v["empresa"])
        self.nome_sici = {r: n for r, (_, n) in nome_sici.items()}
        reg = _ler(base, date, "registro_br.json.gz") or {}
        self.asns_raiz: dict[str, set[int]] = defaultdict(set)
        self.nome_registro: dict[str, str] = {}
        for a in reg.get("asns") or []:
            r = _digitos(a.get("cnpj"))[:8]
            if len(r) == 8:
                self.asns_raiz[r].add(int(a["asn"]))
                self.nome_registro.setdefault(r, a.get("name") or "")
        try:
            curada = marcas.carregar_curada()
        except Exception:                                   # tabela ilegível: o vínculo atual fica sem marca nem rede de terceiro
            log.warning("tabela curada ilegível: vínculo atual sem marca nem rede de terceiro", exc_info=True)
            curada = {"marcas": {}, "redes_de_terceiro": []}
        self.curada = curada
        self.grupos = _carregar_grupos(base, date)
        self.arestas_produtores, self.cabecalhos = vinculos.ler_produtores(base, date, log)
        self.por_produtor = _arestas_por_produtor(base, date)
        rc = _ler(base, date, "receita_cnpj.json.gz")
        self.receita_ok = rc is not None
        rc = rc or {}
        self.ei: set[str] = {r for r, e in (rc.get("empresa") or {}).items() if pessoa_natural.e_empresario_individual(codigo=(e or {}).get("nat"))}
        self.ei |= {r for r, s in (rc.get("simples") or {}).items() if (s or {}).get("mei")}
        # Nome de quem não declara ao SICI nem tem ASN (holding, operadora sem acessos declarados): outorga da Anatel, depois a razão da Receita.
        self.nome_outro: dict[str, str] = {}
        for arq in ("anatel_scm.json.gz", "anatel_smp.json.gz", "anatel_stfc.json.gz", "anatel_seac.json.gz"):
            for c, recs in ((_ler(base, date, arq) or {}).get("by_cnpj") or {}).items():
                r = _digitos(c)[:8]
                if recs and len(r) == 8:
                    self.nome_outro.setdefault(r, (recs[0] or {}).get("nome_fantasia") or (recs[0] or {}).get("razao_social") or "")
        for r, e in (rc.get("empresa") or {}).items():
            if (e or {}).get("razao"):
                self.nome_outro.setdefault(r, e["razao"])
        self._asn_atual: dict[str, bool] = {}

    def asn_pelo_vinculo_atual(self, raiz: str) -> bool:
        """Réplica de `asns_vinculados` sem o `estrangeiro`: ASN na raiz, em outra raiz da mesma marca curada ou na rede de terceiro."""
        if raiz in self._asn_atual:
            return self._asn_atual[raiz]
        ok = bool(self.asns_raiz.get(raiz))
        if not ok:
            for m in self.curada["marcas"].values():
                if raiz in m["raizes"] and any(self.asns_raiz.get(o) for o in m["raizes"] if o != raiz):
                    ok = True
                    break
        if not ok:
            for t in self.curada.get("redes_de_terceiro") or []:
                if raiz in t["raizes"] and any(self.asns_raiz.get(o) for o in t["raizes_rede"]):
                    ok = True
                    break
        self._asn_atual[raiz] = ok
        return ok

    def nome_para_revisao(self, raiz: str) -> str:
        """Nome de empresa que a amostra pode mostrar. Empresário individual sai pelo rótulo; sem a natureza jurídica (receita_cnpj), nenhum nome sai."""
        if not self.receita_ok:
            return "(nome omitido: natureza jurídica indisponível)"
        nome = self.nome_sici.get(raiz) or self.nome_registro.get(raiz) or self.nome_outro.get(raiz) or ""
        if raiz in self.ei or pessoa_natural.e_empresario_individual(texto=nome):
            return EI_ROTULO
        return nome


def _carregar_grupos(base: Path, date: str) -> dict:
    """Normaliza os dois formatos: `grupo_de` {raiz: gid}, `grau` {raiz: forte|provavel}, `membros` {gid: [raízes]}, `arestas` (do documento),
    `fusoes_bloqueadas` e `indicios`."""
    p = normalized_path(base, date, "summary", "grupos_societarios.json.gz")
    if not p.exists():
        p = published_path(base, date, "grupos_societarios.json.gz")
    doc = read_json_gz(p) if p.exists() else None
    out = {"presente": doc is not None, "formato": None, "grupo_de": {}, "grau": {}, "membros": {}, "arestas": [], "fusoes_bloqueadas": [], "indicios": 0}
    if not doc:
        log.warning("grupos_societarios ausente", date=date)
        return out
    novo = False
    for g in doc.get("grupos") or []:
        gid = g["grupo_id"]
        if g.get("membros"):
            novo = True
            ms = {m["cnpj_basico"]: m.get("grau") or "forte" for m in g["membros"]}
        else:
            ms = {r: "forte" for r in g.get("cnpj_basicos") or []}
        out["membros"][gid] = sorted(ms)
        for r, gr in ms.items():
            out["grupo_de"][r] = gid
            out["grau"][r] = gr if gr in vinculos.GRAUS_NO_GRUPO else "forte"
    out["formato"] = "contrato" if novo else "antigo"
    vistos = set()
    for cnpj, e in (doc.get("by_cnpj") or {}).items():
        a = _digitos(cnpj)[:8]
        for it in (e.get("mesmo_grupo") or []) + (e.get("relacionadas_parcial") or []):
            b = _digitos(it.get("cnpj"))[:8]
            tipo = it.get("tipo_ligacao") or it.get("tipo_relacao") or "societaria"
            grau = it.get("grau") or "forte"
            chave = (frozenset((a, b)), tipo, grau)
            if a == b or chave in vistos:
                continue
            vistos.add(chave)
            evs = [{k: ev[k] for k in ("tipo", "fonte", "data") if ev.get(k)} for ev in it.get("evidencias") or []]
            out["arestas"].append({"a": min(a, b), "b": max(a, b), "tipo": tipo, "grau": grau,
                                   "evidencias": evs or [{"tipo": it.get("tipo_relacao") or tipo, "fonte": "receita_socios"}]})
    for par in doc.get("fusoes_bloqueadas") or []:
        out["fusoes_bloqueadas"].append(sorted(([par["a"], par["b"]] if isinstance(par, dict) else list(par))[:2]))
    ind = doc.get("indicios")
    out["indicios"] = (ind.get("total") or ind.get("n") or 0) if isinstance(ind, dict) else (ind if isinstance(ind, int) else len(ind or []))
    return out


def _arestas_por_produtor(base: Path, date: str) -> dict[str, list[dict]]:
    pasta = normalized_path(base, date, "summary", "x").parent
    out = {}
    for p in sorted(pasta.glob(f"{vinculos._PREFIXO_ARQ}*.json.gz")):
        doc = read_json_gz(p) or {}
        out[doc.get("produtor") or p.name[len(vinculos._PREFIXO_ARQ):-len(".json.gz")]] = vinculos.validar(doc.get("arestas") or [])
    return out


# ---------------------------------------------------------------------------
# Métricas
# ---------------------------------------------------------------------------

def _categoria(d: Dados, raiz: str) -> str:
    """Exclusiva e em ordem: `atual`, `grupo_forte`, `grupo_provavel`, `sem_asn`."""
    if d.asn_pelo_vinculo_atual(raiz):
        return "atual"
    g = d.grupos
    gid = g["grupo_de"].get(raiz)
    if gid:
        com_asn = [m for m in g["membros"][gid] if m != raiz and d.asns_raiz.get(m)]
        if com_asn:
            if g["grau"][raiz] == "forte" and any(g["grau"][m] == "forte" for m in com_asn):
                return "grupo_forte"
            return "grupo_provavel"
    return "sem_asn"


def cobertura(d: Dados) -> dict:
    cats = ("atual", "grupo_forte", "grupo_provavel", "sem_asn")
    por_raiz = {r: a for r, a in d.acessos_raiz.items() if a > 0}
    cat_raiz = {r: _categoria(d, r) for r in por_raiz}
    faixas = {}
    for nome, minimo in FAIXAS.items():
        f = {"raizes": 0, "acessos": 0, **{c: {"raizes": 0, "acessos": 0} for c in cats}}
        for r, a in por_raiz.items():
            if a >= minimo:
                f["raizes"] += 1
                f["acessos"] += a
                f[cat_raiz[r]]["raizes"] += 1
                f[cat_raiz[r]]["acessos"] += a
        faixas[nome] = f
    ge5 = [c for c, a in d.acessos_cnpj.items() if a >= 5000]
    cat_c = Counter(cat_raiz.get(_digitos(c)[:8]) or _categoria(d, _digitos(c)[:8]) for c in ge5)
    return {"raizes_com_acessos": len(por_raiz), "acessos": sum(por_raiz.values()), "faixas": faixas,
            "cnpjs_ge_5000": len(ge5),
            "cnpjs_ge_5000_sem_asn": {"vinculo_atual": len(ge5) - cat_c["atual"],
                                      "apos_grupo_forte": cat_c["sem_asn"] + cat_c["grupo_provavel"],
                                      "apos_grupo": cat_c["sem_asn"]}}


def _grau_do_par(g: dict, ra: str, rb: str) -> str | None:
    if ra == rb:
        return "forte"                                       # mesma raiz: fato, não aresta
    ga = g["grupo_de"].get(ra)
    if ga is None or ga != g["grupo_de"].get(rb):
        return None
    return "forte" if g["grau"][ra] == "forte" and g["grau"][rb] == "forte" else "provavel"


def _taxa(n: int, d: int) -> float | None:
    return round(n / d, 4) if d else None


def referencia(d: Dados, itens: list[dict]) -> dict:
    detalhe, por_rotulo = [], defaultdict(list)
    for it in itens:
        grau = _grau_do_par(d.grupos, it["grupo_raiz"], it["asn_raiz"])
        r = {"grupo": it.get("grupo"), "grupo_raiz": it["grupo_raiz"], "asn_raiz": it["asn_raiz"], "asn": it.get("asn"), "rotulo": it["rotulo"],
             "fonte": it["fonte"], "mesmo_grupo": grau is not None, "grau": grau}
        detalhe.append(r)
        por_rotulo[it["rotulo"]].append(r)

    def rev(rs: list[dict]) -> dict:
        return {"total": len(rs), "recuperados": sum(1 for x in rs if x["mesmo_grupo"]), "recuperados_forte": sum(1 for x in rs if x["grau"] == "forte"),
                "revocacao": _taxa(sum(1 for x in rs if x["mesmo_grupo"]), len(rs)), "revocacao_forte": _taxa(sum(1 for x in rs if x["grau"] == "forte"), len(rs)),
                "perdidos": [{"grupo": x["grupo"], "asn": x["asn"]} for x in rs if not x["mesmo_grupo"]]}

    vinc = por_rotulo["vinculado"]
    nao = por_rotulo["nao_vinculado"]
    return {"itens": len(itens), "por_rotulo": {k: len(por_rotulo[k]) for k in ROTULOS},
            "vinculado": rev(vinc),
            "vinculado_externo": rev([x for x in vinc if x["fonte"] != FONTE_CURADA]),
            "controle_curado": rev([x for x in vinc if x["fonte"] == FONTE_CURADA]),
            "provavel_relatorio": rev(por_rotulo["provavel_relatorio"]),
            "nao_vinculado": {"total": len(nao), "falsos_positivos_fortes": [{"grupo": x["grupo"], "asn": x["asn"]} for x in nao if x["grau"] == "forte"],
                              "no_mesmo_grupo_provavel": [{"grupo": x["grupo"], "asn": x["asn"]} for x in nao if x["grau"] == "provavel"]},
            "detalhe": detalhe}


def integridade(d: Dados) -> dict:
    g = d.grupos
    tams = {gid: len(ms) for gid, ms in g["membros"].items()}
    dist = {rot: sum(1 for t in tams.values() if lo <= t <= hi) for rot, lo, hi in _BUCKETS}
    maior = max(tams, key=lambda k: (tams[k], k)) if tams else None
    por_grupo, acima = [], []
    for gid, ms in sorted(g["membros"].items()):
        prov = [m for m in ms if g["grau"][m] == "provavel"]
        if not prov:
            continue
        ac_t = sum(d.acessos_raiz.get(m, 0) for m in ms)
        ac_p = sum(d.acessos_raiz.get(m, 0) for m in prov)
        as_t = len(set().union(*(d.asns_raiz.get(m, set()) for m in ms)))
        as_p = len(set().union(*(d.asns_raiz.get(m, set()) for m in prov)))
        e = {"grupo_id": gid, "tamanho": len(ms), "membros_provaveis": len(prov), "acessos": ac_t, "acessos_provavel": ac_p,
             "parcela_acessos_provavel": _taxa(ac_p, ac_t), "asns": as_t, "asns_provavel": as_p, "parcela_asns_provavel": _taxa(as_p, as_t)}
        por_grupo.append(e)
        if (e["parcela_acessos_provavel"] or 0) > 0.5 or (e["parcela_asns_provavel"] or 0) > 0.5:
            acima.append(e)
    return {"formato_grupos": g["formato"], "grupos": len(tams), "raizes_em_grupo": sum(tams.values()),
            "maior_grupo": {"grupo_id": maior, "tamanho": tams[maior], "forte": sum(1 for m in g["membros"][maior] if g["grau"][m] == "forte"),
                            "provavel": sum(1 for m in g["membros"][maior] if g["grau"][m] == "provavel")} if maior else None,
            "distribuicao_tamanhos": dist, "grupos_com_membros_provaveis": len(por_grupo), "por_grupo_com_provavel": por_grupo,
            "grupos_acima_de_50_pct_provavel": acima,
            "fusoes_bloqueadas": {"total": len(g["fusoes_bloqueadas"]), "pares": g["fusoes_bloqueadas"][:200]}, "indicios": g["indicios"]}


def _arestas_fortes(d: Dados) -> set[frozenset]:
    pool = [x for x in d.arestas_produtores if x["grau"] == "forte"] + [x for x in d.grupos["arestas"] if x["grau"] == "forte"]
    return {frozenset((x["a"], x["b"])) for x in pool}


def estabilidade(d: Dados, anterior: Dados) -> dict:
    a, b = _arestas_fortes(anterior), _arestas_fortes(d)
    uniao = a | b
    return {"anterior": anterior.date, "arestas_fortes_anterior": len(a), "arestas_fortes": len(b), "comuns": len(a & b), "entraram": len(b - a), "sairam": len(a - b),
            "jaccard": round(len(a & b) / len(uniao), 4) if uniao else 1.0}


def produtores(d: Dados) -> dict:
    out = {}
    for nome, arestas in d.por_produtor.items():
        por: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
        for x in arestas:
            por[x["tipo"]][x["grau"]] += 1
        out[nome] = {"arestas": len(arestas), "por_tipo_e_grau": {t: dict(gs) for t, gs in sorted(por.items())}}
    return out


# ---------------------------------------------------------------------------
# Amostra e precisão anotada
# ---------------------------------------------------------------------------

COLUNAS_CSV = ("estrato_tipo", "grau", "raiz_a", "empresa_a", "raiz_b", "empresa_b", "evidencias", "revisao")


def amostrar(d: Dados, n: int, semente: str | int) -> list[dict]:
    """N pares por (tipo, grau), sorteio com semente fixa sobre o conjunto ordenado (mesma entrada, mesma amostra)."""
    pool: dict[tuple, dict] = {}
    for x in list(d.arestas_produtores) + d.grupos["arestas"]:
        pool.setdefault((x["a"], x["b"], x["tipo"], x["grau"]), x)
    estratos: dict[tuple, list] = defaultdict(list)
    for k in sorted(pool):
        estratos[(k[2], k[3])].append(pool[k])
    linhas = []
    for (tipo, grau), xs in sorted(estratos.items()):
        for x in random.Random(f"{semente}:{tipo}:{grau}").sample(xs, min(n, len(xs))):
            evs = "; ".join(":".join(str(e[k]) for k in ("tipo", "fonte", "data") if e.get(k)) for e in x["evidencias"])
            linhas.append({"estrato_tipo": tipo, "grau": grau, "raiz_a": x["a"], "empresa_a": d.nome_para_revisao(x["a"]),
                           "raiz_b": x["b"], "empresa_b": d.nome_para_revisao(x["b"]), "evidencias": evs, "revisao": ""})
    return linhas


def gravar_csv(caminho: Path, linhas: list[dict]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    with open(caminho, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS_CSV)
        w.writeheader()
        w.writerows(linhas)


_CERTO, _ERRADO = {"correto", "sim", "ok", "verdadeiro"}, {"incorreto", "nao", "não", "erro", "falso"}


def precisao_anotada(arquivos: list[Path]) -> dict:
    """Precisão por grau a partir de CSV (coluna `revisao`) ou YAML (lista de `{grau, revisao}`, ou `itens:`). Revisão vazia ou outra
    (incerto) não conta."""
    c: dict[str, Counter] = defaultdict(Counter)
    for p in arquivos:
        if p.suffix in (".yaml", ".yml"):
            doc = yaml.safe_load(p.read_text(encoding="utf-8")) or []
            linhas = doc.get("itens", []) if isinstance(doc, dict) else doc
        else:
            with open(p, encoding="utf-8", newline="") as f:
                linhas = list(csv.DictReader(f))
        for r in linhas:
            v = str(r.get("revisao") or "").strip().lower()
            if v in _CERTO:
                c[r.get("grau")]["certo"] += 1
            elif v in _ERRADO:
                c[r.get("grau")]["errado"] += 1
    return {g: {"revisados": k["certo"] + k["errado"], "corretos": k["certo"], "precisao": _taxa(k["certo"], k["certo"] + k["errado"])} for g, k in sorted(c.items())}


def reprovacoes(rel: dict) -> list[str]:
    """Motivos pelos quais a avaliação reprova (`--falhar-abaixo`)."""
    out = []
    ref = rel.get("referencia")
    if ref:
        r = ref["vinculado_externo"]["revocacao"] if ref["vinculado_externo"]["total"] else ref["vinculado"]["revocacao"]
        if r is not None and r < META_REVOCACAO:
            out.append(f"revocação nos vinculado {r:.2f} < {META_REVOCACAO:.2f}")
        if ref["nao_vinculado"]["falsos_positivos_fortes"]:
            out.append(f"{len(ref['nao_vinculado']['falsos_positivos_fortes'])} falso(s) positivo(s) forte(s) nos nao_vinculado")
    for grau, meta in META_PRECISAO.items():
        p = (rel.get("precisao_anotada") or {}).get(grau)
        if p and p["precisao"] is not None and p["precisao"] < meta:
            out.append(f"precisão anotada do grau {grau} {p['precisao']:.2f} < {meta:.2f}")
    return out


# ---------------------------------------------------------------------------
# Execução
# ---------------------------------------------------------------------------

def avaliar(base: Path, date: str, *, referencia_arq: Path | None = REFERENCIA, anterior: str | None = None, amostra: int = 0,
            semente: str | int = 0, revisoes: list[Path] | None = None) -> tuple[dict, list[dict]]:
    d = Dados(base, date)
    rel = {"date": date, "formato_grupos": d.grupos["formato"], "cobertura": cobertura(d)}
    if referencia_arq and referencia_arq.exists():
        rel["referencia"] = referencia(d, carregar_referencia(referencia_arq))
    rel["integridade"] = integridade(d)
    if anterior:
        rel["estabilidade"] = estabilidade(d, Dados(base, anterior))
    rel["produtores"] = produtores(d)
    if revisoes:
        rel["precisao_anotada"] = precisao_anotada(revisoes)
    linhas = amostrar(d, amostra, semente) if amostra else []
    return rel, linhas


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--date", required=True)
    ap.add_argument("--base", type=Path, help="diretório de dados (padrão: DATA_DIR)")
    ap.add_argument("--saida", type=Path, help="JSON de saída (padrão: {base}/ops/vinculos/{date}.json)")
    ap.add_argument("--anterior", help="data anterior, para a estabilidade")
    ap.add_argument("--amostra", type=int, default=0, help="pares por (tipo, grau) no CSV de revisão")
    ap.add_argument("--semente", default="0")
    ap.add_argument("--referencia", type=Path, default=REFERENCIA)
    ap.add_argument("--revisao", type=Path, action="append", default=[], help="CSV/YAML com a coluna `revisao` preenchida (repetível)")
    ap.add_argument("--falhar-abaixo", action="store_true")
    a = ap.parse_args(argv)
    configure_logging()
    base = a.base or data_dir()
    saida = a.saida or base / "ops" / "vinculos" / f"{a.date}.json"
    rel, linhas = avaliar(base, a.date, referencia_arq=a.referencia, anterior=a.anterior, amostra=a.amostra, semente=a.semente, revisoes=a.revisao)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(json.dumps(rel, ensure_ascii=False, indent=1), encoding="utf-8")
    log.info("avaliação gravada", caminho=str(saida))
    if a.amostra:
        csv_path = saida.with_suffix(".amostra.csv")
        gravar_csv(csv_path, linhas)
        log.info("amostra gravada", caminho=str(csv_path), pares=len(linhas))
    motivos = reprovacoes(rel)
    cob = rel["cobertura"]
    print(f"{a.date}: {cob['raizes_com_acessos']} raízes com acessos; CNPJs >= 5.000 sem ASN: {cob['cnpjs_ge_5000_sem_asn']['vinculo_atual']} (vínculo atual), "
          f"{cob['cnpjs_ge_5000_sem_asn']['apos_grupo']} (após o grupo); saída: {saida}")
    for m in motivos:
        print("reprovado:", m, file=sys.stderr)
    return 1 if (motivos and a.falhar_abaixo) else 0


if __name__ == "__main__":
    sys.exit(main())
