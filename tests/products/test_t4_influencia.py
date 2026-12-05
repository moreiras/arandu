# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — influência estimada dos PTTs na API: rotas abertas, contas iguais às do artefato, índice compacto, 404/204 e nada de CNPJ ou grupo."""
import gzip
import json
import re

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1


ARQUIVO = "territorio/influencia_ptt.json.gz"


def _doc(base):
    return json.loads(gzip.open(base / "published" / T1 / ARQUIVO, "rt", encoding="utf-8").read())


def _sem_identificacao(texto: str):
    assert '"cnpj"' not in texto and "grp_" not in texto and not re.search(r"\b\d{14}\b", texto)


def test_rota_nacional_e_aberta_para_anonimo_e_bate_com_o_artefato(api, pipeline):
    base, _ = pipeline
    d = _doc(base)
    r = api.get("/api/v1/ixps/influencia")                                   # sem cabeçalho da allowlist: anônimo
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["natureza"] == "inferido" and j["limites"] == d["limites"] and j["metodo_versao"] == d["metodo_versao"] and j["campos_fora"] == d["campos_fora"]
    assert j["totais"] == d["totais"] and j["calibracao"] == d["calibracao"] and j["parametros"] == d["parametros"] and j["insumos"] == d["insumos"]
    assert j["campos_municipio"] == ["acessos", "atribuidos", "n_efetivo", "fora", "ptts"] and "municipios_nomes" not in j and "generated_at" not in j
    assert set(j["municipios"]) == set(d["municipios"])
    for ibge, linha in j["municipios"].items():
        m = d["municipios"][ibge]
        assert linha == [m["acessos"], m["atribuidos"], m["n_efetivo"], m["fora"], m["ptts"]]
    assert set(j["ptts"]) == set(d["ptts"])
    for c, p in j["ptts"].items():
        assert "municipios_parcela" not in p and "pix" not in p and p["pix_aproximado"] == d["ptts"][c]["pix"]["aproximado"] and p["ponto"] == d["ptts"][c]["ponto"]
        assert p["acessos_atribuidos"] == d["ptts"][c]["acessos_atribuidos"] and p["trafego"] == d["ptts"][c]["trafego"]
    # contas: o atribuído por PTT soma o atribuído do país, a menos de arredondamento
    assert abs(sum(p["acessos_atribuidos"] for p in j["ptts"].values()) - j["totais"]["atribuidos"]) <= len(j["ptts"])
    _sem_identificacao(r.text)


def test_rota_por_ptt_traz_o_ptt_completo_e_so_os_nomes_dele(api, pipeline):
    base, _ = pipeline
    d = _doc(base)
    code = next(c for c, p in d["ptts"].items() if p["municipios_parcela"])
    r = api.get(f"/api/v1/ixps/{code}/influencia")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ixp"] == code and j["ptt"] == d["ptts"][code] and j["ptt"]["pix"]["pontos"] and j["totais"] == d["totais"] and j["calibracao"] == d["calibracao"]
    assert set(j["municipios_nomes"]) == set(d["ptts"][code]["municipios_parcela"]) and all(j["municipios_nomes"][i] == d["municipios_nomes"][i] for i in j["municipios_nomes"])
    assert sum(a for a, _ in j["ptt"]["municipios_parcela"].values()) <= j["ptt"]["acessos_atribuidos"] + len(j["ptt"]["municipios_parcela"])
    _sem_identificacao(r.text)
    assert api.get("/api/v1/ixps/nao-existe/influencia").status_code == 404
    assert api.get("/api/v1/ixps/nao-existe/influencia", params={"opcional": 1}).status_code == 204


def test_snapshot_sem_o_arquivo_da_404_e_204_com_opcional(api, monkeypatch):
    monkeypatch.setattr(api.app.state.store, "influencia_doc", lambda d: None)
    assert api.get("/api/v1/ixps/influencia").status_code == 404
    assert api.get("/api/v1/ixps/influencia", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/influencia", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/influencia", headers=ALLOWED).status_code == 404


def test_as_duas_rotas_sao_abertas_na_politica():
    from api.auth.access_policy import OPEN, classify
    for p in ("/api/v1/ixps/influencia", "/api/v1/ixps/sp/influencia"):
        assert classify("GET", p, {}, [T1]).cls == OPEN, p
