# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tool de licitações com propostas em aberto do MCP: `licitacao_abertas`.

Mesma fonte das rotas `/licitacoes/abertas` e `/licitacoes/abertas/resumo` (`api.services.licitacoes_abertas`): sem `date`, o estado atual de `cache/`; com `date`, a cópia do snapshot.
"""
from __future__ import annotations

from typing import Optional

from api.services import licitacoes_abertas as la
from api.services.empresas import EmpresasErro
from mcp_server.contexto import _store, mcp

#: o teto de 25 linhas por chamada, e o objeto cortado em 200 caracteres, é o que mantém o texto livre dos editais fora de saída em massa: quem precisa de mais usa a API (com login)
TETO = 25
OBJETO_MAX = 200

_AVISO = ("A situação de uma licitação muda em horas (suspensão, revogação, prorrogação): o PNCP no instante da coleta (`coletado_em`) e o sistema de origem (`link_origem`) são a referência. "
          "Não diga que está aberta: diga \"com recebimento de propostas até <encerramento_propostas>, segundo o PNCP em <coletado_em>\". Dado declarado; a `classe` é inferida por regra e erra; sem recomendação.")


def _curta(linha: dict) -> dict:
    o = linha.get("objeto") or ""
    return {**linha, "objeto": o if len(o) <= OBJETO_MAX else o[:OBJETO_MAX - 1].rstrip() + "…"}


@mcp.tool()
def licitacao_abertas(uf: Optional[str] = None, regiao: Optional[str] = None, ibge: Optional[str] = None, classe: Optional[str] = None, grupo: Optional[str] = None,
                      esfera: Optional[str] = None, modalidade: Optional[int] = None, limit: int = 15, offset: int = 0, date: Optional[str] = None) -> dict:
    """Licitações de telecomunicações com recebimento de propostas até uma data, segundo o PNCP no instante da coleta (declarado pela fonte; classe de serviço INFERIDA por regra).

    Sem `date`: o estado atual da coleta (`coletado_em`); com `date`: o que o snapshot tinha. Devolve `resumo` do filtro (contagens por classe, UF, esfera, modalidade), `total` do filtro e as linhas por data
    de encerramento das propostas (sem ordenar por valor), com `objeto` resumido e `link_origem`. A lista é a do instante da coleta: não é filtrada pelo relógio, e o que já passou do encerramento desde
    então continua nela. Até 25 linhas por chamada. Só dados, sem recomendação nem juízo sobre órgão ou fornecedor.

    Args:
        uf: Sigla da UF do órgão (ex.: "SP").
        regiao: Norte, Nordeste, Centro-Oeste, Sudeste ou Sul.
        ibge: Código IBGE (7 dígitos) do município do órgão.
        classe: Classe de serviço (ex.: internet_dedicada).
        grupo: conectividade ou telecom (todas).
        esfera: federal, estadual, distrital, municipal ou nao_se_aplica.
        modalidade: Código da modalidade no PNCP (ex.: 6, pregão eletrônico).
        limit: Linhas por chamada (1..25).
        offset: A pular (acima de 0 só com login ou chave).
        date: Data do snapshot (YYYY-MM-DD). Omita para o estado atual.
    """
    limit, offset = max(1, min(limit, TETO)), max(0, offset)
    if (date or "").strip():
        d = _store.resolve_date(date)
        doc = _store.licitacoes_abertas_doc(d) if d else None
        if not doc:
            raise ValueError(f"Licitações com propostas em aberto não publicadas no snapshot {d}.")
    else:
        doc = _store.licitacoes_abertas_atual_doc()
        if not doc:
            raise ValueError("Licitações com propostas em aberto ainda não coletadas nesta instância.")
    try:
        f = la.filtros(uf=uf, regiao=regiao, ibge=ibge, classe=classe, grupo=grupo, esfera=esfera, modalidade=modalidade)
        r = la.lista(doc, f, limit, offset)
    except EmpresasErro as e:
        raise ValueError(e.mensagem)
    m = la.meta(doc)
    return {"snapshot_date": m.get("snapshot_date"), **{k: m[k] for k in ("estado", "coletado_em", "referencia", "natureza", "ordem") if k in m}, "aviso": _AVISO, "frase_modelo": la.FRASE,
            "fonte": (doc.get("fonte") or {}).get("nome"), "precisao_da_classe": (doc.get("classificacao") or {}).get("avaliacao"),
            "filtros": f, "resumo": la.resumo(doc, f), "total": r["total"], "limit": limit, "offset": offset, "licitacoes": [_curta(x) for x in r["licitacoes"]]}
