# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações de telecomunicações com recebimento de propostas em aberto: o documento publicado, montado do normalizado de `pncp_contratacoes`.

Função pura (`documento`), usada em dois lugares: pelo coletor, no fim de cada rodada da trilha contínua, para o estado atual em
`cache/licitacoes/abertas_atual.json.gz` (a API o servirá sem data), e pelo produto `licitacoes_abertas`, para a cópia imutável do snapshot
(`published/<data>/licitacoes/abertas.json.gz`, "o que estava em aberto em D"). Mora em `core/` porque a fonte não pode importar o produto (regras de camada).

O instante de referência é o fim da rodada de coleta (`fetched_at` do normalizado), não a hora em que o documento é montado: entra na lista a contratação
de telecom com situação "Divulgada no PNCP" cujo encerramento do recebimento de propostas é posterior a esse instante e que não sumiu da consulta de
propostas em aberto lida depois. O texto nunca diz "aberta" como fato presente: diz até quando a fonte informava o recebimento de propostas, e quando.
"""
from __future__ import annotations

import datetime as _dt
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterable, Optional

from core import contratos_classes, pncp
from core.autocontido import LICITACOES_ABERTAS_ATUAL, caminho_cache
from core.cetic_microdados import REGIOES_UF
from core.siasg import objeto_resumido

ARQUIVO = "licitacoes/abertas.json.gz"
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
ESFERAS = ("federal", "estadual", "distrital", "municipal", "nao_se_aplica")
#: suspensas, revogadas, anuladas e de encerramento passado só contam no resumo quando o encerramento é recente (ou ausente): o normalizado guarda 400 dias
JANELA_RECENTES_DIAS = 30
ORDEM = "data e hora de encerramento do recebimento de propostas, crescente; empate pelo número de controle do PNCP"
NATUREZA = "declarado pela fonte (PNCP); classe de serviço inferida por regra"
AVISO = ("Contratações de telecomunicações com recebimento de propostas até a data indicada, segundo o PNCP no instante da coleta (`coletado_em`). "
         "A situação muda em horas (suspensão, revogação, prorrogação): o sistema de origem de cada licitação é a referência. Lista de dados da fonte, não recomendação.")
LIMITES = (
    "A situação de uma licitação muda em horas; a lista vale para o instante da coleta, e cada fatia da consulta tem a própria idade de leitura (`cobertura.fatias`).",
    "A API de consulta do PNCP não filtra por texto: todas as contratações das modalidades lidas são consultadas e a seleção de telecomunicações é feita aqui.",
    "A classe de serviço vem de regra automática sobre o objeto e erra (precisão medida do classificador em `classificacao.avaliacao`, numa amostra estratificada de editais do PNCP rotulada por leitura de modelo de linguagem, sem revisão humana).",
    "Valor estimado ausente quer dizer não informado pela fonte (a API devolve zero), não valor zero.",
    "O município e a UF são os da unidade do órgão que compra, não os do local de prestação do serviço.",
    "O PNCP só tem o que foi publicado nele: licitação divulgada só no sistema de origem ou no diário oficial não aparece.",
    "Licitação com encerramento das propostas além do horizonte da consulta de propostas em aberto só aparece se a leitura por data de publicação a alcançou.",
)
METODO = {
    "fonte": "API pública de consulta do PNCP: contratações por data de publicação (leitura incremental, dia a dia, por modalidade) e contratações com recebimento de propostas em aberto (rodízio por modalidade e UF, a mais antiga primeiro).",
    "selecao": "Contratação com classe principal de telecomunicações (`core.contratos_classes`), situação 'Divulgada no PNCP' e encerramento do recebimento de propostas posterior ao instante da coleta. A que deixou de constar numa leitura completa da consulta de propostas em aberto da sua fatia sai da lista e é contada em `resumo.fora_da_lista.ausentes_da_consulta`.",
    "datas": "As datas da fonte são do horário de Brasília (UTC−3) e saem com o fuso explícito.",
    "valores": "Valor total estimado como informado pelo órgão; zero vira ausente. Somas só sobre as licitações com valor informado, com a contagem ao lado.",
    "itens": "Quando os itens já foram lidos (API de integração do PNCP): `itens_total` é o número de itens e `itens_sigilosos` os de orçamento sigiloso; sem o valor estimado da contratação, `valor_estimado_itens` é a soma do valor total estimado dos itens que o informam (os sigilosos não entram). Nulos enquanto os itens não foram lidos.",
    "suspensas": "Situação 'Suspensa' com encerramento posterior à coleta (ou sem data) vai em `suspensas`, fora da lista principal; revogadas e anuladas só são contadas.",
}


def _instante(v: Optional[str]) -> Optional[_dt.datetime]:
    if not v:
        return None
    try:
        d = _dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)


def _r2(v: float) -> float:
    return round(v, 2)


def _reclassificado(reg: dict) -> dict:
    """O registro com a classe da versão corrente do método: o normalizado guarda a classe do instante da leitura, e a publicação não mistura versões."""
    if not reg.get("objeto"):
        return reg
    cl = contratos_classes.classificar(reg["objeto"])
    return {**reg, "classe": cl["classe"], "classes": cl["classes"], "marcadores": cl["marcadores"]}


def _linha(reg: dict, conectividade: frozenset) -> dict:
    uf = reg.get("uf")
    itens = reg.get("itens")
    com_valor = [it["valor_total_estimado"] for it in itens or [] if it.get("valor_total_estimado") is not None]
    return {
        "numero_controle": reg["numero_controle"], "ano": reg.get("ano"), "sequencial": reg.get("sequencial"),
        "cnpj": reg.get("cnpj"), "orgao": reg.get("orgao"), "esfera": reg.get("esfera"), "poder": reg.get("poder"),
        "uf": uf, "regiao": REGIOES_UF.get(uf or ""), "municipio": reg.get("municipio"), "ibge": reg.get("ibge"), "unidade": reg.get("unidade"),
        "modalidade_id": reg.get("modalidade_id"), "modalidade": reg.get("modalidade"), "modo_disputa": reg.get("modo_disputa"), "srp": reg.get("srp"),
        "classe": reg.get("classe"), "classes": reg.get("classes") or [], "marcadores": reg.get("marcadores") or [],
        "conectividade": any(c in conectividade for c in reg.get("classes") or []),
        "objeto": objeto_resumido(reg.get("objeto")), "valor_estimado": reg.get("valor_estimado"),
        "itens_total": len(itens) if itens is not None else None, "itens_sigilosos": sum(1 for it in itens if it.get("sigiloso")) if itens is not None else None,
        "valor_estimado_itens": _r2(sum(com_valor)) if reg.get("valor_estimado") is None and com_valor else None,
        "abertura_propostas": pncp.com_fuso(reg.get("abertura_propostas")), "encerramento_propostas": pncp.com_fuso(reg.get("encerramento_propostas")),
        "publicada_em": pncp.com_fuso(reg.get("publicada_em")), "atualizada_em": pncp.com_fuso(reg.get("atualizada_em")),
        "situacao": reg.get("situacao"), "link_origem": reg.get("link_origem"), "lida_em": reg.get("lida_em"), "vista_em_aberto_em": reg.get("vista_em_aberto_em"),
    }


class _Soma:
    __slots__ = ("licitacoes", "com_valor", "valor", "conectividade")

    def __init__(self) -> None:
        self.licitacoes = self.com_valor = self.conectividade = 0
        self.valor = 0.0

    def add(self, linha: dict) -> None:
        self.licitacoes += 1
        self.conectividade += 1 if linha["conectividade"] else 0
        if linha.get("valor_estimado") is not None:
            self.com_valor += 1
            self.valor += linha["valor_estimado"]

    def doc(self) -> dict:
        return {"licitacoes": self.licitacoes, "conectividade": self.conectividade, "com_valor_estimado": self.com_valor,
                "sem_valor_estimado": self.licitacoes - self.com_valor, "valor_estimado_informado": _r2(self.valor)}


def _resumo(linhas: list[dict], fora: Counter) -> dict:
    total, conect = _Soma(), _Soma()
    por: dict[str, dict] = {k: defaultdict(_Soma) for k in ("classe", "uf", "regiao", "esfera", "modalidade")}
    marcadores: Counter = Counter()
    for x in linhas:
        total.add(x)
        if x["conectividade"]:
            conect.add(x)
        por["classe"][x["classe"]].add(x)
        por["uf"][x["uf"] or "sem_uf"].add(x)
        por["regiao"][x["regiao"] or "sem_regiao"].add(x)
        por["esfera"][x["esfera"] or "nao_informada"].add(x)
        por["modalidade"][(x["modalidade_id"], x["modalidade"])].add(x)
        marcadores.update(x["marcadores"])
    ordem_classe = {c: i for i, c in enumerate(contratos_classes.rotulos_classes())}
    ordem_esfera = {e: i for i, e in enumerate(ESFERAS)}
    ordem_regiao = {r: i for i, r in enumerate(REGIOES)}
    enc = [x["encerramento_propostas"] for x in linhas if x["encerramento_propostas"]]
    return {
        "total": total.doc(),
        "por_grupo": {"telecom": total.doc(), "conectividade": conect.doc()},
        "por_classe": [{"classe": c, "rotulo": contratos_classes.rotulo(c), **s.doc()} for c, s in sorted(por["classe"].items(), key=lambda kv: (ordem_classe.get(kv[0], 99), kv[0]))],
        "por_uf": [{"uf": u, "regiao": REGIOES_UF.get(u), **s.doc()} for u, s in sorted(por["uf"].items())],
        "por_regiao": [{"regiao": r, **s.doc()} for r, s in sorted(por["regiao"].items(), key=lambda kv: (ordem_regiao.get(kv[0], 99), kv[0]))],
        "por_esfera": [{"esfera": e, **s.doc()} for e, s in sorted(por["esfera"].items(), key=lambda kv: (ordem_esfera.get(kv[0], 99), kv[0]))],
        "por_modalidade": [{"modalidade_id": m[0], "modalidade": m[1], **s.doc()} for m, s in sorted(por["modalidade"].items(), key=lambda kv: (kv[0][0] or 0, kv[0][1] or ""))],
        "marcadores": {m: {"rotulo": contratos_classes.rotulo_marcador(m), "licitacoes": marcadores.get(m, 0)} for m in contratos_classes.rotulos_marcadores()},
        "encerramento": {"primeiro": min(enc) if enc else None, "ultimo": max(enc) if enc else None},
        "fora_da_lista": {k: fora.get(k, 0) for k in ("suspensas", "revogadas", "anuladas", "encerramento_passado", "sem_data_de_encerramento", "ausentes_da_consulta")},
        "janela_fora_da_lista_dias": JANELA_RECENTES_DIAS,
    }


def resumo_das_linhas(linhas: list[dict], fora: Optional[Counter] = None) -> dict:
    """O mesmo resumo do documento para um conjunto de linhas (a API recalcula o recorte de uma UF com ela)."""
    return _resumo(linhas, fora or Counter())


def _cobertura(norm: dict, ref: _dt.datetime) -> dict:
    fatias = norm.get("fatias") or {}
    prop = []
    lidas: Counter = Counter()
    for k, f in sorted(fatias.items(), key=lambda kv: (kv[1].get("modalidade") or 0, kv[1].get("uf") or "")):
        if f.get("frente") != "proposta":
            continue
        quando = _instante(f.get("lida_em"))
        prop.append({"fatia": k, "modalidade_id": f.get("modalidade"), "modalidade": pncp.MODALIDADES.get(f.get("modalidade") or 0), "uf": f.get("uf") or "BR",
                     "lida_em": f.get("lida_em"), "idade_horas": round((ref - quando).total_seconds() / 3600, 1) if quando else None,
                     "registros": f.get("total"), "erro": f.get("erro")})
        if quando:
            c = f.get("contagem") or {}
            lidas["contratacoes"] += c.get("lidos", 0)
            for cl, n in (c.get("classe") or {}).items():
                grupo = "nao_classificada" if cl == contratos_classes.NAO_CLASSIFICADA else ("fora_telecom" if cl == contratos_classes.FORA else "telecom")
                lidas[grupo] += n
    lidas_em = sorted(x["lida_em"] for x in prop if x["lida_em"])
    pub: dict[str, dict] = {}
    for f in fatias.values():
        if f.get("frente") != "publicacao" or f.get("uf"):
            continue
        m = str(f.get("modalidade"))
        d = pub.setdefault(m, {"modalidade": pncp.MODALIDADES.get(f.get("modalidade") or 0), "dias_completos": 0, "dias_pendentes": 0, "ultimo_dia_completo": None})
        if f.get("completa"):
            d["dias_completos"] += 1
            d["ultimo_dia_completo"] = max(d["ultimo_dia_completo"] or "", f.get("dia") or "") or None
        else:
            d["dias_pendentes"] += 1
    ult = norm.get("ultima_execucao") or {}
    return {
        "fatias_proposta": len(prop), "fatias_proposta_lidas": len(lidas_em), "fatias_proposta_sem_leitura": len(prop) - len(lidas_em),
        "leitura_mais_antiga": lidas_em[0] if lidas_em else None, "leitura_mais_recente": lidas_em[-1] if lidas_em else None,
        "fatias": prop,
        "contratacoes_em_aberto_lidas": {k: lidas.get(k, 0) for k in ("contratacoes", "telecom", "fora_telecom", "nao_classificada")},
        "publicacao": dict(sorted(pub.items(), key=lambda kv: int(kv[0]))),
        "rodada": {k: ult.get(k) for k in ("inicio", "fim", "parada", "bloqueio", "requisicoes_gastas", "segundos")},
        "horizonte_dias": (norm.get("parametros") or {}).get("horizonte_dias"),
    }


def documento(norm: dict, snapshot_date: Optional[str] = None, agora: Optional[_dt.datetime] = None, gerado_em: Optional[str] = None) -> dict:
    """Documento publicado (`licitacoes/abertas.json.gz` e o estado atual em `cache/`) a partir do normalizado de `pncp_contratacoes`."""
    ref = agora or _instante(norm.get("fetched_at")) or _dt.datetime.now(_dt.timezone.utc)
    piso = ref - _dt.timedelta(days=JANELA_RECENTES_DIAS)
    conectividade = frozenset(contratos_classes.grupo_conectividade())
    linhas, suspensas = [], []
    fora: Counter = Counter()
    for reg in (norm.get("contratacoes") or {}).values():
        reg = _reclassificado(reg)
        if not contratos_classes.eh_telecom(reg.get("classe")):
            continue
        enc = pncp.instante(reg.get("encerramento_propostas"))
        recente = enc is None or enc >= piso
        sit = reg.get("situacao_id")
        if sit in (pncp.REVOGADA, pncp.ANULADA):
            fora["revogadas" if sit == pncp.REVOGADA else "anuladas"] += 1 if recente else 0
        elif sit == pncp.SUSPENSA:
            if enc is None or enc > ref:
                fora["suspensas"] += 1
                suspensas.append(_linha(reg, conectividade))
        elif sit == pncp.DIVULGADA:
            if enc is None:
                pub = pncp.instante(reg.get("publicada_em"))
                fora["sem_data_de_encerramento"] += 1 if pub is None or pub >= piso else 0
            elif enc <= ref:
                fora["encerramento_passado"] += 1 if recente else 0
            elif reg.get("ausente_da_consulta_em"):
                fora["ausentes_da_consulta"] += 1
            else:
                linhas.append(_linha(reg, conectividade))
    chave = (lambda x: (x["encerramento_propostas"] or "", x["numero_controle"]))
    linhas.sort(key=chave)
    suspensas.sort(key=chave)
    coletado = norm.get("fetched_at")
    out = {
        **({"snapshot_date": snapshot_date} if snapshot_date else {"estado": "atual"}),
        "generated_at": gerado_em or pncp.utc_iso(_dt.datetime.now(_dt.timezone.utc)),
        "coletado_em": coletado, "referencia": pncp.utc_iso(ref), "natureza": NATUREZA,
        "fonte": {"nome": "PNCP, Portal Nacional de Contratações Públicas (API de consulta), Lei 14.133", "url": norm.get("fonte") or pncp.FONTE_URL,
                  "api": norm.get("api") or [pncp.BASE_URL + pncp.ENDPOINT_PUBLICACAO, pncp.BASE_URL + pncp.ENDPOINT_PROPOSTA],
                  "licenca": norm.get("licenca") or pncp.LICENCA, "consultado_em": coletado},
        "licenca": norm.get("licenca") or pncp.LICENCA, "aviso": AVISO, "limites": list(LIMITES), "metodo": METODO, "ordem": ORDEM,
        "classificacao": contratos_classes.metadados("editais"), "cobertura": _cobertura(norm, ref), "resumo": _resumo(linhas, fora),
        "regioes": list(REGIOES), "licitacoes": linhas, "suspensas": suspensas,
    }
    return out


def gravar_atomico(destino: Path, doc: dict) -> None:
    """Grava ao lado e troca: quem lê nunca vê o arquivo pela metade."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            json.dump(doc, f, ensure_ascii=False)
        tmp.replace(destino)
    finally:
        if tmp.exists():
            tmp.unlink()


def caminho_atual(base: Path) -> Path:
    return caminho_cache(base, LICITACOES_ABERTAS_ATUAL)


def gravar_atual(base: Path, norm: dict) -> Path:
    """Estado atual (sem data) em `cache/licitacoes/abertas_atual.json.gz`, gravado de forma atômica."""
    destino = caminho_atual(base)
    gravar_atomico(destino, documento(norm))
    return destino


def contagem(classes: Iterable[tuple[Optional[int], Optional[str], Optional[str], str]]) -> dict:
    """Contagens de leitura (modalidade, UF, esfera, classe), de telecom ou não, para a cobertura: nada além do número."""
    c = {"lidos": 0, "modalidade": Counter(), "uf": Counter(), "esfera": Counter(), "classe": Counter()}
    for mod, uf, esfera, classe in classes:
        c["lidos"] += 1
        c["modalidade"][str(mod)] += 1
        c["uf"][uf or "sem_uf"] += 1
        c["esfera"][esfera or "nao_informada"] += 1
        c["classe"][classe] += 1
    return {"lidos": c["lidos"], **{k: dict(sorted(c[k].items())) for k in ("modalidade", "uf", "esfera", "classe")}}
