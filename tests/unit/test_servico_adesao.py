# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — leitura dos grupos com sessão própria por distância (`api.services.adesao`) e raio do potencial por PTT (`IxpPotencialService.raio_potencial`)."""
from api.services import adesao as ad
from api.services.ixp_potencial import IxpPotencialService


def _ptt(grupos, p80):
    return {"nome": "Um", "uf": "SP", "membros": 10, "cdns": 3, "sessoes": {"asns": 12, "grupos": grupos},
            "distancia": {"mais_proximo": {"p50_km": 10, "p80_km": p80, "p90_km": 99}, "mediana": {"p50_km": 11, "p80_km": 50, "p90_km": 100}},
            "perfil": {"km": [10, 50], "mais_proximo": [0.5, 0.8], "mediana": [0.4, 0.7]}, "faixas": [{"de_km": 0, "ate_km": 25, "grupos": 3}],
            "fortes": {"grupos": grupos - 1, "distancia": {"mais_proximo": {"p80_km": p80}}, "faixas": [{"de_km": 0}]}}


def _doc():
    return {"snapshot_date": "2026-12-01", "generated_at": "x", "natureza": "inferido", "metodo_versao": 1, "limites": ["l"], "metodo": {"a": "b"}, "situacoes": ["com_sessao"],
            "parametros": {"lista_max": 3}, "fontes": {}, "insumos": {}, "totais": {"grupos": 9}, "ptts": {"p1": _ptt(8, 120), "p2": _ptt(2, 900)}}


def _grupos_doc():
    def g(i, s, km):
        return {"cnpj": f"{i:014d}", "empresa": f"Empresa {i}", "empresas": 1, "asns": [i], "acessos": 10 * i, "km_mais_proximo": km, "km_mediana": km + 5, "situacao": s, "vinculo_provavel": False}
    return {"snapshot_date": "2026-12-01", "lista_max": 3, "situacoes": list(ad.SITUACOES_LISTA),
            "ptts": {"p1": {"total": 7, "grupos": [g(1, "por_terceiros", 1), g(2, "em_nenhum_ptt", 2), g(3, "por_terceiros", 3)]}}}


def test_nacional_sem_perfil_nem_faixas_e_sem_generated_at():
    n = ad.nacional(_doc())
    assert set(n["ptts"]) == {"p1", "p2"} and n["totais"] == {"grupos": 9} and "generated_at" not in n and n["metodo"] == {"a": "b"}
    for p in n["ptts"].values():
        assert "perfil" not in p and "faixas" not in p and "faixas" not in p["fortes"] and set(p["fortes"]) == {"grupos", "distancia"}
        assert {"nome", "uf", "membros", "cdns", "sessoes", "distancia"} <= set(p)
    assert "perfil" in _doc()["ptts"]["p1"]                                   # o documento original não é alterado


def test_por_ptt_traz_o_objeto_completo_e_o_total_da_lista():
    r = ad.por_ptt(_doc(), "p1", _grupos_doc())
    assert r["code"] == "p1" and "perfil" in r["ptt"] and "faixas" in r["ptt"] and "faixas" in r["ptt"]["fortes"] and r["lista_total"] == 7
    assert ad.por_ptt(_doc(), "p2", _grupos_doc())["lista_total"] is None      # PTT sem lista
    assert ad.por_ptt(_doc(), "p1")["lista_total"] is None                     # sem o arquivo de grupos
    assert ad.por_ptt(_doc(), "zz") is None


def test_grupos_pagina_e_filtra_dentro_do_que_o_arquivo_guarda():
    d = _grupos_doc()
    r = ad.grupos(d, "p1", 2, 0, None)
    assert [x["cnpj"] for x in r["grupos"]] == ["00000000000001", "00000000000002"] and r["total"] == 7 and r["total_na_lista"] == 3 and r["lista_max"] == 3
    assert [x["cnpj"] for x in ad.grupos(d, "p1", 2, 2, None)["grupos"]] == ["00000000000003"]
    f = ad.grupos(d, "p1", 10, 0, "por_terceiros")
    assert [x["cnpj"] for x in f["grupos"]] == ["00000000000001", "00000000000003"] and f["total"] == 7 and f["total_na_lista"] == 2 and f["situacao"] == "por_terceiros"
    assert ad.grupos(d, "p1", 10, 5, None)["grupos"] == [] and ad.grupos(d, "zz", 10, 0, None) is None


class _Loja:
    def __init__(self, adesao, area=None):
        self._a, self._area = adesao, area

    def adesao_doc(self, d):
        return self._a

    def area_influencia_doc(self, d):
        return self._area


def _raio(adesao, code, area=None):
    return IxpPotencialService(_Loja(adesao, area)).raio_potencial("2026-12-01", code)


def test_raio_do_ptt_e_o_p80_dos_diretos_com_5_grupos_ou_mais():
    assert _raio(_doc(), "p1") == (120.0, "p80_diretos_do_ptt")
    assert _raio(_doc(), "P1") == (120.0, "p80_diretos_do_ptt")                 # o código vem em qualquer caixa


def test_raio_do_ptt_tem_minimo_de_25_km():
    d = _doc()
    d["ptts"]["p1"]["distancia"]["mais_proximo"]["p80_km"] = 3
    assert _raio(d, "p1") == (25.0, "p80_diretos_do_ptt")


def test_ptt_com_menos_de_5_grupos_volta_ao_raio_nacional():
    assert _raio(_doc(), "p2") == (80.0, "padrao_80km")                           # 2 grupos; sem área de influência: 80 km
    area = {"ptts": {"x": {"visoes": {"alcance_diretos": {"mediana_operadora_km": 40}}}, "y": {"visoes": {"alcance_diretos": {"mediana_operadora_km": 60}}}}}
    assert _raio(_doc(), "p2", area) == (50.0, "mediana_operadora_alcance_diretos")
    d = _doc()
    d["ptts"]["p1"]["sessoes"]["grupos"] = 4
    assert _raio(d, "p1")[1] == "padrao_80km"
    d["ptts"]["p1"]["sessoes"]["grupos"] = 5
    assert _raio(d, "p1") == (120.0, "p80_diretos_do_ptt")                        # o limite é 5 inclusive


def test_sem_o_produto_ou_sem_p80_o_comportamento_e_o_de_antes():
    assert _raio(None, "p1") == (80.0, "padrao_80km")
    assert _raio({}, "p1") == (80.0, "padrao_80km")
    assert _raio(_doc(), "zz") == (80.0, "padrao_80km")                           # PTT fora do produto
    d = _doc()
    d["ptts"]["p1"]["distancia"]["mais_proximo"]["p80_km"] = None
    assert _raio(d, "p1") == (80.0, "padrao_80km")
    assert IxpPotencialService(_Loja(_doc())).raio_potencial("2026-12-01") == (80.0, "padrao_80km")   # sem `code`: nacional, como antes
