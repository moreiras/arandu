# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Prefixos de um AS nos PTTs do IX.br: resumo por PTT e lista de prefixos de um PTT. Funções puras sobre `prefixos_ptt/asns/{asn}.json.gz`.

O route server só vê o que recebe: peering bilateral fora dele não aparece. "Via terceiros" é o que o route server recebeu de outro membro com o AS como
origem, o que não garante uso. As communities são a declaração do membro e o efeito é inferido. Nenhum contato aqui: só ASN, prefixos públicos e códigos.
"""
from __future__ import annotations

from typing import Optional

AFIS = ("v6", "v4")
LIMITES = ("O route server só vê o que recebe: peering bilateral fora dele não aparece. \"Via terceiros\" é o prefixo recebido pelo route server de outro membro, com o AS "
           "como origem, e não garante que alguém use esse caminho. O universo são os prefixos que o AS origina na tabela global (RouteViews e RIS). Um prefixo coberto por "
           "um menos específico visto no PTT conta como coberto, não como ausente. \"Sem dado\" é a família sem leitura do looking glass naquela data. As rotas rejeitadas "
           "por sessão são exatas; os prefixos marcados como rejeitados vêm de uma amostra, então um rejeitado fora dela aparece como ausente. As communities são a "
           "declaração do membro, o perfil é inferido, e não há communities por prefixo na coleta.")
SELOS = {"universo": "fato", "contagens": "fato", "rejeicoes": "fato", "communities": "inferido"}


def _completo(linha: dict) -> Optional[bool]:
    """Todos os prefixos do universo chegam direto do AS, nas famílias com leitura. None se nenhuma família tem leitura e universo."""
    fams = [f for f in linha["familias"].values() if f.get("status") == "ok" and f.get("universo")]
    if not fams:
        return None
    return all(f["direto"] + f["direto_e_terceiros"] == f["universo"] for f in fams)


def resumo(doc: dict) -> dict:
    """Regra fixa da frase de resumo: em quantos PTTs todos os prefixos chegam direto, e em quantos parte deles só chega por terceiros."""
    linhas = doc.get("ptts") or []
    avaliados = [ln for ln in linhas if _completo(ln) is not None]
    return {"ptts": len(linhas), "ptts_avaliados": len(avaliados), "ptts_todos_diretos": sum(1 for ln in avaliados if _completo(ln)),
            "ptts_com_so_terceiros": sum(1 for ln in linhas if any((f.get("so_terceiros") or 0) > 0 for f in ln["familias"].values()))}


def bloco_asn(doc: Optional[dict], meta: Optional[dict], asn: int) -> Optional[dict]:
    """Resumo por PTT, sem as listas de prefixos. None se o snapshot não tem o artefato; o AS fora de qualquer PTT vem com `ptts` vazio."""
    if meta is None:
        return None
    doc = doc or {"ptts": []}
    linhas = [{k: v for k, v in ln.items() if k != "prefixos"} | {"prefixos_total": len(ln.get("prefixos") or [])} for ln in doc.get("ptts") or []]
    return {"snapshot_date": meta.get("snapshot_date"), "asn": asn, "selos": SELOS, "limites": LIMITES, "ptts_com_leitura": meta.get("ptts_com_leitura"),
            "resumo": resumo(doc), "ptts": linhas}


def lista_ptt(doc: Optional[dict], meta: Optional[dict], asn: int, ptt: str, limit: int, offset: int, estado: Optional[str] = None,
              familia: Optional[str] = None) -> Optional[dict]:
    """Linha de um PTT com a lista de prefixos paginada (IPv6 antes de IPv4). None se o artefato ou o PTT do AS não existe."""
    if meta is None or not doc:
        return None
    ln = next((x for x in doc.get("ptts") or [] if x["ixp"] == ptt), None)
    if ln is None:
        return None
    itens = [p for p in ln.get("prefixos") or [] if (not estado or p.get("e") == estado) and (not familia or p.get("f") == familia)]
    return {"snapshot_date": meta.get("snapshot_date"), "asn": asn, "selos": SELOS, "limites": LIMITES,
            **{k: v for k, v in ln.items() if k != "prefixos"}, "prefixos_total": len(itens), "limit": limit, "offset": offset, "prefixos": itens[offset:offset + limit]}
