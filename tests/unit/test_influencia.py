# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — influência estimada dos PTTs: vínculo por níveis, espaço por célula, bloqueios e a repartição em cenários de dois PTTs feitos à mão."""
import numpy as np
import pytest

from products.influencia_ptt.build import bloqueios_do_asn, calcular, celulas_do_asn, montar_matrizes, repartir, vinculos

# na linha do equador (1° de longitude ≈ 111,2 km): PIX de p1 em 0° e de p2 em 3°; centroides são (lon, lat)
PIX = {"p1": [(0.0, 0.0, "coordenada")], "p2": [(0.0, 3.0, "coordenada")]}
PTTS = {"p1": {"ixbr_members_count": 10}, "p2": {"ixbr_members_count": 10}}
CNPJ = "11111111000191"


def _par(**k):
    p = {"tau": 0.25, "lambda_km": 200, "omega": 0.0, "alpha": 1.0, "r0_km": 100, "pesos_por_nome": {}, "peso_cdn_padrao": 1,
         "perfil_km": [0, 100, 400], "ptts_por_municipio": 6}
    p.update(k)
    return p


def _doc_prefixos(estados: dict[str, dict[str, str]]) -> dict:
    """{ptt: {prefixo: estado}} no formato de `prefixos_ptt/asns/{asn}.json.gz`."""
    return {"ptts": [{"ixp": ptt, "prefixos": [{"p": p, "f": "v6" if ":" in p else "v4", "e": e} for p, e in pref.items()]} for ptt, pref in estados.items()]}


def _celulas(por_asn: dict[int, dict[str, dict[str, str]]]):
    cel, tot = {}, {}
    for a, est in por_asn.items():
        cel[a], tot[a] = celulas_do_asn(_doc_prefixos(est), lambda px: None)
    return cel, tot


def _calc(por_asn, asns_de, lon_municipio=0.0, acessos=1000, cdns=(), bloqueios=None, **par):
    cel, tot = _celulas(por_asn)
    return calcular([("M", CNPJ, acessos)], asns_de, cel, tot, bloqueios or {}, {"M": (lon_municipio, 0.0)}, PIX, PTTS, list(cdns), _par(**par))


# --- vínculo ---------------------------------------------------------------------------------------------------------------------------

def test_vinculos_por_nivel_cada_um_contem_o_anterior_e_provavel_so_no_grupo():
    cnpj_de = {1: "11111111000191", 2: "11111111000272", 3: "22222222000101", 4: "33333333000101", 5: "44444444000101"}
    grupos = {"grupos": [{"grupo_id": "grp_x", "membros": [{"cnpj_basico": "11111111", "grau": "forte"}, {"cnpj_basico": "22222222", "grau": "forte"},
                                                          {"cnpj_basico": "33333333", "grau": "provavel"}]}]}
    v = vinculos({"11111111000191", "33333333000101", "44444444000101"}, cnpj_de, grupos)
    a = v["11111111000191"]
    assert a["cnpj"] == {1} and a["raiz"] == {1, 2} and a["forte"] == {1, 2, 3} and a["grupo"] == {1, 2, 3, 4}
    assert a["cnpj"] <= a["raiz"] <= a["forte"] <= a["grupo"]
    p = v["33333333000101"]                                                  # o próprio CNPJ é membro provável: forte fica na raiz
    assert p["forte"] == {4} and p["grupo"] == {1, 2, 3, 4}
    assert v["44444444000101"] == {"cnpj": {5}, "raiz": {5}, "forte": {5}, "grupo": {5}}      # fora de grupo


# --- espaço por célula -----------------------------------------------------------------------------------------------------------------

def test_celulas_o_mais_especifico_desconta_do_mais_geral():
    doc = _doc_prefixos({"p1": {"198.18.0.0/22": "direto", "198.18.0.0/23": "so_terceiros", "198.18.0.0/24": "ausente"},
                         "p2": {"198.18.0.0/22": "coberto_por_agregado", "2001:db8::/48": "direto_e_terceiros"}})
    cel, tot = celulas_do_asn(doc, lambda px: None)
    assert tot == {"v4": 4.0, "v6": 1.0}                                     # /22 = 4 /24, sem contar o /23 e o /24 em dobro
    v4 = cel[("v4", None, None, None)]
    assert v4["u"] == 4.0
    assert v4["ptt"]["p1"] == [3.0, 2.0]                                     # /22 líquido (2, próprio) + /23 líquido (1, só terceiros); o /24 ausente não conta
    assert v4["ptt"]["p2"] == [2.0, 0.0]                                     # só o /22 líquido, coberto por agregado (visível, não próprio)
    assert cel[("v6", None, None, None)] == {"u": 1.0, "ptt": {"p2": [1.0, 1.0]}}


def test_celulas_separam_os_prefixos_localizados():
    doc = _doc_prefixos({"p1": {"198.18.0.0/24": "direto", "198.18.1.0/24": "direto"}})
    cel, _ = celulas_do_asn(doc, lambda px: (-1.0, -2.0, "AA") if px == "198.18.0.0/24" else None)
    assert cel[("v4", -1.0, -2.0, "AA")]["u"] == 1.0 and cel[("v4", None, None, None)]["u"] == 1.0


def test_bloqueios_exigem_a_fracao_minima():
    pol = {"ixps": {"p1": {"politica": {"acoes": {"nao_exportar_para": {"alvos": [{"alvo": 900, "fracao": 0.6}, {"alvo": 901, "fracao": 0.3}, {"alvo": "x", "fracao": 1.0}]}}}},
                    "p2": {"politica": {}}, "p3": {}}}
    assert bloqueios_do_asn(pol, 0.5) == {"p1": {900}}
    assert bloqueios_do_asn(pol, 0.2) == {"p1": {900, 901}}
    assert bloqueios_do_asn({}, 0.5) == {}


# --- repartição ------------------------------------------------------------------------------------------------------------------------

CDN_P2 = {"name": "C", "asns": [900], "ixbr": ["p2"]}
CDN_AMBOS = {"name": "C", "asns": [900], "ixbr": ["p1", "p2"]}


def test_cdn_so_num_ptt_leva_todo_o_conteudo_para_ele():
    r = _calc({1: {"p1": {"198.18.0.0/24": "direto"}, "p2": {"198.18.0.0/24": "direto"}}}, {CNPJ: {1}}, cdns=[CDN_P2])
    assert r["ptts"]["p2"]["acessos_atribuidos"] == 1000 and r["ptts"]["p1"]["acessos_atribuidos"] == 0       # o município está no p1, mas a CDN não
    assert r["totais"]["atribuidos"] == 1000 and r["totais"]["conteudo_sem_ptt_viavel"] == 0


def test_operadora_com_10_por_cento_visivel_tem_no_maximo_10_por_cento_atribuido():
    pref = {f"198.18.{i}.0/24": ("direto" if i == 0 else "ausente") for i in range(10)}
    r = _calc({1: {"p1": pref, "p2": pref}}, {CNPJ: {1}}, cdns=[CDN_AMBOS], omega=0.05)
    assert 0 < r["totais"]["atribuidos"] <= 100 + 1
    assert r["totais"]["prefixo_fora_dos_ptts"] == pytest.approx(900, abs=1)
    assert r["totais"]["atribuidos"] + sum(r["totais"][k] for k in ("sem_asn", "sem_espaco_anunciado", "prefixo_fora_dos_ptts", "conteudo_sem_ptt_viavel")) == pytest.approx(1000, abs=2)


def test_no_export_para_a_cdn_no_ptt_mais_proximo_manda_o_conteudo_ao_outro():
    pref = {"p1": {"198.18.0.0/24": "direto"}, "p2": {"198.18.0.0/24": "direto"}}
    sem = _calc({1: pref}, {CNPJ: {1}}, cdns=[CDN_AMBOS])
    assert sem["ptts"]["p1"]["acessos_atribuidos"] > sem["ptts"]["p2"]["acessos_atribuidos"]               # sem bloqueio, o mais próximo ganha
    pol = {"ixps": {"p1": {"politica": {"acoes": {"nao_exportar_para": {"alvos": [{"alvo": 900, "fracao": 1.0}]}}}}}}
    com = _calc({1: pref}, {CNPJ: {1}}, cdns=[CDN_AMBOS], bloqueios={1: bloqueios_do_asn(pol, 0.5)})
    assert com["ptts"]["p1"]["acessos_atribuidos"] == 0 and com["ptts"]["p2"]["acessos_atribuidos"] == 1000


def test_bloqueio_num_grupo_desconta_so_a_parte_do_asn_que_bloqueia():
    est1 = {p: {"198.18.0.0/24": "direto", "198.18.1.0/24": "direto", "198.18.2.0/24": "direto"} for p in ("p1", "p2")}
    est2 = {p: {"198.18.8.0/24": "direto"} for p in ("p1", "p2")}
    bloq = {2: {"p1": {900}}}                                                # só o ASN 2 (1/4 do espaço visível) bloqueia a CDN no p1
    r = _calc({1: est1, 2: est2}, {CNPJ: {1, 2}}, lon_municipio=1.5, cdns=[CDN_AMBOS], bloqueios=bloq)       # município equidistante
    assert r["ptts"]["p1"]["acessos_atribuidos"] == round(1000 * 0.75 / 1.75)
    assert r["ptts"]["p2"]["acessos_atribuidos"] == round(1000 * 1 / 1.75)
    so_um = _calc({2: est2}, {CNPJ: {2}}, lon_municipio=1.5, cdns=[CDN_AMBOS], bloqueios=bloq)               # sozinho, o bloqueio é total
    assert so_um["ptts"]["p1"]["acessos_atribuidos"] == 0


def test_linhas_da_reparticao_somam_no_maximo_1():
    rng = np.random.default_rng(3)
    estados = ("direto", "so_terceiros", "ausente", "coberto_por_agregado")
    por_asn = {a: {p: {f"198.{18 + a % 2}.{a}.{i * 64}/26": estados[rng.integers(4)] for i in range(4)} for p in ("p1", "p2")} for a in range(1, 9)}
    cel, tot = _celulas(por_asn)
    cnpjs = [f"{n:08d}000100" for n in range(1, 5)]
    asns_de = {c: {2 * k + 1, 2 * k + 2} for k, c in enumerate(cnpjs)}
    cen = {str(i): (float(i) / 2, 0.0) for i in range(8)}
    pares = [(str(i), c, 100 + 10 * i) for i in range(8) for c in cnpjs]
    cdns = [CDN_P2, {"name": "D", "asns": [901], "ixbr": ["p1", "p2"]}]
    bloq = {1: {"p2": {901}}, 4: {"p1": {900, 901}}}
    par = _par(omega=0.05)
    M = montar_matrizes(pares, asns_de, cel, tot, bloq, cen, PIX, ["p1", "p2"], cdns, par)
    presenca = np.array([[0.0, 1.0], [1.0, 1.0]])
    S, Sd = repartir(M, presenca, np.array([4.0, 1.0]), np.array([10.0, 10.0]), par)
    assert S.shape == (32, 2) and (S >= 0).all() and (S.sum(1) <= 1 + 1e-9).all() and (Sd <= S + 1e-12).all()
    r = calcular(pares, asns_de, cel, tot, bloq, cen, PIX, PTTS, cdns, par)
    for m in r["municipios"].values():
        assert m["atribuidos"] + sum(m["fora"]) <= m["acessos"] + 2 and sum(x for _, x in m["ptts"]) <= 1 + 1e-3
