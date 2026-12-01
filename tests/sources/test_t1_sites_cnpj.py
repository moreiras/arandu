# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — CNPJ no rodapé dos sites: robots.txt, redirecionamento, DV, ritmo e orçamento, sem rede (respx, páginas sintéticas)."""
import json

import httpx
import pytest
import respx

from core import dominios as dom
from core.common import read_json_gz, write_json_gz
from sources.sites_cnpj import collect as fonte

C1, C2 = "11111111000191", "22222222000191"


@pytest.fixture
def pagina(fx):
    return fx("sites_cnpj", "pagina_rodape.html").read_text(encoding="utf-8")


@pytest.fixture
def robots(fx):
    return {"livre": fx("sites_cnpj", "robots_livre.txt").read_text(encoding="utf-8"),
            "proibe": fx("sites_cnpj", "robots_proibe.txt").read_text(encoding="utf-8")}


def _universo(tmp_path, emails=(), websites=None, data="2026-12-01"):
    by = {f"{i:08d}000191": [{"email": e}] for i, e in enumerate(emails, start=1)}
    write_json_gz(tmp_path / "normalized" / data / "summary" / "anatel_scm.json.gz", {"by_cnpj": by})
    if websites:
        write_json_gz(tmp_path / "normalized" / data / "summary" / "peeringdb_networks.json.gz",
                      {"networks": {str(64496 + i): {"website": w} for i, w in enumerate(websites)}})


def _doc(tmp_path, d="2026-12-01"):
    return read_json_gz(tmp_path / "normalized" / d / "summary" / fonte.ARQUIVO)


class Rede:
    """Servidor falso: `sites` = {host: {"robots": texto|int|Exception, "/": Response|Exception}}; registra pedidos e o relógio de cada um."""

    def __init__(self, sites):
        self.sites, self.pedidos, self.t, self.dormidas = sites, [], {"v": 0.0}, []

    def relogio(self):
        return self.t["v"]

    def dormir(self, s):
        self.dormidas.append(s)
        self.t["v"] += s

    def _despachar(self, request: httpx.Request):
        assert request.headers["user-agent"].startswith("arandurape/")
        host, path = request.url.host, request.url.path
        self.pedidos.append((request.url.scheme, host, path, self.t["v"]))
        site = self.sites.get(host)
        if site is None:
            raise httpx.ConnectError("sem rota")
        item = site.get("robots", 404) if path == "/robots.txt" else site.get(path)
        if isinstance(item, Exception):
            raise item
        if isinstance(item, int):
            return httpx.Response(item)
        if isinstance(item, str):
            return httpx.Response(200, text=item, headers={"content-type": "text/plain" if path == "/robots.txt" else "text/html; charset=utf-8"})
        return item

    def mock(self):
        m = respx.mock(assert_all_called=False)
        m.route().mock(side_effect=self._despachar)
        return m

    def run(self, tmp_path, log, d="2026-12-01", **kw):
        kw.setdefault("intervalo_s", 1)
        return fonte.run(d, tmp_path, log, dormir=self.dormir, relogio=self.relogio, **kw)

    def paginas(self):
        return [(h, p) for _, h, p, _ in self.pedidos if p != "/robots.txt"]


def test_extrair_cnpjs_dv_invalido_e_digitos_soltos(pagina):
    assert dom.extrair_cnpjs(pagina) == [C1, C2]                      # o de DV inválido e o protocolo de 14 dígitos ficam fora
    assert dom.extrair_cnpjs("CNPJ: 11111111000191") == [C1]          # sem pontuação só depois da palavra CNPJ
    assert dom.extrair_cnpjs("id 11111111000191") == []
    assert dom.extrair_cnpjs("CNPJ 11.111.111/0001-92") == []


def test_robots_proibe_nao_baixa_a_pagina(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@exemplo.com.br"])
    rede = Rede({"exemplo.com.br": {"robots": robots["proibe"], "/": pagina}})
    with rede.mock():
        med = rede.run(tmp_path, log)
    assert rede.paginas() == [] and [p for _, _, p, _ in rede.pedidos] == ["/robots.txt"]
    v = _doc(tmp_path)["dominios"]["exemplo.com.br"]
    assert v["status"] == "robots_proibe" and v["cnpjs"] == [] and med["robots_proibe"] == 1


def test_robots_indisponivel_nao_baixa(tmp_path, log, pagina):
    _universo(tmp_path, ["a@exemplo.com.br"])
    rede = Rede({"exemplo.com.br": {"robots": 503, "/": pagina}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert rede.paginas() == []
    assert _doc(tmp_path)["dominios"]["exemplo.com.br"]["status"] == "robots_indisponivel"


def test_le_so_a_pagina_inicial_e_grava_so_o_recorte(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@exemplo.com.br"])
    rede = Rede({"exemplo.com.br": {"robots": robots["livre"], "/": pagina}})
    with rede.mock():
        med = rede.run(tmp_path, log)
    assert rede.paginas() == [("exemplo.com.br", "/")] and rede.pedidos[0][0] == "https"
    v = _doc(tmp_path)["dominios"]["exemplo.com.br"]
    assert v == {"em": "2026-12-01", "tentou_em": "2026-12-01", "status": "ok", "host_final": "exemplo.com.br", "dominio_final": "exemplo.com.br",
                 "cnpjs": [C1, C2]}
    assert med["ok"] == 1 and med["com_cnpj"] == 1
    texto = json.dumps(_doc(tmp_path))
    for conteudo in ("Empresa Ficticia", "Internet de fibra", "Planos", "Parceira", "R$", "12345678901234", "<"):
        assert conteudo not in texto                                  # nada do conteúdo da página


def test_redirecionamento_registra_o_host_final_e_confere_o_robots_dele(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@antigo.com.br"])
    rede = Rede({"antigo.com.br": {"robots": 404, "/": httpx.Response(301, headers={"location": "https://www.novo.com.br/"})},
                 "www.novo.com.br": {"robots": robots["livre"], "/": pagina}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert [(h, p) for _, h, p, _ in rede.pedidos] == [("antigo.com.br", "/robots.txt"), ("antigo.com.br", "/"),
                                                      ("www.novo.com.br", "/robots.txt"), ("www.novo.com.br", "/")]
    v = _doc(tmp_path)["dominios"]["antigo.com.br"]
    assert v["host_final"] == "www.novo.com.br" and v["dominio_final"] == "novo.com.br" and v["cnpjs"] == [C1, C2]


def test_redirecionamento_para_host_que_proibe_nao_baixa(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@antigo.com.br"])
    rede = Rede({"antigo.com.br": {"robots": 404, "/": httpx.Response(302, headers={"location": "https://novo.com.br/"})},
                 "novo.com.br": {"robots": robots["proibe"], "/": pagina}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert rede.paginas() == [("antigo.com.br", "/")]
    v = _doc(tmp_path)["dominios"]["antigo.com.br"]
    assert v["status"] == "robots_proibe" and v["host_final"] == "novo.com.br" and v["cnpjs"] == []


def test_laco_de_redirecionamento(tmp_path, log):
    _universo(tmp_path, ["a@laco.com.br"])
    rede = Rede({"laco.com.br": {"robots": 404, "/": httpx.Response(302, headers={"location": "/"})}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert _doc(tmp_path)["dominios"]["laco.com.br"]["status"] == "redirecionamentos_demais"
    assert len(rede.paginas()) == fonte.MAX_SALTOS + 1


def test_https_falha_tenta_http(tmp_path, log, pagina):
    _universo(tmp_path, ["a@exemplo.com.br"])
    rede = Rede({"exemplo.com.br": {"robots": 404, "/": pagina}})

    def despachar(request):
        if request.url.scheme == "https":
            raise httpx.ConnectError("sem TLS")
        return rede._despachar(request)

    m = respx.mock(assert_all_called=False)
    m.route().mock(side_effect=despachar)
    with m:
        fonte.run("2026-12-01", tmp_path, log, intervalo_s=1, dormir=rede.dormir, relogio=rede.relogio)
    assert rede.pedidos and all(e == "http" for e, *_ in rede.pedidos)
    assert _doc(tmp_path)["dominios"]["exemplo.com.br"]["cnpjs"] == [C1, C2]


def test_sem_resposta_nenhum_esquema(tmp_path, log):
    _universo(tmp_path, ["a@fora.com.br"])
    rede = Rede({})
    with rede.mock():
        med = rede.run(tmp_path, log)
    assert _doc(tmp_path)["dominios"]["fora.com.br"]["status"] == "sem_resposta" and med["sem_resposta"] == 1


def test_http_erro_e_conteudo_nao_texto(tmp_path, log):
    _universo(tmp_path, ["a@a.com.br", "a@b.com.br"])
    rede = Rede({"a.com.br": {"robots": 404, "/": 404},
                 "b.com.br": {"robots": 404, "/": httpx.Response(200, content=b"11.111.111/0001-91", headers={"content-type": "application/pdf"})}})
    with rede.mock():
        rede.run(tmp_path, log)
    d = _doc(tmp_path)["dominios"]
    assert d["a.com.br"]["status"] == "http_erro" and d["a.com.br"]["http"] == 404
    assert d["b.com.br"]["status"] == "nao_texto" and d["b.com.br"]["cnpjs"] == []


def test_website_do_peeringdb_define_o_host(tmp_path, log, pagina):
    _universo(tmp_path, [], websites=["https://www.provedor.com.br/inicio", "https://www.gmail.com"])
    rede = Rede({"www.provedor.com.br": {"robots": 404, "/": pagina}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert rede.paginas() == [("www.provedor.com.br", "/")]            # o gratuito não entra no universo
    assert _doc(tmp_path)["dominios"]["provedor.com.br"]["cnpjs"] == [C1, C2]


def test_uma_requisicao_por_vez_com_pelo_menos_1_s_entre_elas(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@a.com.br", "a@b.com.br", "a@c.com.br"])
    rede = Rede({h: {"robots": robots["livre"], "/": pagina} for h in ("a.com.br", "b.com.br", "c.com.br")})
    with rede.mock():
        rede.run(tmp_path, log, intervalo_s=0)                         # tentar baixar o piso: continua em 1 s
    tempos = [t for *_, t in rede.pedidos]
    assert len(tempos) == 6 and all(b - a >= 1.0 for a, b in zip(tempos, tempos[1:]))        # robots.txt também conta


def test_robots_e_lido_uma_vez_por_host(tmp_path, log, pagina, robots):
    _universo(tmp_path, ["a@a.com.br"], websites=["https://a.com.br/x"])
    rede = Rede({"a.com.br": {"robots": robots["livre"], "/": pagina}})
    with rede.mock():
        rede.run(tmp_path, log)
    assert [p for _, _, p, _ in rede.pedidos].count("/robots.txt") == 1


def test_orcamento_de_dominios_e_rodizio(tmp_path, log, pagina):
    _universo(tmp_path, [f"a@d{i}.com.br" for i in range(5)])
    write_json_gz(tmp_path / "normalized" / "2026-11-30" / "summary" / fonte.ARQUIVO, {"dominios": {
        "d0.com.br": {"em": "2026-11-30", "tentou_em": "2026-11-30", "status": "ok", "host_final": "d0.com.br", "dominio_final": "d0.com.br", "cnpjs": []}}})
    rede = Rede({f"d{i}.com.br": {"robots": 404, "/": pagina} for i in range(5)})
    with rede.mock():
        med = rede.run(tmp_path, log, dominios_por_execucao=2)
    assert rede.paginas() == [("d1.com.br", "/"), ("d2.com.br", "/")] and med["requisicoes_gastas"] == 2     # d0 foi lido ontem: não volta
    doc = _doc(tmp_path)
    assert doc["dominios"]["d0.com.br"]["em"] == "2026-11-30" and doc["cobertura"]["lidos"] == 3


def test_limite_de_bytes_lidos(tmp_path, log, monkeypatch):
    _universo(tmp_path, ["a@grande.com.br"])
    corpo = "x" * 5000 + " CNPJ 11.111.111/0001-91"                    # o CNPJ está depois do limite
    rede = Rede({"grande.com.br": {"robots": 404, "/": corpo}})
    monkeypatch.setenv("SITES_MAX_BYTES", "4096")
    with rede.mock():
        rede.run(tmp_path, log)
    assert _doc(tmp_path)["dominios"]["grande.com.br"]["cnpjs"] == []


def test_falhas_de_rede_seguidas_encerram_a_rodada(tmp_path, log, monkeypatch):
    _universo(tmp_path, [f"a@d{i}.com.br" for i in range(40)])
    rede = Rede({})
    with rede.mock():
        med = rede.run(tmp_path, log)
    assert med["sem_resposta"] == fonte.FALHAS_SEGUIDAS_MAX and "falhas seguidas" in med["parou"]
