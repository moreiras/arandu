# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Preços homologados de serviços no módulo de pesquisa de preço do Compras.gov.br: constantes, parâmetros (`config/siasg_precos.yaml`) e funções puras.

Cada registro da API é um item de compra com o preço unitário homologado e o fornecedor. Só pessoa jurídica entra: `item_compacto` devolve None para fornecedor
sem CNPJ de 14 dígitos (o CPF não é guardado). O nome do fornecedor, que a API traz, também não é guardado: na publicação o nome sai da Receita.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

from core.siasg import BASE_URL, digitos, numero

CONFIG = Path(__file__).resolve().parent.parent / "config" / "siasg_precos.yaml"
ENDPOINT_PRECOS = "/modulo-pesquisa-preco/3_consultarServico"
ENDPOINT_ITENS_PNCP = "/modulo-contratacoes/2.1_consultarItensContratacoes_PNCP_14133_Id"
FONTE_URL = BASE_URL
ESFERAS = {"F": "federal", "E": "estadual", "M": "municipal", "D": "distrital"}
PODERES = {"E": "executivo", "L": "legislativo", "J": "judiciario"}
FORMAS = {"SISPP": "compra_firme", "SISRP": "registro_de_preco"}
# Rótulo da modalidade pelo código de 2 dígitos do `idCompra` (UASG + modalidade + número + ano). A API só traz o código: o rótulo é INFERIDO
# por comparação com o sistema de compras e conferido em 2026-12-06 só para 5, 6 e 7; os demais saem como "código NN".
MODALIDADES = {5: "pregão", 6: "dispensa", 7: "inexigibilidade"}
TAMANHO_ID_COMPRA = 17


@lru_cache(maxsize=1)
def config() -> dict:
    return yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}


def codigos() -> dict[int, dict]:
    """{código CATSER: {nome, grupo, preco_mbps, classe | classe_fixa}} na ordem do arquivo."""
    return {int(k): dict(v) for k, v in (config().get("codigos") or {}).items()}


def id_compra(v: object) -> Optional[str]:
    """`idCompra` com 17 dígitos: em 5,7% dos registros lidos em 2026-12-06 a API o devolve com 16, sem o zero à esquerda da UASG."""
    d = digitos(v)
    if not d or len(d) > TAMANHO_ID_COMPRA:
        return None
    return d.zfill(TAMANHO_ID_COMPRA)


def modalidade(id_c: Optional[str], codigo: object = None) -> Optional[dict]:
    """{codigo, rotulo, natureza: "inferida"} pelo código do registro ou, na falta, pelo segmento do `idCompra`."""
    c = None
    try:
        c = int(codigo) if codigo not in (None, "") else None
    except (TypeError, ValueError):
        c = None
    if c is None and id_c and len(id_c) == TAMANHO_ID_COMPRA:
        c = int(id_c[6:8])
    if c is None:
        return None
    return {"codigo": c, "rotulo": MODALIDADES.get(c, f"código {c:02d}"), "natureza": "inferida"}


def _texto(v: object) -> Optional[str]:
    t = " ".join(str(v or "").split())
    return t or None


def _data(v: object) -> Optional[str]:
    t = str(v or "")[:10]
    return t if len(t) == 10 else None


def item_compacto(r: dict) -> Optional[dict]:
    """Registro reduzido à lista branca. None se falta a chave do item ou o fornecedor não é pessoa jurídica (CNPJ de 14 dígitos).

    Não entram: `nomeFornecedor` (o nome sai da Receita na publicação), `informacaoComplementar` e qualquer outro campo fora da lista."""
    cnpj = digitos(r.get("niFornecedor"))
    if len(cnpj) != 14 or r.get("idItemCompra") in (None, ""):
        return None
    idc = id_compra(r.get("idCompra"))
    atual = max((str(r.get(k) or "") for k in ("dataHoraAtualizacaoItem", "dataHoraAtualizacaoCompra", "dataAtualizacaoFato")), default="") or None
    return {"id": str(r["idItemCompra"]), "compra": idc, "item": r.get("numeroItemCompra"), "forma": _texto(r.get("forma")), "modalidade": r.get("modalidade"),
            "criterio": _texto(r.get("criterioJulgamento")), "codigo": r.get("codigoItemCatalogo"), "descricao": _texto(r.get("descricaoItem")),
            "unidade": _texto(r.get("nomeUnidadeMedida")), "sigla_unidade": _texto(r.get("siglaUnidadeMedida")), "quantidade": numero(r.get("quantidade")),
            "preco_unitario": numero(r.get("precoUnitario")), "desconto": numero(r.get("percentualMaiorDesconto")), "cnpj": cnpj,
            "uasg": _texto(r.get("codigoUasg")), "uasg_nome": _texto(r.get("nomeUasg")), "orgao": _texto(r.get("codigoOrgao")), "orgao_nome": _texto(r.get("nomeOrgao")),
            "ibge": str(r["codigoMunicipio"]) if r.get("codigoMunicipio") else None, "municipio": _texto(r.get("municipio")), "uf": _texto(r.get("estado")),
            "poder": _texto(r.get("poder")), "esfera": _texto(r.get("esfera")), "data_compra": _data(r.get("dataCompra")), "data_resultado": _data(r.get("dataResultado")),
            "objeto": _texto(r.get("objetoCompra")), "detalhe": _texto(r.get("descricaoDetalhadaItem")), "atualizado": atual}


def numero_pncp(resultado: list) -> Optional[str]:
    """Número de controle do PNCP da compra na resposta do `2.1` (uma linha por situação do item; o primeiro preenchido vale)."""
    for r in resultado or []:
        n = r.get("numeroControlePNCPCompra") or r.get("idContratacaoPNCP")
        if n:
            return str(n)
    return None
