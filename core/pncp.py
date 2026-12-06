# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""PNCP (Portal Nacional de Contratações Públicas, Lei 14.133): constantes e funções puras sobre a API pública de consulta (`/api/consulta/v1/contratacoes/…`).

Cada contratação lida vira um registro de lista branca (`registro_compacto`): número de controle, órgão (pessoa jurídica: razão social e CNPJ), unidade, modalidade, objeto inteiro,
valores, datas e situação. `informacaoComplementar`, `usuarioNome` (nome da plataforma ou do leiloeiro), `processo`, fontes orçamentárias e qualquer campo novo da fonte ficam de fora.
A rota não traz fornecedor. As datas da fonte vêm sem fuso e são do horário de Brasília (UTC−3, sem horário de verão desde 2019).
"""
from __future__ import annotations

import datetime as _dt
import re
from typing import Optional
from urllib.parse import urlsplit

from core.siasg import LICENCA as _LICENCA_SIASG, digitos, numero

BASE_URL = "https://pncp.gov.br"
ENDPOINT_PUBLICACAO = "/api/consulta/v1/contratacoes/publicacao"
ENDPOINT_PROPOSTA = "/api/consulta/v1/contratacoes/proposta"
FONTE_URL = "https://pncp.gov.br"
TAMANHO_PAGINA = 50                                   # a API aceita de 10 a 50; 100 dá HTTP 400 (medido em 2026-12-06)
FORMATO = 1                                           # formato do registro guardado no normalizado
BRT = _dt.timezone(_dt.timedelta(hours=-3), "BRT")
#: mesma decisão de licença do Compras.gov.br (mantenedor, 2026-11-10), estendida ao PNCP em 2026-12-05
LICENCA = _LICENCA_SIASG

MODALIDADES = {1: "Leilão - Eletrônico", 2: "Diálogo Competitivo", 3: "Concurso", 4: "Concorrência - Eletrônica", 5: "Concorrência - Presencial", 6: "Pregão - Eletrônico",
               7: "Pregão - Presencial", 8: "Dispensa", 9: "Inexigibilidade", 10: "Manifestação de Interesse", 11: "Pré-qualificação", 12: "Credenciamento",
               13: "Leilão - Presencial", 14: "Inaplicabilidade da Licitação", 15: "Chamada pública", 16: "Concorrência – Eletrônica Internacional",
               17: "Concorrência – Presencial Internacional", 18: "Pregão – Eletrônico Internacional", 19: "Pregão – Presencial Internacional", 20: "Diálogo Competitivo Internacional"}
#: `esferaId` da fonte; N aparece em empresas estatais, serviços sociais autônomos e consórcios (5,8% da amostra de 2026-12-06)
ESFERAS = {"F": "federal", "E": "estadual", "M": "municipal", "D": "distrital", "N": "nao_se_aplica"}
PODERES = {"E": "executivo", "L": "legislativo", "J": "judiciario", "N": "nao_se_aplica"}
SITUACOES = {1: "Divulgada no PNCP", 2: "Revogada", 3: "Anulada", 4: "Suspensa"}
DIVULGADA, REVOGADA, ANULADA, SUSPENSA = 1, 2, 3, 4
UFS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI", "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO")
_DATA_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}(:\d{2}(\.\d+)?)?)?$")


def url_publica(v: object) -> Optional[str]:
    """URL http(s) sem credencial embutida e sem espaço; o resto vira None (texto livre, caminho relativo, outro esquema)."""
    if not isinstance(v, str):
        return None
    v = v.strip()
    if not v or len(v) > 500 or any(c.isspace() for c in v):
        return None
    try:
        p = urlsplit(v)
        host = p.hostname
    except ValueError:
        return None
    if p.scheme.lower() not in ("http", "https") or not host or p.username or p.password:
        return None
    return v


def data_fonte(v: object) -> Optional[str]:
    """Data e hora como a fonte manda (horário de Brasília, sem fuso), conferida; None se vazia ou fora do formato."""
    if not isinstance(v, str) or not _DATA_RE.match(v.strip()):
        return None
    return v.strip()


def instante(v: Optional[str]) -> Optional[_dt.datetime]:
    """Data da fonte (horário de Brasília) como instante com fuso."""
    if not v:
        return None
    try:
        d = _dt.datetime.fromisoformat(v)
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=BRT)


def com_fuso(v: Optional[str]) -> Optional[str]:
    """`2026-12-08T10:00:00` → `2026-12-08T10:00:00-03:00` (o horário de Brasília explícito, para quem lê o publicado)."""
    d = instante(v)
    return d.isoformat() if d else None


def dia_brasilia(agora: _dt.datetime) -> _dt.date:
    return agora.astimezone(BRT).date()


def utc_iso(agora: _dt.datetime) -> str:
    return agora.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _valor(v: object) -> Optional[float]:
    """Valor em reais; zero ou ausente vira None (a rota não tem campo de sigilo: zero é "não informado", nunca R$ 0)."""
    x = numero(v)
    return x if x is not None and x > 0 else None


def chave(r: dict) -> Optional[str]:
    c = r.get("numeroControlePNCP")
    return c.strip() if isinstance(c, str) and c.strip() else None


def registro_compacto(r: dict, lida_em: str, classificacao: dict) -> Optional[dict]:
    """Contratação reduzida à lista branca, com a classificação do objeto. None se falta o número de controle."""
    numero_controle = chave(r)
    if not numero_controle:
        return None
    org = r.get("orgaoEntidade") or {}
    un = r.get("unidadeOrgao") or {}
    srp = r.get("srp")
    try:
        mod = int(r.get("modalidadeId")) if r.get("modalidadeId") is not None else None
    except (TypeError, ValueError):
        mod = None
    try:
        sit = int(r.get("situacaoCompraId")) if r.get("situacaoCompraId") is not None else None
    except (TypeError, ValueError):
        sit = None
    ibge = digitos(un.get("codigoIbge")) or None
    return {
        "numero_controle": numero_controle, "ano": r.get("anoCompra"), "sequencial": r.get("sequencialCompra"),
        "cnpj": digitos(org.get("cnpj")) or None, "orgao": org.get("razaoSocial") or None,
        "esfera": ESFERAS.get(str(org.get("esferaId") or "").upper()), "poder": PODERES.get(str(org.get("poderId") or "").upper()),
        "uf": (un.get("ufSigla") or "").upper() or None, "municipio": un.get("municipioNome") or None, "ibge": ibge, "unidade": un.get("nomeUnidade") or None,
        "modalidade_id": mod, "modalidade": r.get("modalidadeNome") or MODALIDADES.get(mod or 0), "modo_disputa": r.get("modoDisputaNome") or None,
        "srp": srp if isinstance(srp, bool) else None, "objeto": " ".join((r.get("objetoCompra") or "").split()),
        "valor_estimado": _valor(r.get("valorTotalEstimado")), "valor_homologado": _valor(r.get("valorTotalHomologado")),
        "abertura_propostas": data_fonte(r.get("dataAberturaProposta")), "encerramento_propostas": data_fonte(r.get("dataEncerramentoProposta")),
        "publicada_em": data_fonte(r.get("dataPublicacaoPncp")), "atualizada_em": data_fonte(r.get("dataAtualizacaoGlobal") or r.get("dataAtualizacao")),
        "situacao_id": sit, "situacao": r.get("situacaoCompraNome") or SITUACOES.get(sit or 0),
        "link_origem": url_publica(r.get("linkSistemaOrigem")),
        "classe": classificacao.get("classe"), "classes": list(classificacao.get("classes") or []), "marcadores": list(classificacao.get("marcadores") or []),
        "lida_em": lida_em, "itens": None, "v": FORMATO,
    }
