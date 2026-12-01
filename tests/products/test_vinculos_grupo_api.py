# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4/T5 do plano de vínculos (F5 e F6): o vínculo ASN `grupo`, os graus no grupo e a privacidade das evidências.

O dataset sintético ainda não traz os campos novos do contrato de dados (`docs/vinculos-contrato.md` §3). Cada teste roda duas vezes:
- `sem_campos_novos`: o documento de grupos como o pipeline o grava hoje; vale o recuo (todo membro é `forte`, o tipo vem da relação do quadro de sócios);
- `com_campos_novos`: o mesmo documento com `membros` (graus e tipos), um membro sem outorga (titular de ASN) e arestas com grau, tipo e evidências, estas
  com campos que não podem sair (e-mail, nome, telefone, endereço), plantados para o teste varrer a REST, o `query` e o MCP.
"""
import asyncio
import copy
import json
import re
import sys

import pytest

from tests.products.api_contract import ALLOWED, ANON
from tests.products.conftest import fake_pix
from tests.synth.world import T1

GRUPO = "grp_90000011"
A, B = "90000011", "90000012"                       # A: ASN 64506 (forte); B: ASN 64507 (provável no documento novo)
CNPJ_A, CNPJ_B = "90000011000164", "90000012000109"
ASN_A, ASN_B = 64506, 64507

SENSIVEL = re.compile(r"segredo@plantado|FULANA PLANTADA|99999-?0000|Rua Plantada Vinculo|98765432100|52998224725", re.I)
EV_SUJA = {"tipo": "email_comum", "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2,
           "valor": "segredo@plantado.example", "nome": "FULANA PLANTADA", "telefone": "11 99999-0000", "endereco": "Rua Plantada Vinculo, 7", "cpf": "98765432100"}


def _titular_sem_outorga(store) -> str:
    """CNPJ de 14 dígitos que registra ASN, está fora de qualquer grupo e não tem outorga (como um titular de ASN do universo ampliado)."""
    doc = store._load_socios_grupos(T1)
    for cnpj, asns in sorted(store.cnpj_asns_index(T1).items()):
        if (doc["by_cnpj"].get(cnpj) or {}).get("grupo_id") or any(store.outorgas_flags_for_cnpj(T1, cnpj).values()):
            continue
        if store.grupo_do_cnpj(T1, cnpj) and not store.grupo_do_cnpj(T1, cnpj)["grupo_id"].startswith("ind_"):
            continue
        return cnpj
    raise AssertionError("o sintético não tem titular de ASN sem outorga e fora de grupo")


def _documento_novo(base: dict, novo: str) -> dict:
    doc = copy.deepcopy(base)
    g = next(x for x in doc["grupos"] if x["grupo_id"] == GRUPO)
    g["cnpj_basicos"] = sorted([*g["cnpj_basicos"], novo[:8]])
    g["cnpjs"] = sorted([*g["cnpjs"], novo])
    g["tamanho"] = 3
    g["membros"] = [
        {"cnpj_basico": A, "grau": "forte", "tipos": ["societaria"], "sem_outorga": False},
        {"cnpj_basico": B, "grau": "provavel", "tipos": ["contato"], "sem_outorga": False},
        {"cnpj_basico": novo[:8], "grau": "forte", "tipos": ["gestao"], "sem_outorga": True, "papel": "titular_asn"},
    ]
    g["graus"] = {"forte": 2, "provavel": 1}
    g["ancora"] = [A, novo[:8]]
    by = doc["by_cnpj"]
    # A e B passam a ligar por contato provável (com evidência suja); o novo liga a A por gestão forte
    by[CNPJ_A]["mesmo_grupo"] = []
    by[CNPJ_B]["mesmo_grupo"] = []
    by[CNPJ_A]["relacionadas_parcial"] = [{"cnpj": CNPJ_B, "tipo_relacao": "socios_em_comum", "socios_em_comum": 1, "tipo_ligacao": "contato", "grau": "provavel", "evidencias": [EV_SUJA]},
                                           {"cnpj": novo, "tipo_relacao": "socios_em_comum", "socios_em_comum": 2, "tipo_ligacao": "gestao", "grau": "forte",
                                            "evidencias": [{"tipo": "administrador_em_comum", "fonte": "receita_socios"}]}]
    by[CNPJ_B]["relacionadas_parcial"] = [{"cnpj": CNPJ_A, "tipo_relacao": "socios_em_comum", "socios_em_comum": 1, "tipo_ligacao": "contato", "grau": "provavel", "evidencias": [EV_SUJA]}]
    by[novo] = {"cnpj": novo, "grupo_id": GRUPO, "tamanho_grupo": 3, "socios": [], "mesmo_grupo": [], "holdings_externas": [], "grau_no_grupo": "forte", "tipos_ligacao": ["gestao"],
                "sem_outorga": True,
                "relacionadas_parcial": [{"cnpj": CNPJ_A, "tipo_relacao": "socios_em_comum", "socios_em_comum": 2, "tipo_ligacao": "gestao", "grau": "forte",
                                          "evidencias": [{"tipo": "administrador_em_comum", "fonte": "receita_socios"}]}]}
    for c, grau, tipos in ((CNPJ_B, "provavel", ["contato"]), (CNPJ_A, "forte", ["societaria"])):
        by[c].update({"grau_no_grupo": grau, "tipos_ligacao": tipos, "sem_outorga": False, "tamanho_grupo": 3})
    return doc


@pytest.fixture(scope="module", params=["sem_campos_novos", "com_campos_novos"])
def cenario(request, api, pipeline):
    """(modo, CNPJ do membro sem outorga) com o documento de grupos trocado no `Store` da API e num `Store` do MCP novo."""
    from api.store import Store
    from api.services.operadoras import OperadorasService, _so_evidencia_publica
    from core.cpf import sem_socios_pessoa_fisica
    from mcp_server import app as m

    base, _ = pipeline
    loja = api.app.state.store
    original = loja._load_socios_grupos(T1)
    novo = _titular_sem_outorga(loja)
    doc = _documento_novo(original, novo) if request.param == "com_campos_novos" else copy.deepcopy(original)
    doc = _so_evidencia_publica(sem_socios_pessoa_fisica(doc))             # o que o leitor real faz com o arquivo antes de guardar

    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(OperadorasService, "_original", OperadorasService._load_socios_grupos, raising=False)
        mp.setattr(OperadorasService, "_load_socios_grupos", lambda self, d: doc if d == T1 else OperadorasService._original(self, d))
        _limpar(api.app, loja)
        mp.setenv("DATA_DIR", str(base))
        mp.setattr(Store, "_load_pix_config", lambda self: fake_pix())
        nova = Store(base)
        for nome, mod in list(sys.modules.items()):
            if nome.startswith("mcp_server") and hasattr(mod, "_store"):
                mp.setattr(mod, "_store", nova)
        yield request.param, novo
    _limpar(api.app, loja)


def _limpar(app, loja) -> None:
    """Esquece o que a loja calculou do documento de grupos (índices por data, vínculo, respostas do módulo de grupos)."""
    from api.routes import grupos as rotas

    for k in [k for k in loja._query_tables if k.startswith(T1)]:
        loja._query_tables.pop(k)
    loja._operadoras._vinculo_cache.clear()
    loja._operadoras._socios_grupos_cache.clear()
    app.state.latest_cache.esvaziar()
    rotas._IDX.clear()
    rotas._cache_onde_atua.clear()


def _get(api, caminho, **params):
    r = api.get(f"/api/v1{caminho}", params={"date": T1, **params}, headers=ALLOWED)
    assert r.status_code == 200, r.text[:300]
    return r.json()


# ── vínculo `grupo` na operadora e no ASN ──

def test_vinculo_grupo_na_operadora_com_grau_tipo_e_evidencia_sem_o_que_nao_sai(api, cenario):
    modo, novo = cenario
    d = _get(api, f"/acessos/operadora/{CNPJ_A}")
    por = {v["asn"]: v for v in d["asns_vinculados"]}
    assert por[ASN_A]["vinculo"] == "cnpj"
    v = por[ASN_B]
    assert v["vinculo"] == "grupo" and v["selo"] == "inferido" and v["cnpj_registro"] == CNPJ_B
    assert d["rede"]["asn_count"] == 1                                         # `grupo` lista, mas fica fora da soma de rede da operadora
    if modo == "sem_campos_novos":
        assert (v["grau"], v["tipo_ligacao"]) == ("forte", ["societaria"])
        # o combinador já grava a evidência da relação do quadro (só tipo, fonte, data e frequência)
        assert all(set(e) <= {"tipo", "fonte", "data", "frequencia"} for e in v["evidencias"])
    else:
        assert (v["grau"], v["tipo_ligacao"]) == ("provavel", ["contato"])
        assert v["evidencias"] == [{"tipo": "email_comum", "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2}]
        titular = [x for x in d["asns_vinculados"] if x["vinculo"] == "grupo" and x["cnpj_registro"] == novo]
        assert titular and titular[0]["grau"] == "forte" and titular[0]["tipo_ligacao"] == ["gestao"]
        assert titular[0]["evidencias"] == [{"tipo": "administrador_em_comum", "fonte": "receita_socios"}]
    assert d["asn_vinculo"] == "cnpj"


def test_elo_mais_fraco_vale_nos_dois_sentidos(api, cenario):
    """B é provável no grupo: o ASN de A, forte, também chega a B como provável (a ligação vale o elo mais fraco)."""
    modo, _ = cenario
    d = _get(api, f"/acessos/operadora/{CNPJ_B}")
    v = next(x for x in d["asns_vinculados"] if x["asn"] == ASN_A)
    assert v["vinculo"] == "grupo" and v["grau"] == ("forte" if modo == "sem_campos_novos" else "provavel")


def test_com_asn_vale_para_o_vinculo_grupo(api, cenario):
    from api.services.operadoras import VINCULOS_ASN, VINCULOS_COM_ASN

    assert VINCULOS_ASN == ("cnpj", "raiz", "grupo", "marca", "rede_terceiro", "estrangeiro")
    assert set(VINCULOS_COM_ASN) == set(VINCULOS_ASN) - {"estrangeiro"}
    r = api.post("/api/v1/query/operadoras", json={"filter": {"field": "cnpj", "op": "eq", "value": CNPJ_B}, "select": ["cnpj", "asn_vinculo", "com_asn"]}, headers=ALLOWED)
    assert r.status_code == 200 and r.json()["items"][0]["com_asn"] is True


def test_asn_detalhe_traz_os_irmaos_do_grupo_com_grau(api, cenario):
    modo, _ = cenario
    d = _get(api, f"/asns/{ASN_B}")
    irmaos = {x["asn"]: x for x in d["same_grupo_asns"]}
    assert ASN_A in irmaos and irmaos[ASN_A]["vinculo"] == "grupo" and irmaos[ASN_A]["cnpj"] == CNPJ_A
    assert irmaos[ASN_A]["grau"] == ("forte" if modo == "sem_campos_novos" else "provavel")


# ── o grupo ──

def test_grupo_traz_membros_graus_e_somas_fortes(api, cenario):
    modo, novo = cenario
    g = _get(api, f"/grupos/{GRUPO}")
    por = {m["cnpj_basico"]: m for m in g["membros"]}
    assert set(por) == ({A, B} if modo == "sem_campos_novos" else {A, B, novo[:8]})
    assert por[A]["asns"] == [ASN_A] and por[B]["asns"] == [ASN_B]
    assert sum(g["graus"].values()) == len(por)
    soma_fortes, usuarios = g["somas_fortes"], {a: _get(api, f"/asns/{a}")["apnic_users"] or 0 for a in (ASN_A, ASN_B)}
    if modo == "sem_campos_novos":
        assert g["graus"] == {"forte": 2, "provavel": 0}
        assert all(m["grau"] == "forte" and m["tipos"] == [{"tipo": "societaria", "rotulo": "participação societária"}] for m in por.values())
        assert soma_fortes == {"assinantes": g["assinantes"], "usuarios_apnic": g["usuarios_apnic"], "asns": len(g["asns"]),
                               "municipios": len(g["municipios"]), "empresas": 2}
    else:
        assert g["graus"] == {"forte": 2, "provavel": 1}
        assert por[B]["grau"] == "provavel" and por[B]["tipos"] == [{"tipo": "contato", "rotulo": "contato em comum"}]
        assert por[novo[:8]] == {"cnpj_basico": novo[:8], "cnpjs": [novo], "empresa": por[novo[:8]]["empresa"], "grau": "forte",
                                 "tipos": [{"tipo": "gestao", "rotulo": "mesma administração"}], "sem_outorga": True, "papel": "titular_asn",
                                 "asns": por[novo[:8]]["asns"]}
        assert por[novo[:8]]["asns"] and set(g["asns"]) >= {ASN_A, ASN_B, *por[novo[:8]]["asns"]}
        # o que depende do vínculo provável: B fica fora das somas fortes, e o titular sem outorga entra
        assert soma_fortes["empresas"] == 2 and soma_fortes["asns"] == len(g["asns"]) - 1
        assert soma_fortes["usuarios_apnic"] == g["usuarios_apnic"] - usuarios[ASN_B]
        assert soma_fortes["assinantes"] <= g["assinantes"] and soma_fortes["municipios"] <= len(g["municipios"])
    graus_asn = {v["asn"]: v["grau"] for v in g["asns_vinculados"]}
    assert graus_asn[ASN_A] == "forte" and graus_asn[ASN_B] == ("forte" if modo == "sem_campos_novos" else "provavel")


def test_lista_de_grupos_traz_graus_sem_a_composicao(api, cenario):
    modo, _ = cenario
    g = next(x for x in _get(api, "/grupos")["grupos"] if x["grupo_id"] == GRUPO)
    assert "membros" not in g and set(g["graus"]) == {"forte", "provavel"}
    assert g["somas_fortes"]["empresas"] == g["graus"]["forte"]
    ind = next(x for x in _get(api, "/grupos")["grupos"] if x["classificacao"] == "individual")
    assert ind["graus"]["provavel"] == 0 and ind["somas_fortes"]["assinantes"] == ind["assinantes"]


def test_relacoes_do_grupo_levam_grau_tipo_e_evidencia_publica(api, cenario):
    modo, novo = cenario
    r = _get(api, f"/grupos/{GRUPO}", include="relacoes")["relacoes"]
    assert r["ligacoes"] and all(x["grau"] in ("forte", "provavel") and x["grau_rotulo"] in ("forte", "provável") for x in r["ligacoes"])
    if modo == "com_campos_novos":
        contato = next(x for x in r["ligacoes"] if x["tipo"] == "contato")
        assert contato["grau"] == "provavel" and contato["forca"] == "provavel" and contato["tipo_rotulo"] == "Contato em comum"
        assert contato["evidencias"] == [{"tipo": "email_comum", "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2}]
        assert any(x["tipo"] == "gestao" and x["grau"] == "forte" for x in r["ligacoes"])
        assert r["resumo"]["provaveis"] == 1


# ── privacidade: nada de contato, nome, documento ou endereço em REST, query e MCP ──

def _rotas(novo):
    return [f"/grupos/{GRUPO}", f"/grupos/{GRUPO}?include=relacoes,regulatorio,tecnico,mercado", "/grupos", f"/grupos/empresa/{CNPJ_A}", f"/grupos/empresa/{CNPJ_B}",
            f"/acessos/operadora/{CNPJ_A}", f"/acessos/operadora/{CNPJ_B}", f"/asns/{ASN_A}", f"/asns/{ASN_B}", "/acessos/operadoras?limit=200"]


def test_rest_nao_devolve_dado_de_contato_nem_de_pessoa(api, cenario):
    _, novo = cenario
    vazou = {}
    for rota in _rotas(novo):
        for h in (ANON, ALLOWED):
            r = api.get(f"/api/v1{rota}", params={"date": T1}, headers=h)
            if r.status_code == 200 and (achou := SENSIVEL.findall(r.text)):
                vazou[rota] = achou
    assert vazou == {}


def test_query_nao_devolve_dado_de_contato_nem_de_pessoa(api, cenario):
    vazou = {}
    for col in ("operadoras", "socios", "asns", "scms"):
        for h in (ANON, ALLOWED):
            r = api.post(f"/api/v1/query/{col}", json={"limit": 500}, headers=h)
            if r.status_code == 200 and (achou := SENSIVEL.findall(r.text)):
                vazou[col] = achou
    assert vazou == {}
    r = api.post("/api/v1/query/socios", json={"filter": {"field": "cnpj", "op": "eq", "value": CNPJ_A}}, headers=ALLOWED)
    item = r.json()["items"][0]
    for e in item["relacionadas_parcial"]:
        for ev in e.get("evidencias") or []:
            assert set(ev) <= {"tipo", "fonte", "data", "frequencia"}


def _tool(nome, args) -> str:
    from mcp_server import app as m

    out = asyncio.run(m.mcp.call_tool(nome, args))
    blocos = out[0] if isinstance(out, tuple) else out
    return "".join(getattr(b, "text", "") for b in blocos)


def test_mcp_traz_os_campos_novos_sem_dado_de_contato_nem_de_pessoa(cenario):
    modo, novo = cenario
    chamadas = {"operadora_grupo": {"cnpj": CNPJ_A, "date": T1}, "grupo_perfil": {"grupo_id": GRUPO, "blocos": ["relacoes", "tecnico"], "date": T1},
                "operadora_detalhe": {"cnpj": CNPJ_A, "date": T1}, "asn_detalhe": {"asn": ASN_B, "date": T1}}
    textos = {n: _tool(n, a) for n, a in chamadas.items()}
    for n, t in textos.items():
        assert not SENSIVEL.findall(t), n
    g = json.loads(textos["operadora_grupo"])
    assert {"membros", "graus", "somas_fortes"} <= set(g) and g["membros"] and g["membros_total"] == len(g["membros"])
    assert {"membros", "graus", "somas_fortes"} <= set(json.loads(textos["grupo_perfil"]))
    d = json.loads(textos["operadora_detalhe"])
    assert any(v["vinculo"] == "grupo" and v["grau"] for v in d["scm"]["asns_vinculados"]) if "scm" in d else "grupo" in textos["operadora_detalhe"]
    assert any(x["asn"] == ASN_A and x["grau"] for x in json.loads(textos["asn_detalhe"])["same_grupo_asns"])
