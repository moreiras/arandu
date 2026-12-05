# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4 — contratações por classe de serviço na API: `/contratos/servicos`, `/contratos/ufs/{uf}`, os campos novos das rotas de contratos e a soma por classe do grupo."""
import gzip
import json

from tests.products.api_contract import ALLOWED
from tests.synth.world import T1

GRUPO = "grp_90000011"          # as operadoras 11 e 12 do sintético (raízes 90000011 e 90000012), que vendem telecom


def _ler(base, nome):
    return json.loads(gzip.open(base / "published" / T1 / "contratos" / nome, "rt", encoding="utf-8").read())


def test_servicos_traz_o_nacional_sem_linhas_e_com_linhas_a_pedido(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "servicos.json.gz")
    r = api.get("/api/v1/contratos/servicos")                               # anônimo: página avançada, dentro do orçamento
    assert r.status_code == 200, r.text
    j = r.json()
    assert {"snapshot_date", "natureza", "metodo", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "insumos", "nacional", "por_classe", "marcadores", "por_regiao", "por_uf"} <= set(j)
    assert "linhas" not in j and j["natureza"] == "inferido" and j["snapshot_date"] == T1
    for k in ("nacional", "por_classe", "marcadores", "por_regiao", "por_uf", "cobertura", "classificacao"):
        assert j[k] == d[k], k
    assert set(j["nacional"]) == {"telecom", "conectividade", "fora_telecom", "nao_classificada"}
    c = api.get("/api/v1/contratos/servicos", params={"linhas": 1}, headers=ALLOWED).json()
    assert c["linhas"] == d["linhas"] and {k: v for k, v in c.items() if k != "linhas"} == j


def test_uf_traz_resumo_fornecedores_paginados_e_grupos(api, pipeline):
    base, _ = pipeline
    d = _ler(base, "ufs.json.gz")
    uf = next(u for u, x in d["ufs"].items() if x["fornecedores"] and x["grupos"])       # uma UF com fornecedor e grupo
    x = d["ufs"][uf]
    r = api.get(f"/api/v1/contratos/ufs/{uf.lower()}")
    assert r.status_code == 200, r.text
    j = r.json()
    assert set(j) == {"snapshot_date", "natureza", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "ordem", "criterio_fornecedor",
                      "uf", "regiao", "resumo", "fornecedores", "total_fornecedores", "limit", "offset", "grupos"}
    assert j["uf"] == uf and j["regiao"] == x["regiao"] and j["resumo"] == x["resumo"] and j["grupos"] == x["grupos"]
    assert j["ordem"] == d["ordem"] and j["criterio_fornecedor"] == d["criterio_fornecedor"] and j["classificacao"] == d["classificacao"]
    assert j["fornecedores"] == x["fornecedores"][:100] and j["total_fornecedores"] == len(x["fornecedores"]) and j["limit"] == 100 and j["offset"] == 0
    assert set(j["fornecedores"][0]) >= {"raiz", "cnpj", "empresa", "grupo_id", "vinculo_provavel", "asns", "ptts", "acessos_uf", "contratacoes_telecom", "contratacoes_conectividade"}
    assert all("fortes" in g for g in j["grupos"])
    p = api.get(f"/api/v1/contratos/ufs/{uf}", params={"limit": 1, "offset": 1}, headers=ALLOWED).json()
    assert p["fornecedores"] == x["fornecedores"][1:2] and p["offset"] == 1 and p["limit"] == 1 and p["total_fornecedores"] == j["total_fornecedores"]
    assert api.get(f"/api/v1/contratos/ufs/{uf}", params={"limit": 501}, headers=ALLOWED).status_code == 422
    for q in ({"limit": 101}, {"offset": 1}):                                                 # anônimo: ampliar ou avançar exige login
        assert api.get(f"/api/v1/contratos/ufs/{uf}", params=q).status_code == 401, q


def test_uf_invalida_400_e_sem_contratacao_404_ou_204(api, monkeypatch):
    for ruim in ("S", "SPX", "1A", "S%20"):
        assert api.get(f"/api/v1/contratos/ufs/{ruim}", headers=ALLOWED).status_code == 400, ruim
    assert api.get("/api/v1/contratos/ufs/ZZ", headers=ALLOWED).status_code == 404
    assert api.get("/api/v1/contratos/ufs/ZZ", params={"opcional": 1}, headers=ALLOWED).status_code == 204
    store = api.app.state.store
    monkeypatch.setattr(store, "contratos_servicos_doc", lambda d: None)
    monkeypatch.setattr(store, "contratos_ufs_doc", lambda d: None)
    assert api.get("/api/v1/contratos/servicos", headers=ALLOWED).status_code == 404
    assert api.get("/api/v1/contratos/servicos", params={"opcional": 1}, headers=ALLOWED).status_code == 204
    assert api.get("/api/v1/contratos/ufs/SP", headers=ALLOWED).status_code == 404
    assert api.get("/api/v1/contratos/ufs/SP", params={"opcional": 1}, headers=ALLOWED).status_code == 204


def test_politica_de_acesso_das_duas_rotas():
    from api.auth.access_policy import LOGIN, METERED, classify
    assert classify("GET", "/api/v1/contratos/servicos", {}, [T1]).cls == METERED
    assert classify("GET", "/api/v1/contratos/servicos", {"linhas": "1"}, [T1]).cls == METERED
    u = "/api/v1/contratos/ufs/SP"
    assert classify("GET", u, {}, [T1]).cls == METERED and classify("GET", u, {"limit": "100"}, [T1]).cls == METERED
    for q in ({"limit": "101"}, {"offset": "1"}, {"limit": "50", "offset": "50"}, {"offset": "1e3"}):
        assert classify("GET", u, q, [T1]).cls == LOGIN, q


def test_leitura_so_do_publicado_e_cache_por_data(api):
    store = api.app.state.store
    api.get("/api/v1/contratos/servicos", headers=ALLOWED)
    api.get("/api/v1/contratos/ufs/RJ", headers=ALLOWED)
    chaves = set(store._contratos._cache)
    assert (T1, "contratos/servicos.json.gz") in chaves and (T1, "contratos/ufs.json.gz") in chaves          # a data entra na chave (api/memoria.py)
    assert store.contratos_ufs_doc(T1) is store.contratos_ufs_doc(T1)                                         # uma leitura por data


def test_rotas_de_contratos_ja_trazem_a_classe(api, pipeline):
    base, _ = pipeline
    op = api.get("/api/v1/contratos/operadoras/90000011", headers=ALLOWED).json()
    assert {"por_classe", "telecom", "fora_telecom", "nao_classificada", "conectividade", "classificacao"} <= set(op) and op["telecom"]["contratacoes"] == 2
    mun = api.get("/api/v1/contratos/municipios/9900001", headers=ALLOWED).json()
    assert {"por_classe", "telecom", "conectividade", "classificacao"} <= set(mun)
    res = _ler(base, "resumo.json.gz")
    r = api.get("/api/v1/contratos/resumo", headers=ALLOWED).json()
    for k in ("por_classe", "telecom", "fora_telecom", "nao_classificada", "conectividade"):
        assert r[k] == res[k], k
    assert r["classificacao"] == res["classificacao"]
    uf = res["por_uf"][0]["uf"]
    ru = api.get("/api/v1/contratos/resumo", params={"uf": uf}, headers=ALLOWED).json()
    assert ru["uf"] == uf and ru["contratacoes_telecom"] == res["por_uf"][0]["contratacoes_telecom"] and ru["valor_telecom"] == res["por_uf"][0]["valor_telecom"]


def _soma(ops, k):
    com = [o[k] for o in ops]
    return {"contratacoes": sum(x["contratacoes"] for x in com), "itens": sum(x["itens"] for x in com), "valor": round(sum(x["valor"] for x in com), 2)}


def test_soma_do_grupo_traz_as_classes_e_a_versao_so_com_fortes(api, pipeline):
    base, _ = pipeline
    ops = _ler(base, "operadoras.json.gz")["operadoras"]
    g = api.get(f"/api/v1/grupos/{GRUPO}", headers=ALLOWED).json()
    membros = {m["cnpj_basico"]: m["grau"] for m in g["membros"]}
    lidas = [ops[r] for r in sorted(membros) if r in ops]
    fortes = [ops[r] for r in sorted(membros) if r in ops and membros[r] == "forte"]
    assert len(lidas) == 2, "o grupo do sintético precisa ter duas empresas com contratação lida"
    c = g["contratos"]
    for k in ("telecom", "fora_telecom", "nao_classificada", "conectividade"):
        assert c[k] == _soma(lidas, k), k
    assert {x["classe"]: x["contratacoes"] for x in c["por_classe"]} == {"internet_dedicada": 2, "telefonia_fixa": 1}
    sf = c["somas_fortes"]
    assert sf["empresas_lidas"] == len(fortes) and sf["contratacoes"] == sum(o["contratacoes"] for o in fortes) and sf["valor_homologado"] == sum(o["valor_homologado"] for o in fortes)
    for k in ("telecom", "conectividade"):
        assert sf[k] == (_soma(fortes, k) if fortes else None), k
    assert c["empresas_lidas"] == 2 and "por_classe" in sf


def test_soma_do_grupo_em_snapshot_sem_classe_sai_nula_sem_erro(api, monkeypatch):
    store = api.app.state.store
    ops = store.contratos_operadoras_doc(T1)
    velho = {**ops, "operadoras": {r: {k: v for k, v in o.items() if k not in ("por_classe", "telecom", "fora_telecom", "nao_classificada", "conectividade")} for r, o in ops["operadoras"].items()}}
    monkeypatch.setattr(store, "contratos_operadoras_doc", lambda d: velho)
    r = api.get(f"/api/v1/grupos/{GRUPO}", headers=ALLOWED)
    assert r.status_code == 200, r.text
    c = r.json()["contratos"]
    for k in ("por_classe", "telecom", "fora_telecom", "nao_classificada", "conectividade"):
        assert c[k] is None and c["somas_fortes"][k] is None, k
    assert c["contratacoes"] >= 1
