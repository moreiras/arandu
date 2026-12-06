# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
`socios_grupos` — o combinador do grupo econômico: cruza o quadro societário, a gestão, o titular de empresário individual, os vínculos curados e os produtores
externos (contato, domínio, site) e monta os grupos (`grupo_id`). Plano: plano-melhoria-vinculos.md; contrato de dados: docs/vinculos-contrato.md.

Entrada: normalized/{date}/summary/receita_socios.json.gz (`receita_socios`) + anatel_{scm,smp,stfc,seac}.json.gz + registro_br.json.gz (titulares de ASN) +
         receita_cnpj.json.gz (natureza jurídica) + vinculos_<produtor>.json.gz (opcionais)
Saída:   normalized/{date}/summary/grupos_societarios.json.gz

**Nós** (CNPJ básico): as raízes das outorgas, os titulares de ASN do Registro.br e as holdings sócias PJ cujo quadro foi lido (todas as chaves de
`receita_socios.by_cnpj_basico`, com a ampliação da decisão M5). Nó sem outorga leva `sem_outorga: true` e o `papel` (`titular_asn` ou `holding`).
Holding que liga menos de duas raízes não entra no grupo (continua em `holdings_externas` da empresa que ela controla).

**Arestas** (cada uma com tipo, grau e evidências, sem nome de pessoa, CPF nem contato; `core.vinculos`):
  * `societaria` (forte): propriedade direta (o sócio PJ de uma empresa é o CNPJ básico de outra) e sócio em comum (mesmo sócio PF, casado por nome normalizado + CPF
    parcialmente mascarado pela Receita, ou a mesma holding PJ), sempre com qualificação de participação. IMPORTANTE: o campo "CNPJ/CPF do sócio" da Receita, para
    sócio PJ, traz SEMPRE só os 8 dígitos do CNPJ básico (confirmado em 100% dos casos observados). Com a holding como nó e o quadro dela lido, a pessoa X na holding H,
    H na empresa A e X na empresa B ligam A e B (evidência `holding_profundidade_1`). Chave de sócio presente em mais de `societario.grau_max_profundidade_1` raízes
    (fundo, grande grupo) não gera aresta de sócio em comum; a participação direta continua.
  * `gestao` (forte, decisão M3): a mesma pessoa com cargo de administração (classe `administracao`) numa empresa e participação ou administração na outra, inclusive no
    quadro de sociedade anônima; procurador e demais representantes não ligam (`qualificacoes.py`, `arestas.py`). Mesma guarda de grau. O quadro de empresa baixada
    ou nula (situação da matriz em `receita_cnpj`) não liga por gestão: fica congelado na baixa, sem a saída de quem administrava.
  * `titular`: empresário individual (natureza 2135); os 6 dígitos centrais do CPF no fim da razão social (Anatel ou Receita) casam com os dígitos visíveis de um sócio PF
    de outra empresa e o nome é compatível (forte); sem CPF, o nome normalizado idêntico (provável).
  * `curada`: `grupos_curados` em `config/curada_marcas_operadoras.yaml` (decisão do mantenedor de 2026-11-30): vínculos conferidos em fonte pública que o quadro da Receita
    não mostra (S.A.), com base e fonte.
  * `contato`, `dominio`, `site`: produtores externos (`core.vinculos.ler_produtores`); produtor ausente não é erro.

**Grupo** (`core.vinculos.combinar`): arestas fortes e prováveis unem (decisões M1 e M2); indício fica fora; fusão de dois grupos já grandes por aresta provável é bloqueada
(`fusoes_bloqueadas`). O grau de cada membro é o do elo mais fraco do melhor caminho até a âncora. O `grupo_id` é `grp_` + o menor CNPJ básico do componente: o mesmo conjunto
tem o mesmo id em snapshots diferentes; `equivalencia_grupo_id` leva o id de cada membro ao id do grupo.

Duas fontes de relação entre CNPJs, classificadas em TOTAL ou PARCIAL só nas arestas de participação (a transitividade não vira relação direta):
  - TOTAL ("mesmo_grupo"): o quadro de sócios das duas empresas é IDÊNTICO, ou uma delas tem a outra como ÚNICA sócia.
  - PARCIAL ("relacionadas_parcial"): sócio(s) em comum com quadro não idêntico, propriedade não exclusiva, e todas as ligações que não são de participação
    (gestão, titular, curada, contato, domínio, site), cada uma com `grau`, `tipo_ligacao` e `evidencias`.

Sócios pessoa jurídica que são holdings EXTERNAS à base (sem outorga) têm o cadastro resolvido via BrasilAPI, pela matriz (CNPJ básico + "0001" + dígitos verificadores
calculados pelo módulo 11), com cache próprio em normalized/holdings_cache/cartoes.json.gz.

Sociedade anônima (`core/sociedade_anonima.py`): o quadro de S.A. traz gestão, não acionistas; não gera aresta de participação, mas gera de gestão. `grupo_inferivel: false`
significa só que o quadro não mostra acionistas.

Uso:
    python -m sources.socios_grupos.enrich --date 2026-09-27
"""

from __future__ import annotations

import argparse
import re
import sys
import time
import unicodedata
from pathlib import Path

import httpx

from core.common import (
    configure_logging,
    data_dir,
    normalized_path,
    now_iso,
    read_json_gz,
    today_str,
    write_json_gz,
)
from core.site import USER_AGENT
from core.cpf import sem_socios_pessoa_fisica
from core import marcas, receita_cnpj, sociedade_anonima as sa
from core.vinculos import ROTULO_GRAU, ROTULO_TIPO, aresta, carregar_config, combinar, contagem_por_grau, ler_produtores
from sources.socios_grupos.arestas import arestas_gestao, arestas_titular
from sources.socios_grupos.qualificacoes import classe_da_qualificacao, liga_empresas, regra_publicada

BRASILAPI_URL = "https://brasilapi.com.br/api/cnpj/v1/{cnpj}"
BRASILAPI_DELAY = 0.35  # segundos entre requisições — evita 429 em lotes de centenas de holdings

_BASE_SOURCES = ("anatel_scm.json.gz", "anatel_smp.json.gz",
                  "anatel_stfc.json.gz", "anatel_seac.json.gz")

_ENDERECO_FIELDS = ("logradouro", "numero", "complemento", "bairro",
                     "municipio", "uf", "cep", "codigo_ibge")

NATUREZA_EI = "2135"          # Empresário (Individual): razão social = nome da pessoa física (+ CPF)
_FONTE_QUADRO = "receita_socios"


def _normalize_name(name: str) -> str:
    """Maiúsculas, sem acento, espaços colapsados — chave de casamento de nome."""
    nfkd = unicodedata.normalize("NFKD", name or "")
    ascii_only = "".join(c for c in nfkd if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", ascii_only.upper()).strip()


def _cnpj_check_digits(base12: str) -> str:
    """Calcula os 2 dígitos verificadores de um CNPJ a partir dos 12 primeiros
    dígitos (8 do básico + 4 da ordem), pelo algoritmo padrão módulo 11."""
    def _digit(digits: str, weights: list[int]) -> str:
        total = sum(int(d) * w for d, w in zip(digits, weights))
        r = total % 11
        return "0" if r < 2 else str(11 - r)

    d1 = _digit(base12, [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = _digit(base12 + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return d1 + d2


def _matriz_cnpj(cnpj_basico: str) -> str:
    """CNPJ da matriz (ordem 0001) a partir do CNPJ básico, com DV calculado."""
    base12 = cnpj_basico + "0001"
    return base12 + _cnpj_check_digits(base12)


def _load_base_cnpjs(
    base: Path, date_str: str, log
) -> tuple[set[str], dict[str, set[str]], dict[str, dict]]:
    """Retorna (todos os CNPJs da base, mapa cnpj_basico -> {CNPJs completos},
    mapa CNPJ -> endereço da outorga Anatel — a mesma fonte que alimenta as
    collections `scms`/`smps`/`stfcs`/`seacs`)."""
    all_cnpjs: set[str] = set()
    endereco_by_cnpj: dict[str, dict] = {}
    for name in _BASE_SOURCES:
        path = normalized_path(base, date_str, "summary", name)
        if not path.exists():
            continue
        data = read_json_gz(path)
        by_cnpj = (data or {}).get("by_cnpj", {})
        all_cnpjs.update(by_cnpj.keys())
        for cnpj, recs in by_cnpj.items():
            if cnpj in endereco_by_cnpj or not recs:
                continue
            rec = recs[0]
            end = {f: rec.get(f, "") for f in _ENDERECO_FIELDS}
            if end.get("logradouro") or end.get("municipio"):
                endereco_by_cnpj[cnpj] = end

    basico_to_full: dict[str, set[str]] = {}
    for cnpj in all_cnpjs:
        if len(cnpj) == 14:
            basico_to_full.setdefault(cnpj[:8], set()).add(cnpj)
    return all_cnpjs, basico_to_full, endereco_by_cnpj


def _razoes_das_outorgas(base: Path, date_str: str, raizes: set[str]) -> dict[str, list[tuple[str, str]]]:
    """{raiz: [(id da fonte, razão social)]} das outorgas da Anatel, só das raízes pedidas (empresário individual: a razão social leva o CPF)."""
    out: dict[str, list[tuple[str, str]]] = {}
    if not raizes:
        return out
    for name in _BASE_SOURCES:
        path = normalized_path(base, date_str, "summary", name)
        if not path.exists():
            continue
        fonte = name.removesuffix(".json.gz")
        for cnpj, recs in ((read_json_gz(path) or {}).get("by_cnpj") or {}).items():
            if cnpj[:8] not in raizes:
                continue
            for rec in recs or []:
                razao = (rec.get("razao_social") or "").strip()
                if razao and (fonte, razao) not in out.setdefault(cnpj[:8], []):
                    out[cnpj[:8]].append((fonte, razao))
    return out


def _titulares_asn(base: Path, date_str: str, log) -> dict[str, set[str]]:
    """{raiz: {CNPJs de 14 dígitos}} dos titulares de ASN do Registro.br (`summary/registro_br.json.gz`, `asns[].cnpj`). Arquivo ausente: vazio."""
    path = normalized_path(base, date_str, "summary", "registro_br.json.gz")
    if not path.exists():
        log.warning("registro_br ausente: titulares de ASN fora do universo de outorgas não entram no agrupamento", data=date_str)
        return {}
    out: dict[str, set[str]] = {}
    for a in (read_json_gz(path) or {}).get("asns") or []:
        d = re.sub(r"\D", "", str(a.get("cnpj") or ""))
        if len(d) in (8, 14):
            out.setdefault(d[:8], set()).update([d] if len(d) == 14 else [])
    return out


class _UnionFind:
    def __init__(self, items: list[str]):
        self.parent = {i: i for i in items}

    def find(self, x: str) -> str:
        while self.parent[x] != x:
            self.parent[x] = self.parent[self.parent[x]]
            x = self.parent[x]
        return x

    def union(self, a: str, b: str) -> None:
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb


def _fetch_cartao_cnpj(cnpj: str, client: httpx.Client) -> dict:
    """Busca o cadastro completo na BrasilAPI, com um retry após 429.

    A quantidade de holdings externas resolvidas por execução pode passar de
    mil — sem pausa entre chamadas, a BrasilAPI passa a responder 429 em
    sequência (observado empiricamente); o delay entre chamadas é aplicado
    pelo chamador.
    """
    empty = {
        "razao_social": "", "nome_fantasia": "", "situacao_cadastral": "",
        "natureza_juridica": "", "porte": "", "capital_social": None,
        "data_inicio_atividade": "", "cnae_fiscal_descricao": "",
        "logradouro": "", "numero": "", "complemento": "", "bairro": "",
        "municipio": "", "uf": "", "cep": "",
    }
    for attempt in range(2):
        try:
            r = client.get(BRASILAPI_URL.format(cnpj=cnpj), timeout=15)
            if r.status_code == 429:
                time.sleep(BRASILAPI_DELAY * 5)
                continue
            if r.status_code != 200:
                return empty
            d = r.json()
            return {
                "razao_social": d.get("razao_social") or "",
                "nome_fantasia": d.get("nome_fantasia") or "",
                "situacao_cadastral": d.get("descricao_situacao_cadastral") or "",
                "natureza_juridica": d.get("natureza_juridica") or "",
                "porte": d.get("porte") or "",
                "capital_social": d.get("capital_social"),
                "data_inicio_atividade": d.get("data_inicio_atividade") or "",
                "cnae_fiscal_descricao": d.get("cnae_fiscal_descricao") or "",
                "logradouro": d.get("logradouro") or "",
                "numero": d.get("numero") or "",
                "complemento": d.get("complemento") or "",
                "bairro": d.get("bairro") or "",
                "municipio": d.get("municipio") or "",
                "uf": d.get("uf") or "",
                "cep": d.get("cep") or "",
            }
        except Exception:
            return empty
    return empty


def _holdings_cache_path(base: Path) -> Path:
    return base / "normalized" / "holdings_cache" / "cartoes.json.gz"


def _socio_chave(s: dict) -> str | None:
    ident = s.get("identificador_socio", "")
    doc = (s.get("cnpj_cpf_socio") or "").strip()
    nome = s.get("nome_socio", "")
    if ident == "1" and len(doc) in (8, 14):
        return f"cnpj:{doc[:8]}"
    if ident == "2" and nome.strip() and doc:
        return f"pf:{_normalize_name(nome)}|{doc}"
    return None


def _socio_qualificacoes(socios_raw: list[dict], so_participacao: bool = False) -> dict[str, set[str]]:
    """Chave de identidade -> códigos de qualificação com que o sócio consta no quadro. Com `so_participacao`, só os registros de quem tem
    participação societária (a regra que liga por participação); sem ele, todos (para a gestão, a regra anterior e o titular)."""
    out: dict[str, set[str]] = {}
    for s in socios_raw:
        key = _socio_chave(s)
        if key is None:
            continue
        q = str(s.get("qualificacao_socio") or "").strip()
        if so_participacao and not liga_empresas(q):
            continue
        out.setdefault(key, set()).add(q)
    return out


def _socio_identity_keys(socios_raw: list[dict]) -> set[str]:
    """Chaves de identidade dos sócios COM participação societária de uma empresa: 'pf:nome|cpf' para pessoa física, 'cnpj:basico' para
    pessoa jurídica. Quem só tem cargo (administração e representação) fica de fora da participação, assim como sócio estrangeiro (sem CPF/CNPJ não há
    chave confiável): nunca contam para igualdade/interseção de quadro societário."""
    return set(_socio_qualificacoes(socios_raw, so_participacao=True))


def _classes(codigos: set[str]) -> list[str]:
    return sorted({classe_da_qualificacao(c) for c in codigos})


def _receita_empresas(base: Path, date_str: str, log) -> tuple[dict, bool, dict[str, dict]]:
    """(`empresa` de `receita_cnpj` {raiz: {nat, razao, ...}}, se o arquivo estava disponível, e as raízes baixadas ou nulas
    {raiz: {situacao, data}})."""
    path = normalized_path(base, date_str, "summary", "receita_cnpj.json.gz")
    if not path.exists():
        log.warning("receita_cnpj ausente: sem natureza jurídica, S.A. e empresário individual não são identificados no agrupamento", data=date_str)
        return {}, False, {}
    dados = read_json_gz(path) or {}
    extintas = {r: x for r, ests in (dados.get("estabelecimentos") or {}).items() if (x := receita_cnpj.extincao(ests))}
    return dados.get("empresa") or {}, True, extintas


def _sici_apos_baixa(base: Path, date_str: str, extintas: dict[str, dict], log) -> set[str]:
    """Raízes extintas que declaram acessos ao SICI (`summary/sici_acessos.json.gz`, série por CNPJ) em mês posterior ao da baixa. Sem data de
    baixa não há como comparar, e a raiz não entra. Arquivo ausente: vazio."""
    path = normalized_path(base, date_str, "summary", "sici_acessos.json.gz")
    if not path.exists():
        log.warning("sici_acessos ausente: a atividade de empresa extinta no grupo considera só o ASN", data=date_str)
        return set()
    out: set[str] = set()
    for cnpj, serie in ((read_json_gz(path) or {}).get("serie_por_cnpj") or {}).items():
        x = extintas.get(str(cnpj)[:8])
        if x and x.get("data") and any(len(p) > 1 and p[1] and str(p[0]) > x["data"][:7] for p in serie):
            out.add(str(cnpj)[:8])
    return out


def _vinculos_curados(curada: dict | None, alvo: set[str]) -> tuple[list[dict], list[dict], dict[str, str]]:
    """(vínculos com as duas raízes na base, vínculos com raiz fora dela, {raiz: nome do grupo curado}) da tabela curada."""
    aplicados, fora, nomes = [], [], {}
    for g in (curada or {}).get("grupos_curados") or []:
        for v in g["vinculos"]:
            item = {"grupo": g["nome"], "data": g["data"], "raizes": list(v["raizes"]), "base": v["base"], "fonte": v.get("fonte")}
            if all(r in alvo for r in v["raizes"]):
                aplicados.append(item)
                nomes.update({r: g["nome"] for r in v["raizes"]})
            else:
                fora.append(item)
    return aplicados, fora, nomes


def _podar_holdings(nos: set[str], arestas: list[dict], papel_de) -> tuple[set[str], list[dict], int]:
    """Tira os nós `holding` (sem outorga e sem ASN) que ligam menos de duas outras raízes por aresta de grupo (forte ou provável): a holding de uma empresa só não forma
    grupo nem membro. Repete até estabilizar (uma holding pendurada em outra holding pendente). Devolve (nós, arestas, quantas holdings saíram)."""
    nos = set(nos)
    tiradas = 0
    while True:
        viz: dict[str, set[str]] = {}
        for x in arestas:
            if x["grau"] != "indicio":
                viz.setdefault(x["a"], set()).add(x["b"])
                viz.setdefault(x["b"], set()).add(x["a"])
        sai = {h for h in nos if papel_de(h) == "holding" and len(viz.get(h, ())) < 2}
        if not sai:
            return nos, arestas, tiradas
        tiradas += len(sai)
        nos -= sai
        arestas = [x for x in arestas if x["a"] not in sai and x["b"] not in sai]


def run(date_str: str, base: Path, log, curada: dict | None = None) -> dict:
    """`curada`: a tabela de `core.marcas.carregar_curada` (padrão: a do repositório; os testes injetam uma)."""
    if curada is None:
        curada = marcas.carregar_curada()
    cfg = carregar_config()
    limite_fusao = int(cfg["grupo"]["limite_fusao_provavel"])
    grau_max = int(cfg["societario"]["grau_max_profundidade_1"])
    cfg_titular = cfg.get("titular") or {}
    socios_path = normalized_path(base, date_str, "summary", "receita_socios.json.gz")
    if not socios_path.exists():
        raise FileNotFoundError(
            f"receita_socios.json.gz não encontrado: {socios_path}. Rode a coleta receita_socios primeiro."
        )
    socios_data = read_json_gz(socios_path)
    by_cnpj_basico: dict[str, list[dict]] = (socios_data or {}).get("by_cnpj_basico", {})
    dump_ref = (socios_data or {}).get("dump_reference") or None

    _, basico_to_full, endereco_by_cnpj = _load_base_cnpjs(base, date_str, log)
    outorga = set(basico_to_full.keys())
    asn_titulares = _titulares_asn(base, date_str, log)
    pj_socios = {k[5:] for socios in by_cnpj_basico.values() for s in socios if (k := _socio_chave(s)) and k.startswith("cnpj:")}
    nos = outorga | set(asn_titulares) | (set(by_cnpj_basico) & pj_socios)
    empresas, natureza_disponivel, extintas = _receita_empresas(base, date_str, log)
    sa_basicos = {b for b in nos if sa.e_sociedade_anonima((empresas.get(b) or {}).get("nat"))}

    def papel_de(raiz: str) -> str | None:
        """Papel de uma raiz sem outorga: `titular_asn` (tem ASN no Registro.br) ou `holding` (só é sócia PJ de alguém); com outorga, nenhum."""
        if raiz in outorga:
            return None
        if raiz in asn_titulares:
            return "titular_asn"
        return "holding" if raiz in pj_socios else None

    # Nome legível de cada chave de identidade, para exibir "sócios em comum" (só de sócio PJ; o de PF não é gravado).
    identity_name: dict[str, str] = {}
    socio_sets: dict[str, set[str]] = {}
    # raiz -> {chave -> códigos de qualificação} só de quem tem participação (a regra que liga por participação)
    socio_quals: dict[str, dict[str, set[str]]] = {}
    # raiz -> {chave -> todos os códigos de qualificação}, de todos os nós com quadro lido (gestão e titular)
    quadro_todos: dict[str, dict[str, set[str]]] = {}
    uf_antes = _UnionFind(sorted(outorga))          # a regra D5 anterior (todo registro do quadro liga), só para medir o efeito daquela decisão
    uf_part_antes = _UnionFind(sorted(outorga))     # a regra anterior à decisão M1: só participação, só outorgas, sem guarda
    socio_index: dict[str, set[str]] = {}           # chave -> {raízes que têm esse sócio com participação}
    socio_index_antes: dict[str, set[str]] = {}
    # raiz -> {outra raiz -> {"tipo", "confianca"}}: só arestas com EVIDÊNCIA DIRETA (nunca inferidas por transitividade dentro do grupo)
    edges: dict[str, dict[str, dict]] = {}
    external_holdings: dict[str, set[str]] = {}     # raiz de holding PJ fora das outorgas -> raízes controladas (outorgas)

    def _add_edge(a: str, b: str, tipo: str, confianca: str, **extra) -> None:
        edges.setdefault(a, {})[b] = {"tipo": tipo, "confianca": confianca, **extra}

    for raiz in sorted(nos):
        socios = by_cnpj_basico.get(raiz)
        if socios is None:
            continue
        quadro_todos[raiz] = _socio_qualificacoes(socios)
        socio_quals[raiz] = {} if raiz in sa_basicos else _socio_qualificacoes(socios, so_participacao=True)
        socio_sets[raiz] = set(socio_quals[raiz])
        for s in socios:
            key = _socio_chave(s)
            if key is None:
                continue          # ident == "3" (estrangeiro sem CPF/CNPJ): sem chave confiável de casamento
            identity_name[key] = s.get("nome_socio", "")
            if raiz in outorga:
                socio_index_antes.setdefault(key, set()).add(raiz)
            if raiz in sa_basicos or not liga_empresas(s.get("qualificacao_socio")):
                continue          # o quadro de S.A. não liga por participação (P8); cargo sem participação liga por gestão, mais adiante
            socio_index.setdefault(key, set()).add(raiz)
            if raiz in outorga and key.startswith("cnpj:") and key[5:] not in outorga:
                # A Receita traz só o CNPJ básico (8 dígitos) do sócio PJ, mas trata com tolerância o CNPJ completo (14).
                external_holdings.setdefault(key[5:], set()).add(raiz)

    pares_antes: set[tuple[str, str]] = set()
    for membros in socio_index_antes.values():
        m = sorted(membros)
        for x in m[1:]:
            uf_antes.union(m[0], x)
        pares_antes.update((m[i], m[j]) for i in range(len(m)) for j in range(i + 1, len(m)))

    # --- Propriedade direta: raiz controlada por sócio PJ (CNPJ básico), ambos nós ---
    pares_part_antes: set[tuple[str, str]] = set()      # pares de outorgas ligados por participação, sem guarda (a regra anterior)
    diretas: dict[tuple[str, str], dict] = {}              # par -> detalhe da participação direta (sem nome)
    for raiz in sorted(nos):
        for s in by_cnpj_basico.get(raiz) or []:
            if s.get("identificador_socio") != "1":
                continue
            doc = (s.get("cnpj_cpf_socio") or "").strip()
            if len(doc) not in (8, 14):
                continue
            socio_basico = doc[:8]
            if socio_basico not in nos or socio_basico == raiz:
                continue
            q = s.get("qualificacao_socio")
            if raiz in outorga and socio_basico in outorga:
                uf_antes.union(raiz, socio_basico)
                pares_antes.add(tuple(sorted((raiz, socio_basico))))
            if raiz in sa_basicos or not liga_empresas(q):
                continue
            if raiz in outorga and socio_basico in outorga:
                uf_part_antes.union(raiz, socio_basico)
                pares_part_antes.add(tuple(sorted((raiz, socio_basico))))
            diretas[tuple(sorted((raiz, socio_basico)))] = {"qualificacoes": [str(q or "").strip()], **({"total_socios": len(by_cnpj_basico[raiz])} if len(by_cnpj_basico[raiz]) > 1 else {})}
            ev = {"classes_qualificacao": _classes({str(q or "").strip()}), "qualificacoes_em_comum": [str(q or "").strip()]}
            # Exclusivo: a raiz não tem NENHUM outro sócio além de socio_basico.
            if len(by_cnpj_basico[raiz]) == 1:
                _add_edge(raiz, socio_basico, "controle_exclusivo_recebido", "alta", **ev)
                _add_edge(socio_basico, raiz, "controle_exclusivo_exercido", "alta", **ev)
            else:
                _add_edge(raiz, socio_basico, "controle_parcial_recebido", "alta", total_socios=len(by_cnpj_basico[raiz]), **ev)
                _add_edge(socio_basico, raiz, "controle_parcial_exercido", "alta", total_socios=len(by_cnpj_basico[raiz]), **ev)

    # --- Vínculos curados (S.A. sem acionistas no quadro): unem componentes, com base e fonte; nunca por nome nem por palpite ---
    curados_aplicados, curados_fora, nome_curado_por_basico = _vinculos_curados(curada, nos)
    arestas_curadas = []
    for v in curados_aplicados:
        a, b = v["raizes"]
        ev = {"base": v["base"], "fonte": v.get("fonte"), "grupo_curado": v["grupo"], "data_curadoria": v["data"]}
        _add_edge(a, b, "vinculo_curado", "curada", **ev)
        _add_edge(b, a, "vinculo_curado", "curada", **ev)
        arestas_curadas.append(aresta(a, b, "curada", "forte", [{"tipo": "vinculo_curado", "fonte": "curada_marcas_operadoras", "data": str(v["data"])}]))
        if a in outorga and b in outorga:
            uf_part_antes.union(a, b)
    for v in curados_fora:
        log.warning("socios_grupos: vínculo curado com raiz fora da base de operadoras", grupo=v["grupo"], raizes=v["raizes"])

    # --- Sócio em comum: casa só pares que de fato compartilham aquele sócio COM participação nas duas empresas,
    # nunca todo o resto do componente conectado (isso seria transitividade sem
    # evidência). Chave presente em mais raízes que `grau_max` (fundo, grande grupo) não liga. Classifica em total
    # (quadro idêntico) ou parcial (com a contagem e os nomes PJ em comum). ---
    chaves_cortadas = {"socio_em_comum": 0, "gestao": 0, "titular": 0}
    pares_sc: dict[tuple[str, str], int] = {}
    for key, cnpj_set in socio_index.items():
        members = sorted(cnpj_set)
        mo = [r for r in members if r in outorga]
        for r in mo[1:]:
            uf_part_antes.union(mo[0], r)
        pares_part_antes.update((mo[i], mo[j]) for i in range(len(mo)) for j in range(i + 1, len(mo)))
        if len(members) < 2:
            continue
        if len(members) > grau_max:
            chaves_cortadas["socio_em_comum"] += 1
            continue
        for i in range(len(members)):
            for j in range(i + 1, len(members)):
                pares_sc.setdefault((members[i], members[j]), 0)
    por_par_societaria: dict[tuple[str, str], dict] = {}

    def _ev(tipo: str, frequencia: int | None = None) -> dict:
        return {"tipo": tipo, "fonte": _FONTE_QUADRO, "data": dump_ref, **({"frequencia": frequencia} if frequencia else {})}

    def _com_profundidade(a: str, b: str, evs: list[dict]) -> list[dict]:
        """A ligação passa por um nó holding sem outorga (e sem ASN): a pessoa X na holding H, H na empresa A, X na empresa B."""
        return evs + [_ev("holding_profundidade_1")] if "holding" in (papel_de(a), papel_de(b)) else evs

    for (a, b), det in sorted(diretas.items()):
        por_par_societaria[(a, b)] = aresta(a, b, "societaria", "forte", _com_profundidade(a, b, [_ev("participacao_direta")]), **det)
    for (a, b) in sorted(pares_sc):
        if b in edges.get(a, {}):
            continue  # já tem aresta de propriedade direta (ou curada) entre esse par
        comuns = socio_sets.get(a, set()) & socio_sets.get(b, set())
        quals = sorted({q for k in comuns for q in socio_quals[a].get(k, set()) | socio_quals[b].get(k, set())})
        ev = {"classes_qualificacao": _classes(set(quals)), "qualificacoes_em_comum": quals}
        if socio_sets.get(a) and socio_sets.get(a) == socio_sets.get(b):
            _add_edge(a, b, "quadro_identico", "media", socios_em_comum=len(comuns), **ev)
            _add_edge(b, a, "quadro_identico", "media", socios_em_comum=len(comuns), **ev)
        else:
            nomes = sorted({identity_name.get(k, k) for k in comuns})
            _add_edge(a, b, "socios_em_comum", "media", socios_em_comum=len(comuns), nomes_em_comum=nomes, **ev)
            _add_edge(b, a, "socios_em_comum", "media", socios_em_comum=len(comuns), nomes_em_comum=nomes, **ev)
        n_pj = sum(1 for k in comuns if k.startswith("cnpj:"))
        evs = ([_ev("socio_em_comum", len(comuns) - n_pj)] if len(comuns) - n_pj else []) + ([_ev("holding_em_comum", n_pj)] if n_pj else [])
        por_par_societaria[(a, b)] = aresta(a, b, "societaria", "forte", _com_profundidade(a, b, evs or [_ev("socio_em_comum")]),
                                            socios_em_comum=len(comuns), qualificacoes=quals)
    arestas_part = list(por_par_societaria.values())

    # --- Gestão (M3) e titular de empresário individual ---
    arestas_g, chaves_cortadas["gestao"] = arestas_gestao(quadro_todos, grau_max, _FONTE_QUADRO, dump_ref, extintas=set(extintas) & nos)
    # Medida da regra da empresa extinta: as arestas de gestão que o quadro congelado das baixadas ou nulas criaria
    gestao_de_extinta = len(arestas_gestao(quadro_todos, grau_max, _FONTE_QUADRO, dump_ref)[0]) - len(arestas_g)
    meis_raizes = {r for r in nos if (empresas.get(r) or {}).get("nat") == NATUREZA_EI}
    razoes = _razoes_das_outorgas(base, date_str, meis_raizes)
    meis: dict[str, list[tuple[str, str]]] = {}
    for r in meis_raizes:
        lista = list(razoes.get(r, []))
        if (empresas.get(r) or {}).get("razao"):
            lista.append(("receita_cnpj", empresas[r]["razao"]))
        if lista:
            meis[r] = lista
    arestas_t, chaves_cortadas["titular"] = arestas_titular(
        meis, quadro_todos, _normalize_name, grau_max=grau_max, max_raizes_nome=int(cfg_titular.get("max_raizes_nome", 3)),
        similaridade_min=float(cfg_titular.get("similaridade_min", 0.9)), fonte_quadro=_FONTE_QUADRO, data_quadro=dump_ref)

    # --- Produtores externos (contato, domínio, site): opcionais ---
    arestas_ext, produtores = ler_produtores(base, date_str, log)
    # Só o universo do plano entra no grupo (outorgas, titulares de ASN, holdings com quadro lido). Os produtores enxergam toda empresa
    # do recorte da Receita (CNAE 61), que serve para medir a frequência dos contatos, mas uma empresa de fora não vira membro de grupo:
    # medido em 2026-11-29, sem este filtro 8.526 dos 11.149 grupos não tinham nenhuma operadora.
    fora_do_universo = sum(1 for x in arestas_ext if x["a"] not in nos or x["b"] not in nos)
    arestas_ext = [x for x in arestas_ext if x["a"] in nos and x["b"] in nos]

    todas_arestas = arestas_part + arestas_curadas + arestas_g + arestas_t + arestas_ext

    # Empresa extinta (baixada ou nula) só fica no grupo com sinal de atividade (ASN no Registro.br ou SICI declarado depois da baixa) ou se o
    # grupo tem pelo menos duas empresas ativas: um grupo de uma ativa só, mantido por uma empresa que não existe mais, não é grupo econômico.
    # Medido em 2026-12-01 no ambiente de teste: 57 grupos só existiam por causa de uma extinta, e 106 das 126 extintas em grupo não tinham sinal.
    atividade_extinta: dict[str, list[str]] = {}
    for r in set(extintas) & nos & set(asn_titulares):
        atividade_extinta.setdefault(r, []).append("asn")
    for r in _sici_apos_baixa(base, date_str, {r: x for r, x in extintas.items() if r in nos}, log):
        atividade_extinta.setdefault(r, []).append("sici_apos_baixa")
    extintas_fora: set[str] = set()
    while True:
        nos_rodada = nos - extintas_fora
        nos_final, todas, holdings_podadas = _podar_holdings(nos_rodada, [x for x in todas_arestas if x["a"] in nos_rodada and x["b"] in nos_rodada], papel_de)
        res = combinar(nos_final, todas, limite_fusao_provavel=limite_fusao, fora_do_id={n for n in nos_final if papel_de(n) == "holding"})
        grupos_comb = {gid: g for gid, g in res["grupos"].items() if sum(1 for m in g["membros"] if papel_de(m) != "holding") >= 2}
        sair = set()
        for g in grupos_comb.values():
            if sum(1 for m in g["membros"] if papel_de(m) != "holding" and m not in extintas) < 2:
                sair |= {m for m in g["membros"] if m in extintas and m not in atividade_extinta}
        if not sair:
            break
        extintas_fora |= sair
    grupo_id_by_basico = {m: gid for gid, g in grupos_comb.items() for m in g["membros"]}

    def _extincao_saida(raiz: str) -> dict:
        """Campos de saída da empresa extinta: a situação na Receita, a data e os sinais de atividade (para a etiqueta "Baixada")."""
        x = extintas.get(raiz)
        if not x:
            return {}
        return {"situacao_cadastral": x["situacao"], "data_situacao": x["data"], **({"atividade_apos_baixa": sorted(atividade_extinta[raiz])} if raiz in atividade_extinta else {})}

    # CNPJs de 14 dígitos de cada membro: outorgas (Anatel), titulares de ASN sem outorga (Registro.br) ou a matriz (holding)
    def full_de(raiz: str) -> set[str]:
        # Outorgas e titulares de ASN da mesma raiz: a filial que só registra o ASN (Eletronet 03052673/0003-45, AS267613) é a mesma
        # pessoa jurídica da matriz com outorga e aparece no grupo, com o ASN; sem ela a página do grupo não mostrava o ASN na linha da empresa.
        cnpjs = set(basico_to_full.get(raiz) or []) | set(asn_titulares.get(raiz) or [])
        return cnpjs or {_matriz_cnpj(raiz)}

    # Resolve cadastro completo das holdings externas pela matriz (poucas
    # chamadas, com cache). Chave do cache é o CNPJ básico (8 dígitos) — o
    # único dado que a Receita dá do sócio.
    cache_path = _holdings_cache_path(base)
    holdings_cache: dict[str, dict] = read_json_gz(cache_path) if cache_path.exists() else {}
    missing = [basico for basico in external_holdings if basico not in holdings_cache]
    if missing:
        with httpx.Client(headers={"User-Agent": USER_AGENT},
                           follow_redirects=True) as client:
            for i, basico in enumerate(missing, 1):
                holdings_cache[basico] = _fetch_cartao_cnpj(_matriz_cnpj(basico), client)
                time.sleep(BRASILAPI_DELAY)
                if i % 100 == 0:
                    log.info("holdings: progresso", feitos=i, total=len(missing))
                    write_json_gz(cache_path, holdings_cache)  # checkpoint incremental
        write_json_gz(cache_path, holdings_cache)
        log.info("holdings externas resolvidas", total=len(missing))

    _TOTAL_TIPOS = {"controle_exclusivo_recebido", "controle_exclusivo_exercido",
                     "quadro_identico"}

    # Monta os grupos — agrupamento amplo e transitivo, distinto das relações diretas total/parcial abaixo.
    grupos = []
    aceitas_por_grupo: dict[str, dict[tuple[str, str, str], dict]] = {}
    for grupo_id, g in sorted(grupos_comb.items()):
        members = sorted(g["membros"])
        aceitas_por_grupo[grupo_id] = {(x["a"], x["b"], x["tipo"]): x for x in g["arestas"]}

        # Classificação do CLUSTER inteiro (só as arestas de participação): "total" se toda relação DIRETA entre membros for TOTAL,
        # "parcial" se toda relação for PARCIAL, "misto" se houver as duas. Grupo sem nenhuma aresta de participação (só gestão, titular, contato...)
        # sai "parcial" por compatibilidade, com `tem_participacao: false`.
        members_set = set(members)
        tem_total = tem_parcial = False
        for m in members:
            for outro, rel in edges.get(m, {}).items():
                if outro not in members_set or rel["tipo"] == "vinculo_curado":
                    continue          # a aresta curada une, mas a classificação diz só o que o quadro da Receita mostra
                if rel["tipo"] in _TOTAL_TIPOS:
                    tem_total = True
                else:
                    tem_parcial = True
        classificacao = "misto" if tem_total and tem_parcial else "total" if tem_total else "parcial"

        curados = sorted({nome_curado_por_basico[m] for m in members if m in nome_curado_por_basico})
        grupos.append({
            "grupo_id": grupo_id,
            "cnpj_basicos": members,
            "cnpjs": sorted({c for m in members for c in full_de(m)}),
            "tamanho": len(members),
            "classificacao": classificacao,
            "tem_participacao": tem_total or tem_parcial,
            "membros": [{"cnpj_basico": m, "grau": g["membros"][m]["grau"], "tipos": g["membros"][m]["tipos"], "sem_outorga": m not in outorga,
                         **({"papel": papel_de(m)} if m not in outorga and papel_de(m) else {}), **_extincao_saida(m)} for m in members],
            "graus": contagem_por_grau(g["membros"]),
            "ancora": g["ancora"],
            **({"curado": {"nome": curados[0], "vinculos": [v for v in curados_aplicados if v["raizes"][0] in members_set]}} if curados else {}),
        })
    grupo_por_id = {g["grupo_id"]: g for g in grupos}

    def _entry_do_grupo(raiz: str) -> tuple[list[dict], list[dict]]:
        gid = grupo_id_by_basico[raiz]
        aceitas = aceitas_por_grupo[gid]
        mesmo_grupo: list[dict] = []
        relacionadas_parcial: list[dict] = []
        for outro_basico, rel in edges.get(raiz, {}).items():
            if grupo_id_by_basico.get(outro_basico) != gid:
                continue
            tipo_core = "curada" if rel["tipo"] == "vinculo_curado" else "societaria"
            core = aceitas.get((min(raiz, outro_basico), max(raiz, outro_basico), tipo_core)) or {}
            novos = {"grau": core.get("grau", "forte"), "tipo_ligacao": tipo_core, "evidencias": core.get("evidencias", [])}
            for outro_cnpj in sorted(full_de(outro_basico)):
                ev = {k: rel[k] for k in ("classes_qualificacao", "qualificacoes_em_comum") if k in rel}
                if rel["tipo"] in _TOTAL_TIPOS:
                    mesmo_grupo.append({"cnpj": outro_cnpj, "tipo_relacao": rel["tipo"], **ev, **novos})
                else:
                    entry = {"cnpj": outro_cnpj, "tipo_relacao": rel["tipo"], **ev, **novos}
                    if "socios_em_comum" in rel:
                        entry["socios_em_comum"] = rel["socios_em_comum"]
                    if "nomes_em_comum" in rel:
                        entry["nomes_em_comum"] = rel["nomes_em_comum"]
                    if "total_socios" in rel:
                        entry["total_socios_da_controlada"] = rel["total_socios"]
                    for k in ("base", "fonte", "grupo_curado", "data_curadoria"):
                        if rel.get(k):
                            entry[k] = rel[k]
                    relacionadas_parcial.append(entry)
        # ligações que não são de participação nem curadas: gestão, titular, contato, domínio, site
        for (a, b, tipo), x in sorted(aceitas.items()):
            if raiz not in (a, b) or tipo in ("societaria", "curada"):
                continue
            outro_basico = b if a == raiz else a
            for outro_cnpj in sorted(full_de(outro_basico)):
                relacionadas_parcial.append({"cnpj": outro_cnpj, "tipo_relacao": tipo, "grau": x["grau"], "tipo_ligacao": tipo, "evidencias": x["evidencias"],
                                             **(x.get("detalhe") or {})})
        return mesmo_grupo, relacionadas_parcial

    by_cnpj: dict[str, dict] = {}
    raizes_saida = sorted(outorga | {m for m in grupo_id_by_basico})
    for cnpj_basico in raizes_saida:
        full_cnpjs = full_de(cnpj_basico)
        grupo_id = grupo_id_by_basico.get(cnpj_basico)
        socios_raw = by_cnpj_basico.get(cnpj_basico, [])
        socios_out = [{
            "tipo": {"1": "juridica", "2": "fisica", "3": "estrangeiro"}.get(
                s.get("identificador_socio", ""), "desconhecido"),
            "nome": s.get("nome_socio", ""),
            "documento": s.get("cnpj_cpf_socio", ""),
            "qualificacao": s.get("qualificacao_socio", ""),
        } for s in socios_raw]

        mesmo_grupo, relacionadas_parcial = _entry_do_grupo(cnpj_basico) if grupo_id else ([], [])
        info = grupos_comb[grupo_id]["membros"][cnpj_basico] if grupo_id else None

        holdings_out = [
            {"cnpj_basico": basico, **holdings_cache.get(basico, {})}
            for basico, basicos in external_holdings.items()
            if cnpj_basico in basicos
        ]
        # Nome de quem não tem outorga nem SICI (holding, titular de ASN): sem ele a página do grupo mostrava o CNPJ no lugar do nome.
        # Empresário individual fica sem: a razão social é o nome da pessoa (o coletor já não a guarda; aqui é a segunda trava).
        emp = empresas.get(cnpj_basico) or {}
        razao = (emp.get("razao") or "").strip() if emp.get("nat") != NATUREZA_EI else ""

        entry = {
            **({"grupo_inferivel": False, "motivo": sa.MOTIVO} if cnpj_basico in sa_basicos else {}),
            "grupo_id": grupo_id,
            **({"razao_social": razao} if razao else {}),
            "tamanho_grupo": len(grupo_por_id[grupo_id]["cnpj_basicos"]) if grupo_id else 1,
            "grau_no_grupo": info["grau"] if info else None,
            "tipos_ligacao": info["tipos"] if info else [],
            "sem_outorga": cnpj_basico not in outorga,
            **({"papel": papel_de(cnpj_basico)} if cnpj_basico not in outorga and papel_de(cnpj_basico) else {}),
            **_extincao_saida(cnpj_basico),
            "socios": socios_out,
            "mesmo_grupo": mesmo_grupo,
            "relacionadas_parcial": relacionadas_parcial,
            "holdings_externas": holdings_out,
            "endereco_sede": endereco_by_cnpj.get(next(iter(sorted(full_cnpjs)), ""), None),
            "receita_dump_reference": (socios_data or {}).get("dump_reference", ""),
        }
        for cnpj in full_cnpjs:
            by_cnpj[cnpj] = {
                "cnpj": cnpj,
                **entry,
                "endereco_sede": endereco_by_cnpj.get(cnpj) or entry["endereco_sede"],
            }

    # --- Efeito da regra ---
    tamanho_por_grupo = {g["grupo_id"]: g["tamanho"] for g in grupos}
    comp_antes: dict[str, list[str]] = {}
    for c in sorted(outorga):
        comp_antes.setdefault(uf_antes.find(c), []).append(c)
    grandes_antes = [m for m in comp_antes.values() if len(m) >= 2]
    comp_part: dict[str, list[str]] = {}
    for c in sorted(outorga):
        comp_part.setdefault(uf_part_antes.find(c), []).append(c)
    grupos_anteriores = [m for m in comp_part.values() if len(m) >= 2]
    antigo_de = {c: i for i, m in enumerate(grupos_anteriores) for c in m}

    def _intacto(m: list[str]) -> bool:
        """O grupo da regra D5 anterior continua o mesmo conjunto (mesmos membros, nenhum a mais)."""
        gids = {grupo_id_by_basico.get(c) for c in m}
        return len(gids) == 1 and None not in gids and tamanho_por_grupo[next(iter(gids))] == len(m)

    novos = fundidos = ampliados = iguais = 0
    for g in grupos:
        antigos = {antigo_de[m] for m in g["cnpj_basicos"] if m in antigo_de}
        if not antigos:
            novos += 1
        elif len(antigos) > 1:
            fundidos += 1
        elif g["tamanho"] > len(grupos_anteriores[next(iter(antigos))]):
            ampliados += 1
        else:
            iguais += 1
    em_grupo = set(grupo_id_by_basico)
    entraram = sorted(r for r in em_grupo if r in outorga and r not in antigo_de)
    contagem_arestas: dict[str, dict[str, int]] = {}
    for g in grupos_comb.values():
        for x in g["arestas"]:
            contagem_arestas.setdefault(x["tipo"], {}).setdefault(x["grau"], 0)
            contagem_arestas[x["tipo"]][x["grau"]] += 1

    output = {
        "snapshot_date": date_str,
        "generated_at": now_iso(),
        "receita_socios_generated_at": (socios_data or {}).get("generated_at", ""),
        "receita_dump_reference": (socios_data or {}).get("dump_reference", ""),
        "total_grupos": len(grupos),
        "total_cnpjs_em_grupo": sum(g["tamanho"] for g in grupos),
        "regra_qualificacao": regra_publicada(),
        "regra_agrupamento": {
            "decisoes": "M1, M2, M3 e M5 (mantenedor, 2026-12-01)",
            "texto": ("O grupo reúne empresas ligadas por participação societária, por gestão (a mesma pessoa na administração), por empresário individual, por vínculo curado "
                      "e por contato, domínio ou site em comum. Cada ligação traz o tipo, o grau (forte ou provável) e as evidências, sem nome de pessoa, CPF nem contato. "
                      "Ligação de grau indício fica fora do grupo. O grau de cada empresa é o da ligação mais fraca do melhor caminho até o núcleo forte do grupo."),
            "graus_no_grupo": [{"grau": g, "rotulo": ROTULO_GRAU[g]} for g in ("forte", "provavel")],
            "tipos_de_ligacao": dict(ROTULO_TIPO),
            "universo": "raízes das outorgas, titulares de ASN do Registro.br e holdings sócias cujo quadro foi lido",
            "parametros": {"limite_fusao_provavel": limite_fusao, "grau_max_profundidade_1": grau_max,
                           "titular": {"max_raizes_nome": int(cfg_titular.get("max_raizes_nome", 3)), "similaridade_min": float(cfg_titular.get("similaridade_min", 0.9))}},
            "versao_config": cfg.get("versao"),
        },
        "produtores": produtores,
        "fusoes_bloqueadas": [{"a": x["a"], "b": x["b"], "tipo": x["tipo"], "grau": x["grau"]} for x in res["fusoes_bloqueadas"]],
        "indicios": len(res["indicios"]),
        "efeito_da_regra": {
            "pares_ligados_so_por_cargo_sem_participacao": len(pares_antes - pares_part_antes),
            "grupos_pela_regra_anterior": len(grandes_antes),
            "cnpjs_basicos_em_grupo_pela_regra_anterior": sum(len(m) for m in grandes_antes),
            "grupos": len(grupos),
            "cnpjs_basicos_em_grupo": sum(g["tamanho"] for g in grupos),
            "grupos_desfeitos_ou_reduzidos": sum(1 for m in grandes_antes if not _intacto(m)),
            "sociedades_anonimas_sem_inferencia": len(sa_basicos & outorga),
            "natureza_juridica_disponivel": natureza_disponivel,
            "regra_anterior_participacao_so_outorgas": {
                "grupos": len(grupos_anteriores), "cnpjs_basicos_em_grupo": sum(len(m) for m in grupos_anteriores),
                "grupos_novos": novos, "grupos_fundidos": fundidos, "grupos_ampliados": ampliados, "grupos_iguais": iguais,
                "cnpjs_basicos_que_entraram_em_grupo": len(entraram),
                "membros_sem_outorga": sum(1 for r in em_grupo if r not in outorga),
            },
            "guarda_de_grau": {"grau_max": grau_max, "chaves_cortadas": chaves_cortadas, "holdings_de_uma_so_raiz_fora_do_grupo": holdings_podadas},
            "gestao_de_empresa_extinta": {"raizes_extintas_com_quadro": len(set(extintas) & set(quadro_todos)), "arestas_nao_criadas": gestao_de_extinta},
            "empresa_extinta_no_grupo": {
                "regra": "a empresa baixada ou nula fica no grupo se tem ASN no Registro.br ou declara acessos ao SICI depois da baixa, ou se o grupo tem pelo menos duas empresas ativas",
                "no_universo": len(set(extintas) & nos), "com_atividade": len(atividade_extinta),
                "em_grupo": sum(1 for m in grupo_id_by_basico if m in extintas),
                "retiradas_sem_atividade": len(extintas_fora),
            },
            "arestas_de_produtor_fora_do_universo": fora_do_universo,
            "arestas_no_grupo": {t: contagem_arestas[t] for t in sorted(contagem_arestas)},
            "arestas_holding_profundidade_1": sum(1 for g in grupos_comb.values() for x in g["arestas"] if any(e["tipo"] == "holding_profundidade_1" for e in x["evidencias"])),
            "fusoes_bloqueadas": len(res["fusoes_bloqueadas"]),
        },
        "regra_sociedade_anonima": sa.regra_publicada(),
        "grupos_curados": {"fonte": "config/curada_marcas_operadoras.yaml (grupos_curados)", "aplicados": curados_aplicados, "fora_da_base": curados_fora},
        "equivalencia_grupo_id": {f"grp_{m}": g["grupo_id"] for g in grupos for m in g["cnpj_basicos"] if f"grp_{m}" != g["grupo_id"]},
        "grupos": grupos,
        "by_cnpj": by_cnpj,
    }

    dst = normalized_path(base, date_str, "summary", "grupos_societarios.json.gz")
    write_json_gz(dst, sem_socios_pessoa_fisica(output))      # nome de sócio pessoa física não é gravado (só tipo e qualificação)
    log.info("grupos_societarios saved", path=str(dst),
             total_grupos=len(grupos), total_cnpjs=len(by_cnpj), novos=novos, fundidos=fundidos, chaves_cortadas=chaves_cortadas)
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="`socios_grupos` — cruzamento de quadro societário entre operadoras")
    parser.add_argument("--date", default=today_str())
    args = parser.parse_args(argv)

    log = configure_logging()
    base = data_dir()

    try:
        run(date_str=args.date, base=base, log=log)
    except FileNotFoundError as e:
        log.error("input not found", error=str(e))
        return 1
    except Exception:
        log.exception("unexpected error")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
