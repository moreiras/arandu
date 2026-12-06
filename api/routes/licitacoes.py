# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações de telecomunicações com recebimento de propostas em aberto (PNCP).

  * `GET /licitacoes/abertas/resumo` — metadados, método, cobertura da coleta e contagens (por classe, UF, região, esfera, modalidade), sem linhas.
  * `GET /licitacoes/abertas` — as linhas, com filtros, na ordem de encerramento das propostas; `suspensas=true` devolve as suspensas.

Sem `date`, lê o estado atual de `cache/` (regravado pelo coletor a cada rodada; `Cache-Control: public, max-age=900`, nunca imutável); com `date`, a cópia imutável do snapshot.
A API devolve o arquivo como está, sem filtrar pelo relógio do servidor: `coletado_em` diz de quando é. Dado declarado pelo PNCP; a classe de serviço é inferida por regra e erra.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from api.services import licitacoes_abertas as s
from api.services.empresas import EmpresasErro

router = APIRouter()

_DOC = """
**Licitações de telecomunicações com recebimento de propostas até uma data, segundo o PNCP no instante da coleta** (`coletado_em`). Não afirma que a licitação está aberta: a situação muda em horas
(suspensão, revogação, prorrogação) e o sistema de origem de cada licitação (`link_origem`) é a referência. Dado declarado pela fonte; a classe de serviço é inferida por regra automática sobre o objeto
e erra (precisão medida em `classificacao.avaliacao`). A UF e o município são os da unidade do órgão que compra, não os do local do serviço. `valor_estimado` nulo é "não informado", não zero.

Sem `date`: o estado atual da coleta (`Cache-Control: public, max-age=900`). Com `date`: o que a coleta daquele snapshot tinha (imutável). A API não filtra pelo relógio do servidor: a lista é a do instante
da coleta, e o que já passou do encerramento desde então continua nela. Ordem: data e hora de encerramento do recebimento de propostas, depois o número de controle; sem ordenação por valor.
"""


def _doc(request: Request, date: Optional[str]) -> dict:
    store = request.app.state.store
    if not (date or "").strip():
        doc = store.licitacoes_abertas_atual_doc()
        if not doc:
            raise HTTPException(404, "Licitações com propostas em aberto ainda não coletadas nesta instância.")
        return doc
    d = store.resolve_date(date)
    doc = store.licitacoes_abertas_doc(d) if d else None
    if not doc:
        raise HTTPException(404, f"Licitações com propostas em aberto não publicadas no snapshot {d}.")
    return doc


@router.get(
    "/licitacoes/abertas/resumo",
    summary="Licitações de telecom com recebimento de propostas em aberto (PNCP): resumo, método e cobertura da coleta",
    description=_DOC + """
Devolve `coletado_em`, `referencia`, `aviso`, `limites`, `fonte`, `licenca`, `classificacao` e `metodo`, `cobertura` (idade da leitura de cada fatia) e `resumo` (total, grupo, classe, UF, região, esfera,
modalidade, marcadores, janela de encerramentos). Com `uf`, as contagens são recalculadas das linhas da UF (`resumo.fora_da_lista` é nacional e vai nulo no recorte). Sem linhas. Inferido e declarado.

Sem o arquivo: 404 (204 com `?opcional=1`).
""",
)
def licitacoes_abertas_resumo(
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD). Omita para o estado atual da coleta."),
    uf: Optional[str] = Query(None, description="Sigla da UF do órgão (recalcula o resumo para a UF)."),
) -> dict:
    doc = _doc(request, date)
    try:
        return s.resumo_doc(doc, s.filtros(uf=uf))
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


@router.get(
    "/licitacoes/abertas",
    summary="Licitações de telecom com recebimento de propostas em aberto (PNCP): linhas por data de encerramento",
    description=_DOC + """
Uma linha por licitação: órgão (`cnpj` do órgão público), esfera, UF, município, modalidade, modo de disputa, SRP, `classe` e `classes`, marcadores, `conectividade`, `objeto` resumido, `valor_estimado`,
abertura e encerramento do recebimento de propostas, situação, `link_origem` e as datas de leitura. `total` é o do filtro. Filtros: `uf`, `regiao`, `ibge`, `classe`, `grupo` (`conectividade` ou `telecom`),
`esfera`, `modalidade` (código do PNCP), `srp`; `suspensas=true` devolve a lista das suspensas no lugar da principal.

Até 100 linhas por página (`limit`), sem `offset`, sem login; mais que isso exige login. Sem o arquivo: 404 (204 com `?opcional=1`).
""",
)
def licitacoes_abertas(
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD). Omita para o estado atual da coleta."),
    uf: Optional[str] = Query(None, description="Sigla da UF do órgão."),
    regiao: Optional[str] = Query(None, description="Região do órgão (ex.: `Sudeste`)."),
    ibge: Optional[str] = Query(None, description="Código IBGE (7 dígitos) do município do órgão."),
    classe: Optional[str] = Query(None, description="Classe de serviço (ex.: `internet_dedicada`)."),
    grupo: Optional[str] = Query(None, description="`conectividade` (só as classes de conectividade) ou `telecom` (todas)."),
    esfera: Optional[str] = Query(None, description="`federal`, `estadual`, `distrital`, `municipal` ou `nao_se_aplica`."),
    modalidade: Optional[int] = Query(None, ge=1, le=99, description="Código da modalidade no PNCP (ex.: 6 = Pregão eletrônico)."),
    srp: Optional[bool] = Query(None, description="Só as de sistema de registro de preços (`true`) ou só as que não são (`false`)."),
    suspensas: bool = Query(False, description="`true`: devolve as licitações suspensas no lugar da lista principal."),
    limit: int = Query(50, ge=1, le=500, description="Linhas por página (até 100 sem login)."),
    offset: int = Query(0, ge=0, description="Linhas a pular (qualquer valor acima de 0 exige login)."),
) -> dict:
    doc = _doc(request, date)
    try:
        f = s.filtros(uf=uf, regiao=regiao, ibge=ibge, classe=classe, grupo=grupo, esfera=esfera, modalidade=modalidade, srp=srp)
        return s.lista(doc, f, limit, offset, suspensas)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)
