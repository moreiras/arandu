# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Influência estimada dos PTTs do IX.br: `GET /ixps/influencia` (país, por município) e `GET /ixps/{code}/influencia`.

Lê só `territorio/influencia_ptt.json.gz`; snapshot sem o arquivo devolve 404 (204 com `?opcional=1`), nunca calcula na hora.
Rotas novas, e não campo novo em `/area-influencia`: `?date=` sai `immutable`, e o front só veria o campo mudando a URL.
Registrado antes do roteador de `/ixps`: `/ixps/influencia` não pode cair em `/ixps/{code}`."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from api.services import influencia as inf

router = APIRouter()

_DESCRICAO_COMUM = """
**Inferência, não medida de tráfego por município nem cobertura de rede.** Os acessos de banda larga fixa declarados ao SICI por município e operadora são repartidos entre os PTTs pelo roteamento
observado: a fração do espaço de endereços do grupo econômico da operadora que aparece em cada PTT (com peso maior para os prefixos geolocalizados perto do município), a distância em linha reta do
centroide do município ao PIX mais próximo, as CDNs presentes em cada PTT e os bloqueios por community nos route servers. A parte que não chega a PTT nenhum não é atribuída e aparece em `fora`.
O grupo econômico é inferido e tem grau: `totais.somas_fortes` e `acessos_atribuidos_fortes` repetem as somas só com vínculo de fato e de grau forte. Peering privado, cache dentro da rede da operadora
e trânsito não aparecem; só banda larga fixa entra. O mês do SICI (`fontes.sici`) difere da data do snapshot. Nenhum nome de operadora, CNPJ ou grupo é publicado, só contagens.

Metadados: `natureza` (`inferido`), `metodo_versao`, `limites`, `metodo` (o cálculo em texto), `parametros`, `fontes`, `insumos` (o que havia de cada insumo opcional na data) e `campos_fora`
(a ordem dos motivos de acesso não atribuído: sem ASN, sem espaço anunciado, prefixo fora dos PTTs, conteúdo sem PTT viável). `totais`: acessos do país, atribuídos e fora por motivo.
`calibracao`: constante de bps por acesso (`kappa_bps_por_acesso`) e a qualidade do ajuste, só para conferência.

Por PTT: `membros`; `acessos_atribuidos`; `operadoras` e `municipios` que recebem pelo menos meio acesso; `municipios_80` (quantos municípios somam 80% dos acessos); `p50_km`, `p80_km` e `p90_km`
(distância pesada pelos acessos atribuídos); `origem` (parte por prefixo em sessão própria e parte só por terceiros); `perfil_km` (fração acumulada dos acessos até cada distância); `cdns` (quantas CDNs
da lista estão no PTT); `trafego` (`medio_bps` medido, `explicado_bps` = acessos atribuídos × κ, e `medido_sobre_explicado`: acima de 1, o tráfego medido no PTT supera o que os acessos atribuídos explicam
pelo modelo, que não vê trânsito, redes móveis nem conteúdo fora da lista de CDNs; abaixo de 1, fica aquém).
"""


def _doc(request: Request, date: Optional[str]) -> tuple[str, dict]:
    store = request.app.state.store
    d = store.resolve_date(date)
    if d is None:
        raise HTTPException(404, "Nenhum snapshot disponível")
    doc = store.influencia_doc(d)
    if not doc:
        raise HTTPException(404, f"Influência estimada dos PTTs não publicada no snapshot {d}.")
    return d, doc


@router.get(
    "/ixps/influencia",
    summary="Influência estimada dos PTTs, por município (país)",
    description="""
Os metadados do cálculo, `totais`, `calibracao`, o resumo de cada PTT em `ptts` (tudo do PTT menos a lista de municípios; `ponto` é a média dos PIX, `pix_total` quantos PIX entraram e
`pix_aproximado` diz se algum foi posicionado no centroide do município do endereço ou da sede) e o índice por município. Para poupar bytes, cada município em `municipios` é uma lista na ordem de
`campos_municipio`: acessos do SICI no município, acessos atribuídos a algum PTT, número efetivo de PTTs (1 dividido pela soma dos quadrados das parcelas), os acessos que ficam fora na ordem de
`campos_fora` e os PTTs de maior parcela como `[código, parcela]`, em que a parcela é a fração dos acessos do município que o PTT recebe. Não traz os nomes dos municípios (a malha do mapa já os tem;
a rota por PTT traz os dos municípios dele). Cacheada por snapshot.
""" + _DESCRICAO_COMUM,
)
def influencia_nacional(request: Request, date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD).")) -> dict:
    _, doc = _doc(request, date)
    return inf.nacional(doc)


@router.get(
    "/ixps/{code}/influencia",
    summary="Influência estimada de um PTT",
    description="""
Os metadados do cálculo, `totais` e `calibracao` do país, `ixp` e, em `ptt`, o PTT completo: os campos do resumo nacional, `pix` (`total`, `aproximado` e os pontos usados, cada um
`[lat, lon, origem]`) e `municipios_parcela`, que dá, por código IBGE, `[acessos atribuídos ao PTT, parcela]`, com a parcela como fração dos acessos do município. `municipios_nomes` traz
"Nome/UF" só dos municípios do PTT. PTT que não consta no artefato: 404. Cacheada por snapshot.
""" + _DESCRICAO_COMUM,
)
def influencia_ptt(code: str, request: Request, date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD).")) -> dict:
    d, doc = _doc(request, date)
    r = inf.por_ptt(doc, code)
    if r is None:
        raise HTTPException(404, f"PTT '{code}' sem influência estimada no snapshot '{d}'")
    return r
