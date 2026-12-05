# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — grupos com sessão própria nos PTTs, por distância: a unidade (grupo × raiz de CNPJ, nível forte × grupo), a mediana ponderada e o cálculo de
situação, faixa, distância e lista em cenários de dois PTTs feitos à mão."""
import math
from collections import Counter

import numpy as np
import pytest

from products.adesao_ptt.build import SITUACOES, _mediana, calcular, unidades

R = 6371.0088                                                    # raio usado em `products.influencia_ptt.build`
GRAU_KM = lambda graus: graus * math.pi / 180 * R                # distância ao longo do equador

# no equador; centroides são (lon, lat) e PIX são (lat, lon, origem). p1 está em lon 0 e p2 em lon 3
CENTROIDES = {"M1": (0.0, 0.0), "M2": (1.0, 0.0), "M3": (5.0, 0.0), "M4": (10.0, 0.0)}
PIX = {"p1": [(0.0, 0.0, "coordenada")], "p2": [(0.0, 3.0, "coordenada")]}
PAR = {"parcela_minima_municipio": 0.01, "faixas_km": [100, 400], "perfil_km": [0, 200, 1000], "lista_max": 10}


def _u(asns, mun, cnpjs=None, provavel=False):
    return {"asns": set(asns), "mun": Counter(mun), "cnpjs": Counter(cnpjs or {"c": sum(mun.values())}), "provavel": provavel}


# A, F: sessão em p1; E: sessão em p2; B: prefixo chega a p1 por terceiros; C e G: sem sessão em lugar nenhum; D: sem ASN
UN = {
    "A": _u({10}, {"M1": 100}),
    "B": _u({40}, {"M2": 50}),
    "C": _u({99}, {"M3": 10}),
    "D": _u(set(), {"M1": 5}),
    "E": _u({30}, {"M1": 1000, "M4": 5, "M2": 5}, {"c1": 1000, "c2": 10}, provavel=True),
    "F": _u({20}, {"M3": 1000, "M1": 5}),                       # M1 tem 5 de 1005 acessos: abaixo da parcela mínima (1%)
    "G": _u({77}, {"M1": 2000}),
}
DIRETOS = {"p1": {10, 20}, "p2": {30}}
ORIGEM = {"p1": {40}, "p2": set()}


@pytest.fixture(scope="module")
def r():
    return calcular(UN, DIRETOS, ORIGEM, CENTROIDES, PIX, PAR)


# --- unidade ---------------------------------------------------------------------------------------------------------------------------

def _pares_de_grupo():
    pares = [("M1", "11111111000191", 100), ("M2", "22222222000101", 50), ("M3", "33333333000101", 7), ("M1", "11111111000272", 20)]
    vinc = {"11111111000191": {"grupo": {1, 2, 3}, "forte": {1}}, "11111111000272": {"grupo": {1, 2, 3}, "forte": {1, 4}},
            "22222222000101": {"grupo": {1, 2, 3}, "forte": {2}}, "33333333000101": {"grupo": {9}, "forte": {9}}}
    grupos = {"grupos": [{"grupo_id": "grp_x", "membros": [{"cnpj_basico": "11111111", "grau": "forte"}, {"cnpj_basico": "22222222", "grau": "provavel"}]}]}
    return pares, vinc, grupos


def test_unidades_no_nivel_grupo_juntam_membros_fortes_e_provaveis_e_marcam_o_provavel():
    pares, vinc, grupos = _pares_de_grupo()
    u = unidades(pares, vinc, grupos, "grupo")
    assert set(u) == {"grp_x", "33333333"}                              # quem não tem grupo é a própria raiz
    g = u["grp_x"]
    assert g["asns"] == {1, 2, 3} and g["mun"] == {"M1": 120, "M2": 50} and g["cnpjs"] == {"11111111000191": 100, "22222222000101": 50, "11111111000272": 20}
    assert g["provavel"] is True and u["33333333"]["provavel"] is False
    assert sum(sum(x["mun"].values()) for x in u.values()) == 177     # nenhum acesso se perde


def test_unidades_no_nivel_forte_deixam_o_membro_provavel_fora_do_grupo():
    pares, vinc, grupos = _pares_de_grupo()
    u = unidades(pares, vinc, grupos, "forte")
    assert set(u) == {"grp_x", "22222222", "33333333"}
    assert u["grp_x"]["asns"] == {1, 4} and u["grp_x"]["mun"] == {"M1": 120} and u["grp_x"]["provavel"] is False
    assert u["22222222"]["asns"] == {2} and u["22222222"]["provavel"] is False   # provável fica fora do grupo forte, e a raiz não é "provável"
    assert sum(sum(x["mun"].values()) for x in u.values()) == 177


def test_unidades_sem_documento_de_grupos_sao_a_raiz_do_cnpj():
    pares, vinc, _ = _pares_de_grupo()
    u = unidades(pares, vinc, None, "grupo")
    assert set(u) == {"11111111", "22222222", "33333333"} and u["11111111"]["mun"] == {"M1": 120}


# --- mediana ponderada ----------------------------------------------------------------------------------------------------------------

def test_mediana_pondera_pelos_acessos_e_vale_por_coluna():
    v = np.array([[1.0, 10.0], [5.0, 20.0], [9.0, 30.0]])
    assert list(_mediana(v, np.array([1.0, 1.0, 1.0]))) == [5.0, 20.0]
    assert list(_mediana(v, np.array([1.0, 1.0, 10.0]))) == [9.0, 30.0]       # o peso do último passa da metade
    assert list(_mediana(v, np.array([10.0, 1.0, 1.0]))) == [1.0, 10.0]


def test_mediana_ordena_os_valores_e_toma_o_inferior_no_empate():
    assert list(_mediana(np.array([[9.0], [1.0], [5.0]]), np.array([10.0, 1.0, 1.0]))) == [9.0]
    assert list(_mediana(np.array([[2.0], [1.0]]), np.array([1.0, 1.0]))) == [1.0]            # metade exata do peso: fica o menor
    assert list(_mediana(np.array([[7.0]]), np.array([3.0]))) == [7.0]


# --- calcular --------------------------------------------------------------------------------------------------------------------------

def test_situacoes_de_cada_grupo_em_cada_ptt(r):
    assert r["codes"] == ["p1", "p2"]
    p1 = {g["asns"][0]: g["situacao"] for g in r["listas"]["p1"]["grupos"]}
    p2 = {g["asns"][0]: g["situacao"] for g in r["listas"]["p2"]["grupos"]}
    assert p1 == {40: "por_terceiros", 99: "em_nenhum_ptt", 30: "sessao_em_outro_ptt", 77: "em_nenhum_ptt"}
    assert p2 == {10: "sessao_em_outro_ptt", 40: "em_nenhum_ptt", 99: "em_nenhum_ptt", 20: "sessao_em_outro_ptt", 77: "em_nenhum_ptt"}
    assert not {10, 20} & set(p1) and 30 not in p2                       # quem tem sessão no PTT não entra na lista dele


def test_faixas_somam_os_grupos_e_as_situacoes_batem(r):
    for c in r["codes"]:
        for f in r["ptts"][c]["faixas"]:
            assert sum(f[s] for s in SITUACOES) == f["grupos"] + f["sem_asn"]
            assert sum(f[s] for s in SITUACOES if s != "sem_asn") == f["grupos"]
        assert sum(f["grupos"] for f in r["ptts"][c]["faixas"]) == r["totais"]["grupos"]
        assert sum(f["sem_asn"] for f in r["ptts"][c]["faixas"]) == r["totais"]["grupos_sem_asn"] == 1
    f1 = r["ptts"]["p1"]["faixas"]
    assert [(f["de_km"], f["ate_km"]) for f in f1] == [(0, 100), (100, 400), (400, None)]
    assert [(f["grupos"], f["com_sessao"], f["por_terceiros"], f["sessao_em_outro_ptt"], f["em_nenhum_ptt"], f["sem_asn"]) for f in f1] == \
        [(3, 1, 0, 1, 1, 1), (1, 0, 1, 0, 0, 0), (2, 1, 0, 0, 1, 0)]
    f2 = r["ptts"]["p2"]["faixas"]
    assert [(f["grupos"], f["com_sessao"], f["sessao_em_outro_ptt"], f["em_nenhum_ptt"], f["sem_asn"]) for f in f2] == [(0, 0, 0, 0, 0), (6, 1, 2, 3, 1), (0, 0, 0, 0, 0)]


def test_totais(r):
    t = r["totais"]
    assert t == {"grupos": 6, "acessos": 4175, "grupos_sem_asn": 1, "acessos_sem_asn": 5, "grupos_com_sessao_em_algum_ptt": 3, "acessos_sem_centroide": 0}


def test_distancia_mais_proxima_respeita_a_parcela_minima_do_municipio(r):
    """F tem 5 de 1005 acessos em M1 (sobre p1): abaixo de 1%, não define a distância; vale M3, a 5 graus."""
    p1 = {g["asns"][0]: g for g in r["listas"]["p1"]["grupos"]}
    p2 = {g["asns"][0]: g for g in r["listas"]["p2"]["grupos"]}
    assert p2[20]["km_mais_proximo"] == round(GRAU_KM(2))               # M3 a 2 graus de p2; M1 (3 graus) nem entra
    assert p1[30]["km_mais_proximo"] == 0                                # E: M1 com 1000 de 1010 acessos, sobre p1
    assert p2[77]["km_mais_proximo"] == round(GRAU_KM(3))                # G: todos os acessos em M1, a 3 graus de p2
    # F entra nos percentis de p1 pela distância de M3 (5 graus), não pela de M1 (0)
    assert r["ptts"]["p1"]["distancia"]["mais_proximo"]["p50_km"] == round(GRAU_KM(5) / 2)       # entre A (0) e F (5 graus)
    assert r["ptts"]["p1"]["distancia"]["mais_proximo"]["p90_km"] == round(GRAU_KM(5) * 0.9)


def test_distancia_pela_mediana_dos_acessos(r):
    p1 = {g["asns"][0]: g for g in r["listas"]["p1"]["grupos"]}
    assert p1[30]["km_mediana"] == 0 and p1[30]["km_mais_proximo"] == 0     # E: a maior parte dos acessos está em M1
    um = calcular({"X": _u({10}, {"M1": 1, "M3": 10})}, {"p1": {10}}, {}, CENTROIDES, PIX, {**PAR, "parcela_minima_municipio": 0})
    assert um["ptts"]["p1"]["distancia"]["mais_proximo"]["p50_km"] == 0                  # com parcela mínima 0, M1 conta
    assert um["ptts"]["p1"]["distancia"]["mediana"]["p50_km"] == round(GRAU_KM(5))       # a mediana dos acessos está em M3


def test_percentis_e_perfil_so_dos_grupos_com_sessao(r):
    p1 = r["ptts"]["p1"]
    assert p1["sessoes"] == {"asns": 2, "asns_de_grupos_com_acessos": 2, "asns_sem_acessos_declarados": 0, "grupos": 2}
    assert p1["perfil"]["km"] == [0, 200, 1000]
    assert p1["perfil"]["mais_proximo"] == [0.5, 0.5, 1.0]            # A a 0 km, F a 556 km
    assert p1["perfil"]["mediana"] == [0.5, 0.5, 1.0]
    d = p1["distancia"]["mais_proximo"]
    assert d["p50_km"] <= d["p80_km"] <= d["p90_km"]
    assert r["ptts"]["p2"]["sessoes"]["grupos"] == 1 and r["ptts"]["p2"]["perfil"]["mais_proximo"] == [0.0, 0.0, 1.0]   # E a 334 km


def test_asns_com_sessao_sem_acessos_declarados_sao_contados_a_parte():
    r = calcular(UN, {"p1": {10, 20, 555, 556}, "p2": {30}}, ORIGEM, CENTROIDES, PIX, PAR)
    s = r["ptts"]["p1"]["sessoes"]
    assert s == {"asns": 4, "asns_de_grupos_com_acessos": 2, "asns_sem_acessos_declarados": 2, "grupos": 2}


def test_lista_ordenada_por_distancia_e_depois_por_acessos(r):
    p1 = r["listas"]["p1"]
    assert p1["total"] == 4
    assert [(g["asns"][0], g["km_mais_proximo"], g["acessos"]) for g in p1["grupos"]] == \
        [(77, 0, 2000), (30, 0, 1010), (40, round(GRAU_KM(1)), 50), (99, round(GRAU_KM(5)), 10)]       # empate em 0 km: mais acessos primeiro
    p2 = r["listas"]["p2"]
    assert [g["asns"][0] for g in p2["grupos"]] == [20, 40, 99, 77, 10]                            # 2 graus (F, B, C por acessos) e depois 3 graus (G, A)
    e = next(g for g in p1["grupos"] if g["asns"] == [30])
    assert e["cnpj"] == "c1" and e["empresas"] == 2 and e["vinculo_provavel"] is True              # o CNPJ de maior acesso representa o grupo


def test_lista_max_corta_a_lista_mas_o_total_continua(r):
    c = calcular(UN, DIRETOS, ORIGEM, CENTROIDES, PIX, {**PAR, "lista_max": 2})
    assert c["listas"]["p1"]["total"] == 4 and [g["asns"][0] for g in c["listas"]["p1"]["grupos"]] == [77, 30]


def test_asns_da_linha_sao_limitados_a_vinte():
    c = calcular({"X": _u(range(100, 150), {"M3": 10})}, {"p1": {1}}, {}, CENTROIDES, PIX, PAR)
    assert c["listas"]["p1"]["grupos"][0]["asns"] == list(range(100, 120))


def test_versao_forte_tem_mais_unidades_e_menos_sessao_que_a_do_grupo():
    pares, vinc, grupos = _pares_de_grupo()
    diretos = {"p1": {1, 2}}
    ug, uf = unidades(pares, vinc, grupos, "grupo"), unidades(pares, vinc, grupos, "forte")
    rg = calcular(ug, diretos, {}, CENTROIDES, {"p1": PIX["p1"]}, PAR)
    rf = calcular(uf, diretos, {}, CENTROIDES, {"p1": PIX["p1"]}, PAR)
    assert rg["totais"]["grupos"] == 2 and rf["totais"]["grupos"] == 3
    assert rg["totais"]["acessos"] == rf["totais"]["acessos"] == 177
    assert rg["ptts"]["p1"]["sessoes"]["grupos"] == 1 and rf["ptts"]["p1"]["sessoes"]["grupos"] == 2    # o ASN 2 era do membro provável
    assert rf["ptts"]["p1"]["sessoes"]["asns"] == rg["ptts"]["p1"]["sessoes"]["asns"] == 2


def test_municipio_sem_centroide_fica_fora_e_e_contado():
    un = {"X": _u({10}, {"M1": 30, "ZZ": 70}), "Y": _u({11}, {"ZZ": 5})}
    c = calcular(un, {"p1": {10}}, {}, CENTROIDES, PIX, PAR)
    assert c["totais"]["acessos_sem_centroide"] == 75 and c["totais"]["grupos"] == 1 and c["totais"]["acessos"] == 30      # Y some: nada a medir


def test_ptt_sem_sessoes_lidas_ou_sem_pix_nao_entra():
    c = calcular(UN, {"p1": {10}}, ORIGEM, CENTROIDES, {"p1": PIX["p1"], "p2": PIX["p2"], "p3": [(0.0, 0.0, "coordenada")]}, PAR)
    assert c["codes"] == ["p1"]
