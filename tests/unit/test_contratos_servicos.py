# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — contratos de telecom por classe de serviço, UF, região e esfera: contagens por recorte, contratação única com itens de duas empresas, grupo econômico e a versão
forte, parcela da maior contratação, ordem alfabética dos fornecedores, cruzamentos (ASN, PTT, acessos) e normalizado em formato antigo, em cenário feito à mão."""
import pytest

from products.contratos_servicos.build import Grupos, calcular, contratacoes_unicas

PAR = {"asns_grupo_max": 2, "esferas": ["federal", "estadual", "municipal", "distrital"]}
A, B, C, D, E, F = "11111111", "22222222", "33333333", "44444444", "55555555", "66666666"


def _item(raiz, n, compra, uf, org, valor, sit="Informado", data="2026-01-10"):
    return {"id": f"{raiz}{n}", "compra": compra, "un": "1", "uf": uf, "org": org, "valor": valor, "sit": sit, "data": data}


def _det(orgao, org, esfera, uf, objeto):
    return {"orgao": orgao, "org": org, "esfera": esfera, "uf": uf, "objeto": objeto}


LINK, FONE, BANDA, PCS = ("Contratação de link dedicado de acesso à Internet", "Serviço de telefonia fixa comutada", "Serviço de banda larga fixa", "Aquisição de computadores e notebooks")
DOC = {
    "faixas": {A: "A", B: "A", C: "A", D: "A", E: "A", F: "A", "77777777": "B"},
    "compras": {
        "k1": _det("Federal 1", "o1", "federal", "SP", LINK + " com BGP e sistema autônomo"),
        "k2": _det("Estadual 1", "o2", "estadual", "SP", FONE),
        "k3": _det("Prefeitura 1", "o3", "municipal", "SP", BANDA),
        "k4": _det("Prefeitura 2", "o4", "municipal", "RJ", BANDA),
        "k5": _det("Federal 1", "o1", "federal", "SP", PCS),
        "k8": _det("Federal 2", "o5", "federal", "RJ", LINK + "…"),
    },
    "uasg": {},
    "fornecedores": {
        A: {"cnpj": A + "000191", "itens": [_item(A, 1, "k1", "SP", "o1", 1000.0), _item(A, 2, "k2", "SP", "o2", 200.0), _item(A, 3, "k7", "SP", "o2", 9999.0, sit="Cancelado")]},
        B: {"cnpj": B + "000191", "itens": [_item(B, 1, "k1", "SP", "o1", 3000.0, data="2026-03-01")]},
        C: {"cnpj": C + "000191", "itens": [_item(C, 1, "k3", "SP", "o3", 100.0), _item(C, 2, "k4", "RJ", "o4", 50.0, data="2026-05-05"), _item(C, 3, "k5", "SP", "o1", 99.0),
                                            _item(C, 4, "k6", "MG", "o6", 77.0)]},
        D: {"cnpj": D + "000191", "itens": [_item(D, 1, "k8", "RJ", "o5", 400.0)]},
        F: {"cnpj": F + "000191", "itens": [_item(F, 1, "k2", "SP", "o2", 10.0)]},
        "77777777": {"cnpj": "77777777000191", "itens": []},
    },
}
# A é forte e B é provável no grupo g1; D é forte no g2, que tem um membro (E) que não vendeu; C e F não têm grupo
GRUPOS = {"grupos": [{"grupo_id": "g1", "membros": [{"cnpj_basico": A, "grau": "forte"}, {"cnpj_basico": B, "grau": "provavel"}]},
                     {"grupo_id": "g2", "membros": [{"cnpj_basico": D, "grau": "forte"}, {"cnpj_basico": E, "grau": "forte"}]}]}
NOMES = {A: "Zeta Telecom", B: "Alfa Net", C: "alfa Conecta", D: "Édson Fibra"}               # F não tem nome
ASNS = {A: {10, 11, 12}, B: {20}, C: {30}, D: {40}, E: {50}}
DIRETOS = {"sp": {11, 30}, "rj": {20, 12}}
ACESSOS = {A: {"SP": 500, "RJ": 80}, C: {"SP": 40}}


@pytest.fixture(scope="module")
def res():
    return calcular(DOC, NOMES, GRUPOS, ASNS, DIRETOS, ACESSOS, PAR)


def test_contratacao_vale_uma_vez_com_itens_de_duas_empresas_e_sem_item_cancelado():
    por = contratacoes_unicas(DOC)
    assert set(por) == {"k1", "k2", "k3", "k4", "k5", "k6", "k8"}                  # k7 só tinha item cancelado
    assert por["k1"]["itens"] == 2 and por["k1"]["valor"] == 4000.0 and set(por["k1"]["raizes"]) == {A, B}
    assert por["k2"]["valor"] == 210.0 and por["k2"]["data"] == "2026-01-10"
    assert por["k6"]["classe"] == "nao_classificada" and por["k6"]["uf"] == "MG"


def test_nacional_por_recorte(res):
    n = res[0]["nacional"]
    assert n["telecom"] == {"contratacoes": 5, "itens": 7, "orgaos": 5, "fornecedores": 5, "grupos": 4, "grupos_fortes": 5, "valor": 4760.0, "valor_mediano_por_contratacao": 210.0}
    assert (n["conectividade"]["contratacoes"], n["conectividade"]["orgaos"], n["conectividade"]["valor"]) == (4, 4, 4550.0)
    assert (n["fora_telecom"]["contratacoes"], n["fora_telecom"]["valor"]) == (1, 99.0)
    assert (n["nao_classificada"]["contratacoes"], n["nao_classificada"]["valor"]) == (1, 77.0)
    # k1 tem A (g1 forte) e B (g1 provável): uma unidade no grupo, duas se só o vínculo forte vale (A no g1 e B sozinha)
    assert n["conectividade"]["grupos"] == 3 and n["conectividade"]["grupos_fortes"] == 4
    assert n["telecom"]["fornecedores"] == len({A, B, C, D, F})


def test_por_classe_e_marcadores(res):
    s = res[0]
    cl = {x["classe"]: x for x in s["por_classe"]}
    assert set(cl) == {"internet_dedicada", "telefonia_fixa", "banda_larga", "fora_telecom", "nao_classificada"} and [x["classe"] for x in s["por_classe"]] == sorted(cl)
    assert cl["internet_dedicada"]["contratacoes"] == 2 and cl["internet_dedicada"]["fornecedores"] == 3 and cl["internet_dedicada"]["valor"] == 4400.0
    assert cl["internet_dedicada"]["valor_mediano_por_contratacao"] == 2200.0
    assert s["marcadores"] == {"bgp_as": {"contratacoes": 1}, "anti_ddos": {"contratacoes": 0}}


def test_regiao_uf_e_parcela_da_maior_contratacao(res):
    s = res[0]
    uf = {x["uf"]: x for x in s["por_uf"]}
    assert set(uf) == {"SP", "RJ", "MG"} and uf["MG"]["contratacoes_telecom"] == 0 and uf["MG"]["maior_contratacao_parcela_do_valor"] is None   # MG só tem contratação sem objeto lido
    sp = uf["SP"]
    assert sp["regiao"] == "Sudeste" and sp["contratacoes_telecom"] == 3 and sp["contratacoes_conectividade"] == 2 and sp["orgaos_conectividade"] == 2
    assert sp["fornecedores_conectividade"] == 3 and sp["grupos_conectividade"] == 2 and sp["grupos_conectividade_fortes"] == 3
    assert sp["valor_conectividade"] == 4100.0 and sp["maior_contratacao_parcela_do_valor"] == round(4000 / 4100, 4)
    assert uf["RJ"]["maior_contratacao_parcela_do_valor"] == round(400 / 450, 4)
    assert [x["regiao"] for x in s["por_regiao"]] == ["Sudeste"] and s["por_regiao"][0]["contratacoes_conectividade"] == 4
    assert s["por_regiao"][0]["valor_conectividade"] == 4550.0


def test_linhas_ordenadas_por_uf_esfera_e_classe(res):
    linhas = res[0]["linhas"]
    chaves = [(x["uf"], ["federal", "estadual", "municipal"].index(x["esfera"]) if x["esfera"] != "nao_detalhada" else 9, x["classe"]) for x in linhas]
    assert chaves == sorted(chaves)
    assert sum(x["contratacoes"] for x in linhas) == 7
    k1 = next(x for x in linhas if (x["uf"], x["esfera"], x["classe"]) == ("SP", "federal", "internet_dedicada"))
    assert (k1["contratacoes"], k1["itens"], k1["orgaos"], k1["fornecedores"], k1["valor"], k1["regiao"]) == (1, 2, 1, 2, 4000.0, "Sudeste")
    assert any(x["esfera"] == "nao_detalhada" and x["uf"] == "MG" for x in linhas)


def test_fornecedores_da_uf_em_ordem_alfabetica_e_sem_nome_por_ultimo(res):
    sp = res[1]["SP"]["fornecedores"]
    assert [x["raiz"] for x in sp] == [C, B, A, F]                                 # alfa Conecta, Alfa Net, Zeta Telecom, sem nome (a ordem ignora caixa e acento)
    assert [x["empresa"] for x in sp] == ["alfa Conecta", "Alfa Net", "Zeta Telecom", None]
    assert all("valor" not in x and "valor_homologado" not in x for x in sp)
    rj = res[1]["RJ"]["fornecedores"]
    assert [x["raiz"] for x in rj] == [C, D]                                       # "Édson" ordena como "Edson", depois de "alfa"


def test_fornecedor_traz_asn_ptt_acessos_e_o_que_vendeu(res):
    a = next(x for x in res[1]["SP"]["fornecedores"] if x["raiz"] == A)
    assert a["cnpj"] == A + "000191" and a["grupo_id"] == "g1" and a["vinculo_provavel"] is False and a["asns"] == [10, 11, 12] and a["ptts"] == ["rj", "sp"]
    assert a["acessos_uf"] == 500 and a["contratacoes_telecom"] == 2 and a["contratacoes_conectividade"] == 1 and a["orgaos"] == 2
    assert a["esferas"] == ["federal", "estadual"] and a["classes"] == ["internet_dedicada", "telefonia_fixa"] and a["marcadores"] == ["bgp_as"] and a["ultimo_resultado"] == "2026-01-10"
    b = next(x for x in res[1]["SP"]["fornecedores"] if x["raiz"] == B)
    assert b["vinculo_provavel"] is True and b["ptts"] == ["rj"] and b["acessos_uf"] is None and b["ultimo_resultado"] == "2026-03-01"
    f = next(x for x in res[1]["SP"]["fornecedores"] if x["raiz"] == F)
    assert f["grupo_id"] is None and f["asns"] == [] and f["ptts"] == [] and f["acessos_uf"] is None
    c_rj = next(x for x in res[1]["RJ"]["fornecedores"] if x["raiz"] == C)
    assert c_rj["acessos_uf"] is None and c_rj["contratacoes_telecom"] == 1 and c_rj["ptts"] == ["sp"]     # SICI de C só em SP


def test_fornecedor_so_entra_na_uf_se_vendeu_telecom_la(res):
    assert {x["raiz"] for x in res[1]["MG"]["fornecedores"]} == set()               # C vendeu em MG, mas a classe é `nao_classificada`
    assert {x["raiz"] for x in res[1]["SP"]["fornecedores"]} == {A, B, C, F}        # C em SP tem banda larga; a compra de computadores não conta


def test_grupos_da_uf_e_o_que_vale_so_com_vinculo_forte(res):
    sp, rj = res[1]["SP"]["grupos"], res[1]["RJ"]["grupos"]
    assert [g["grupo_id"] for g in sp] == ["g1"]                                   # g2 não vendeu em SP
    g1 = sp[0]
    assert g1["empresas"] == 2 and g1["vinculo_provavel"] is True and g1["asns"] == [10, 11] and g1["asns_total"] == 4 and g1["ptts"] == ["rj", "sp"]
    assert (g1["contratacoes_telecom"], g1["contratacoes_conectividade"], g1["orgaos"]) == (2, 1, 2)        # k1 conta uma vez, mesmo com A e B
    assert g1["fortes"] == {"empresas": 1, "contratacoes_telecom": 2, "contratacoes_conectividade": 1, "orgaos": 2}
    assert [g["grupo_id"] for g in rj] == ["g2"]                                   # um só fornecedor na UF, mas o grupo tem dois membros
    g2 = rj[0]
    assert g2["empresas"] == 1 and g2["vinculo_provavel"] is False and g2["asns"] == [40, 50] and g2["fortes"]["empresas"] == 1
    assert "valor" not in g1 and "evidencias" not in g1


def test_resumo_da_uf(res):
    r = res[1]["SP"]["resumo"]
    assert (r["contratacoes_telecom"], r["contratacoes_conectividade"], r["grupos_conectividade"], r["grupos_conectividade_fortes"]) == (3, 2, 2, 3)
    assert [e["esfera"] for e in r["por_esfera"]] == ["federal", "estadual", "municipal"]
    assert {c["classe"]: c["contratacoes"] for c in r["por_classe"]} == {"internet_dedicada": 1, "telefonia_fixa": 1, "banda_larga": 1}


def test_cobertura(res):
    c = res[2]
    assert (c["contratacoes"], c["contratacoes_com_uf"], c["contratacoes_sem_uf"], c["contratacoes_nao_classificadas"]) == (7, 7, 0, 1)
    assert c["raizes_no_universo"] == 7 and c["raizes_com_leitura"] == 6 and c["raizes_com_contratacao"] == 5 and c["contratacoes_com_esfera"] == 6


def test_formato_antigo_do_normalizado_sem_v_e_objeto_truncado():
    antigo = {"fornecedores": DOC["fornecedores"], "compras": {k: v for k, v in DOC["compras"].items()}, "uasg": {}}      # sem `faixas`, sem `v`
    servicos, ufs, cob = calcular(antigo, {}, None, {}, {}, {})
    assert servicos["nacional"]["telecom"]["contratacoes"] == 5 and cob["raizes_no_universo"] == 0
    assert ufs["RJ"]["fornecedores"][0]["empresa"] is None and ufs["SP"]["grupos"] == [] and ufs["SP"]["fornecedores"][0]["grupo_id"] is None
    assert servicos["nacional"]["telecom"]["grupos"] == servicos["nacional"]["telecom"]["fornecedores"]       # sem grupos, cada raiz é a sua unidade


def test_unidade_forte_e_provavel():
    g = Grupos(GRUPOS)
    assert (g.unidade(B), g.unidade_forte(B), g.provavel(B)) == ("g1", B, True)
    assert (g.unidade(A), g.unidade_forte(A), g.provavel(A)) == ("g1", "g1", False)
    assert (g.unidade(C), g.unidade_forte(C), g.provavel(C)) == (C, C, False)
