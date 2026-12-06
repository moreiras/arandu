# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — fornecedores e preços de telecom pelos resultados do PNCP (`pncp_servicos`) sobre o dataset sintético: só contratação com resultado de pessoa jurídica conta
como homologada, pessoa física e cancelado ficam fora, contagens distintas que fecham, sobreposição com o Compras.gov.br contada, cobertura dos dias lidos, fornecedores em
ordem alfabética com o mesmo formato de `contratos/ufs.json.gz` (sem valor e sem nome da fonte), o preço pelo mesmo extrator com funil e estatística só com n mínimo, sem a
descrição inteira do item, e o produto sem normalizado não gera nada."""
import gzip
import json

import pytest

from core import contratos_classes, precos_servicos
from core.common import configure_logging
from products.pncp_servicos import build as produto
from tests.synth.licitacoes import CPF_FICTICIO, FORA_DO_UNIVERSO
from tests.synth.world import T1


def _ler(p):
    return json.loads(gzip.open(p, "rt", encoding="utf-8").read())


def _chaves(x) -> set:
    if isinstance(x, dict):
        return set(x) | {k for v in x.values() for k in _chaves(v)}
    if isinstance(x, list):
        return {k for v in x for k in _chaves(v)}
    return set()


@pytest.fixture(scope="module")
def base(pipeline):
    return pipeline[0]


@pytest.fixture(scope="module")
def docs(base):
    d = base / "published" / T1 / "contratos"
    return {k: _ler(d / f"{k}.json.gz") for k in ("pncp_servicos", "pncp_ufs", "pncp_precos", "pncp_precos_observacoes")}


@pytest.fixture(scope="module")
def norm(base):
    return _ler(base / "normalized" / T1 / "summary" / "pncp_contratacoes.json.gz")


def test_homologada_e_so_a_com_resultado_de_pessoa_juridica(docs, norm):
    cob = docs["pncp_servicos"]["cobertura"]
    telecom = [r for r in norm["contratacoes"].values() if contratos_classes.eh_telecom(r["classe"])]
    com_pj = [r for r in telecom if any(not x["cancelado"] for it in r.get("itens") or [] for x in it.get("resultados") or [])]
    assert cob["contratacoes_telecom"] == len(telecom) and cob["com_itens_lidos"] == sum(1 for r in telecom if r.get("itens") is not None)
    assert cob["homologadas"] == len(com_pj) == 8                     # seis de link, banda larga e móvel; a sem resultado e a sem itens ficam fora
    assert cob["resultados_descartados"] == {"pessoa_fisica": 1, "sem_cnpj": 0}
    assert docs["pncp_servicos"]["nacional"]["telecom"]["contratacoes"] == 8 and docs["pncp_servicos"]["nacional"]["conectividade"]["contratacoes"] == 7


def test_contagens_por_dimensao_fecham_e_linhas_em_ordem_declarada(docs):
    s = docs["pncp_servicos"]
    tel = s["nacional"]["telecom"]["contratacoes"]
    for dim in ("por_classe", "por_uf", "por_regiao", "por_esfera", "por_modalidade", "por_ano"):
        assert sum(x["telecom"]["contratacoes"] for x in s[dim]) == tel, dim                     # toda homologada tem UF no sintético
    assert sum(x["contratacoes"] for x in s["linhas"]) == tel
    chaves = [(x["uf"], x["esfera"], x["modalidade_id"], -x["ano"], x["classe"], x["conectividade"]) for x in s["linhas"]]
    assert [c[0] for c in chaves] == sorted(c[0] for c in chaves)
    assert all(x["telecom"]["fornecedores"] >= x["telecom"]["grupos"] >= 1 and x["telecom"]["grupos_fortes"] >= x["telecom"]["grupos"] for x in s["por_uf"])
    assert not {k for k in _chaves(s) if k.startswith("valor") or k == "empresa"}                 # só contagens: sem valor e sem nome


def test_plataforma_de_origem_e_sobreposicao_contadas(docs):
    s, p = docs["pncp_servicos"], docs["pncp_precos"]
    plat = s["cobertura"]["por_plataforma"]
    assert plat["via_compras_gov"]["homologadas"] == 4 and plat["outras_plataformas"]["homologadas"] == 3 and plat["desconhecida"]["homologadas"] == 1
    n = s["nacional"]["telecom"]
    assert (n["via_compras_gov"], n["outras_plataformas"]) == (4, 3)
    assert p["observacoes_por_plataforma"] == {"via_compras_gov": 6, "outras_plataformas": 6, "desconhecida": 1}
    assert any("Compras.gov.br" in x for x in s["limites"])


def test_cobertura_dos_dias_lidos_e_do_historico(docs, norm):
    cob = docs["pncp_servicos"]["cobertura"]
    assert cob["dias_publicacao"]["6"]["de"] == "2025-06-01" and cob["dias_publicacao"]["6"]["intervalos"] == norm["dias_lidos"]["6"]
    assert cob["historico"] == {"ate": "2025-01-01", "dia_mais_antigo": norm["historico"], "completo": False}


def test_fornecedores_por_uf_em_ordem_alfabetica_sem_valor_e_sem_nome_da_fonte(docs, base):
    ufs = docs["pncp_ufs"]["ufs"]
    assert set(ufs) == {"SP", "RJ", "RS", "MG"}
    for uf, d in ufs.items():
        nomes = [(f["empresa"] is None, contratos_classes.normalizar(f["empresa"]), f["raiz"]) for f in d["fornecedores"]]
        assert nomes == sorted(nomes), uf
        assert all(len(f["cnpj"]) == 14 and f["raiz"] == f["cnpj"][:8] for f in d["fornecedores"])
    sp = {f["cnpj"]: f for f in ufs["SP"]["fornecedores"]}
    assert sp[FORA_DO_UNIVERSO]["empresa"] is None and sp[FORA_DO_UNIVERSO]["asns"] == []      # fora do que o projeto publica: sem nome
    assert all(f["empresa"] for c, f in sp.items() if c != FORA_DO_UNIVERSO)
    assert any(f["ptts"] for f in sp.values())
    texto = json.dumps(docs, ensure_ascii=False)
    assert "NAO PODE SER PUBLICADO" not in texto and CPF_FICTICIO not in texto and "TEXTO LIVRE SINTETICO DO ITEM" not in texto
    assert not {k for k in _chaves(ufs) if k.startswith("valor")}
    mesmo = _ler(base / "published" / T1 / "contratos" / "ufs.json.gz")
    um = next(f for u in mesmo["ufs"].values() for f in u["fornecedores"])
    assert set(sp[FORA_DO_UNIVERSO]) == set(um)                         # o mesmo formato de `contratos/ufs.json.gz`


def test_grupos_da_uf_com_somas_fortes(docs):
    mg = docs["pncp_ufs"]["ufs"]["MG"]
    assert [g["empresas"] for g in mg["grupos"]] == [2]
    g = mg["grupos"][0]
    assert g["fortes"]["empresas"] == 2 and g["fortes"]["contratacoes_telecom"] == g["contratacoes_telecom"] == 1


def test_preco_pelo_mesmo_extrator_com_funil_e_estatistica_so_com_n_minimo(docs):
    p = docs["pncp_precos"]
    f = p["funil"]
    assert f["lidos"] == 16 and f["utilizaveis"] == p["observacoes"] == 13
    assert p["descartes"] == {"codigo_sem_preco_por_mbps": 2, "nao_e_link": 1}           # pacote móvel (código da lista sem preço por Mbps), aparelho (material) e anti-DDoS
    fontes = {x["fonte_codigo"]: x for x in p["funil_por_codigo"]}
    assert fontes["material"]["lidos"] == 1 and fontes["material"]["utilizaveis"] == 0 and fontes["sem_catser"]["utilizaveis"] == 7
    com = [a for a in p["agregados"] if a["preco_mbps_mes"]]
    assert [(a["recorte"], a["territorio"]) for a in com] == [("brasil", "BR"), ("regiao", "Sudeste")]
    assert all(a["n"] == 12 and a["compras"] == 6 for a in com)
    assert all(a["preco_mbps_mes"] is None and a["sem_estatistica_por"] for a in p["agregados"] if a["recorte"] == "uf")
    assert p["metodo"]["avaliacao_universo"] and p["metodo"]["metodo_versao"] == precos_servicos.metodo_versao()
    assert "média" not in json.dumps(p["agregados"], ensure_ascii=False)


def test_observacoes_sem_descricao_inteira_ordenadas_por_data_e_com_plataforma(docs, norm):
    obs = docs["pncp_precos_observacoes"]["observacoes"]
    assert len(obs) == 13 and all(o["cnpj"] and o["via_compras_gov"] in (True, False, None) and o["numero_pncp"] == o["id_compra"] for o in obs)
    chaves = [o["data_compra"] for o in obs]
    assert chaves == sorted(chaves, reverse=True)
    descricoes = {it["descricao"] for r in norm["contratacoes"].values() for it in r.get("itens") or [] if len(it["descricao"] or "") > 160}
    texto = json.dumps(obs, ensure_ascii=False)
    assert all(d not in texto for d in descricoes) and all(len(o["trecho_capacidade"] or "") <= 160 for o in obs)
    um = next(o for o in obs if o["fonte_codigo"] == "catser_da_lista")
    assert um["codigo_catser"] == 26484 and um["modalidade"]["natureza"] == "declarada" and um["forma"] == "compra_firme"
    bl = next(o for o in obs if o["classe"] == "banda_larga")
    assert bl["forma"] == "registro_de_preco" and bl["via_compras_gov"] is None


def test_sem_normalizado_nao_gera_nada(tmp_path):
    assert produto.publicar_pncp_servicos(tmp_path, T1, configure_logging()) == {}
    assert not (tmp_path / "published").exists()
