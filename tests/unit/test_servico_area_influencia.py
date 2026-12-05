# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — leitura da área de influência (`api.services.area_influencia`) nos dois formatos e da influência estimada (`api.services.influencia`).

O sintético só produz o formato novo (visões com disputa aposentadas); o formato antigo, de quatro visões, que os snapshots já
publicados continuam servindo, é montado à mão aqui."""
import pytest

from api.services import area_influencia as ai
from api.services import influencia as inf


def _visao(p50, muns):
    return {"operadoras": 2, "municipios": len(muns), "acessos": sum(a for a, _ in muns.values()), "p50_km": p50, "p80_km": p50 * 2, "p90_km": p50 * 3,
            "mediana_operadora_km": p50, "faixas": {"1": [1, 10]}, "municipios_faixa": dict(muns)}


def _doc_antigo():
    v = {"diretos": _visao(10.0, {"1": (100, 1)}), "todos": _visao(20.0, {"1": (150, 1), "2": (50, 2)}),
         "alcance_diretos": _visao(30.0, {"1": (100, 1)}), "alcance_todos": _visao(40.0, {"1": (150, 1), "2": (60, 3)})}
    return {"snapshot_date": "2026-06-01", "natureza": "inferido", "limites": "Inferência", "metodo": {}, "fontes": {}, "faixas": {"1": "ate_p50"},
            "ptts_com_pix_aproximado": [], "municipios_nomes": {"1": "Um/SP", "2": "Dois/SP"},
            "totais": {"diretos": {"acessos_atribuidos": 100}, "todos": {"acessos_atribuidos": 200}},
            "municipios": {"diretos": {"1": ["p1", 1, 100, 100, 1]}, "todos": {"1": ["p1", 1, 150, 150, 1], "2": ["p1", 2, 50, 50, 1]}},
            "ptts": {"p1": {"nome": "Um", "uf": "SP", "pix": {"total": 1, "aproximado": False, "pontos": [[-23.0, -46.0, "coordenada"]]}, "visoes": v}}}


def _doc_novo():
    d = _doc_antigo()
    for p in d["ptts"].values():
        p["visoes"] = {k: x for k, x in p["visoes"].items() if k.startswith("alcance_")}
    return {**d, "totais": {}, "municipios": {}, "visoes_aposentadas": ["diretos", "todos"]}


def test_formato_antigo_continua_com_as_quatro_visoes_e_o_nacional():
    d = _doc_antigo()
    r = ai.por_ptt(d, "p1")
    assert set(r["visoes"]) == set(ai.VISOES_PTT) and set(r["totais"]) == {"diretos", "todos"} and "visoes_aposentadas" not in r
    assert r["municipios_nomes"] == {"1": "Um/SP", "2": "Dois/SP"}
    assert ai.por_ptt(d, "p1", "diretos")["totais"] == {"diretos": {"acessos_atribuidos": 100}}
    n = ai.nacional(d, "todos")
    assert n["total"] == {"acessos_atribuidos": 200} and n["municipios"] == d["municipios"]["todos"] and n["ptts"]["p1"]["p50_km"] == 20.0
    assert n["ptts"]["p1"]["ponto"] == [-23.0, -46.0]
    assert ai.por_ptt(d, "zz") is None


def test_formato_novo_so_traz_o_alcance_e_recusa_as_aposentadas():
    d = _doc_novo()
    r = ai.por_ptt(d, "p1")
    assert set(r["visoes"]) == {"alcance_diretos", "alcance_todos"} and r["totais"] == {} and r["visoes_aposentadas"] == ["diretos", "todos"]
    assert set(ai.por_ptt(d, "p1", "alcance_todos")["visoes"]) == {"alcance_todos"}
    for v in ("diretos", "todos"):
        with pytest.raises(ai.VisaoAposentada, match="/ixps/p1/influencia"):
            ai.por_ptt(d, "p1", v)
        with pytest.raises(ai.VisaoAposentada, match="/ixps/influencia"):
            ai.nacional(d, v)


def _doc_influencia():
    return {"snapshot_date": "2026-12-01", "generated_at": "x", "natureza": "inferido", "metodo_versao": 2, "limites": "Inferência", "metodo": {}, "parametros": {},
            "fontes": {}, "insumos": {}, "campos_fora": ["sem_asn", "sem_espaco_anunciado", "prefixo_fora_dos_ptts", "conteudo_sem_ptt_viavel"],
            "totais": {"acessos": 1000, "atribuidos": 300, "somas_fortes": {"atribuidos": 250}}, "calibracao": {"kappa_bps_por_acesso": 1},
            "ptts": {"p1": {"nome": "Um", "uf": "SP", "ponto": [-23.0, -46.0], "pix": {"total": 2, "aproximado": True, "pontos": [[-23.0, -46.0, "coordenada"]]},
                            "acessos_atribuidos": 300, "municipios_parcela": {"1": [200, 0.4], "2": [100, 0.2]}}},
            "municipios": {"1": {"acessos": 500, "atribuidos": 200, "n_efetivo": 1.0, "fora": [10, 20, 30, 40], "ptts": [["p1", 0.4]]}},
            "municipios_nomes": {"1": "Um/SP", "2": "Dois/SP", "3": "Três/SP"}}


def test_influencia_nacional_compacta_e_sem_nomes():
    n = inf.nacional(_doc_influencia())
    assert n["campos_municipio"] == ["acessos", "atribuidos", "n_efetivo", "fora", "ptts"] and n["municipios"] == {"1": [500, 200, 1.0, [10, 20, 30, 40], [["p1", 0.4]]]}
    p = n["ptts"]["p1"]
    assert "municipios_parcela" not in p and "pix" not in p and p["pix_aproximado"] is True and p["pix_total"] == 2 and p["ponto"] == [-23.0, -46.0]
    assert "municipios_nomes" not in n and "generated_at" not in n and n["totais"]["somas_fortes"] == {"atribuidos": 250} and n["metodo_versao"] == 2


def test_influencia_por_ptt_e_municipio():
    d = _doc_influencia()
    r = inf.por_ptt(d, "p1")
    assert r["ixp"] == "p1" and r["ptt"]["pix"]["pontos"] and r["ptt"]["municipios_parcela"] == {"1": [200, 0.4], "2": [100, 0.2]}
    assert r["municipios_nomes"] == {"1": "Um/SP", "2": "Dois/SP"}                       # só os do PTT
    assert inf.por_ptt(d, "zz") is None
    m = inf.municipio(d, "1")
    assert m["nome"] == "Um/SP" and m["fora"] == {"sem_asn": 10, "sem_espaco_anunciado": 20, "prefixo_fora_dos_ptts": 30, "conteudo_sem_ptt_viavel": 40}
    assert m["ptts"] == [{"ixp": "p1", "parcela": 0.4}] and inf.municipio(d, "9") is None
