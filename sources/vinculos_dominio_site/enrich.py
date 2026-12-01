# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Produtor `dominio_site` do vínculo entre empresas (plano-melhoria-vinculos.md, F4; contrato em docs/vinculos-contrato.md).

Junta o titular do domínio no RDAP do Registro.br (`rdap_dominios`) e o CNPJ publicado no site (`sites_cnpj`) aos domínios que cada raiz de CNPJ
usa nos contatos (e-mails das outorgas, contatos RDAP de ASN e website do PeeringDB) e grava `summary/vinculos_dominio_site.json.gz`.

Regras (A é a raiz que usa o domínio; B, a outra):
  - `titular_dominio` (tipo `dominio`): o RDAP diz que o domínio usado nos contatos de A pertence ao CNPJ de B ≠ A. Forte se o núcleo
    do domínio está no nome de A ou de B; senão provável (titular pode ser contador, hospedagem ou web designer).
  - `site_publica_cnpj` (tipo `site`): o site de um domínio de A publica o CNPJ de B ≠ A. Forte se a página publica também o CNPJ de A ou se B
    é a única outra raiz da página; provável se a página traz CNPJ de `dominio.site_raizes_lista` (3) raízes ou mais (pode ser lista de
    parceiros) ou duas outras raízes sem a de A.
  - `redirecionamento_dominio` (tipo `dominio`, provável): o domínio dos contatos de um ASN da raiz B redireciona para um domínio da raiz A.
Domínio usado por mais de `dominio.max_raizes_dominio_titular` (3) raízes é de terceiro e não gera aresta.

Privacidade: a aresta leva só as raízes, o tipo, o grau e evidências {tipo, fonte, data}; nunca domínio, URL, e-mail nem conteúdo de página.

Uso:
    python -m sources.vinculos_dominio_site.enrich --date 2026-12-01
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core import contatos, dominios as dom
from core.common import configure_logging, data_dir, today_str
from core.vinculos import GRAUS, aresta, carregar_config, gravar_produtor

PRODUTOR = "dominio_site"


def _unir(arestas: dict, a: str, b: str, tipo: str, grau: str, evidencia: dict) -> None:
    """Acumula por (a, b, tipo): o maior grau e as evidências distintas."""
    if a == b:
        return
    a, b = sorted((a, b))
    atual = arestas.get((a, b, tipo))
    if atual is None:
        arestas[(a, b, tipo)] = {"grau": grau, "evidencias": [evidencia]}
        return
    if GRAUS.index(grau) < GRAUS.index(atual["grau"]):
        atual["grau"] = grau
    if evidencia not in atual["evidencias"]:
        atual["evidencias"].append(evidencia)


def construir(base: Path, date_str: str, log=None) -> tuple[list[dict], dict, dict]:
    """(arestas, fontes, métricas)."""
    cfg = carregar_config()
    gratuitos = (cfg.get("contato") or {}).get("dominios_gratuitos") or []
    cfg_dom = cfg.get("dominio") or {}
    max_raizes = int(cfg_dom.get("max_raizes_dominio_titular", 3))
    raizes_lista = int(cfg_dom.get("site_raizes_lista", 3))

    outorgas = dom.dominios_das_outorgas(base, date_str, gratuitos)
    por_asn, _ = dom.dominios_dos_asns(base, date_str, gratuitos)
    raiz_asn = dom.raiz_por_asn(base, date_str)
    de_asn: dict[str, set[str]] = {}                  # raiz -> domínios dos contatos dos ASNs dela
    for asn, doms in por_asn.items():
        if asn in raiz_asn:
            de_asn.setdefault(raiz_asn[asn], set()).update(doms)
    por_raiz: dict[str, set[str]] = {}
    for fonte in (outorgas, de_asn):
        for raiz, doms in fonte.items():
            por_raiz.setdefault(raiz, set()).update(doms)
    usuarios: dict[str, set[str]] = {}                # domínio -> raízes que o usam nos contatos
    for raiz, doms in por_raiz.items():
        for d in doms:
            usuarios.setdefault(d, set()).add(raiz)
    usuarios_asn: dict[str, set[str]] = {}
    for raiz, doms in de_asn.items():
        for d in doms:
            usuarios_asn.setdefault(d, set()).add(raiz)

    rdap = dom.ler_recente(base, date_str, "rdap_dominios.json.gz").get("dominios") or {}
    sites = dom.ler_recente(base, date_str, "sites_cnpj.json.gz").get("dominios") or {}
    dono: dict[str, tuple[str, str]] = {}             # domínio -> (raiz do titular, data da leitura)
    for d, v in rdap.items():
        raiz = (v.get("documento") or "")[:8]
        if len(raiz) == 8 and v.get("em"):
            dono[d] = (raiz, v["em"])

    cfg_ct = cfg.get("contato") or {}
    nomes = dom.nomes_por_raiz(base, date_str)

    def bate(d: str, ns: set[str]) -> bool:
        return contatos.dominio_bate_com_nome(d, ns, cfg_ct.get("termos_genericos_dominio") or [], int(cfg_ct.get("tamanho_min_nucleo_dominio", 3)))

    arestas: dict[tuple, dict] = {}
    n = {"titular_dominio": 0, "site_publica_cnpj": 0, "redirecionamento_dominio": 0}
    for d, (b, em) in sorted(dono.items()):
        raizes = usuarios.get(d, set())
        if not raizes or len(raizes) > max_raizes:
            continue
        # Titular que não tem o nome no domínio (contador, hospedagem, web designer registrando para o cliente) não prova grupo: provável.
        for a in sorted(raizes - {b}):
            proprio = bate(d, nomes.get(a, set()) | nomes.get(b, set()))
            _unir(arestas, a, b, "dominio", "forte" if proprio else "provavel",
                  {"tipo": "titular_dominio", "fonte": "rdap_dominios", "data": em})
            n["titular_dominio"] += 1

    for d, v in sorted(sites.items()):
        if v.get("status") != "ok" or not v.get("em"):
            continue
        em = v["em"]
        pagina = {c[:8] for c in v.get("cnpjs") or []}
        raizes = usuarios.get(d, set())
        if pagina and raizes and len(raizes) <= max_raizes:
            for a in sorted(raizes):
                outras = pagina - {a}
                for b in sorted(outras):
                    if len(pagina) >= raizes_lista:
                        grau = "provavel"
                    else:
                        grau = "forte" if a in pagina or len(outras) == 1 else "provavel"
                    _unir(arestas, a, b, "site", grau, {"tipo": "site_publica_cnpj", "fonte": "sites_cnpj", "data": em})
                    n["site_publica_cnpj"] += 1
        final = v.get("dominio_final")
        if final and final != d and len(usuarios_asn.get(d, ())) <= max_raizes:
            donas = set(usuarios.get(final, set()))
            if final in dono:
                donas.add(dono[final][0])
            if donas and len(usuarios.get(final, set())) <= max_raizes:
                for b in sorted(usuarios_asn.get(d, set())):
                    for a in sorted(donas - {b}):
                        _unir(arestas, a, b, "dominio", "provavel", {"tipo": "redirecionamento_dominio", "fonte": "sites_cnpj", "data": em})
                        n["redirecionamento_dominio"] += 1

    lista = [aresta(a, b, tipo, v["grau"], v["evidencias"]) for (a, b, tipo), v in arestas.items()]
    fontes = {"rdap_dominios": _data_mais_recente(rdap), "sites_cnpj": _data_mais_recente(sites)}
    metricas = {"dominios_com_titular": len(dono), "dominios_com_site_lido": sum(1 for v in sites.values() if v.get("status") == "ok"),
                "regras_disparadas": n, "arestas": len(lista),
                "por_grau": {g: sum(1 for x in lista if x["grau"] == g) for g in GRAUS}}
    if log:
        log.info("vinculos_dominio_site: arestas", **{k: v for k, v in metricas.items() if k != "por_grau"}, **metricas["por_grau"])
    return lista, fontes, metricas


def _data_mais_recente(dominios: dict) -> str:
    datas = [v["em"] for v in dominios.values() if v.get("em")]
    return max(datas) if datas else "ausente"


def run(date_str: str, base: Path, log) -> dict:
    lista, fontes, metricas = construir(base, date_str, log)
    gravar_produtor(base, date_str, PRODUTOR, lista, fontes=fontes, metricas=metricas)
    return metricas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Vínculos por titular de domínio (RDAP) e CNPJ publicado no site")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produtor sempre refaz")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        print(run(a.date, data_dir(), log))
    except Exception:
        log.exception("falha em vinculos_dominio_site")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
