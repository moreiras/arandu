# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — licitações com propostas em aberto na API: `/licitacoes/abertas/resumo` (open) e `/licitacoes/abertas` (metered; login acima de 100), estado atual de `cache/` sem `date` e snapshot com `date`."""
import gzip
import json
import os
import time

from tests.products.api_contract import ALLOWED
from tests.synth.world import T0, T1

R = "/api/v1/licitacoes/abertas/resumo"
L = "/api/v1/licitacoes/abertas"


def _snap(base):
    return json.loads(gzip.open(base / "published" / T1 / "licitacoes" / "abertas.json.gz", "rt", encoding="utf-8").read())


def _caminho_atual(base):
    return base / "cache" / "licitacoes" / "abertas_atual.json.gz"


def _atual(base):
    return json.loads(gzip.open(_caminho_atual(base), "rt", encoding="utf-8").read())


def test_resumo_e_open_para_anonimo_com_a_politica_ligada(api, pipeline):
    base, _ = pipeline
    r = api.get(R)                                                     # anônimo, política em enforce
    assert r.status_code == 200, r.text
    j = r.json()
    d = _atual(base)
    assert j["estado"] == "atual" and "licitacoes" not in j and j["coletado_em"] == d["coletado_em"] and j["referencia"] == d["referencia"]
    assert j["resumo"] == d["resumo"] and j["cobertura"] == d["cobertura"] and j["aviso"] == d["aviso"] and j["limites"] == d["limites"]
    assert j["classificacao"] == d["classificacao"] and j["fonte"] == d["fonte"] and j["licenca"] == d["licenca"] and j["filtros"] == {}
    assert "segundo o PNCP em" in j["frase_modelo"]


def test_resumo_com_uf_recalcula_as_contagens_das_linhas_da_uf(api, pipeline):
    base, _ = pipeline
    d = _atual(base)
    sp = [x for x in d["licitacoes"] if x["uf"] == "SP"]
    assert sp
    j = api.get(R, params={"uf": "sp"}).json()
    assert j["filtros"] == {"uf": "SP"} and j["resumo"]["total"]["licitacoes"] == len(sp) < d["resumo"]["total"]["licitacoes"]
    assert [u["uf"] for u in j["resumo"]["por_uf"]] == ["SP"] and sum(c["licitacoes"] for c in j["resumo"]["por_classe"]) == len(sp)
    assert j["resumo"]["fora_da_lista"] is None                        # contagem nacional da coleta: não vira número da UF
    assert api.get(R, params={"uf": "SPX"}).status_code == 400


def test_lista_e_metered_e_ampliar_exige_login(api):
    from api.auth.access_policy import LOGIN, METERED, OPEN, classify
    assert classify("GET", R, {}, [T1]).cls == OPEN and classify("GET", L, {}, [T1]).cls == METERED and classify("GET", L, {"limit": "100"}, [T1]).cls == METERED
    for q in ({"limit": "101"}, {"offset": "1"}, {"offset": "1e3"}):
        assert classify("GET", L, q, [T1]).cls == LOGIN, q
    for q in ({"limit": 101}, {"offset": 1}):
        assert api.get(L, params=q).status_code == 401, q
    assert api.get(L, params={"limit": 100}).status_code == 200
    assert api.get(L, params={"limit": 101}, headers=ALLOWED).status_code == 200
    assert api.get(L, params={"limit": 501}, headers=ALLOWED).status_code == 422


def test_lista_na_ordem_do_arquivo_com_total_e_paginacao(api, pipeline):
    base, _ = pipeline
    d = _atual(base)
    j = api.get(L).json()
    assert j["total"] == len(d["licitacoes"]) and j["limit"] == 50 and j["offset"] == 0 and j["licitacoes"] == d["licitacoes"][:50] and j["ordem"] == d["ordem"]
    assert j["coletado_em"] == d["coletado_em"] and j["referencia"] == d["referencia"] and j["aviso"] == d["aviso"] and j["lista"] == "com_propostas_ate_a_data"
    enc = [x["encerramento_propostas"] for x in j["licitacoes"]]
    assert enc == sorted(enc)                                         # data de encerramento crescente; sem ordenação por valor
    p = api.get(L, params={"limit": 3, "offset": 2}, headers=ALLOWED).json()
    assert p["licitacoes"] == d["licitacoes"][2:5] and p["total"] == len(d["licitacoes"])
    assert api.get(L, params={"offset": 999}, headers=ALLOWED).json()["licitacoes"] == []


def test_filtros(api, pipeline):
    base, _ = pipeline
    ls = _atual(base)["licitacoes"]

    def ids(**q):
        return [x["numero_controle"] for x in api.get(L, params={"limit": 100, **q}).json()["licitacoes"]]
    assert ids(uf="sp") == [x["numero_controle"] for x in ls if x["uf"] == "SP"]
    assert ids(regiao="sul") == [x["numero_controle"] for x in ls if x["regiao"] == "Sul"]
    um = next(x for x in ls if x["ibge"])
    assert ids(ibge=um["ibge"]) == [x["numero_controle"] for x in ls if x["ibge"] == um["ibge"]]
    assert ids(classe="internet_dedicada") == [x["numero_controle"] for x in ls if x["classe"] == "internet_dedicada"]
    assert ids(grupo="conectividade") == [x["numero_controle"] for x in ls if x["conectividade"]] and ids(grupo="telecom") == [x["numero_controle"] for x in ls]
    assert ids(esfera="federal") == [x["numero_controle"] for x in ls if x["esfera"] == "federal"]
    assert ids(modalidade=6) == [x["numero_controle"] for x in ls if x["modalidade_id"] == 6]
    assert ids(srp="true") == [x["numero_controle"] for x in ls if x["srp"] is True] and ids(srp="false") == [x["numero_controle"] for x in ls if x["srp"] is False]
    assert ids(uf="SP", esfera="estadual", grupo="conectividade") == [x["numero_controle"] for x in ls if (x["uf"], x["esfera"], x["conectividade"]) == ("SP", "estadual", True)]
    j = api.get(L, params={"uf": "SP", "limit": 1}).json()
    assert len(j["licitacoes"]) == 1 and j["total"] == len([x for x in ls if x["uf"] == "SP"]) > 1         # total é o do filtro
    for ruim in ({"uf": "S"}, {"regiao": "x"}, {"ibge": "12"}, {"grupo": "x"}, {"esfera": "x"}):
        assert api.get(L, params=ruim).status_code == 400, ruim
    assert api.get(L, params={"classe": "nao_existe"}).json()["total"] == 0


def test_suspensas_no_lugar_da_lista(api, pipeline):
    base, _ = pipeline
    d = _atual(base)
    j = api.get(L, params={"suspensas": "true"}).json()
    assert j["lista"] == "suspensas" and j["licitacoes"] == d["suspensas"] and j["total"] == len(d["suspensas"]) > 0
    assert all(x["situacao"] == "Suspensa" for x in j["licitacoes"])


def test_sem_date_le_o_cache_com_max_age_e_sem_immutable(api):
    for rota in (R, L):
        r = api.get(rota)
        assert r.status_code == 200
        assert r.headers["cache-control"] == "public, max-age=900" and "etag" not in r.headers, rota
        # nunca 304 pelo ETag do latest: o estado atual não é função do latest
        assert api.get(rota, headers={"If-None-Match": 'W/"qualquer"'}).status_code == 200


def test_com_date_le_o_snapshot_e_e_imutavel(api, pipeline):
    base, _ = pipeline
    s = _snap(base)
    r = api.get(L, params={"date": T1, "limit": 100})
    assert r.status_code == 200 and r.headers["cache-control"] == "public, max-age=31536000, immutable"
    j = r.json()
    assert j["snapshot_date"] == T1 and "estado" not in j and j["licitacoes"] == s["licitacoes"] and j["coletado_em"] == s["coletado_em"]
    rr = api.get(R, params={"date": T1})
    assert rr.status_code == 200 and rr.json()["snapshot_date"] == T1 and rr.json()["resumo"] == s["resumo"]
    assert "immutable" not in api.get(L, params={"date": "1999-01-01"}, headers=ALLOWED).headers.get("cache-control", "")


def test_sem_o_arquivo_404_ou_204_com_opcional(api, pipeline, monkeypatch):
    store = api.app.state.store
    monkeypatch.setattr(store, "licitacoes_abertas_atual_doc", lambda: None)
    monkeypatch.setattr(store, "licitacoes_abertas_doc", lambda d: None)
    for rota in (R, L):
        for q in ({}, {"date": T0}):   # T0 não é o latest: o byte-cache do latest não responde por ela
            assert api.get(rota, params=q, headers=ALLOWED).status_code == 404, (rota, q)
            assert api.get(rota, params={**q, "opcional": 1}, headers=ALLOWED).status_code == 204, (rota, q)


def test_cache_regravado_e_relido_sem_reler_a_cada_pedido(api, pipeline):
    base, _ = pipeline
    store = api.app.state.store
    caminho = _caminho_atual(base)
    original = caminho.read_bytes()
    try:
        a = store.licitacoes_abertas_atual_doc()
        assert store.licitacoes_abertas_atual_doc() is a                  # sem mudança no arquivo, o mesmo objeto
        novo = _atual(base)
        novo["coletado_em"] = "2030-01-01T00:00:00Z"
        novo["licitacoes"] = novo["licitacoes"][:2]
        with gzip.open(caminho.with_name("tmp.gz"), "wt", encoding="utf-8") as f:
            json.dump(novo, f)
        caminho.with_name("tmp.gz").replace(caminho)
        os.utime(caminho, ns=(time.time_ns(), time.time_ns() + 5_000_000_000))
        j = api.get(L).json()
        assert j["coletado_em"] == "2030-01-01T00:00:00Z" and j["total"] == 2
    finally:
        caminho.write_bytes(original)
        os.utime(caminho, ns=(time.time_ns(), time.time_ns() + 9_000_000_000))
    assert api.get(L).json()["coletado_em"] != "2030-01-01T00:00:00Z"


def test_a_resposta_nao_depende_de_quem_pede_e_nao_ha_ordenacao_por_valor(api):
    for rota, q in ((R, {"uf": "SP"}), (L, {"limit": 20})):
        assert api.get(rota, params=q).json() == api.get(rota, params=q, headers=ALLOWED).json(), rota
    spec = api.get("/api/v1/openapi.json").json()["paths"]
    parametros = {p["name"] for rota in (R, L) for p in spec[rota]["get"]["parameters"]}
    assert not {"ordem", "order", "sort", "order_by", "ordenar", "ordenar_por", "valor"} & parametros


def test_a_lista_nao_filtra_pelo_relogio_do_servidor(api, pipeline):
    base, _ = pipeline
    j = api.get(L, params={"limit": 100}).json()                      # o sintético tem encerramento em 2026-09; o relógio já passou disso
    assert j["total"] == len(_atual(base)["licitacoes"]) > 0
