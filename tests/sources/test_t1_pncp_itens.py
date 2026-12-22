# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — PNCP (`pncp_contratacoes`), frentes de itens, resultados e histórico, sem rede (respx): paginação de itens, item sigiloso sem valor estimado, resultado de
pessoa física descartado e contado, nome do fornecedor nunca gravado, recuo e revisita, revogada não lida, abertas primeiro, teto da reconciliação, histórico para trás
com orçamento e retomada, 429 na rota de itens e o booleano `via_compras_gov`."""
import datetime as _dt
import gzip
import json
import re

import httpx
import pytest
import respx

from core import pncp
from core.common import write_json_gz
from sources.pncp_contratacoes import collect as fonte

AGORA = _dt.datetime(2026, 12, 6, 15, 0, tzinfo=_dt.timezone.utc)
DATA = "2026-12-06"
_ITENS = re.compile(r"^/api/pncp/v1/orgaos/(\d{14})/compras/(\d+)/(\d+)/itens(?:/(\d+)/resultados)?$")
PROIBIDOS = ("NAO PODE SER GRAVAD", "12345678909", "INFORMACAO COMPLEMENTAR FICTICIA DO ITEM", "PATRIMONIO-FICTICIO", "nomeRazaoSocialFornecedor", "PLATAFORMA FICTICIA")


def _cfg(**mud):
    cfg = fonte.carregar_config()
    cfg["publicacao"] = {**cfg["publicacao"], "modalidades": [6], "dias_iniciais": 3}
    cfg["proposta"] = {**cfg["proposta"], "modalidades": [7], "por_uf": []}
    cfg["itens"] = {**cfg["itens"], "tamanho_pagina": 2}
    cfg["historico"] = {"ate": None, "modalidades": [6]}
    for k, v in mud.items():
        cfg[k] = v
    return cfg


def _ler_norm(base, d=DATA):
    return json.loads(gzip.open(base / "normalized" / d / "summary" / "pncp_contratacoes.json.gz", "rt", encoding="utf-8").read())


@pytest.fixture
def api(fx):
    """Consulta: 204 (ou `publicacao_p1` no dia de `api.dia_publicado`); integração: itens em duas páginas de 2 e resultados dos itens 1 e 2. `api.modo`: "final"
    (item 3 fracassado na releitura), "429_itens", "404:<cnpj>"."""
    class Pedidos(list):
        modo: set
        dia_publicado = None

    pedidos = Pedidos()
    pedidos.modo = set()

    def js(nome):
        return json.loads(fx("pncp_contratacoes", nome).read_text(encoding="utf-8"))

    def despachar(request: httpx.Request):
        p = dict(request.url.params)
        caminho = request.url.path
        pedidos.append((caminho, p))
        assert "arandurape" in request.headers["user-agent"].lower()
        m = _ITENS.match(caminho)
        if m:
            if "429_itens" in pedidos.modo:
                return httpx.Response(429, text="too many requests")
            if f"404:{m.group(1)}" in pedidos.modo:
                return httpx.Response(404, json={"message": "não encontrado"})
            if m.group(4):
                if "404_res" in pedidos.modo:
                    return httpx.Response(404, json={"message": "não encontrado"})
                n = int(m.group(4))
                return httpx.Response(200, json=js(f"resultados_item{n}.json") if n in (1, 2) else [])
            assert p["tamanhoPagina"] == "2"
            pagina = int(p["pagina"])
            if pagina == 1:
                return httpx.Response(200, json=js("itens_p1.json"))
            if pagina == 2:
                return httpx.Response(200, json=js("itens_p2_final.json" if "final" in pedidos.modo else "itens_p2.json"))
            return httpx.Response(200, json=[])
        assert p["tamanhoPagina"] == "50"
        if caminho == pncp.ENDPOINT_PUBLICACAO and p["dataInicial"] == pedidos.dia_publicado:
            d = js("publicacao_p1.json")
            d["totalPaginas"] = 1
            return httpx.Response(200, json=d)
        return httpx.Response(204)

    with respx.mock(base_url=pncp.BASE_URL, assert_all_called=False) as m:
        m.route().mock(side_effect=despachar)
        yield pedidos


def _reg(fx, seq: int, enc, sit: int = pncp.DIVULGADA, pub: str = "2026-11-10T09:00:00") -> dict:
    """Contratação de telecom já guardada (formato do normalizado), montada do registro sintético da consulta."""
    r = json.loads(fx("pncp_contratacoes", "publicacao_p1.json").read_text(encoding="utf-8"))["data"][0]
    r = {**r, "sequencialCompra": seq, "numeroControlePNCP": f"11222333000181-1-{seq:06d}/2026", "dataEncerramentoProposta": enc, "situacaoCompraId": sit, "dataPublicacaoPncp": pub}
    return pncp.registro_compacto(r, "2026-11-10T12:00:00Z", {"classe": "internet_dedicada", "classes": ["internet_dedicada"], "marcadores": []}, via=False)


def _semear(base, regs, d="2026-12-05", **extra):
    write_json_gz(base / "normalized" / d / "summary" / "pncp_contratacoes.json.gz",
                  {"fetched_at": f"{d}T20:00:00Z", "contratacoes": {r["numero_controle"]: r for r in regs}, "publicacao_inicio": {"6": "2026-12-04", "8": "2026-12-04"}, **extra})


def _rodar(base, log, cfg=None, agora=AGORA, date=DATA, **kw):
    return fonte.run(date, base, log, cfg=cfg or _cfg(), agora=lambda: agora, dormir=lambda s: None, gravar_cache=False, **kw)


def test_itens_paginados_resultado_de_pessoa_fisica_descartado_e_sigiloso_sem_valor(api, base, log, fx):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])                  # encerrou há 16 dias: o primeiro recuo (7) já venceu
    m = _rodar(base, log)
    reg = _ler_norm(base)["contratacoes"]["11222333000181-1-000001/2026"]
    assert [it["numero"] for it in reg["itens"]] == [1, 2, 3]
    paginas = [p["pagina"] for c, p in api if _ITENS.match(c) and not c.endswith("resultados")]
    assert paginas == ["1", "2"]                                            # a página 2 veio com menos de 2 itens: fim
    assert [c for c, _ in api if c.endswith("resultados")] == [f"/api/pncp/v1/orgaos/11222333000181/compras/2026/1/itens/{n}/resultados" for n in (1, 2)]
    it1, it2, it3 = reg["itens"]
    assert it1["valor_unitario_estimado"] == 1500.0 and it1["catalogo_id"] == 1 and it1["codigo_catalogo"] == "26484" and it1["descricao"].startswith("Acesso a Internet")
    assert it2["sigiloso"] and it2["valor_unitario_estimado"] is None and it2["valor_total_estimado"] is None
    assert [r["cnpj"] for r in it1["resultados"]] == ["22333444000181"] and it1["resultados_descartados"] == {"pessoa_fisica": 1, "sem_cnpj": 1}
    assert it2["resultados"][0]["natureza_juridica_id"] == "2135" and it3["resultados"] is None
    assert m["itens"]["descartados_pessoa_fisica"] == 1 and m["itens"]["descartados_sem_cnpj"] == 1 and m["itens"]["resultados_pj"] == 2 and m["itens"]["visitas"] == 1
    assert reg["visitas"] == 1 and reg["resultados_lidos_em"] == "2026-12-06T15:00:00Z" and reg["proxima_visita"] == "2026-12-11"      # 20/11 + 21 dias
    texto = gzip.open(base / "normalized" / DATA / "summary" / "pncp_contratacoes.json.gz", "rt", encoding="utf-8").read()
    for proibido in PROIBIDOS:
        assert proibido not in texto
    assert m["requisicoes_rapidas_gastas"] == 4 and m["frentes"]["itens"]["requisicoes_rapidas"] == 4


def test_pausa_minima_de_1_s_tambem_nas_rotas_rapidas(api, base, log, fx):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    pausas = []
    fonte.run(DATA, base, log, cfg=_cfg(intervalo_rapido_s=0.2), agora=lambda: AGORA, dormir=pausas.append, relogio=lambda: 0.0, gravar_cache=False)
    assert pausas and min(pausas) >= 1.0                                    # o piso do projeto vale mesmo se a configuração pedir menos


def test_revisita_so_quando_vence_e_para_com_os_itens_finais(api, base, log, fx):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    _rodar(base, log)
    api.clear()
    _rodar(base, log, agora=AGORA + _dt.timedelta(days=2), date="2026-12-08")
    assert not [c for c, _ in api if _ITENS.match(c)]                       # próxima visita em 11/12: nada lido
    api.clear()
    api.modo.add("final")
    m = _rodar(base, log, agora=AGORA + _dt.timedelta(days=6), date="2026-12-12")
    reg = _ler_norm(base, "2026-12-12")["contratacoes"]["11222333000181-1-000001/2026"]
    assert [p["pagina"] for c, p in api if _ITENS.match(c)] == ["1", "2"]   # os itens são relidos
    assert not [c for c, _ in api if c.endswith("resultados")]              # itens 1 e 2 homologados, sem mudança desde a leitura: resultados não relidos
    assert reg["visitas"] == 2 and reg["proxima_visita"] is None and reg["revisita_encerrada"] == "itens_finais"
    assert [r["cnpj"] for r in reg["itens"][0]["resultados"]] == ["22333444000181"]       # o resultado lido antes é preservado na releitura dos itens
    assert m["itens"]["revisita_encerrada_itens_finais"] == 1


def test_revogada_nao_e_lida_e_idade_maxima_encerra_a_revisita(api, base, log, fx):
    velha = _reg(fx, 2, "2025-11-20T10:00:00", pub="2025-11-10T09:00:00")
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00", sit=pncp.REVOGADA), velha])
    _rodar(base, log)
    cs = _ler_norm(base)["contratacoes"]
    assert cs["11222333000181-1-000001/2026"]["itens"] is None
    assert not [c for c, _ in api if "/compras/2026/1/" in c]
    v = cs[velha["numero_controle"]]                                         # encerrou há 381 dias: uma visita (a primeira) e acabou
    assert v["visitas"] == 1 and v["proxima_visita"] is None and v["revisita_encerrada"] == "idade_maxima"


def test_abertas_primeiro_e_itens_sem_resultado_antes_do_encerramento(api, base, log, fx):
    fechada, aberta = _reg(fx, 1, "2026-11-20T10:00:00", pub="2026-11-15T09:00:00"), _reg(fx, 2, "2026-12-20T10:00:00", pub="2026-11-01T09:00:00")
    _semear(base, [fechada, aberta])
    cfg = _cfg(requisicoes_rapidas_max=2)
    m = _rodar(base, log, cfg=cfg)
    cs = _ler_norm(base)["contratacoes"]
    assert [c for c, _ in api if _ITENS.match(c)] == ["/api/pncp/v1/orgaos/11222333000181/compras/2026/2/itens"] * 2      # a aberta vem primeiro
    assert cs[aberta["numero_controle"]]["itens"] and cs[aberta["numero_controle"]].get("visitas") is None
    assert cs[fechada["numero_controle"]]["itens"] is None and m["parada"] == "orçamento de 2 requisições esgotado"
    assert m["estado_itens"]["com_itens"] == 1 and m["estado_itens"]["sem_itens"] == 1 and m["estado_itens"]["outras_plataformas"] == 2


def test_404_na_rota_de_itens_espera_antes_de_tentar_de_novo(api, base, log, fx):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    api.modo.add("404:11222333000181")
    m = _rodar(base, log)
    reg = _ler_norm(base)["contratacoes"]["11222333000181-1-000001/2026"]
    assert reg["itens"] is None and reg["itens_erro"] == "http_404" and m["itens"]["itens_falhas"] == 1 and m["parada"] is None
    api.clear()
    _rodar(base, log, agora=AGORA + _dt.timedelta(days=1), date="2026-12-07")
    assert not [c for c, _ in api if _ITENS.match(c)]                       # `reler_apos_falha_dias` (3) ainda não passou


def test_404_nos_resultados_nao_trava_a_agenda(api, base, log, fx, monkeypatch):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    api.modo.add("404_res")
    m = _rodar(base, log)
    reg = _ler_norm(base)["contratacoes"]["11222333000181-1-000001/2026"]
    assert m["itens"]["resultados_falhas"] == 2 and reg["visitas"] == 1 and reg["proxima_visita"] == "2026-12-11"
    assert reg["itens"][0]["resultados"] == [] and reg["itens"][0]["resultados_erro"] == "http_404"


def test_429_na_rota_de_itens_encerra_a_rodada_e_grava_o_que_leu(api, base, log, fx, monkeypatch):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    api.modo.add("429_itens")
    m = _rodar(base, log)
    # 429 sem Retry-After: três esperas (120, 240, 480 s) e a mesma requisição de novo; a quarta espera passaria do teto e encerra a rodada por limite
    assert m["limite_429"] and not m["bloqueio"] and "429" in m["parada"] and sum(1 for c, _ in api if _ITENS.match(c)) == 4
    assert "11222333000181-1-000001/2026" in _ler_norm(base)["contratacoes"] and m["frentes"]["itens"]["parada"].startswith("HTTP 429")
    monkeypatch.setattr(fonte, "run", lambda *a, **k: {"bloqueio": True})
    monkeypatch.setattr(fonte, "data_dir", lambda: base)
    assert fonte.main(["--date", DATA]) == 3


def test_teto_da_reconciliacao_deixa_orcamento_para_as_frentes_seguintes(api, base, log, fx):
    _semear(base, [_reg(fx, 1, "2026-11-20T10:00:00")])
    cfg = _cfg(proposta={**fonte.carregar_config()["proposta"], "modalidades": [6], "por_uf": [6]}, historico={"ate": "2026-11-01", "modalidades": [6]})
    m = _rodar(base, log, cfg=cfg, requisicoes=10)
    f = m["frentes"]
    assert f["publicacao"]["requisicoes"] == 3                              # 04, 05 e 06/12
    assert f["proposta"]["requisicoes"] == 4 and f["proposta"]["parada"] == "teto da frente: 70% das requisições da rodada"
    assert f["itens"]["requisicoes_rapidas"] == 4 and f["historico"]["requisicoes"] == 3 and m["parada"] == "orçamento de 10 requisições esgotado"
    assert _ler_norm(base)["historico"] == {"6": "2026-12-01"}


def test_historico_anda_para_tras_com_orcamento_retoma_e_devolve_a_sobra(api, base, log, fx):
    api.dia_publicado = "20261202"
    cfg = _cfg(historico={"ate": "2026-12-01", "modalidades": [6]})
    m1 = _rodar(base, log, cfg=cfg, requisicoes=5)                         # sem estado: começa nos últimos 3 dias (04 a 06/12)
    n1 = _ler_norm(base)
    assert m1["historico"]["dias_completos"] == 1 and n1["historico"] == {"6": "2026-12-03"} and not m1["historico"]["completo"]
    assert n1["dias_lidos"] == {"6": [["2026-12-03", "2026-12-05"]]}         # o dia corrente nunca fica completo
    assert [k for k in n1["fatias"] if k.startswith("historico:")] == ["historico:6:2026-12-02:BR"]       # dia completo não deixa fatia; só o seguinte, ainda sem leitura
    api.clear()
    m2 = _rodar(base, log, cfg=cfg, agora=AGORA + _dt.timedelta(hours=3), requisicoes=20)
    n2 = _ler_norm(base)
    assert n2["historico"] == {"6": "2026-12-01"} and m2["historico"]["completo"] and n2["dias_lidos"] == {"6": [["2026-12-01", "2026-12-05"]]}
    datas = [p["dataInicial"] for c, p in api if c == pncp.ENDPOINT_PUBLICACAO]
    assert datas == ["20261206", "20261202", "20261201"]
    assert 1 in {int(k.split("-")[2].split("/")[0]) for k in n2["contratacoes"]}        # telecom do dia 02/12, guardada pelo histórico
    assert sum(1 for c, _ in api if c == pncp.ENDPOINT_PROPOSTA) == 1                   # a sobra volta para a reconciliação, que não relê a fatia já lida na rodada
    assert m2["frentes"]["proposta"]["requisicoes"] == 1


def test_carga_inicial_le_o_historico_sem_teto_ate_n_dias_e_nao_o_da_por_completo(api, base, log, fx):
    api.dia_publicado = "20261202"
    cfg = _cfg(historico={"ate": "2026-11-01", "modalidades": [6]})
    m = _rodar(base, log, cfg=cfg, carga_inicial_dias=5)                    # hoje 06/12: a carga vai até 02/12; a publicação já leu 04 a 06/12
    n = _ler_norm(base)
    assert n["historico"] == {"6": "2026-12-02"} and m["historico"]["dias_completos"] == 2 and not m["historico"]["completo"]
    assert n["dias_lidos"] == {"6": [["2026-12-02", "2026-12-05"]]}
    f = m["frentes"]
    assert f["historico"]["teto"] is None and f["itens"]["teto"] is None and f["resultados"]["teto"] is None and f["proposta"]["teto"] is None
    ordem = [c for c, _ in api if c in (pncp.ENDPOINT_PUBLICACAO, pncp.ENDPOINT_PROPOSTA)]
    assert ordem.index(pncp.ENDPOINT_PROPOSTA) > len([c for c in ordem if c == pncp.ENDPOINT_PUBLICACAO]) - 1     # a reconciliação só depois de todo o histórico
    assert 1 in {int(k.split("-")[2].split("/")[0]) for k in n["contratacoes"]}        # telecom do dia 02/12, com itens lidos na mesma rodada
    api.clear()
    m2 = _rodar(base, log, cfg=cfg, agora=AGORA + _dt.timedelta(hours=3), requisicoes=4)          # rodada normal depois: o histórico segue de onde a carga parou
    assert _ler_norm(base)["historico"]["6"] < "2026-12-02" and not m2["historico"]["completo"]


def test_via_compras_gov_pelo_nome_da_plataforma_ou_pelo_host():
    cg = fonte.carregar_config()["compras_gov"]
    via = lambda r: pncp.via_compras_gov(r, cg["usuario_nome"], cg["hosts"])        # noqa: E731
    assert via({"usuarioNome": "Compras.gov.br"}) is True
    assert via({"usuarioNome": "Outra plataforma", "linkSistemaOrigem": "https://cnetmobile.estaleiro.serpro.gov.br/comprasnet-web/x"}) is True
    assert via({"usuarioNome": "Plataforma estadual", "linkSistemaOrigem": "https://sistema.comprasnet.se.gov.br/x"}) is False
    assert via({}) is None and via({"linkSistemaOrigem": "javascript:alert(1)"}) is None


def test_resultado_compacto_so_pessoa_juridica_com_cnpj_valido():
    assert pncp.resultado_compacto({"niFornecedor": "12345678909", "tipoPessoa": "PJ"}) == (None, "pessoa_fisica")      # 11 dígitos é CPF, diga o tipo o que disser
    assert pncp.resultado_compacto({"niFornecedor": "22333444000181", "tipoPessoa": "PF"}) == (None, "pessoa_fisica")
    assert pncp.resultado_compacto({"niFornecedor": "22333444000182", "tipoPessoa": "PJ"}) == (None, "sem_cnpj")
    assert pncp.resultado_compacto({"niFornecedor": "EX123", "tipoPessoa": "PE"}) == (None, "sem_cnpj")
    ok, motivo = pncp.resultado_compacto({"niFornecedor": "22.333.444/0001-81", "tipoPessoa": "PJ", "nomeRazaoSocialFornecedor": "X", "situacaoCompraItemResultadoId": 2})
    assert motivo is None and ok["cnpj"] == "22333444000181" and ok["cancelado"] and "X" not in json.dumps(ok)
