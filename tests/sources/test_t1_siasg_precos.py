# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — preços homologados do Compras.gov.br (módulo de pesquisa de preço): primeira carga, janela deslizante, releitura completa, lista branca, número de controle do
PNCP com reconsulta espaçada e parada por bloqueio, sem rede (respx)."""
import json
from pathlib import Path

import httpx
import pytest
import respx

from core import siasg_precos
from core.common import read_json_gz
from sources.siasg_precos import collect as fonte

CFG = {"inicio": "2021-01-01", "janela_dias": 120, "releitura_completa_dias": 30, "tamanho_pagina": 500, "espera_s": 0, "orcamento_requisicoes": 100,
       "tempo_max_s": 600, "falhas_seguidas_max": 8, "paginas_max_por_consulta": 10, "pncp": {"por_rodada": 10, "reconsulta_sem_resposta_dias": 30},
       "codigos": {26484: {"nome": "ACESSO A INTERNET VIA CABO", "grupo": "link_cabo", "preco_mbps": True, "classe": "internet_nao_especificada"},
                   26506: {"nome": "SERVICO DE LINK VIA CABO", "grupo": "link_cabo", "preco_mbps": True, "classe": "internet_nao_especificada"}}}


@pytest.fixture
def api(fx):
    """Simula a API; devolve a lista de (caminho, parâmetros) pedidos. `api.estado["modo"]` troca o comportamento (ok, 403); `sem_900003` tira um item da fonte."""
    class Pedidos(list):
        estado: dict

    pedidos = Pedidos()
    estado = {"modo": "ok", "sem_900003": False}

    def js(nome):
        return json.loads(fx("siasg_precos", nome).read_text(encoding="utf-8"))

    def despachar(request: httpx.Request):
        p = dict(request.url.params)
        c = request.url.path
        pedidos.append((c, p))
        assert "arandurape" in request.headers["user-agent"].lower()
        if estado["modo"] == "403":
            return httpx.Response(403, text="forbidden")
        if c == siasg_precos.ENDPOINT_PRECOS:
            assert p["tamanhoPagina"] == "500" and p["dataCompraInicio"] and p["dataCompraFim"]
            if p["codigoItemCatalogo"] != "26484":
                return httpx.Response(200, json=js("precos_vazio.json"))
            d = js(f"precos_26484_{p['pagina']}.json")
            if estado["sem_900003"]:
                d["resultado"] = [r for r in d["resultado"] if r["idItemCompra"] != 900003]
            return httpx.Response(200, json=d)
        if c == siasg_precos.ENDPOINT_ITENS_PNCP:
            assert p["tipo"] == "idCompra" and len(p["codigo"]) == 17
            if p["codigo"] == "99000105000012026":
                return httpx.Response(200, json=js("pncp_99000105000012026.json"))
            return httpx.Response(200, json={"resultado": [], "totalRegistros": 0, "totalPaginas": 0, "paginasRestantes": 0})
        raise AssertionError(c)

    with respx.mock(base_url=siasg_precos.FONTE_URL, assert_all_called=False) as m:
        m.route().mock(side_effect=despachar)
        pedidos.estado = estado
        yield pedidos


def _doc(base, d):
    return read_json_gz(base / "normalized" / d / "summary" / "siasg_precos.json.gz")


def _run(base, log, d, **kw):
    kw.setdefault("cfg", CFG)
    kw.setdefault("espera_s", 0)
    return fonte.run(d, base, log, **kw)


def _precos(api):
    return [p for c, p in api if c == siasg_precos.ENDPOINT_PRECOS]


def test_primeira_carga_le_tudo_desde_o_inicio_com_lista_branca(base, log, api):
    m = _run(base, log, "2026-12-06")
    assert {p["dataCompraInicio"] for p in _precos(api)} == {"2021-01-01"} and {p["dataCompraFim"] for p in _precos(api)} == {"2026-12-06"}
    assert [p["pagina"] for p in _precos(api) if p["codigoItemCatalogo"] == "26484"] == ["1", "2"]
    doc = _doc(base, "2026-12-06")
    assert sorted(doc["itens"]) == ["900001", "900002", "900003", "900005"]          # 900004 tem fornecedor pessoa física: fora
    assert m["descartados_sem_cnpj"] == 1 and m["itens_novos"] == 4 and m["codigos_relidos_inteiros"] == 2
    texto = json.dumps(doc, ensure_ascii=False)
    assert "EMPRESA SINTETICA" not in texto and "FULANO" not in texto and "52998224725" not in texto and "nomeFornecedor" not in texto
    it = doc["itens"]["900003"]
    assert it["compra"] == "09900020600012025" and len(it["cnpj"]) == 14 and it["lido_em"] == "2026-12-06"
    assert set(it) == {"id", "compra", "item", "forma", "modalidade", "criterio", "codigo", "descricao", "unidade", "sigla_unidade", "quantidade", "preco_unitario", "desconto",
                       "cnpj", "uasg", "uasg_nome", "orgao", "orgao_nome", "ibge", "municipio", "uf", "poder", "esfera", "data_compra", "data_resultado", "objeto", "detalhe",
                       "atualizado", "lido_em"}
    assert doc["itens"]["900001"]["detalhe"].startswith("Acesso a Internet Via Cabo link dedicado de 200 Mbps")      # texto inteiro no normalizado
    assert doc["por_codigo"]["26484"]["completa_em"] == "2026-12-06" and doc["por_codigo"]["26506"]["total_ultima_consulta"] == 0
    assert doc["ultima_execucao"]["requisicoes_gastas"] == len(api)


def test_rodada_seguinte_usa_a_janela_e_herda_o_resto(base, log, api):
    _run(base, log, "2026-12-06")
    api.clear()
    api.estado["sem_900003"] = True
    m = _run(base, log, "2026-12-07")
    assert {p["dataCompraInicio"] for p in _precos(api)} == {"2026-08-09"}              # 120 dias
    doc = _doc(base, "2026-12-07")
    assert "900003" in doc["itens"] and doc["itens"]["900003"]["lido_em"] == "2026-12-06"   # fora da janela: herdado com a data da leitura
    assert m["removidos"] == 0 and m["itens_novos"] == 0 and m["codigos_relidos_inteiros"] == 0


def test_releitura_completa_depois_do_intervalo_tira_o_que_a_fonte_nao_devolve(base, log, api):
    _run(base, log, "2026-12-06")
    api.clear()
    api.estado["sem_900003"] = True
    m = _run(base, log, "2027-01-05")                                                   # 30 dias depois
    assert {p["dataCompraInicio"] for p in _precos(api)} == {"2021-01-01"}
    assert "900003" not in _doc(base, "2027-01-05")["itens"] and m["removidos"] == 1


def test_numero_do_pncp_prioriza_compra_com_observacao_e_espaca_a_reconsulta(base, log, api, monkeypatch):
    monkeypatch.setattr(fonte, "_utilizavel", lambda: (lambda it: it["id"] == "900005"))
    _run(base, log, "2026-12-06")
    pncp = [p["codigo"] for c, p in api if c == siasg_precos.ENDPOINT_ITENS_PNCP]
    assert pncp[0] == "99000105000042026"                                               # a compra com observação utilizável vem primeiro
    assert set(pncp) == {"99000105000042026", "99000105000012026", "09900020600012025"}
    doc = _doc(base, "2026-12-06")
    assert doc["pncp"]["99000105000012026"] == {"numero": "11000000000191-1-000101/2026", "em": "2026-12-06"}
    assert doc["pncp"]["09900020600012025"] == {"numero": None, "em": "2026-12-06"}
    api.clear()
    _run(base, log, "2026-12-07")
    assert not [p for c, p in api if c == siasg_precos.ENDPOINT_ITENS_PNCP]              # com número ou sem resposta há menos de 30 dias: nada
    assert _doc(base, "2026-12-07")["pncp"]["99000105000012026"]["numero"]
    assert fonte.fila_pncp(doc["itens"], doc["pncp"], "2027-01-06", 30) == ["99000105000042026", "09900020600012025"]


def test_bloqueio_para_a_rodada_e_grava_o_que_tinha(base, log, api):
    _run(base, log, "2026-12-06")
    api.estado["modo"] = "403"
    api.clear()
    m = _run(base, log, "2026-12-07")
    assert m["bloqueio"] and "403" in m["parada"] and len(api) == 1
    assert len(_doc(base, "2026-12-07")["itens"]) == 4


def test_orcamento_esgotado_nao_marca_releitura_completa(base, log, api):
    m = _run(base, log, "2026-12-06", orcamento_requisicoes=1)
    doc = _doc(base, "2026-12-06")
    assert m["requisicoes_gastas"] == 1 and "orçamento" in m["parada"]
    assert "26506" not in doc["por_codigo"] and "completa_em" not in (doc["por_codigo"].get("26484") or {})


def test_id_compra_modalidade_e_cpf():
    assert siasg_precos.id_compra("9900020600012025") == "09900020600012025" and siasg_precos.id_compra("99000105000012026") == "99000105000012026"
    assert siasg_precos.id_compra("123456789012345678") is None and siasg_precos.id_compra(None) is None
    assert siasg_precos.modalidade("99000105000012026") == {"codigo": 5, "rotulo": "pregão", "natureza": "inferida"}
    assert siasg_precos.modalidade("99000199000012026")["rotulo"] == "código 99" and siasg_precos.modalidade(None) is None
    assert siasg_precos.item_compacto({"idItemCompra": 1, "niFornecedor": "52998224725"}) is None
    assert siasg_precos.numero_pncp([{"numeroControlePNCPCompra": None}, {"idContratacaoPNCP": "X-1-000001/2026"}]) == "X-1-000001/2026"


def test_config_do_repositorio_tem_os_21_codigos():
    cod = siasg_precos.codigos()
    assert len(cod) == 21 and all(v.get("nome") and v.get("grupo") for v in cod.values())
    assert {c for c, v in cod.items() if not v["preco_mbps"]} == {26166, 26344, 26387, 26379, 25755, 24783}


def test_nomes_dos_codigos_catser_nao_saem_truncados():
    """O mapeamento da lista é em linha: vírgula num valor sem aspas o cortava ("... SMP (VOZ"). Nome com parêntese aberto é nome cortado."""
    import yaml
    cod = yaml.safe_load((Path(__file__).resolve().parents[2] / "config" / "siasg_precos.yaml").read_text(encoding="utf-8"))["codigos"]
    assert cod[26387]["nome"] == "PACOTE DE SERVICOS SMP (VOZ, DADOS, SMS, ETC)"
    for c, d in cod.items():
        n = d["nome"]
        assert n.count("(") == n.count(")") and n == n.strip() and not n.endswith((",", "-", "/")), f"{c}: nome truncado: {n!r}"
