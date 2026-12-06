# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — as quatro rotas do PNCP: `/contratos/pncp/servicos`, `/contratos/pncp/ufs/{uf}`, `/contratos/pncp/precos` e `/contratos/pncp/precos/observacoes`; as rotas do Compras.gov.br ficam como estavam."""
import gzip
import json

import pytest

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1

S, U, P, O = ("/api/v1/contratos/pncp/servicos", "/api/v1/contratos/pncp/ufs/{}", "/api/v1/contratos/pncp/precos", "/api/v1/contratos/pncp/precos/observacoes")


def _ler(base, nome):
    return json.loads(gzip.open(base / "published" / T1 / "contratos" / nome, "rt", encoding="utf-8").read())


def test_servicos_traz_os_recortes_do_pncp_sem_linhas_e_com_linhas_a_pedido(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "pncp_servicos.json.gz")
    r = api.get(S)                                                              # anônimo: página avançada, dentro do orçamento
    assert r.status_code == 200, r.text
    j = r.json()
    assert {"snapshot_date", "natureza", "metodo", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "insumos", "grupos_classe", "nacional", "por_classe", "por_regiao", "por_uf",
            "por_esfera", "por_modalidade", "por_ano"} <= set(j)
    assert "linhas" not in j and "marcadores" not in j and j["natureza"] == "inferido" and j["snapshot_date"] == T1
    for k in ("nacional", "por_classe", "por_regiao", "por_uf", "por_esfera", "por_modalidade", "por_ano", "cobertura", "classificacao"):
        assert j[k] == d[k], k
    assert set(j["nacional"]) == {"telecom", "conectividade"} and set(j["cobertura"]["por_plataforma"]) == {"via_compras_gov", "outras_plataformas", "desconhecida"}
    assert j["classificacao"]["universo"] == "editais"
    c = api.get(S, params={"linhas": 1}, headers=ALLOWED).json()
    assert c["linhas"] == d["linhas"] and {k: v for k, v in c.items() if k != "linhas"} == j


def test_uf_traz_resumo_fornecedores_paginados_e_grupos(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "pncp_ufs.json.gz")
    uf = next(u for u, x in d["ufs"].items() if x["fornecedores"] and x["grupos"])
    x = d["ufs"][uf]
    j = api.get(U.format(uf.lower())).json()
    assert set(j) == {"snapshot_date", "natureza", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "ordem", "criterio_fornecedor",
                      "uf", "regiao", "resumo", "fornecedores", "total_fornecedores", "limit", "offset", "grupos"}
    assert j["uf"] == uf and j["resumo"] == x["resumo"] and j["grupos"] == x["grupos"] and j["fornecedores"] == x["fornecedores"][:100]
    assert j["total_fornecedores"] == len(x["fornecedores"]) and j["ordem"] == d["ordem"] and j["cobertura"] == d["cobertura"]
    p = api.get(U.format(uf), params={"limit": 1, "offset": 1}, headers=ALLOWED).json()
    assert p["fornecedores"] == x["fornecedores"][1:2] and p["offset"] == 1 and p["limit"] == 1
    assert api.get(U.format(uf), params={"limit": 501}, headers=ALLOWED).status_code == 422
    for q in ({"limit": 101}, {"offset": 1}):                                   # anônimo: ampliar ou avançar exige login
        assert api.get(U.format(uf), params=q).status_code == 401, q
    assert api.get(U.format(uf), params={"limit": 101}, headers=ALLOWED).status_code == 200


def test_uf_invalida_400_e_sem_contratacao_404_ou_204(api):
    for ruim in ("S", "SPX", "1A"):
        assert api.get(U.format(ruim), headers=ALLOWED).status_code == 400, ruim
    r = api.get(U.format("ZZ"), headers=ALLOWED)
    assert r.status_code == 404 and "PNCP" in r.json()["detail"]
    assert api.get(U.format("ZZ"), params={"opcional": 1}, headers=ALLOWED).status_code == 204


def test_precos_traz_metodo_funil_cobertura_e_agregados_do_brasil_por_padrao(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "pncp_precos.json.gz")
    j = api.get(P).json()
    assert j["filtros"] == {"recorte": "brasil"} and j["agregados"] == [a for a in d["agregados"] if a["recorte"] == "brasil"]
    for k in ("metodo", "funil", "descartes", "funil_por_codigo", "cobertura", "observacoes_por_plataforma", "nao_afirma", "unidade", "n_minimo", "compras_minimo"):
        assert j[k] == d[k], k
    assert "coleta" not in j and "avaliacao_universo" in j["metodo"] and all("fonte_codigo" in f for f in j["funil_por_codigo"])
    for a in j["agregados"]:                                                     # estatística só com o mínimo de observações e de compras; nunca média
        assert (a["preco_mbps_mes"] is None) == bool(a["sem_estatistica_por"]) and "media" not in (a["preco_mbps_mes"] or {})


def test_precos_filtros(api, pipeline):
    base, _ = pipeline
    todos = _ler(base, "pncp_precos.json.gz")["agregados"]
    uf = api.get(P, params={"recorte": "uf", "territorio": "sp"}).json()
    assert uf["agregados"] == [a for a in todos if a["recorte"] == "uf" and a["territorio"] == "SP"] and uf["agregados"]
    f = api.get(P, params={"classe": "internet_dedicada", "forma": "compra_firme", "ano": 2026}).json()
    assert f["agregados"] and all((a["classe"], a["forma"], a["ano"]) == ("internet_dedicada", "compra_firme", 2026) for a in f["agregados"])
    assert api.get(P, params={"classe": "nao_existe"}).json()["agregados"] == []
    assert api.get(P, params={"ano": 1999}).status_code == 422
    for ruim in ({"recorte": "pais"}, {"forma": "x"}, {"faixa": "x"}, {"recorte": "uf", "territorio": "SPX"}, {"recorte": "regiao", "territorio": "Atlantida"}):
        assert api.get(P, params=ruim).status_code in (400, 422), ruim


def test_observacoes_ordem_total_paginacao_e_filtros(api, pipeline):
    base, _ = pipeline
    todas = _ler(base, "pncp_precos_observacoes.json.gz")["observacoes"]
    j = api.get(O, params={"limit": 100}).json()
    assert j["total"] == len(todas) and j["observacoes"] == todas[:100] and j["limit"] == 100 and j["offset"] == 0
    assert {"numero_item", "data_resultado", "fonte_codigo", "via_compras_gov", "cnpj", "empresa", "preco_mbps_mes"} <= set(j["observacoes"][0])
    p = api.get(O, params={"limit": 2, "offset": 1}, headers=ALLOWED).json()
    assert p["observacoes"] == todas[1:3] and p["total"] == len(todas)
    sp = api.get(O, params={"uf": "sp", "classe": "internet_dedicada"}).json()
    esperado = [o for o in todas if o["uf"] == "SP" and o["classe"] == "internet_dedicada"]
    assert sp["total"] == len(esperado) and sp["observacoes"] == esperado[:50] and sp["filtros"] == {"uf": "SP", "classe": "internet_dedicada"}
    for ruim in ({"uf": "SPX"}, {"regiao": "Atlantida"}, {"forma": "x"}):
        assert api.get(O, params=ruim).status_code == 400, ruim


def test_observacoes_acima_de_100_ou_com_offset_exigem_login(api):
    for q in ({"limit": 101}, {"offset": 1}, {"limit": 20, "offset": 20}):
        assert api.get(O, params=q).status_code == 401, q
    assert api.get(O, params={"limit": 100}).status_code == 200 and api.get(O, params={"limit": 101}, headers=ALLOWED).status_code == 200
    assert api.get(P).status_code == 200                                        # os agregados não paginam: sem login


def test_sem_o_arquivo_404_ou_204_com_opcional(api, monkeypatch):
    store = api.app.state.store
    for nome in ("servicos", "ufs", "precos", "precos_observacoes"):
        monkeypatch.setattr(store, f"contratos_pncp_{nome}_doc", lambda d: None)
    for rota in (S, U.format("SP"), P, O):
        assert api.get(rota, headers=ALLOWED).status_code == 404, rota
        assert api.get(rota, params={"opcional": 1}, headers=ALLOWED).status_code == 204, rota
    assert api.get(S, params={"date": "1999-01-01"}, headers=ALLOWED).status_code == 404
    assert api.get("/api/v1/contratos/servicos", headers=ALLOWED).status_code == 200      # as rotas do Compras.gov.br não dependem dos arquivos do PNCP


def test_politica_de_acesso():
    from api.auth.access_policy import LOGIN, METERED, classify
    for rota in (S, P, O, U.format("SP")):
        assert classify("GET", rota, {}, [T1]).cls == METERED, rota
    for rota in (O, U.format("SP")):
        assert classify("GET", rota, {"limit": "100"}, [T1]).cls == METERED
        for q in ({"limit": "101"}, {"offset": "1"}, {"limit": "50", "offset": "50"}, {"offset": "1e3"}):
            assert classify("GET", rota, q, [T1]).cls == LOGIN, (rota, q)


def test_nao_oferece_ordenacao_por_preco_nem_por_fornecedor(api):
    ops = api.get("/api/v1/openapi.json").json()["paths"]
    parametros = {p["name"] for rota in (P, O) for p in ops[rota]["get"]["parameters"]}
    assert not {"ordem", "order", "sort", "order_by", "ordenar", "ordenar_por", "fornecedor", "cnpj", "empresa"} & parametros
    a = api.get(O, params={"ordenar": "preco_mbps_mes"}).json()["observacoes"]
    assert [o["data_compra"] for o in a] == [o["data_compra"] for o in api.get(O).json()["observacoes"]]


def test_descricoes_dizem_o_que_e_e_o_que_nao_e(api):
    ops = api.get("/api/v1/openapi.json").json()["paths"]
    for rota in (S, U.format("{uf}"), P, O):
        d = " ".join(ops[rota]["get"]["description"].lower().split())
        assert "publicad" in d and "pncp" in d and "todas as esferas e plataformas" in d and "em construção" in d, rota
        assert "homologada" in d and "pessoa jurídica" in d and "não participação de mercado" in d, rota
        assert not any(t in d for t in ("mais caro", "mais barato", "preço de mercado", "melhor fornecedor")), rota
    for rota in (P, O):
        assert "não há medida para itens de outras plataformas" in " ".join(ops[rota]["get"]["description"].split())


def test_leitura_so_do_publicado_e_cache_por_data(api):
    store = api.app.state.store
    for rota in (S, U.format("SP"), P, O):
        api.get(rota, headers=ALLOWED)
    chaves = set(store._contratos._cache)
    assert {(T1, f"contratos/{n}.json.gz") for n in ("pncp_servicos", "pncp_ufs", "pncp_precos", "pncp_precos_observacoes")} <= chaves
    assert store.contratos_pncp_precos_doc(T1) is store.contratos_pncp_precos_doc(T1)


def test_resposta_nao_depende_de_quem_pede(api):
    for rota, q in ((S, {}), (U.format("SP"), {}), (P, {"recorte": "uf"}), (O, {"limit": 20})):
        assert api.get(rota, params=q).json() == api.get(rota, params=q, headers=ALLOWED).json(), rota


@pytest.mark.parametrize("rota,chaves", [("/api/v1/contratos/servicos", {"nacional", "por_classe", "marcadores"}), ("/api/v1/contratos/precos", {"coleta", "agregados"}), ("/api/v1/contratos/precos/observacoes", {"observacoes"})])
def test_rotas_do_compras_gov_ficam_como_estavam(api, rota, chaves):
    j = api.get(rota, headers=ALLOWED).json()
    assert chaves <= set(j) and not {"por_esfera", "por_modalidade", "por_ano", "observacoes_por_plataforma", "origem"} & set(j)
    assert "avaliacao_universo" not in (j.get("metodo") or {})
