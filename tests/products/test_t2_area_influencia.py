# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — alcance observado dos PTTs: invariantes do artefato publicado sobre o dataset sintético (contas fecham com o SICI, visões com disputa aposentadas, percentis, PIX aproximado, privacidade)."""
import gzip
import json

from tests.synth.world import T1

ARQUIVO = "territorio/area_influencia_ptt.json.gz"


def _doc(base):
    return json.loads(gzip.open(base / "published" / T1 / ARQUIVO, "rt", encoding="utf-8").read())


def _sici(base):
    return json.loads(gzip.open(base / "published" / T1 / "sici_municipios.json.gz", "rt", encoding="utf-8").read())["municipios"]


def test_alcance_conta_cada_operadora_uma_vez_por_ptt_e_fecha_com_o_sici(pipeline):
    base, _ = pipeline
    d, sici = _doc(base), _sici(base)
    for v in ("alcance_diretos", "alcance_todos"):
        for code, p in d["ptts"].items():
            r = p["visoes"][v]
            if not r:
                continue
            assert sum(x[0] for x in r["municipios_faixa"].values()) == r["acessos"]
            for ibge, (ac, _) in r["municipios_faixa"].items():
                assert ac <= sum(op["acessos"] for op in sici[ibge]["operadores"])        # nenhum município passa dos acessos declarados
    for code, p in d["ptts"].items():
        if p["visoes"]["alcance_diretos"]:
            assert p["visoes"]["alcance_todos"]["acessos"] >= p["visoes"]["alcance_diretos"]["acessos"]


def test_visoes_com_disputa_aposentadas(pipeline):
    base, _ = pipeline
    d = _doc(base)
    assert d["visoes_aposentadas"] == ["diretos", "todos"] and d["municipios"] == {} and d["totais"] == {}
    assert all(set(p["visoes"]) == {"alcance_diretos", "alcance_todos"} for p in d["ptts"].values())
    assert "influencia_ptt" in d["limites"] and "influencia_ptt" in d["metodo"]["visoes_aposentadas"]
    assert set(d["municipios_nomes"]) == {i for p in d["ptts"].values() for r in p["visoes"].values() if r for i in r["municipios_faixa"]}


def test_percentis_em_ordem_e_faixas_somam_o_ptt(pipeline):
    base, _ = pipeline
    for code, p in _doc(base)["ptts"].items():
        for v, r in p["visoes"].items():
            if not r:
                continue
            assert 0 <= r["p50_km"] <= r["p80_km"] <= r["p90_km"] and r["mediana_operadora_km"] >= 0
            assert sum(f["municipios"] for f in r["faixas"].values()) == r["municipios"] == len(r["municipios_faixa"])
            assert sum(f["acessos"] for f in r["faixas"].values()) == r["acessos"]
            assert {f for _, f in r["municipios_faixa"].values()} <= {1, 2, 3}


def test_pix_aproximados_ficam_registrados(pipeline):
    base, _ = pipeline
    d = _doc(base)
    assert d["ptts_com_pix_aproximado"] == ["zb", "zc"]                                   # zb com um PIX sem endereço (sede), zc só com endereço
    assert d["ptts"]["za"]["pix"]["aproximado"] is False and d["ptts"]["za"]["pix"]["coordenada"] == 1
    assert d["ptts"]["zb"]["pix"]["sede"] == 1 and d["ptts"]["zb"]["pix"]["coordenada"] == 1
    assert d["ptts"]["zc"]["pix"]["endereco"] == 1 and d["ptts"]["zc"]["pix"]["pontos"][0][:2] == [-24.95, -53.45]     # centroide de Mbaracayú Novo
    ops = lambda v: sum((p["visoes"][v] or {}).get("operadoras", 0) for p in d["ptts"].values())
    assert 0 < ops("alcance_diretos") <= ops("alcance_todos")


def test_alcance_diretos_cabe_em_alcance_todos(pipeline):
    base, _ = pipeline
    for code, p in _doc(base)["ptts"].items():
        v = p["visoes"]
        if v["alcance_diretos"]:
            assert v["alcance_todos"] and set(v["alcance_diretos"]["municipios_faixa"]) <= set(v["alcance_todos"]["municipios_faixa"])
            assert all(v["alcance_todos"]["municipios_faixa"][i][0] >= x[0] for i, x in v["alcance_diretos"]["municipios_faixa"].items())


def test_artefato_nao_traz_cnpj_nem_nome_de_operadora(pipeline):
    base, _ = pipeline
    texto = gzip.open(base / "published" / T1 / ARQUIVO, "rt", encoding="utf-8").read()
    sici = _sici(base)
    assert not any(op["cnpj"] in texto or (op["empresa"] and op["empresa"] in texto) for m in sici.values() for op in m["operadores"])
    assert '"cnpj"' not in texto and '"empresa"' not in texto and '"asns"' not in texto
