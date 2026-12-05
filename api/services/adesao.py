# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Grupos com sessão própria nos PTTs, por distância, a partir de `territorio/adesao_ptt.json.gz` e `territorio/adesao_ptt_grupos.json.gz`.

Só leitura dos artefatos publicados (nada é calculado na hora). O resumo nacional não leva `perfil` nem `faixas`; a lista nominal dos
grupos sem sessão vem do arquivo de grupos, que guarda só os `lista_max` mais próximos de cada PTT."""
from __future__ import annotations

from typing import Optional

# metadados repetidos nas rotas e na tool do MCP
META = ("snapshot_date", "natureza", "metodo_versao", "metodo", "limites", "situacoes", "parametros", "fontes", "insumos")
# o que o resumo nacional tira do PTT (a página de todos os PTTs não usa; a do PTT traz inteiro)
_SO_NO_PTT = ("perfil", "faixas")
# situações que a lista nominal guarda (as de quem não tem sessão no PTT mas tem acessos e ASN)
SITUACOES_LISTA = ("por_terceiros", "sessao_em_outro_ptt", "em_nenhum_ptt")


def meta(doc: dict) -> dict:
    return {k: doc.get(k) for k in META}


def resumo_ptt(p: dict) -> dict:
    """O PTT sem `perfil` e sem `faixas`, também nas contagens `fortes`."""
    r = {k: v for k, v in p.items() if k not in _SO_NO_PTT}
    if isinstance(r.get("fortes"), dict):
        r["fortes"] = {k: v for k, v in r["fortes"].items() if k not in _SO_NO_PTT}
    return r


def nacional(doc: dict) -> dict:
    ptts = {c: resumo_ptt(p) for c, p in sorted((doc.get("ptts") or {}).items())}
    return {**meta(doc), "totais": doc.get("totais") or {}, "ptts": ptts}


def lista_total(grupos_doc: Optional[dict], code: str) -> Optional[int]:
    """O `total` de grupos sem sessão do PTT no arquivo de grupos, ou `None` se o arquivo ou o PTT não constam."""
    p = ((grupos_doc or {}).get("ptts") or {}).get(code)
    return None if p is None else p.get("total")


def por_ptt(doc: dict, code: str, grupos_doc: Optional[dict] = None) -> Optional[dict]:
    """O PTT inteiro e os metadados. `None` se o PTT não consta no artefato."""
    p = (doc.get("ptts") or {}).get(code)
    if p is None:
        return None
    return {**meta(doc), "code": code, "ptt": p, "lista_total": lista_total(grupos_doc, code)}


def grupos(grupos_doc: dict, code: str, limit: int, offset: int, situacao: Optional[str]) -> Optional[dict]:
    """Uma página dos grupos sem sessão do PTT, dos mais próximos aos mais distantes. `None` se o PTT não consta.

    `total`: grupos sem sessão do PTT (o arquivo guarda só os `lista_max` primeiros); `total_na_lista`: quantos deles o arquivo guarda
    e passam pelo filtro de `situacao`, a base da paginação."""
    p = (grupos_doc.get("ptts") or {}).get(code)
    if p is None:
        return None
    todos = p.get("grupos") or []
    if situacao:
        todos = [g for g in todos if g.get("situacao") == situacao]
    return {"snapshot_date": grupos_doc.get("snapshot_date"), "code": code, "total": p.get("total"), "total_na_lista": len(todos),
            "lista_max": grupos_doc.get("lista_max"), "limit": limit, "offset": offset, "situacao": situacao,
            "grupos": todos[offset:offset + limit]}
