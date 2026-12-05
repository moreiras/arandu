# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — área de influência (alcance observado) dos PTTs na API: rotas abertas, só o alcance nos snapshots com visões aposentadas, 404/204 e nunca cálculo na hora.\n\nO formato antigo, de quatro visões, é exercitado com um documento montado à mão em `tests/unit/test_servico_area_influencia.py`."""
import gzip
import json

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1


ARQUIVO = "territorio/area_influencia_ptt.json.gz"


def _doc(base):
    return json.loads(gzip.open(base / "published" / T1 / ARQUIVO, "rt", encoding="utf-8").read())


def test_rota_nacional_em_snapshot_com_visoes_aposentadas_da_404_que_aponta_a_influencia(api):
    r = api.get("/api/v1/ixps/area-influencia")                              # sem cabeçalho da allowlist: anônimo (rota aberta, o 404 é do conteúdo)
    assert r.status_code == 404 and "/ixps/influencia" in r.json()["detail"] and "aposentada" in r.json()["detail"]
    assert api.get("/api/v1/ixps/area-influencia", params={"visao": "diretos", "opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/area-influencia", params={"visao": "x"}).status_code == 422
    spec = api.app.openapi()["paths"]
    assert spec["/api/v1/ixps/area-influencia"]["get"].get("deprecated") is True
    assert not spec["/api/v1/ixps/{code}/area-influencia"]["get"].get("deprecated")


def test_rota_por_ptt_traz_so_o_alcance_e_recusa_as_visoes_aposentadas(api, pipeline):
    base, _ = pipeline
    d = _doc(base)
    assert d["visoes_aposentadas"] == ["diretos", "todos"]
    code = next(c for c, p in d["ptts"].items() if p["visoes"].get("alcance_diretos"))
    r = api.get(f"/api/v1/ixps/{code}/area-influencia")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["ixp"] == code and set(j["visoes"]) == {"alcance_diretos", "alcance_todos"} and j["pix"]["pontos"] and j["metodo"]
    assert j["visoes_aposentadas"] == ["diretos", "todos"] and j["totais"] == {}
    assert j["visoes"]["alcance_todos"]["p50_km"] == d["ptts"][code]["visoes"]["alcance_todos"]["p50_km"]
    for v in ("alcance_diretos", "alcance_todos"):
        a = api.get(f"/api/v1/ixps/{code}/area-influencia", params={"visao": v}).json()
        assert set(a["visoes"]) == {v} and a["totais"] == {} and a["visoes"][v]["p50_km"] == d["ptts"][code]["visoes"][v]["p50_km"]
    for v in ("diretos", "todos"):
        x = api.get(f"/api/v1/ixps/{code}/area-influencia", params={"visao": v})
        assert x.status_code == 404 and f"/ixps/{code}/influencia" in x.json()["detail"] and "aposentada" in x.json()["detail"]
        assert api.get(f"/api/v1/ixps/{code}/area-influencia", params={"visao": v, "opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/nao-existe/area-influencia").status_code == 404
    assert api.get(f"/api/v1/ixps/{code}/area-influencia", params={"visao": "x"}).status_code == 422
    assert api.get("/api/v1/ixps/area-influencia", params={"visao": "alcance_todos"}).status_code == 422          # o alcance só existe por PTT


def test_snapshot_sem_o_arquivo_da_204_com_opcional_e_404_sem_ele_e_nunca_calcula(api, monkeypatch):
    monkeypatch.setattr(api.app.state.store, "area_influencia_doc", lambda d: None)
    assert api.get("/api/v1/ixps/area-influencia", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/area-influencia", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/area-influencia").status_code == 404
    assert api.get("/api/v1/ixps/area-influencia", headers=ALLOWED).status_code == 404


def test_potencial_sem_adesao_usa_o_raio_unico_mediana_da_mediana_das_operadoras_do_alcance_dos_diretos(api, pipeline, monkeypatch):
    import statistics

    base, _ = pipeline
    d = _doc(base)
    medianas = [p["visoes"]["alcance_diretos"]["mediana_operadora_km"] for p in d["ptts"].values() if (p["visoes"].get("alcance_diretos") or {}).get("mediana_operadora_km") is not None]
    assert medianas, "o dataset sintético precisa ter alcance_diretos"
    code = next(iter(d["ptts"]))
    store = api.app.state.store
    servico = store._ixp_potencial
    monkeypatch.setattr(store, "adesao_doc", lambda d: None)                          # sem o produto de grupos com sessão própria o raio é o nacional
    monkeypatch.setattr(servico, "_raio_potencial_cache", {})
    monkeypatch.setattr(servico, "_ixp_potential_cache", {})
    j = api.get(f"/api/v1/ixps/{code}/potential", headers=ALLOWED).json()
    assert j["raio_origem"] == "mediana_operadora_alcance_diretos" and j["raio_km"] == round(statistics.median(medianas), 1)
    outro = next(c for c in d["ptts"] if c != code)
    assert api.get(f"/api/v1/ixps/{outro}/potential", headers=ALLOWED).json()["raio_km"] == j["raio_km"]       # o mesmo para todos os PTTs


def test_potencial_sem_area_de_influencia_mantem_80_km_e_diz_a_origem(api, pipeline, monkeypatch):
    base, _ = pipeline
    code = next(iter(_doc(base)["ptts"]))
    store = api.app.state.store
    servico = store._ixp_potencial
    monkeypatch.setattr(store, "area_influencia_doc", lambda d: None)
    monkeypatch.setattr(store, "adesao_doc", lambda d: None)
    monkeypatch.setattr(servico, "_raio_potencial_cache", {})
    monkeypatch.setattr(servico, "_ixp_potential_cache", {})
    j = api.get(f"/api/v1/ixps/{code}/potential", headers=ALLOWED).json()
    assert j["raio_km"] == 80.0 and j["raio_origem"] == "padrao_80km"
