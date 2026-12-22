# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — PNCP (`pncp_contratacoes`), sem rede (respx): as duas frentes, 204, 500 com queda para UF a UF, retomada do rodízio, parada em 429, prazo total, lista branca,
valor zero como ausente, situações 2/3/4, encerramento passado, link inválido, ausência na consulta de propostas em aberto, retenção e o estado atual em `cache/`."""
import datetime as _dt
import gzip
import json

import httpx
import pytest
import respx

from core import licitacoes_abertas, pncp
from core.common import write_json_gz
from sources.pncp_contratacoes import collect as fonte

AGORA = _dt.datetime(2026, 12, 6, 15, 0, tzinfo=_dt.timezone.utc)          # 12:00 em Brasília
DATA = "2026-12-06"


def _cfg(**mud):
    cfg = fonte.carregar_config()
    cfg["publicacao"] = {**cfg["publicacao"], "modalidades": [6], "dias_iniciais": 3}
    cfg["proposta"] = {**cfg["proposta"], "modalidades": [6, 7], "por_uf": [6]}
    cfg.pop("frentes", None)                     # só as duas frentes da consulta; itens, resultados e histórico em `test_t1_pncp_itens.py`
    for k, v in mud.items():
        cfg[k] = v
    return cfg


def _ler_norm(base, d=DATA):
    return json.loads(gzip.open(base / "normalized" / d / "summary" / "pncp_contratacoes.json.gz", "rt", encoding="utf-8").read())


def _seq(nc: str) -> int:
    return int(nc.split("-")[2].split("/")[0])


@pytest.fixture
def api(fx):
    """Simula a API de consulta; `api.modo` liga os cenários (500 na publicação nacional, 500 na proposta nacional, 429, SP sem a contratação 10)."""
    class Pedidos(list):
        modo: set

    pedidos = Pedidos()
    pedidos.modo = set()

    def js(nome, **troca):
        d = json.loads(fx("pncp_contratacoes", nome).read_text(encoding="utf-8"))
        d.update(troca)
        return d

    def despachar(request: httpx.Request):
        p = dict(request.url.params)
        caminho = request.url.path
        pedidos.append((caminho, p))
        assert "arandurape" in request.headers["user-agent"].lower()
        assert p["tamanhoPagina"] == "50"
        if "429" in pedidos.modo and caminho == pncp.ENDPOINT_PROPOSTA:
            return httpx.Response(429, text="too many requests")
        if "429_uma_vez" in pedidos.modo and caminho == pncp.ENDPOINT_PROPOSTA and not getattr(pedidos, "ja_429", False):
            pedidos.ja_429 = True
            return httpx.Response(429, headers={"Retry-After": "30"}, text="too many requests")
        mod, uf, pagina = int(p["codigoModalidadeContratacao"]), p.get("uf"), int(p["pagina"])
        if caminho == pncp.ENDPOINT_PUBLICACAO:
            assert p["dataInicial"] == p["dataFinal"]
            if p["dataInicial"] == "20261205" and uf is None and "500_pub" in pedidos.modo:
                return httpx.Response(500, json=js("erro_500.json"))
            if p["dataInicial"] == "20261205" and uf == "SC":
                return httpx.Response(200, json=js("publicacao_p1.json", totalPaginas=1))
            if p["dataInicial"] == "20261204" and uf is None:
                return httpx.Response(200, json=js(f"publicacao_p{pagina}.json"))
            return httpx.Response(204)
        assert caminho == pncp.ENDPOINT_PROPOSTA and p["dataFinal"] in ("20270306", "20270307")      # horizonte de 90 dias a partir do dia da rodada
        if mod == 6 and uf == "SC":                    # as publicadas em aberto também constam na consulta de propostas em aberto da UF
            return httpx.Response(200, json=js("publicacao_p1.json", totalPaginas=1, data=js("publicacao_p1.json")["data"] + js("publicacao_p2.json")["data"]))
        if mod == 6 and uf == "SP":
            d = js("proposta_uf_p1.json")
            if "sp_sem_10" in pedidos.modo:
                d["data"] = [r for r in d["data"] if r["sequencialCompra"] != 10]
            return httpx.Response(200, json=d)
        if mod == 7 and uf is None:
            if "500_prop" in pedidos.modo:
                return httpx.Response(500, json=js("erro_500.json"))
            return httpx.Response(200, json=js("proposta_nacional_p1.json"))
        if mod == 7 and uf == "MG":
            return httpx.Response(200, json=js("proposta_nacional_p1.json"))
        return httpx.Response(204)

    with respx.mock(base_url=pncp.BASE_URL, assert_all_called=False) as m:
        m.route().mock(side_effect=despachar)
        yield pedidos


def _rodar(base, log, cfg=None, agora=AGORA, **kw):
    return fonte.run(DATA, base, log, cfg=cfg or _cfg(), agora=lambda: agora, dormir=lambda s: None, **kw)


def test_primeira_rodada_guarda_so_telecom_pela_lista_branca(api, base, log):
    m = _rodar(base, log)
    norm = _ler_norm(base)
    regs = {_seq(k): v for k, v in norm["contratacoes"].items()}
    assert sorted(regs) == [1, 3, 4, 10, 11, 12, 13, 20]                           # 2, 5 e 14 são fora de telecom: só contados
    assert m["registros_lidos"] == 11 and m["contagens"]["classe"]["fora_telecom"] == 3 and m["telecom_lidos"] == 8
    texto = json.dumps(norm, ensure_ascii=False)
    for proibido in ("INFORMACAO COMPLEMENTAR FICTICIA", "PLATAFORMA FICTICIA", "PROCESSO-FICTICIO", "informacaoComplementar", "usuarioNome", "amparoLegal"):
        assert proibido not in texto
    r1 = regs[1]
    assert r1["valor_estimado"] is None and r1["cnpj"] == "11222333000181" and r1["esfera"] == "municipal" and r1["classe"] == "internet_nao_especificada"
    assert r1["encerramento_propostas"] == "2026-12-20T10:00:00" and r1["lida_em"] == "2026-12-06T15:00:00Z" and r1["itens"] is None and r1["vista_em_aberto_em"] == r1["lida_em"]
    assert regs[3]["link_origem"] is None and regs[10]["link_origem"] is None                        # ftp: e javascript: não passam
    assert regs[20]["valor_estimado"] == 250000.5 and regs[20]["link_origem"].startswith("https://")
    assert regs[10]["vista_em_aberto_em"] == "2026-12-06T15:00:00Z" and regs[10]["marcadores"] == ["anti_ddos"] and regs[10]["srp"] is True
    assert (regs[11]["situacao_id"], regs[12]["situacao_id"], regs[4]["situacao_id"]) == (pncp.REVOGADA, pncp.ANULADA, pncp.SUSPENSA)
    assert m["parada"] is None and not m["bloqueio"] and m["requisicoes_gastas"] == len(api)


def test_204_e_pagina_vazia_e_fatia_lida(api, base, log):
    _rodar(base, log)
    f = _ler_norm(base)["fatias"]
    assert f["proposta:6:AC"]["lida_em"] == "2026-12-06T15:00:00Z" and f["proposta:6:AC"]["total"] == 0 and f["proposta:6:AC"]["contagem"]["lidos"] == 0
    assert f["proposta:6:SP"]["total"] == 5 and f["proposta:6:SP"]["contagem"]["classe"]["fora_telecom"] == 1
    assert len([k for k in f if k.startswith("proposta:6:")]) == 27 and "proposta:7:BR" in f


def test_publicacao_dia_a_dia_com_o_dia_corrente_pendente(api, base, log):
    _rodar(base, log)
    norm = _ler_norm(base)
    f = norm["fatias"]
    assert f["publicacao:6:2026-12-04:BR"]["completa"] and f["publicacao:6:2026-12-04:BR"]["paginas"] == 2
    assert f["publicacao:6:2026-12-05:BR"]["completa"]
    hoje = f["publicacao:6:2026-12-06:BR"]
    assert not hoje["completa"] and hoje["em_curso"]["proxima_pagina"] == 1
    assert norm["publicacao_inicio"] == {"6": "2026-12-04"} and norm["ultima_execucao"]["dias_publicacao_completos"] == 2
    paginas = [(p["dataInicial"], int(p["pagina"])) for c, p in api if c == pncp.ENDPOINT_PUBLICACAO]
    assert paginas == [("20261204", 1), ("20261204", 2), ("20261205", 1), ("20261206", 1)]


def test_500_na_publicacao_nacional_cai_para_uf_a_uf(api, base, log):
    api.modo.add("500_pub")
    m = _rodar(base, log)
    f = _ler_norm(base)["fatias"]
    nac = f["publicacao:6:2026-12-05:BR"]
    assert nac["por_uf"] and nac["completa"] and not any(k.startswith("publicacao:6:2026-12-05:") and not k.endswith(":BR") for k in f)    # as UFs completas somem do estado
    ufs = [p.get("uf") for c, p in api if c == pncp.ENDPOINT_PUBLICACAO and p["dataInicial"] == "20261205"]
    assert ufs[:2] == [None, None] and sorted(u for u in ufs if u) == sorted(pncp.UFS)                    # nacional e uma nova tentativa; depois as 27 UFs
    assert m["falhas_por_tipo"] == {"http_500": 2}
    assert 1 in {_seq(k) for k in _ler_norm(base)["contratacoes"]}


def test_500_na_proposta_nacional_passa_a_modalidade_para_uf_a_uf(api, base, log):
    api.modo.add("500_prop")
    _rodar(base, log)
    norm = _ler_norm(base)
    assert norm["modalidades_por_uf"] == {"7": DATA}
    f = norm["fatias"]
    assert "proposta:7:BR" not in f and f["proposta:7:MG"]["lida_em"] and len([k for k in f if k.startswith("proposta:7:")]) == 27
    assert 20 in {_seq(k) for k in norm["contratacoes"]}


def test_retomada_do_rodizio_le_primeiro_o_que_nunca_foi_lido(api, base, log):
    m1 = _rodar(base, log, requisicoes=10)
    assert m1["parada"] == "orçamento de 10 requisições esgotado"
    f1 = _ler_norm(base)["fatias"]
    lidas1 = {k for k, f in f1.items() if k.startswith("proposta") and f.get("lida_em")}
    assert len(lidas1) == 6 and m1["fatias_proposta_sem_leitura"] == len([k for k in f1 if k.startswith("proposta")]) - 6
    api.clear()
    depois = AGORA + _dt.timedelta(hours=3)
    m2 = _rodar(base, log, agora=depois, requisicoes=10)
    f2 = _ler_norm(base)["fatias"]
    lidas2 = {k for k, f in f2.items() if k.startswith("proposta") and f.get("lida_em") == pncp.utc_iso(depois)}
    assert lidas2 and not (lidas2 & lidas1)                                                            # a segunda rodada não relê o que a primeira leu
    assert [(p["dataInicial"], int(p["pagina"])) for c, p in api if c == pncp.ENDPOINT_PUBLICACAO] == [("20261206", 1)]   # só o dia corrente, da página em que parou
    assert m2["requisicoes_gastas"] == 10


def test_limite_429_reduz_o_ritmo_grava_o_que_leu_e_so_sai_com_3_sem_progresso(api, base, log, monkeypatch):
    api.modo.add("429")
    esperas = []
    m = fonte.run(DATA, base, log, cfg=_cfg(), agora=lambda: AGORA, dormir=esperas.append)
    assert m["limite_429"] and not m["bloqueio"] and "429" in m["parada"]
    # sem Retry-After: recua 120, 240, 480, 960 s… até o teto de 900 s; a quarta espera passaria dele e encerra a rodada por limite
    assert sum(1 for c, _ in api if c == pncp.ENDPOINT_PROPOSTA) == 4
    assert [e for e in esperas if e > 60] == [121, 241, 481]
    # cada 429 dobra a pausa entre requisições (2, 4, 8, 16 s) e o resumo diz em que requisição e com que pausa ele veio
    d = m["detalhes_falhas"]["429"]
    assert [x["intervalo_s"] for x in d] == [2, 4, 8, 16] and m["ritmo"] == {"intervalo_inicial_s": 2, "intervalo_final_s": 16}
    assert d[0]["corpo"] == "too many requests" and d[0]["requisicao"] >= 1 and "segundos_desde_inicio" in d[0] and m["falhas_por_tipo"]["http_429"] == 4
    norm = _ler_norm(base)
    assert {_seq(k) for k in norm["contratacoes"]} == {1, 3, 4}                                       # o que a frente de publicação leu ficou
    assert licitacoes_abertas.caminho_atual(base).is_file()
    # a publicação completou fatias: a saída é 0 e o executor registra a versão; sem nenhuma fatia completa, é 3
    assert sum(m["fatias_completas"].values()) and fonte.codigo_de_saida(m) == 0
    assert fonte.codigo_de_saida({**m, "fatias_completas": {}}) == 3 and fonte.codigo_de_saida({"bloqueio": True}) == 3

    # a rodada seguinte parte da metade da pausa final, não do intervalo configurado
    api.modo.discard("429")
    m2 = fonte.run(DATA, base, log, cfg=_cfg(), agora=lambda: AGORA + _dt.timedelta(hours=1), dormir=lambda s: None)
    assert m2["ritmo"]["intervalo_inicial_s"] == 8 and not m2["limite_429"]
    monkeypatch.setattr(fonte, "run", lambda *a, **k: {"bloqueio": True})
    monkeypatch.setattr(fonte, "data_dir", lambda: base)
    assert fonte.main(["--date", DATA]) == 3


def test_corpo_html_do_429_vira_texto():
    corpo = "<html><head><title>Limite de Requisições Excedido</title></head><body><h2>Limite de requisições excedido</h2>\n<p>  Tente em 1 min</p></body></html>"
    assert fonte._texto_html(corpo.encode()) == "Limite de Requisições Excedido Limite de requisições excedido Tente em 1 min"


def test_429_com_retry_after_espera_e_repete_a_mesma_requisicao(api, base, log):
    api.modo.add("429_uma_vez")
    esperas = []
    m = fonte.run(DATA, base, log, cfg=_cfg(), agora=lambda: AGORA, dormir=esperas.append)
    assert not m["bloqueio"] and 31 in esperas
    props = [p for c, p in api if c == pncp.ENDPOINT_PROPOSTA]
    assert props[0] == props[1]                                                                    # a mesma página, de novo
    assert m["detalhes_falhas"]["429"][0]["retry_after"] == "30"


def test_retry_after_em_segundos_ou_data_e_teto_vira_bloqueio(log):
    assert fonte._retry_after("120", lambda: AGORA) == 120
    assert fonte._retry_after("Sun, 06 Dec 2026 15:05:00 GMT", lambda: AGORA) == 300
    assert fonte._retry_after("lixo", lambda: AGORA) is None and fonte._retry_after(None, lambda: AGORA) is None
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(429, headers={"Retry-After": "3600"})))
    cfg = fonte.carregar_config()
    api = fonte.Api(cliente, fonte.rodizio.Limitador(0, dormir=lambda s: None), fonte.rodizio.Orcamento(requisicoes=10), cfg, lambda: 0.0, lambda s: None)
    with pytest.raises(fonte.LimiteDeRequisicoes, match="Retry-After '3600'"):
        api.get(pncp.ENDPOINT_PROPOSTA, {"pagina": 1})


def test_estado_atual_em_cache_lista_situacoes_e_encerramento(api, base, log):
    _rodar(base, log)
    atual = json.loads(gzip.open(licitacoes_abertas.caminho_atual(base), "rt", encoding="utf-8").read())
    assert atual["estado"] == "atual" and atual["coletado_em"] == "2026-12-06T15:00:00Z"
    assert sorted(_seq(x["numero_controle"]) for x in atual["licitacoes"]) == [1, 3, 10, 20]        # 13 já encerrou; 11 revogada; 12 anulada; 4 suspensa
    assert [_seq(x["numero_controle"]) for x in atual["suspensas"]] == [4]
    fora = atual["resumo"]["fora_da_lista"]
    assert (fora["revogadas"], fora["anuladas"], fora["encerramento_passado"], fora["suspensas"]) == (1, 1, 1, 1)
    assert all(x["encerramento_propostas"].endswith("-03:00") for x in atual["licitacoes"])
    assert not list(licitacoes_abertas.caminho_atual(base).parent.glob("*.tmp"))


def test_contratacao_que_some_da_consulta_completa_sai_da_lista(api, base, log):
    _rodar(base, log)
    api.modo.add("sp_sem_10")
    m = _rodar(base, log, agora=AGORA + _dt.timedelta(days=1))
    assert m["ausentes_marcados"] == 1
    reg = next(v for k, v in _ler_norm(base, "2026-12-06")["contratacoes"].items() if _seq(k) == 10)
    assert reg["ausente_da_consulta_em"] == "2026-12-07T15:00:00Z" and reg["situacao_id"] == pncp.DIVULGADA
    atual = json.loads(gzip.open(licitacoes_abertas.caminho_atual(base), "rt", encoding="utf-8").read())
    assert 10 not in {_seq(x["numero_controle"]) for x in atual["licitacoes"]} and atual["resumo"]["fora_da_lista"]["ausentes_da_consulta"] == 1


def test_estado_anterior_e_o_de_fetched_at_mais_novo_e_retencao(base, log, api):
    velho = {"numero_controle": "99999999000191-1-000001/2024", "modalidade_id": 6, "uf": "SP", "classe": "telefonia_fixa", "classes": ["telefonia_fixa"],
             "publicada_em": "2024-06-01T09:00:00", "encerramento_propostas": "2024-06-20T10:00:00", "situacao_id": 1, "lida_em": "2024-06-02T00:00:00Z"}
    historico = dict(velho, numero_controle="99999999000191-1-000002/2025", publicada_em="2025-06-01T09:00:00", encerramento_propostas="2025-06-20T10:00:00")
    write_json_gz(base / "normalized" / "2026-12-05" / "summary" / "pncp_contratacoes.json.gz",
                  {"fetched_at": "2026-12-05T20:00:00Z", "contratacoes": {velho["numero_controle"]: velho, historico["numero_controle"]: historico}, "publicacao_inicio": {"6": "2026-12-03"}})
    write_json_gz(base / "normalized" / "2026-12-06" / "summary" / "pncp_contratacoes.json.gz", {"fetched_at": "2026-12-04T20:00:00Z", "contratacoes": {}})   # restaurada do armazém, mais velha
    assert fonte.anterior(base, DATA)["fetched_at"] == "2026-12-05T20:00:00Z"
    m = _rodar(base, log)
    assert m["retiradas_por_retencao"] == 1 and velho["numero_controle"] not in _ler_norm(base)["contratacoes"]
    assert historico["numero_controle"] in _ler_norm(base)["contratacoes"]                          # depois de `historico.ate`: fica, mesmo com mais de 400 dias
    assert [(p["dataInicial"]) for c, p in api if c == pncp.ENDPOINT_PUBLICACAO][0] == "20261203"     # retoma do primeiro dia registrado, não dos últimos 3


def test_prazo_total_por_requisicao_corta_a_resposta_que_pinga(log):
    t = {"agora": 0.0}

    def relogio():
        t["agora"] += 70.0                      # cada leitura do relógio avança 70 s: o corpo "pinga" devagar
        return t["agora"]

    def pinga(request):
        return httpx.Response(200, stream=httpx.ByteStream(b'{"data": [], "totalPaginas": 0}'))

    cliente = httpx.Client(transport=httpx.MockTransport(pinga))
    cfg = fonte.carregar_config()
    orc = fonte.rodizio.Orcamento(requisicoes=10, relogio=relogio)
    api = fonte.Api(cliente, fonte.rodizio.Limitador(0, relogio=relogio, dormir=lambda s: None), orc, cfg, relogio, lambda s: None)
    dados, falha = api.get(pncp.ENDPOINT_PROPOSTA, {"pagina": 1})
    assert dados is None and falha == "prazo_total" and api.falhas["prazo_total"] == 2 and orc.gastas == 2


def test_resposta_que_nao_e_json_e_bloqueio(log):
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text="<html>verifique que você é humano</html>")))
    cfg = fonte.carregar_config()
    orc = fonte.rodizio.Orcamento(requisicoes=10)
    api = fonte.Api(cliente, fonte.rodizio.Limitador(0, dormir=lambda s: None), orc, cfg, lambda: 0.0, lambda s: None)
    with pytest.raises(fonte.Bloqueio):
        api.get(pncp.ENDPOINT_PROPOSTA, {"pagina": 1})


def test_url_publica_e_registro_compacto():
    assert pncp.url_publica("https://exemplo.invalid/a?b=1") == "https://exemplo.invalid/a?b=1"
    for ruim in ("javascript:alert(1)", "ftp://x.invalid/a", "https://u:s@x.invalid/", "www.exemplo.invalid", "https://x.invalid/a b", "", None, 3):
        assert pncp.url_publica(ruim) is None
    assert pncp.com_fuso("2026-12-08T10:00:00") == "2026-12-08T10:00:00-03:00" and pncp.com_fuso(None) is None
    assert pncp.registro_compacto({"objetoCompra": "x"}, "t", {"classe": "fora_telecom"}) is None
