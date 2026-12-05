# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — grupos com sessão própria nos PTTs, por distância na API: rotas abertas, contas iguais às do artefato, lista nominal paginada, 404/204, pessoa natural e raio do potencial."""
import gzip
import json

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1

ARQUIVO = "territorio/adesao_ptt.json.gz"
ARQUIVO_GRUPOS = "territorio/adesao_ptt_grupos.json.gz"


def _ler(base, nome):
    return json.loads(gzip.open(base / "published" / T1 / nome, "rt", encoding="utf-8").read())


def _com_lista(base):
    d, g = _ler(base, ARQUIVO), _ler(base, ARQUIVO_GRUPOS)
    code = next((c for c, p in g["ptts"].items() if p["grupos"] and c in d["ptts"]), None)
    assert code, "o dataset sintético precisa ter ao menos um PTT com grupos sem sessão"
    return d, g, code


def test_rota_de_todos_os_ptts_e_aberta_e_bate_com_o_artefato(api, pipeline):
    base, _ = pipeline
    d = _ler(base, ARQUIVO)
    r = api.get("/api/v1/ixps/adesao")                                      # sem cabeçalho da allowlist: anônimo
    assert r.status_code == 200, r.text
    j = r.json()
    assert {"snapshot_date", "natureza", "metodo_versao", "metodo", "limites", "situacoes", "parametros", "fontes", "insumos", "totais", "ptts"} <= set(j)
    assert j["natureza"] == "inferido" and j["totais"] == d["totais"] and j["metodo"] == d["metodo"] and j["situacoes"] == d["situacoes"] and "generated_at" not in j
    assert set(j["ptts"]) == set(d["ptts"])
    for c, p in j["ptts"].items():
        o = d["ptts"][c]
        assert "perfil" not in p and "faixas" not in p and set(p["fortes"]) == {"grupos", "distancia"}
        assert (p["nome"], p["uf"], p["membros"], p["cdns"], p["sessoes"], p["distancia"]) == (o["nome"], o["uf"], o["membros"], o["cdns"], o["sessoes"], o["distancia"])
        assert p["fortes"]["grupos"] == o["fortes"]["grupos"]
    assert '"cnpj"' not in r.text                                            # o resumo é só contagem


def test_rota_por_ptt_traz_o_ptt_completo_e_o_total_da_lista(api, pipeline):
    base, _ = pipeline
    d, g, code = _com_lista(base)
    r = api.get(f"/api/v1/ixps/{code}/adesao")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["code"] == code and j["ptt"] == d["ptts"][code] and "perfil" in j["ptt"] and "faixas" in j["ptt"]["fortes"] and j["lista_total"] == g["ptts"][code]["total"]
    assert j["metodo_versao"] == d["metodo_versao"] and j["parametros"] == d["parametros"] and j["insumos"] == d["insumos"] and '"cnpj"' not in r.text
    assert api.get(f"/api/v1/ixps/{code.upper()}/adesao").json()["code"] == code
    assert api.get("/api/v1/ixps/nao-existe/adesao").status_code == 404
    assert api.get("/api/v1/ixps/nao-existe/adesao", params={"opcional": 1}).status_code == 204


def test_lista_de_grupos_pagina_filtra_e_traz_o_total(api, pipeline):
    base, _ = pipeline
    _, g, code = _com_lista(base)
    guardados = g["ptts"][code]["grupos"]
    r = api.get(f"/api/v1/ixps/{code}/adesao/grupos")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["code"] == code and j["total"] == g["ptts"][code]["total"] and j["lista_max"] == g["lista_max"] and j["situacao"] is None
    assert j["limit"] == 100 and j["offset"] == 0 and j["grupos"] == guardados[:100] and j["total_na_lista"] == len(guardados)
    assert set(j["grupos"][0]) == {"cnpj", "empresa", "empresas", "asns", "acessos", "km_mais_proximo", "km_mediana", "situacao", "vinculo_provavel"}
    if len(guardados) > 1:
        p = api.get(f"/api/v1/ixps/{code}/adesao/grupos", params={"limit": 1, "offset": 1}, headers=ALLOWED).json()
        assert p["grupos"] == guardados[1:2] and p["offset"] == 1 and p["limit"] == 1
    s = guardados[0]["situacao"]
    f = api.get(f"/api/v1/ixps/{code}/adesao/grupos", params={"situacao": s}).json()
    assert f["grupos"] == [x for x in guardados if x["situacao"] == s] and f["situacao"] == s and f["total"] == j["total"]
    assert api.get(f"/api/v1/ixps/{code}/adesao/grupos", params={"situacao": "com_sessao"}).status_code == 422


def test_snapshot_sem_o_arquivo_da_404_e_204_com_opcional(api, monkeypatch):
    store = api.app.state.store
    monkeypatch.setattr(store, "adesao_doc", lambda d: None)
    assert api.get("/api/v1/ixps/adesao").status_code == 404
    assert api.get("/api/v1/ixps/adesao", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/adesao", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/adesao", headers=ALLOWED).status_code == 404
    monkeypatch.setattr(store, "adesao_grupos_doc", lambda d: None)
    assert api.get("/api/v1/ixps/za/adesao/grupos", params={"opcional": 1}).status_code == 204
    assert api.get("/api/v1/ixps/za/adesao/grupos", headers=ALLOWED).status_code == 404


def test_politica_de_acesso_das_tres_rotas():
    from api.auth.access_policy import LOGIN, METERED, OPEN, classify
    for p in ("/api/v1/ixps/adesao", "/api/v1/ixps/sp/adesao"):
        assert classify("GET", p, {}, [T1]).cls == OPEN, p
    g = "/api/v1/ixps/sp/adesao/grupos"
    assert classify("GET", g, {}, [T1]).cls == METERED                                              # a prévia é de página avançada
    assert classify("GET", g, {"limit": "100"}, [T1]).cls == METERED
    for q in ({"limit": "101"}, {"offset": "1"}, {"page": "2"}, {"limit": "50", "offset": "50"}, {"offset": "1e3"}):
        assert classify("GET", g, q, [T1]).cls == LOGIN, q


def test_potencial_usa_o_p80_dos_diretos_do_ptt_e_volta_ao_nacional_com_menos_de_5_grupos(api, pipeline, monkeypatch):
    base, _ = pipeline
    d = _ler(base, ARQUIVO)
    store = api.app.state.store
    servico = store._ixp_potencial
    code = next(c for c, p in d["ptts"].items() if p["sessoes"]["grupos"] >= 5)
    p80 = d["ptts"][code]["distancia"]["mais_proximo"]["p80_km"]
    j = api.get(f"/api/v1/ixps/{code}/potential", headers=ALLOWED).json()
    assert j["raio_origem"] == "p80_diretos_do_ptt" and j["raio_km"] == max(25.0, float(p80))
    # com poucos grupos com sessão, o raio é o de antes (nacional)
    doc = json.loads(json.dumps(d))
    doc["ptts"][code]["sessoes"]["grupos"] = 4
    monkeypatch.setattr(store, "adesao_doc", lambda dt: doc)
    monkeypatch.setattr(servico, "_ixp_potential_cache", {})
    monkeypatch.setattr(servico, "_raio_potencial_cache", {})
    j2 = api.get(f"/api/v1/ixps/{code}/potential", headers=ALLOWED).json()
    assert j2["raio_origem"] in ("mediana_operadora_alcance_diretos", "padrao_80km")
    # `esquema` (que o front manda para trocar a URL imutável) é aceito e não muda a resposta
    assert api.get(f"/api/v1/ixps/{code}/potential", params={"esquema": 2}, headers=ALLOWED).json() == j2
