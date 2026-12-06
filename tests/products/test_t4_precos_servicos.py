# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — preço homologado de links na API: `/contratos/precos` (agregados) e `/contratos/precos/observacoes` (linhas), com filtros, paginação, 204/404, login acima de 100 e sem ordenação por preço."""
import gzip
import json

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1

P = "/api/v1/contratos/precos"
O = "/api/v1/contratos/precos/observacoes"


def _ler(base, nome):
    return json.loads(gzip.open(base / "published" / T1 / "contratos" / nome, "rt", encoding="utf-8").read())


def test_precos_traz_metadados_funil_e_os_agregados_do_brasil_por_padrao(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "precos.json.gz")
    r = api.get(P)                                                          # anônimo: página avançada, dentro do orçamento
    assert r.status_code == 200, r.text
    j = r.json()
    assert {"snapshot_date", "natureza", "metodo", "nao_afirma", "unidade", "fonte", "n_minimo", "compras_minimo", "funil", "descartes", "coleta", "filtros", "total_agregados", "agregados"} <= set(j)
    assert j["natureza"] == "inferido" and j["snapshot_date"] == T1 and j["funil"] == d["funil"] and j["descartes"] == d["descartes"]
    assert j["metodo"]["avaliacao"] == d["metodo"]["avaliacao"] and j["compras_minimo"] == 5
    brasil = [a for a in d["agregados"] if a["recorte"] == "brasil"]
    assert j["filtros"] == {"recorte": "brasil"} and j["agregados"] == brasil and j["total_agregados"] == len(brasil) > 0
    assert any(a["preco_mbps_mes"] for a in brasil) and all("sem_estatistica_por" in a for a in brasil)


def test_precos_filtros_por_recorte_territorio_classe_faixa_forma_e_ano(api, pipeline):
    base, _ = pipeline
    todos = _ler(base, "precos.json.gz")["agregados"]
    uf = api.get(P, params={"recorte": "uf", "territorio": "sp"}).json()
    assert uf["filtros"] == {"recorte": "uf", "territorio": "SP"} and uf["agregados"] == [a for a in todos if a["recorte"] == "uf" and a["territorio"] == "SP"] and uf["agregados"]
    reg = api.get(P, params={"recorte": "regiao", "territorio": "sudeste"}).json()
    assert reg["filtros"]["territorio"] == "Sudeste" and reg["agregados"] == [a for a in todos if a["recorte"] == "regiao" and a["territorio"] == "Sudeste"] and reg["agregados"]
    f = api.get(P, params={"classe": "internet_dedicada", "faixa": "de_100_a_300", "forma": "compra_firme", "ano": 2026}).json()
    assert [(a["classe"], a["faixa_capacidade"], a["forma"], a["ano"]) for a in f["agregados"]] == [("internet_dedicada", "de_100_a_300", "compra_firme", 2026)] and f["agregados"][0]["n"] == 12
    assert api.get(P, params={"forma": "registro_de_preco"}).json()["total_agregados"] == len([a for a in todos if a["recorte"] == "brasil" and a["forma"] == "registro_de_preco"])
    assert api.get(P, params={"classe": "nao_existe"}).json()["agregados"] == []
    assert api.get(P, params={"ano": 1999}).status_code == 422
    for ruim in ({"recorte": "pais"}, {"forma": "x"}, {"faixa": "x"}, {"recorte": "uf", "territorio": "SPX"}, {"recorte": "regiao", "territorio": "Atlantida"}, {"recorte": "brasil", "territorio": "SP"}):
        assert api.get(P, params=ruim).status_code in (400, 422), ruim


def test_observacoes_na_ordem_do_arquivo_com_total_e_paginacao(api, pipeline):
    base, _ = pipeline
    obs = _ler(base, "precos_observacoes.json.gz")["observacoes"]
    r = api.get(O)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["total"] == len(obs) and j["limit"] == 50 and j["offset"] == 0 and j["observacoes"] == obs[:50] and j["ordem"] == "data da compra decrescente, depois o id do item"
    assert {"snapshot_date", "natureza", "metodo", "nao_afirma", "unidade", "filtros"} <= set(j) and j["filtros"] == {}
    p = api.get(O, params={"limit": 3, "offset": 2}, headers=ALLOWED).json()
    assert p["observacoes"] == obs[2:5] and p["total"] == len(obs) and p["offset"] == 2 and p["limit"] == 3
    assert api.get(O, params={"limit": 3, "offset": 999}, headers=ALLOWED).json()["observacoes"] == []
    assert api.get(O, params={"limit": 501}, headers=ALLOWED).status_code == 422
    # a ordem é a da data da compra, nunca a do preço (o sintético tem preços que não coincidem com a ordem das datas)
    datas = [o["data_compra"] for o in j["observacoes"]]
    assert datas == sorted(datas, reverse=True) and [o["preco_mbps_mes"] for o in j["observacoes"]] != sorted(o["preco_mbps_mes"] for o in j["observacoes"])


def test_observacoes_filtros(api, pipeline):
    base, _ = pipeline
    obs = _ler(base, "precos_observacoes.json.gz")["observacoes"]
    sp = api.get(O, params={"uf": "sp"}).json()
    assert sp["filtros"] == {"uf": "SP"} and sp["observacoes"] == [o for o in obs if o["uf"] == "SP"] and sp["total"] == len(sp["observacoes"]) > 0
    f = api.get(O, params={"regiao": "Sudeste", "classe": "internet_dedicada", "faixa": "de_100_a_300", "forma": "compra_firme", "ano": 2026}).json()
    esperado = [o for o in obs if (o["regiao"], o["classe"], o["faixa_capacidade"], o["forma"], o["ano"]) == ("Sudeste", "internet_dedicada", "de_100_a_300", "compra_firme", 2026)]
    assert f.get("observacoes") == esperado and f["total"] == len(esperado) > 5, f
    assert api.get(O, params={"ano": 2025}).json()["total"] == len([o for o in obs if o["ano"] == 2025])
    pag = api.get(O, params={"classe": "internet_dedicada", "limit": 5}).json()
    assert len(pag["observacoes"]) == 5 and pag["total"] > 5                  # `total` é o do filtro, não o da página
    for ruim in ({"uf": "S"}, {"regiao": "x"}, {"forma": "x"}):
        assert api.get(O, params=ruim).status_code == 400, ruim
    assert api.get(O, params={"faixa": "x"}).json()["observacoes"] == []        # o arquivo de observações não traz a lista de faixas: faixa desconhecida filtra tudo


def test_observacoes_acima_de_100_ou_com_offset_exigem_login(api):
    for q in ({"limit": 101}, {"offset": 1}, {"limit": 20, "offset": 20}):
        assert api.get(O, params=q).status_code == 401, q
    assert api.get(O, params={"limit": 100}).status_code == 200
    assert api.get(O, params={"limit": 101}, headers=ALLOWED).status_code == 200
    assert api.get(P).status_code == 200                                       # os agregados não paginam: sem login


def test_sem_o_arquivo_404_ou_204_com_opcional(api, monkeypatch):
    store = api.app.state.store
    monkeypatch.setattr(store, "contratos_precos_doc", lambda d: None)
    monkeypatch.setattr(store, "contratos_precos_observacoes_doc", lambda d: None)
    for rota in (P, O):
        assert api.get(rota, headers=ALLOWED).status_code == 404, rota
        assert api.get(rota, params={"opcional": 1}, headers=ALLOWED).status_code == 204, rota
    assert api.get(P, params={"date": "1999-01-01"}, headers=ALLOWED).status_code == 404


def test_politica_de_acesso_das_duas_rotas():
    from api.auth.access_policy import LOGIN, METERED, classify
    assert classify("GET", P, {}, [T1]).cls == METERED and classify("GET", P, {"recorte": "uf", "territorio": "SP"}, [T1]).cls == METERED
    assert classify("GET", O, {}, [T1]).cls == METERED and classify("GET", O, {"limit": "100"}, [T1]).cls == METERED
    for q in ({"limit": "101"}, {"offset": "1"}, {"limit": "50", "offset": "50"}, {"offset": "1e3"}):
        assert classify("GET", O, q, [T1]).cls == LOGIN, q


def test_nao_oferece_ordenacao_por_preco_nem_por_fornecedor(api):
    parametros = {p["name"] for rota in (P, O) for p in api.get("/api/v1/openapi.json").json()["paths"][rota]["get"]["parameters"]}
    assert not {"ordem", "order", "sort", "order_by", "ordenar", "ordenar_por", "fornecedor", "cnpj", "empresa"} & parametros
    a = api.get(O, params={"ordenar": "preco_mbps_mes", "sort": "preco_mbps_mes"}).json()          # parâmetro desconhecido é ignorado: a ordem não muda
    assert [o["data_compra"] for o in a["observacoes"]] == sorted((o["data_compra"] for o in a["observacoes"]), reverse=True)


def test_leitura_so_do_publicado_e_cache_por_data(api):
    store = api.app.state.store
    api.get(P, headers=ALLOWED)
    api.get(O, headers=ALLOWED)
    chaves = set(store._contratos._cache)
    assert (T1, "contratos/precos.json.gz") in chaves and (T1, "contratos/precos_observacoes.json.gz") in chaves          # a data entra na chave (api/memoria.py)
    assert store.contratos_precos_observacoes_doc(T1) is store.contratos_precos_observacoes_doc(T1)                      # uma leitura por data


def test_resposta_nao_depende_de_quem_pede(api):
    for rota, q in ((P, {"recorte": "uf"}), (O, {"limit": 20})):
        assert api.get(rota, params=q).json() == api.get(rota, params=q, headers=ALLOWED).json(), rota
