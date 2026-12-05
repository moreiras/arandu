# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Influência estimada dos PTTs, a partir de `territorio/influencia_ptt.json.gz`: recorte nacional (índice compacto por município) e por PTT.

Só leitura do artefato publicado (nada é calculado na hora). O artefato já não traz nome de operadora, CNPJ nem grupo; aqui só se recorta."""
from __future__ import annotations

from typing import Optional

# metadados repetidos nas duas rotas e na tool do MCP
META = ("snapshot_date", "natureza", "metodo_versao", "limites", "metodo", "parametros", "fontes", "insumos", "campos_fora")
# ordem das colunas de cada município no índice nacional (lista em vez de objeto: o índice tem milhares de linhas)
CAMPOS_MUNICIPIO = ["acessos", "atribuidos", "n_efetivo", "fora", "ptts"]


def meta(doc: dict) -> dict:
    """Metadados, `totais` e `calibracao` do documento (o que toda resposta repete)."""
    return {**{k: doc.get(k) for k in META}, "totais": doc.get("totais") or {}, "calibracao": doc.get("calibracao") or {}}


def resumo_ptt(p: dict) -> dict:
    """O PTT sem a lista de municípios e sem os pontos dos PIX (o `ponto` médio já está no documento)."""
    pix = p.get("pix") or {}
    r = {k: v for k, v in p.items() if k not in ("municipios_parcela", "pix")}
    return {**r, "pix_total": pix.get("total"), "pix_aproximado": bool(pix.get("aproximado"))}


def linha_municipio(m: dict) -> list:
    return [m.get(c) for c in CAMPOS_MUNICIPIO]


def nacional(doc: dict) -> dict:
    """Todos os PTTs resumidos e o índice por município em listas na ordem de `campos_municipio`. Sem `municipios_nomes`: o mapa já tem os nomes pela malha."""
    ptts = {c: resumo_ptt(p) for c, p in sorted((doc.get("ptts") or {}).items())}
    municipios = {i: linha_municipio(m) for i, m in (doc.get("municipios") or {}).items()}
    return {**meta(doc), "ptts": ptts, "campos_municipio": list(CAMPOS_MUNICIPIO), "municipios": municipios}


def por_ptt(doc: dict, code: str) -> Optional[dict]:
    """O PTT inteiro (com `pix` e `municipios_parcela`) e os nomes só dos municípios dele. `None` se o PTT não consta no artefato."""
    p = (doc.get("ptts") or {}).get(code)
    if p is None:
        return None
    nomes_doc = doc.get("municipios_nomes") or {}
    nomes = {i: nomes_doc[i] for i in (p.get("municipios_parcela") or {}) if i in nomes_doc}
    return {**meta(doc), "ixp": code, "ptt": p, "municipios_nomes": nomes}


def municipio(doc: dict, ibge: str) -> Optional[dict]:
    """A linha de um município com `fora` nomeado por `campos_fora`. `None` se o município não consta no índice."""
    m = (doc.get("municipios") or {}).get(ibge)
    if m is None:
        return None
    campos = doc.get("campos_fora") or []
    fora = m.get("fora") or []
    return {"ibge": ibge, "nome": (doc.get("municipios_nomes") or {}).get(ibge), "acessos": m.get("acessos"), "atribuidos": m.get("atribuidos"),
            "n_efetivo": m.get("n_efetivo"), "fora": {c: (fora[i] if i < len(fora) else None) for i, c in enumerate(campos)},
            "ptts": [{"ixp": c, "parcela": x} for c, x in (m.get("ptts") or [])]}
