# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""PNCP (Portal Nacional de Contratações Públicas, Lei 14.133): constantes e funções puras sobre a API pública de consulta (`/api/consulta/v1/contratacoes/…`).

Cada contratação lida vira um registro de lista branca (`registro_compacto`): número de controle, órgão (pessoa jurídica: razão social e CNPJ), unidade, modalidade, objeto inteiro,
valores, datas e situação. `informacaoComplementar`, `usuarioNome` (nome da plataforma ou do leiloeiro), `processo`, fontes orçamentárias e qualquer campo novo da fonte ficam de fora;
de `usuarioNome` e do host do link de origem fica só o booleano `via_compras_gov` (`via_compras_gov`). A rota de consulta não traz fornecedor.

Itens e resultados vêm da API de integração (`/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/itens[/{n}/resultados]`), também pública e sem chave: `item_compacto` e
`resultado_compacto` são as listas brancas. Do resultado fica só fornecedor pessoa jurídica com CNPJ válido (o `niFornecedor` de pessoa física é CPF e é descartado, só contado);
`nomeRazaoSocialFornecedor` nunca é gravado (o nome sai da Receita na publicação, pela regra de pessoa natural). Item com orçamento sigiloso não guarda valor estimado.
As datas da fonte vêm sem fuso e são do horário de Brasília (UTC−3, sem horário de verão desde 2019).
"""
from __future__ import annotations

import datetime as _dt
import re
from typing import Iterable, Optional
from urllib.parse import urlsplit

from core.siasg import LICENCA as _LICENCA_SIASG, _dv, digitos, numero

BASE_URL = "https://pncp.gov.br"
ENDPOINT_PUBLICACAO = "/api/consulta/v1/contratacoes/publicacao"
ENDPOINT_PROPOSTA = "/api/consulta/v1/contratacoes/proposta"
ENDPOINT_ITENS = "/api/pncp/v1/orgaos/{cnpj}/compras/{ano}/{sequencial}/itens"
ENDPOINT_RESULTADOS = ENDPOINT_ITENS + "/{numero}/resultados"
FONTE_URL = "https://pncp.gov.br"
TAMANHO_PAGINA = 50                                   # a API aceita de 10 a 50; 100 dá HTTP 400 (medido em 2026-12-06)
FORMATO = 2                                           # formato do registro guardado no normalizado (2: `via_compras_gov` e o estado de itens e resultados)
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
#: `situacaoCompraItem` da API de integração; 2 a 5 são finais (o item não muda mais de situação)
SITUACOES_ITEM = {1: "Em Andamento", 2: "Homologado", 3: "Anulado/Revogado/Cancelado", 4: "Deserto", 5: "Fracassado"}
EM_ANDAMENTO, HOMOLOGADO = 1, 2
ITEM_FINAL = frozenset({2, 3, 4, 5})
#: `situacaoCompraItemResultadoId`: 1 Informado, 2 Cancelado
RESULTADO_CANCELADO = 2
#: catálogo do item: o do Compras.gov.br (`catalogo.id` 1) usa os códigos CATMAT/CATSER
CATALOGO_COMPRAS_GOV = 1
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


def via_compras_gov(r: dict, usuarios: Iterable[str] = (), hosts: Iterable[str] = ()) -> Optional[bool]:
    """A plataforma que enviou a contratação ao PNCP é o Compras.gov.br? Pelo `usuarioNome` (nome da plataforma) e pelo host do `linkSistemaOrigem`; o nome não é guardado.
    None quando a fonte não traz nenhum dos dois."""
    nome = " ".join(str(r.get("usuarioNome") or "").lower().split())
    link = url_publica(r.get("linkSistemaOrigem"))
    host = (urlsplit(link).hostname or "").lower() if link else ""
    if not nome and not host:
        return None
    return nome in {u.lower() for u in usuarios} or host in {h.lower() for h in hosts}


def registro_compacto(r: dict, lida_em: str, classificacao: dict, via: Optional[bool] = None) -> Optional[dict]:
    """Contratação reduzida à lista branca, com a classificação do objeto. None se falta o número de controle. `via`: `via_compras_gov` já calculado pelo coletor."""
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
        "via_compras_gov": via, "lida_em": lida_em, "itens": None, "v": FORMATO,
    }


def caminho_itens(reg: dict) -> Optional[str]:
    """Rota de itens da contratação (CNPJ do órgão, ano e sequencial da compra); None se falta algum dos três."""
    cnpj, ano, seq = digitos(reg.get("cnpj")), reg.get("ano"), reg.get("sequencial")
    if len(cnpj) != 14 or not ano or not seq:
        return None
    return ENDPOINT_ITENS.format(cnpj=cnpj, ano=int(ano), sequencial=int(seq))


def _int(v: object) -> Optional[int]:
    try:
        return int(v) if v is not None and v != "" else None
    except (TypeError, ValueError):
        return None


def _texto(v: object) -> Optional[str]:
    t = " ".join(str(v or "").split())
    return t or None


def item_compacto(it: dict) -> Optional[dict]:
    """Item da contratação reduzido à lista branca; None sem `numeroItem`. Orçamento sigiloso: sem valor estimado (unitário e total).
    A descrição fica inteira (só com os espaços normalizados); `informacaoComplementar`, imagem, patrimônio e campos novos ficam de fora."""
    n = _int(it.get("numeroItem"))
    if n is None:
        return None
    sigiloso = it.get("orcamentoSigiloso") is True
    cat = it.get("catalogo") if isinstance(it.get("catalogo"), dict) else {}
    sit = _int(it.get("situacaoCompraItem"))
    return {"numero": n, "descricao": _texto(it.get("descricao")), "material_ou_servico": it.get("materialOuServico") if it.get("materialOuServico") in ("M", "S") else None,
            "quantidade": numero(it.get("quantidade")), "unidade": _texto(it.get("unidadeMedida")), "sigiloso": sigiloso,
            "valor_unitario_estimado": None if sigiloso else _valor(it.get("valorUnitarioEstimado")), "valor_total_estimado": None if sigiloso else _valor(it.get("valorTotal")),
            "criterio_julgamento": _texto(it.get("criterioJulgamentoNome")), "situacao_id": sit, "situacao": _texto(it.get("situacaoCompraItemNome")) or SITUACOES_ITEM.get(sit or 0),
            "tem_resultado": it.get("temResultado") is True, "beneficio": _texto(it.get("tipoBeneficioNome")), "ncm_nbs": _texto(it.get("ncmNbsCodigo")),
            "catalogo_id": _int(cat.get("id")), "codigo_catalogo": _texto(it.get("catalogoCodigoItem")), "atualizado_em": data_fonte(it.get("dataAtualizacao")),
            "resultados": None}


def cnpj_valido(v: object) -> Optional[str]:
    """CNPJ de 14 dígitos com os dígitos verificadores certos, ou None (CPF, estrangeiro, vazio, dígito errado)."""
    d = digitos(v)
    if len(d) != 14 or d == d[0] * 14 or _dv(d[:12]) != d[12:]:
        return None
    return d


def resultado_compacto(r: dict) -> tuple[Optional[dict], Optional[str]]:
    """(resultado reduzido à lista branca, None) ou (None, motivo do descarte): `pessoa_fisica` (CPF ou `tipoPessoa` PF) ou `sem_cnpj` (estrangeiro, vazio, dígito errado).
    Nada do nome do fornecedor é guardado."""
    tipo = str(r.get("tipoPessoa") or "").upper()
    ni = digitos(r.get("niFornecedor"))
    if tipo == "PF" or len(ni) == 11:
        return None, "pessoa_fisica"
    cnpj = cnpj_valido(ni)
    if tipo not in ("PJ", "") or cnpj is None:
        return None, "sem_cnpj"
    sit = _int(r.get("situacaoCompraItemResultadoId"))
    return {"cnpj": cnpj, "porte": _texto(r.get("porteFornecedorNome")), "natureza_juridica_id": _texto(r.get("naturezaJuridicaId")),
            "natureza_juridica": _texto(r.get("naturezaJuridicaNome")), "quantidade_homologada": numero(r.get("quantidadeHomologada")),
            "valor_unitario_homologado": _valor(r.get("valorUnitarioHomologado")), "valor_total_homologado": _valor(r.get("valorTotalHomologado")),
            "percentual_desconto": numero(r.get("percentualDesconto")), "situacao_id": sit, "situacao": _texto(r.get("situacaoCompraItemResultadoNome")),
            "cancelado": sit == RESULTADO_CANCELADO or bool(r.get("dataCancelamento")), "ordem_srp": _int(r.get("ordemClassificacaoSrp")),
            "sequencial": _int(r.get("sequencialResultado")), "data_resultado": data_fonte(r.get("dataResultado"))}, None
