# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Quem forneceu telecomunicações ao poder público e por quanto, segundo os resultados publicados no PNCP: todas as esferas e plataformas, não só o Compras.gov.br.

Entrada: `normalized/{date}/summary/pncp_contratacoes.json.gz` (contratações de telecom com itens e resultados, fonte `pncp_contratacoes`) e, de `published/{date}/`, o que só
este projeto cruza com a compra pública, pelas mesmas funções de `contratos_servicos` (`insumos_publicados`: grupo econômico, ASNs do titular e do SICI, sessão própria nos PTTs
do IX.br, acessos SICI por UF) e o nome das empresas já publicado (`contratos/operadoras.json.gz` e SICI), sem abrir o cadastro da Receita. O preço por Mbps sai do mesmo
extrator de `precos_servicos` (`core.precos_servicos.extrair`), com a entrada adaptada ao item do PNCP.

Uma contratação é HOMOLOGADA aqui quando tem ao menos um resultado não cancelado de fornecedor pessoa jurídica. Saídas em `published/{date}/contratos/`:
- `pncp_servicos.json.gz`: metadados, cobertura (dias de publicação lidos por modalidade, contratações conhecidas, com itens, com resultado, por plataforma de origem) e as
  contagens de contratações homologadas por classe, grupo (telecom, conectividade), UF, região, esfera, modalidade e ano, com órgãos, fornecedores e grupos econômicos
  distintos (e a versão só de vínculos fortes ao lado). Sem valor por empresa e sem nome de ninguém.
- `pncp_ufs.json.gz`: por UF, os fornecedores (CNPJ, nome publicado com a regra de pessoa natural, ASNs, PTTs, acessos SICI na UF, grupo e grau, contagens) em ordem alfabética
  e os grupos da UF com as contagens só de vínculos fortes; o mesmo formato de `contratos/ufs.json.gz` (`products.contratos_servicos.build._ufs`).
- `pncp_precos.json.gz` e `pncp_precos_observacoes.json.gz`: o preço homologado por Mbps por mês dos itens das contratações homologadas, no formato de `contratos/precos*.json.gz`,
  com `via_compras_gov` por observação (a sobreposição com `precos_servicos` fica contada, não removida).

Uso:
    python -m products.pncp_servicos.build --date 2026-12-06
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

from core import contratos_classes, pessoa_natural, pncp, precos_servicos, siasg, siasg_precos
from core.cetic_microdados import REGIOES_UF
from core.common import configure_logging, data_dir, normalized_path, now_iso, published_path, today_str
from core.jsonio import carregar_json_gz
from products.contratos_servicos.build import Grupos, _ordem_esfera, _ufs, carregar_parametros, insumos_publicados
from products.precos_servicos.build import FORMAS, TRECHO_MAX, _agregados, _contar, _dec, _funil_vazio, _gravar, _indice_publicado, _nomes_publicados

NORMALIZADO = "pncp_contratacoes.json.gz"
ARQUIVO = "contratos/pncp_servicos.json.gz"
ARQUIVO_UFS = "contratos/pncp_ufs.json.gz"
ARQUIVO_PRECOS = "contratos/pncp_precos.json.gz"
ARQUIVO_OBS = "contratos/pncp_precos_observacoes.json.gz"
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
GRUPOS_CLASSE = ("telecom", "conectividade")
NOME_PRECO = "preço homologado em contratações públicas publicadas no PNCP"
SEM_ESFERA = "nao_informada"
FONTE = "PNCP, Portal Nacional de Contratações Públicas (API de consulta e API de integração), Lei 14.133"
LIMITES = (
    "O histórico está em construção: a leitura por data de publicação anda para trás um dia por vez e só cobre os dias em `cobertura.dias_publicacao`; o que foi publicado antes não aparece.",
    "O resultado de uma contratação só aparece semanas depois do encerramento das propostas, e só quando o órgão o publica no PNCP: contratação recente ainda sem resultado não é contada como homologada.",
    "A classe de serviço é inferida por regra sobre o objeto da contratação e erra (precisão medida do classificador em `classificacao.avaliacao`, numa amostra estratificada de editais do PNCP rotulada por leitura de modelo de linguagem, sem revisão humana).",
    "O município e a UF são os da unidade do órgão comprador, não os do local de prestação do serviço.",
    "São contagens de contratações, não participação de mercado: o número de contratações não mede receita nem quota de mercado.",
    "Só fornecedor pessoa jurídica com CNPJ válido entra; resultado de pessoa física é descartado na leitura e só contado (`cobertura.resultados_descartados`).",
    "Contratações realizadas no Compras.gov.br também aparecem em `contratos/servicos.json.gz` (outra coleta, por fornecedor): `via_compras_gov` mostra a sobreposição, que não é removida.",
    "O grupo econômico é inferido e tem grau; as contagens só com vínculo de fato e de grau forte saem ao lado.",
    "Sessão própria é a vista no route server do PTT do IX.br; acordo bilateral sem sessão com o route server não aparece.",
)
METODO = {
    "contratacao": "Contratação do PNCP (número de controle) cujo objeto tem classe principal de telecomunicações; homologada quando ao menos um item tem resultado não cancelado de fornecedor pessoa jurídica. Vale uma vez mesmo que os itens sejam de empresas diferentes.",
    "classe": "Classe principal do objeto por regra (`core.contratos_classes`); conectividade é a contratação que tem alguma classe do grupo de conectividade.",
    "unidade": "Grupo econômico da raiz de CNPJ do fornecedor (membros fortes e prováveis); raiz sem grupo é a própria unidade. As contagens `fortes` só consideram a raiz parte do grupo com vínculo de fato e de grau forte.",
    "recortes": "UF, região e esfera do órgão comprador; modalidade da contratação; ano da compra (`anoCompra`). Contratação sem UF não entra nos recortes territoriais e é contada em `cobertura`.",
    "plataforma": "`via_compras_gov`: a plataforma que enviou a contratação ao PNCP é o Compras.gov.br (pelo nome da plataforma ou pelo host do link de origem); o nome da plataforma não é guardado.",
    "fornecedores": "Em `pncp_ufs`, toda raiz com ao menos uma contratação de telecom homologada de órgão da UF, em ordem alfabética pelo nome da empresa; não há valor por fornecedor.",
}
NAO_AFIRMA_PNCP = (
    "A medição publicada do extrator (`metodo.avaliacao`) foi feita sobre registros do Compras.gov.br com código do catálogo de serviços; nos itens de outras plataformas, e nos sem código da lista, não há medida.",
    "Item sem código do catálogo do Compras.gov.br na lista de `config/siasg_precos.yaml` é lido só pelo texto (descrição do item e objeto); item de material não é lido como link.",
    "Prazo, nível de serviço (SLA), última milha, instalação e equipamento podem estar embutidos no preço mensal: o item não separa.",
    "Impostos e ICMS variam por UF e não são separados do preço.",
    "Um item pode ser parte de um lote com vários serviços, e o preço do lote pode ter sido distribuído entre os itens de forma que não reflete cada um.",
    "Registro de preço (forma `registro_de_preco`) é preço registrado em ata, não despesa: pode nunca ser contratado. Compra firme e registro de preço saem separados.",
    "O município e a UF são os do órgão comprador, não os do local de entrega do serviço.",
    "Não diz o que empresas privadas pagam pelo mesmo serviço, nem se o preço foi adequado: é o preço homologado nessas contratações.",
)


def _resultados_validos(it: dict) -> list[dict]:
    """Resultados não cancelados (todos já são de pessoa jurídica com CNPJ válido: a coleta descarta o resto), na ordem do registro de preço."""
    return sorted((r for r in it.get("resultados") or [] if not r.get("cancelado") and r.get("cnpj")),
                  key=lambda r: (r.get("ordem_srp") or 99, r.get("sequencial") or 0, r["cnpj"]))


def contratacoes_homologadas(norm: dict) -> tuple[dict[str, dict], dict]:
    """({número de controle: contratação no formato de `contratos_servicos.contratacoes_unicas`}, cobertura). Só telecom com resultado de pessoa jurídica."""
    por: dict[str, dict] = {}
    c: Counter = Counter()
    descartes: Counter = Counter()
    plataforma: dict[str, Counter] = defaultdict(Counter)
    for nc, reg in sorted((norm.get("contratacoes") or {}).items()):
        if not contratos_classes.eh_telecom(reg.get("classe")):
            continue
        via = reg.get("via_compras_gov")
        chave_via = "via_compras_gov" if via else ("outras_plataformas" if via is False else "desconhecida")
        c["telecom"] += 1
        plataforma[chave_via]["telecom"] += 1
        if reg.get("itens") is None:
            continue
        c["com_itens"] += 1
        plataforma[chave_via]["com_itens"] += 1
        raizes: dict[str, dict] = {}
        itens = valor = 0
        data = None
        for it in reg["itens"]:
            c["itens"] += 1
            descartes.update(it.get("resultados_descartados") or {})
            rs = _resultados_validos(it)
            if not rs:
                continue
            itens += 1
            for r in rs:
                c["resultados_pj"] += 1
                raiz = r["cnpj"][:8]
                e = raizes.setdefault(raiz, {"itens": 0, "valor": 0.0, "data": None, "cnpj": r["cnpj"]})
                e["itens"] += 1
                e["valor"] += r.get("valor_total_homologado") or 0.0
                valor += r.get("valor_total_homologado") or 0.0
                d = r.get("data_resultado")
                if d and (not e["data"] or d > e["data"]):
                    e["data"] = d
                if d and (not data or d > data):
                    data = d
        c["itens_com_resultado"] += itens
        if not raizes:
            continue
        c["homologadas"] += 1
        plataforma[chave_via]["homologadas"] += 1
        uf = reg.get("uf") if reg.get("uf") in REGIOES_UF else None
        por[nc] = {"itens": itens, "valor": valor, "data": data, "uf": uf, "org": reg.get("cnpj"), "esfera": reg.get("esfera") or SEM_ESFERA, "classe": reg.get("classe"),
                   "classes": list(reg.get("classes") or []), "marcadores": list(reg.get("marcadores") or []), "raizes": raizes, "telecom": True,
                   "conectividade": contratos_classes.eh_conectividade(reg.get("classes") or []), "modalidade_id": reg.get("modalidade_id"),
                   "modalidade": reg.get("modalidade") or pncp.MODALIDADES.get(reg.get("modalidade_id") or 0), "ano": reg.get("ano"), "via": chave_via}
    cobertura = {"contratacoes_telecom": c["telecom"], "com_itens_lidos": c["com_itens"], "homologadas": c["homologadas"], "homologadas_sem_uf": sum(1 for x in por.values() if not x["uf"]),
                 "itens_lidos": c["itens"], "itens_com_resultado": c["itens_com_resultado"], "resultados_pessoa_juridica": c["resultados_pj"],
                 "resultados_descartados": {k: descartes.get(k, 0) for k in ("pessoa_fisica", "sem_cnpj")},
                 "por_plataforma": {k: {m: plataforma[k].get(m, 0) for m in ("telecom", "com_itens", "homologadas")} for k in ("via_compras_gov", "outras_plataformas", "desconhecida")}}
    return por, cobertura


class _Conta:
    """Contagens distintas de um conjunto de contratações homologadas: cada contratação entra uma vez."""

    __slots__ = ("g", "contratacoes", "orgaos", "raizes", "unidades", "fortes", "via")

    def __init__(self, grupos: Grupos) -> None:
        self.g = grupos
        self.contratacoes = 0
        self.orgaos: set[str] = set()
        self.raizes: set[str] = set()
        self.unidades: set[str] = set()
        self.fortes: set[str] = set()
        self.via: Counter = Counter()

    def add(self, c: dict) -> None:
        self.contratacoes += 1
        self.via[c["via"]] += 1
        if c["org"]:
            self.orgaos.add(c["org"])
        for r in c["raizes"]:
            self.raizes.add(r)
            self.unidades.add(self.g.unidade(r))
            self.fortes.add(self.g.unidade_forte(r))

    def doc(self) -> dict:
        return {"contratacoes": self.contratacoes, "orgaos": len(self.orgaos), "fornecedores": len(self.raizes), "grupos": len(self.unidades), "grupos_fortes": len(self.fortes),
                "via_compras_gov": self.via.get("via_compras_gov", 0), "outras_plataformas": self.via.get("outras_plataformas", 0)}


def _servicos(por: dict[str, dict], grupos: Grupos, par: dict) -> dict:
    """Contagens nacionais, por dimensão (cada uma com telecom e conectividade) e as linhas UF × esfera × modalidade × ano × classe × conectividade."""
    ordem_esfera = _ordem_esfera(par)
    total = {g: _Conta(grupos) for g in GRUPOS_CLASSE}
    dims = {d: defaultdict(lambda: {g: _Conta(grupos) for g in GRUPOS_CLASSE}) for d in ("classe", "uf", "regiao", "esfera", "modalidade", "ano")}
    linhas: dict[tuple, _Conta] = {}
    for c in por.values():
        grupos_c = ["telecom"] + (["conectividade"] if c["conectividade"] else [])
        chaves = {"classe": c["classe"], "uf": c["uf"], "regiao": REGIOES_UF.get(c["uf"] or ""), "esfera": c["esfera"], "modalidade": (c["modalidade_id"], c["modalidade"]),
                  "ano": c["ano"]}
        for g in grupos_c:
            total[g].add(c)
            for d, k in chaves.items():
                if k is not None and (d not in ("uf", "regiao") or c["uf"]):
                    dims[d][k][g].add(c)
        if c["uf"]:
            linhas.setdefault((c["uf"], c["esfera"], c["modalidade_id"] or 0, c["ano"] or 0, c["classe"], c["conectividade"]), _Conta(grupos)).add(c)

    def lista(d: str, nome: str, ordem) -> list[dict]:
        return [{**nome(k), **{g: v[g].doc() for g in GRUPOS_CLASSE}} for k, v in sorted(dims[d].items(), key=lambda kv: ordem(kv[0]))]

    ordem_classe = {k: i for i, k in enumerate(contratos_classes.rotulos_classes())}
    ordem_regiao = {r: i for i, r in enumerate(REGIOES)}
    modal = {k: v["modalidade"] for k, v in ((c["modalidade_id"], c) for c in por.values())}
    return {
        "nacional": {g: total[g].doc() for g in GRUPOS_CLASSE},
        "por_classe": lista("classe", lambda k: {"classe": k, "rotulo": contratos_classes.rotulo(k)}, lambda k: (ordem_classe.get(k, 99), k)),
        "por_regiao": lista("regiao", lambda k: {"regiao": k}, lambda k: (ordem_regiao.get(k, 99), k)),
        "por_uf": lista("uf", lambda k: {"uf": k, "regiao": REGIOES_UF[k]}, lambda k: k),
        "por_esfera": lista("esfera", lambda k: {"esfera": k}, ordem_esfera),
        "por_modalidade": lista("modalidade", lambda k: {"modalidade_id": k[0], "modalidade": k[1]}, lambda k: (k[0] or 0, k[1] or "")),
        "por_ano": lista("ano", lambda k: {"ano": k}, lambda k: -int(k)),
        "linhas": [{"uf": uf, "regiao": REGIOES_UF[uf], "esfera": e, "modalidade_id": m or None, "modalidade": modal.get(m or None), "ano": a or None, "classe": cl, "conectividade": cn,
                    **s.doc()}
                   for (uf, e, m, a, cl, cn), s in sorted(linhas.items(), key=lambda kv: (kv[0][0], ordem_esfera(kv[0][1]), kv[0][2], -kv[0][3], kv[0][4], kv[0][5]))],
    }


def _cobertura_publicacao(norm: dict) -> dict:
    """Dias de publicação lidos por completo, por modalidade (intervalos [de, até]), e o estado do histórico."""
    par = norm.get("parametros") or {}
    dias = {}
    for m, ints in sorted((norm.get("dias_lidos") or {}).items(), key=lambda kv: int(kv[0])):
        n = sum((_dia(b) - _dia(a)).days + 1 for a, b in ints)
        dias[m] = {"modalidade": pncp.MODALIDADES.get(int(m)), "dias": n, "de": ints[0][0] if ints else None, "ate": ints[-1][1] if ints else None, "intervalos": ints}
    hist = (norm.get("ultima_execucao") or {}).get("historico") or {}
    return {"dias_publicacao": dias, "historico": {"ate": par.get("historico_ate"), "dia_mais_antigo": norm.get("historico") or {}, "completo": bool(hist.get("completo"))}}


def _dia(v: str) -> _dt.date:
    return _dt.date.fromisoformat(v)


# ── preço ───────────────────────────────────────────────────────────────────────────────────────

def _codigo(it: dict, codigos: dict[int, dict]) -> tuple[Optional[int], dict, str]:
    """(código CATSER, papel do código para o extrator, de onde veio). Só o catálogo do Compras.gov.br tem os códigos de `config/siasg_precos.yaml`; item de material nunca é link.
    Sem código da lista, o extrator decide só pelo texto (`preco_mbps` verdadeiro, sem classe do código)."""
    cod = None
    if it.get("catalogo_id") == pncp.CATALOGO_COMPRAS_GOV and str(it.get("codigo_catalogo") or "").isdigit():
        cod = int(it["codigo_catalogo"])
    if it.get("material_ou_servico") == "M":
        return cod, {"preco_mbps": False}, "material"
    if cod is not None and cod in codigos:
        return cod, codigos[cod], "catser_da_lista"
    return cod, {"preco_mbps": True}, "catser_fora_da_lista" if cod is not None else "sem_catser"


def _forma(srp) -> Optional[str]:
    return "registro_de_preco" if srp is True else ("compra_firme" if srp is False else None)


def _observacao(reg: dict, it: dict, r: dict, e: dict, cod: Optional[int], papel: dict, fonte_cod: str, nomes: dict[str, str]) -> dict:
    uf = reg.get("uf") if reg.get("uf") in REGIOES_UF else None
    data = (reg.get("publicada_em") or "")[:10] or None
    mod = reg.get("modalidade_id")
    return {"id": f"{reg['numero_controle']}#{it['numero']}", "id_compra": reg["numero_controle"], "numero_pncp": reg["numero_controle"], "numero_item": it["numero"],
            "ano": reg.get("ano"), "data_compra": data, "data_resultado": r.get("data_resultado"), "uf": uf, "regiao": REGIOES_UF.get(uf) if uf else None,
            "ibge_orgao": reg.get("ibge"), "esfera": reg.get("esfera"), "poder": reg.get("poder"),
            "modalidade": {"codigo": mod, "rotulo": reg.get("modalidade") or pncp.MODALIDADES.get(mod or 0), "natureza": "declarada"} if mod else None,
            "forma": _forma(reg.get("srp")), "codigo_catser": cod, "nome_catser": papel.get("nome") if fonte_cod == "catser_da_lista" else None, "fonte_codigo": fonte_cod,
            "classe": e["classe"], "capacidade_mbps": e["capacidade_mbps"], "faixa_capacidade": precos_servicos.faixa_capacidade(e["capacidade_mbps"]),
            "fonte_capacidade": e["fonte_capacidade"], "papel_quantidade": e["papel_quantidade"], "meses": e["meses"], "mensalidade": e["mensalidade"],
            "preco_mbps_mes": e["preco_mbps_mes"], "regra": e["regra"], "quantidade": r.get("quantidade_homologada") or it.get("quantidade"), "unidade": it.get("unidade"),
            "preco_unitario": r.get("valor_unitario_homologado"), "objeto": siasg.objeto_resumido(reg.get("objeto")), "trecho_capacidade": (e["trecho"] or "")[:TRECHO_MAX] or None,
            "via_compras_gov": reg.get("via_compras_gov"), "cnpj": r["cnpj"], "empresa": nomes.get(r["cnpj"][:8])}


def calcular_precos(norm: dict, nomes: dict[str, str]) -> tuple[list[dict], dict]:
    """(observações utilizáveis, resumo com funil, descartes e agregados), no formato de `precos_servicos.calcular`. Uma entrada por item homologado (o resultado de pessoa jurídica
    mais bem classificado no registro de preço, não cancelado) das contratações de telecom; o extrator é o mesmo, com a entrada adaptada."""
    cfg = precos_servicos.config()
    codigos = siasg_precos.codigos()
    funil = _funil_vazio()
    por_codigo: dict[tuple, dict] = defaultdict(_funil_vazio)
    descartes: Counter = Counter()
    fora_por_classe: Counter = Counter()
    adicionais = 0
    obs: list[dict] = []
    for _nc, reg in sorted((norm.get("contratacoes") or {}).items()):
        if not contratos_classes.eh_telecom(reg.get("classe")) or reg.get("itens") is None:
            continue
        for it in reg["itens"]:
            rs = _resultados_validos(it)
            if not rs:
                continue
            adicionais += len(rs) - 1
            r = rs[0]
            cod, papel, fonte_cod = _codigo(it, codigos)
            entrada = {"codigo": cod, "descricao": papel.get("nome"), "detalhe": it.get("descricao"), "objeto": reg.get("objeto"), "unidade": it.get("unidade"),
                       "quantidade": r.get("quantidade_homologada") or it.get("quantidade"), "preco_unitario": r.get("valor_unitario_homologado")}
            e = precos_servicos.extrair(entrada, cod=papel)
            _contar(funil, e)
            _contar(por_codigo[(fonte_cod, cod if fonte_cod == "catser_da_lista" else None)], e)
            if e["descartado_por"]:
                descartes[e["descartado_por"]] += 1
                if e["descartado_por"] == "fora_da_faixa":
                    fora_por_classe[e["classe"]] += 1
            if e["utilizavel"]:
                obs.append(_observacao(reg, it, r, e, cod, papel, fonte_cod, nomes))
    obs.sort(key=lambda o: (_dec(o["data_compra"] or ""), o["id"]))
    via = Counter("via_compras_gov" if o["via_compras_gov"] else ("outras_plataformas" if o["via_compras_gov"] is False else "desconhecida") for o in obs)
    ordem_fonte = {"catser_da_lista": 0, "catser_fora_da_lista": 1, "sem_catser": 2, "material": 3}
    resumo = {"funil": funil, "descartes": dict(sorted(descartes.items())), "fora_da_faixa_por_classe": dict(sorted(fora_por_classe.items())),
              "funil_por_codigo": [{"fonte_codigo": f, "codigo_catser": c, "nome_catser": (codigos.get(c) or {}).get("nome") if c else None, **v}
                                   for (f, c), v in sorted(por_codigo.items(), key=lambda kv: (ordem_fonte[kv[0][0]], kv[0][1] or 0))],
              "resultados_adicionais_nao_usados": adicionais,
              "observacoes": len(obs), "observacoes_por_forma": dict(sorted(Counter(o["forma"] or "nao_informada" for o in obs).items())),
              "observacoes_por_plataforma": {k: via.get(k, 0) for k in ("via_compras_gov", "outras_plataformas", "desconhecida")},
              "observacoes_com_numero_pncp": len(obs), "observacoes_com_nome": sum(1 for o in obs if o["empresa"]),
              "agregados": _agregados(obs, int(cfg["n_minimo"]), int(cfg["compras_minimo"]))}
    return obs, resumo


# ── publicação ──────────────────────────────────────────────────────────────────────────────────

def publicar_pncp_servicos(base: Path, date_str: str, log, par: Optional[dict] = None) -> dict:
    par = par or carregar_parametros()
    norm = carregar_json_gz(normalized_path(base, date_str, "summary") / NORMALIZADO)
    if not norm:
        log.info("pncp_contratacoes.json.gz ausente: pncp_servicos não gerado", date=date_str)
        return {}
    por, cob_itens = contratacoes_homologadas(norm)
    ins = insumos_publicados(base, date_str)
    grupos = Grupos(ins["grupos_doc"])
    nomes = _nomes_publicados(base, date_str)
    servicos = _servicos(por, grupos, par)
    ufs = _ufs(por, grupos, nomes, ins["asns_raiz"], ins["diretos"], ins["acessos"], par)
    obs, resumo_precos = calcular_precos(norm, nomes)
    idx = _indice_publicado(base, date_str)
    if idx:                                                  # no pipeline o manifesto aplica a regra a todo o publicado; aqui, quando o índice já está gravado
        ufs = pessoa_natural.aplicar(ufs, idx)
        obs = pessoa_natural.aplicar(obs, idx)
    ue = norm.get("ultima_execucao") or {}
    coletado = norm.get("fetched_at")
    fonte = {"nome": FONTE, "url": norm.get("fonte") or pncp.FONTE_URL, "api": norm.get("api"), "licenca": norm.get("licenca") or pncp.LICENCA,
             "consultado_em": (coletado or "")[:10] or date_str}
    cobertura = {**_cobertura_publicacao(norm), **cob_itens, "rodada": {k: ue.get(k) for k in ("inicio", "fim", "parada", "bloqueio", "requisicoes_gastas", "requisicoes_rapidas_gastas")}}
    insumos = {"grupos_societarios": bool((ins["grupos_doc"] or {}).get("grupos")), "ptts_com_sessoes": len(ins["diretos"]), "sici": bool(ins["sici"].get("municipios")),
               "sici_mes_referencia": ins["sici"].get("mes_referencia"), "nomes_publicados": len(nomes)}
    meta = {"snapshot_date": date_str, "generated_at": now_iso(), "coletado_em": coletado, "natureza": "inferido", "metodo_versao": par.get("metodo_versao"), "fonte": fonte,
            "licenca": fonte["licenca"]}
    destino = published_path(base, date_str) / "contratos"
    destino.mkdir(parents=True, exist_ok=True)
    comum = {**meta, "aviso": "Contagens de contratações de telecomunicações com resultado publicado no PNCP, por classe de serviço (inferida do objeto), não participação de mercado nem valor pago.",
             "limites": list(LIMITES), "metodo": METODO, "cobertura": cobertura, "classificacao": contratos_classes.metadados("editais"), "insumos": insumos}
    _gravar(destino / "pncp_servicos.json.gz", {**comum, "regioes": list(REGIOES), "grupos_classe": list(GRUPOS_CLASSE), **servicos})
    _gravar(destino / "pncp_ufs.json.gz", {**comum, "ordem": "alfabética pelo nome da empresa",
                                           "criterio_fornecedor": "raiz de CNPJ com ao menos uma contratação de telecom homologada (resultado publicado no PNCP) de órgão da UF", "ufs": ufs})
    cfg = precos_servicos.config()
    meta_p = {**meta, "nome": NOME_PRECO, "metodo_versao": precos_servicos.metodo_versao(), "metodo": {**precos_servicos.metadados(), "avaliacao_universo":
              "medição feita sobre registros do Compras.gov.br com código do catálogo de serviços (fonte `siasg_precos`); sem medida sobre itens de outras plataformas nem sobre itens sem código da lista"},
              "nao_afirma": list(NAO_AFIRMA_PNCP), "unidade": "R$ por Mbps por mês (valor unitário homologado, sem correção monetária)"}
    _gravar(destino / "pncp_precos.json.gz", {**meta_p, "regioes": list(REGIOES), "formas": list(FORMAS), "faixas_capacidade": cfg["faixas_capacidade"], "n_minimo": cfg["n_minimo"],
                                              "compras_minimo": cfg["compras_minimo"], "cobertura": cobertura, **resumo_precos})
    _gravar(destino / "pncp_precos_observacoes.json.gz", {**meta_p, "ordem": "data de publicação da contratação decrescente, depois o id do item", "observacoes": obs})
    log.info("pncp_servicos written", date=date_str, homologadas=cob_itens["homologadas"], telecom=cob_itens["contratacoes_telecom"], ufs=len(ufs), observacoes=len(obs))
    return {"homologadas": cob_itens["homologadas"], "ufs": len(ufs), "observacoes": len(obs)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Quem forneceu telecomunicações ao poder público e por quanto, segundo os resultados publicados no PNCP")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produto é sempre recalculado")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        publicar_pncp_servicos(data_dir(), a.date or today_str(), log)
    except Exception:
        log.exception("falha no cálculo dos serviços de telecom do PNCP", date=a.date)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
