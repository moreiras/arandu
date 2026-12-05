# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Grupos com sessão própria nos PTTs do IX.br, por distância: `GET /ixps/adesao` (todos os PTTs), `GET /ixps/{code}/adesao` e `GET /ixps/{code}/adesao/grupos`.

Lê só `territorio/adesao_ptt.json.gz` e `territorio/adesao_ptt_grupos.json.gz`; snapshot sem o arquivo devolve 404 (204 com `?opcional=1`), nunca calcula na hora.
Registrado antes do roteador de `/ixps`: `/ixps/adesao` não pode cair em `/ixps/{code}`."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query, Request

from api.services import adesao as ad

router = APIRouter()

_DESCRICAO_COMUM = """
**Contagem medida na data do snapshot, não previsão de adesão.** A unidade é o grupo econômico das operadoras com acessos de banda larga fixa no SICI (membros fortes e prováveis; operadora
sem grupo é a própria raiz de CNPJ). O grupo tem sessão própria no PTT quando algum dos seus ASNs é vizinho direto do route server ali. A distância é em linha reta do centroide do município
ao PIX mais próximo do PTT, em duas medidas por grupo: a do município atendido mais próximo (`mais_proximo`, entre os que têm a parcela mínima dos acessos do grupo) e a mediana dos acessos
(`mediana`). O grupo econômico é inferido e tem grau: `fortes` repete as contagens só com vínculo de fato e de grau forte.

Metadados: `natureza` (`inferido`), `metodo_versao`, `metodo`, `limites`, `situacoes` (a ordem das situações de cada faixa), `parametros`, `fontes` e `insumos` (o que havia de cada insumo opcional na data).
`situacoes` de um grupo em um PTT: `com_sessao`; `por_terceiros` (sem sessão, mas com prefixo que chega ao PTT por outro participante); `sessao_em_outro_ptt` (nada neste PTT, sessão própria em outro);
`em_nenhum_ptt`; `sem_asn` (não tem como abrir sessão).

Por PTT: `membros` e `cdns`; `sessoes` (ASNs com sessão, quantos são de grupos com acessos declarados, quantos não e `grupos`, o número de grupos com sessão); `distancia` (P50, P80 e P90 em km das duas medidas, entre
os grupos com sessão); `perfil` (fração acumulada dos grupos com sessão até cada distância); `faixas` (por faixa de distância do município mais próximo, os grupos em cada situação).
"""


def _docs(request: Request, date: Optional[str]) -> tuple[str, dict]:
    store = request.app.state.store
    d = store.resolve_date(date)
    if d is None:
        raise HTTPException(404, "Nenhum snapshot disponível")
    doc = store.adesao_doc(d)
    if not doc:
        raise HTTPException(404, f"Grupos com sessão própria por distância não publicados no snapshot {d}.")
    return d, doc


@router.get(
    "/ixps/adesao",
    summary="Grupos com sessão nos PTTs, por distância (todos os PTTs)",
    description="""
Os metadados do cálculo, `totais` do país e, em `ptts`, o resumo de cada PTT: `nome`, `uf`, `membros`, `cdns`, `sessoes`, `distancia` e `fortes` (grupos e distância só com vínculo forte).
Sem `perfil` e sem `faixas` (vêm em `/ixps/{code}/adesao`). Cacheada por snapshot.
""" + _DESCRICAO_COMUM,
)
def adesao_nacional(request: Request, date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD).")) -> dict:
    _, doc = _docs(request, date)
    return ad.nacional(doc)


@router.get(
    "/ixps/{code}/adesao/grupos",
    summary="Grupos econômicos sem sessão num PTT, do mais próximo ao mais distante",
    description="""
Lista nominal dos grupos econômicos com acessos de banda larga fixa e ASN que ainda não têm sessão própria no PTT, em ordem de distância do município atendido mais próximo (`km_mais_proximo`) e,
em empate, de acessos. Cada item: `cnpj` e `empresa` (a maior empresa do grupo), `empresas` (quantas o grupo tem), `asns` (até 20), `acessos`, `km_mais_proximo`, `km_mediana`, `situacao`
(`por_terceiros`, `sessao_em_outro_ptt` ou `em_nenhum_ptt`) e `vinculo_provavel` (o grupo tem membro de grau provável). `total` é o total de grupos sem sessão do PTT; o arquivo guarda só os `lista_max`
mais próximos, e `total_na_lista` conta os que passam pelo filtro `situacao` dentro do que ele guarda. Titular pessoa natural (empresário individual, MEI) sai pelo nome público.
Até 100 itens por página (`limit`), sem `offset`, sem login; mais que isso exige login. Inferido: só dados e comparações, sem juízo sobre quem aderiu ou não.
""",
)
def adesao_grupos(
    code: str,
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD)."),
    limit: int = Query(100, ge=1, le=500, description="Itens por página (até 100 sem login)."),
    offset: int = Query(0, ge=0, description="Itens a pular (qualquer valor acima de 0 exige login)."),
    situacao: Optional[Literal["por_terceiros", "sessao_em_outro_ptt", "em_nenhum_ptt"]] = Query(None, description="Filtra por situação do grupo no PTT."),
) -> dict:
    store = request.app.state.store
    d = store.resolve_date(date)
    if d is None:
        raise HTTPException(404, "Nenhum snapshot disponível")
    doc = store.adesao_grupos_doc(d)
    if not doc:
        raise HTTPException(404, f"Lista de grupos sem sessão dos PTTs não publicada no snapshot {d}.")
    r = ad.grupos(doc, code.lower(), limit, offset, situacao)
    if r is None:
        raise HTTPException(404, f"PTT '{code}' sem lista de grupos no snapshot '{d}'")
    return r


@router.get(
    "/ixps/{code}/adesao",
    summary="Grupos com sessão num PTT, por distância",
    description="""
Os metadados do cálculo, `code`, `ptt` (o PTT completo, com `perfil`, `faixas` e `fortes`) e `lista_total` (o total de grupos sem sessão do PTT no arquivo da lista nominal, ou `null` se ele não existe;
a lista está em `/ixps/{code}/adesao/grupos`). PTT que não consta no artefato: 404. Cacheada por snapshot.
""" + _DESCRICAO_COMUM,
)
def adesao_ptt(code: str, request: Request, date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD).")) -> dict:
    d, doc = _docs(request, date)
    code = code.lower()
    r = ad.por_ptt(doc, code, request.app.state.store.adesao_grupos_doc(d))
    if r is None:
        raise HTTPException(404, f"PTT '{code}' sem grupos com sessão própria por distância no snapshot '{d}'")
    return r
