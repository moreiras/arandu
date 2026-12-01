# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — RDAP de domínio do Registro.br: CNPJ do titular, CPF nunca gravado, rodízio e orçamento, sem rede (respx, dados sintéticos)."""
import json

import httpx
import pytest
import respx

from core import dominios as dom
from core.common import read_json_gz, write_json_gz
from sources.rdap_dominios import collect as fonte

URL = fonte.BASE_URL
CNPJ = "11111111000191"


@pytest.fixture
def respostas(fx):
    def _r(nome):
        return json.loads(fx("rdap_dominios", nome).read_text(encoding="utf-8"))
    return {"pj": _r("domain_pj.json"), "pf": _r("domain_pf.json"), "incompleto": _r("domain_incompleto.json")}


def _universo(tmp_path, emails, data="2026-12-01"):
    """Outorga SCM sintética com os e-mails dados (um CNPJ por e-mail)."""
    by = {f"{i:08d}000191": [{"email": e}] for i, e in enumerate(emails, start=1)}
    write_json_gz(tmp_path / "normalized" / data / "summary" / "anatel_scm.json.gz", {"by_cnpj": by})


def _doc(tmp_path, d="2026-12-01"):
    return read_json_gz(tmp_path / "normalized" / d / "summary" / fonte.ARQUIVO)


def _run(tmp_path, log, d="2026-12-01", **kw):
    kw.setdefault("intervalo_s", 0)
    kw.setdefault("dormir", lambda s: None)
    return fonte.run(d, tmp_path, log, **kw)


def _mock(roteiro):
    pedidos = []

    def despachar(request: httpx.Request):
        assert request.headers["user-agent"].startswith("arandurape/")
        d = request.url.path.rsplit("/", 1)[1]
        pedidos.append(d)
        r = roteiro(d)
        if isinstance(r, Exception):
            raise r
        return r

    m = respx.mock(assert_all_called=False)
    m.route(url__startswith=URL).mock(side_effect=despachar)
    return m, pedidos


def test_extrair_cnpj_pf_e_incompleto(respostas):
    assert fonte.extrair(respostas["pj"]) == {"documento": CNPJ, "situacao": "ok"}
    assert fonte.extrair(respostas["pf"]) == {"documento": None, "situacao": "titular_sem_cnpj"}
    assert fonte.extrair(respostas["incompleto"]) == {"documento": None, "situacao": "incompleto"}
    assert fonte.extrair({"errorCode": 404}) is None and fonte.extrair("x") is None


def test_cnpj_com_dv_invalido_nao_conta(respostas):
    r = json.loads(json.dumps(respostas["pj"]))
    r["entities"][0]["publicIds"][0]["identifier"] = "11.111.111/0001-92"
    assert fonte.extrair(r) == {"documento": None, "situacao": "titular_sem_cnpj"}


def test_universo_so_br_corporativo(tmp_path, log, respostas):
    _universo(tmp_path, ["a@exemplo.com.br", "b@gmail.com", "c@empresa.com", "d@prefeitura.gov.br", "e@mail.outra.net.br"])
    m, pedidos = _mock(lambda d: httpx.Response(200, json=respostas["pj"]))
    with m:
        _run(tmp_path, log)
    assert sorted(pedidos) == ["exemplo.com.br", "outra.net.br"]        # gratuito, .com e governo ficam de fora; subdomínio vira o registrável


def test_grava_so_dominio_data_cnpj_e_status_e_nunca_cpf(tmp_path, log, respostas):
    _universo(tmp_path, ["a@exemplo.com.br", "b@pessoa.com.br", "c@novo.com.br"])
    m, _ = _mock(lambda d: {"exemplo.com.br": httpx.Response(200, json=respostas["pj"]), "pessoa.com.br": httpx.Response(200, json=respostas["pf"]),
                            "novo.com.br": httpx.Response(404)}[d])
    with m:
        med = _run(tmp_path, log)
    doc = _doc(tmp_path)
    assert doc["dominios"]["exemplo.com.br"] == {"em": "2026-12-01", "tentou_em": "2026-12-01", "status": "ok", "documento": CNPJ}
    assert doc["dominios"]["pessoa.com.br"] == {"em": "2026-12-01", "tentou_em": "2026-12-01", "status": "titular_sem_cnpj", "documento": None}
    assert doc["dominios"]["novo.com.br"]["status"] == "nao_encontrado"
    assert med["com_cnpj"] == 1 and med["titular_sem_cnpj"] == 1 and med["nao_encontrado"] == 1
    texto = json.dumps(doc)
    for proibido in ("11144477735", "111.444.777-35", "Pessoa Ficticia", "Empresa Ficticia", "Representante", "contato@", "tecnico@", "legalRepresentative"):
        assert proibido not in texto


def test_incompleta_nao_vale_como_leitura_e_mantem_a_anterior(tmp_path, log, respostas):
    _universo(tmp_path, ["a@exemplo.com.br"])
    m, _ = _mock(lambda d: httpx.Response(200, json=respostas["incompleto"]))
    with m:
        med = _run(tmp_path, log)
    assert med["incompletas"] == 1
    v = _doc(tmp_path)["dominios"]["exemplo.com.br"]
    assert v["em"] is None and v["tentou_em"] == "2026-12-01"
    # a leitura válida anterior continua valendo, com a data dela
    write_json_gz(tmp_path / "normalized" / "2026-12-05" / "summary" / fonte.ARQUIVO,
                  {"dominios": {"exemplo.com.br": {"em": "2026-10-01", "tentou_em": "2026-10-01", "status": "ok", "documento": CNPJ}}})
    _universo(tmp_path, ["a@exemplo.com.br"], data="2026-12-06")
    m, _ = _mock(lambda d: httpx.Response(200, json=respostas["incompleto"]))
    with m:
        _run(tmp_path, log, d="2026-12-06")
    # lido em 2026-10-01 (66 dias antes): elegível; a resposta incompleta não apaga a leitura
    v = _doc(tmp_path, "2026-12-06")["dominios"]["exemplo.com.br"]
    assert v["em"] == "2026-10-01" and v["documento"] == CNPJ and v["tentou_em"] == "2026-12-06"


def test_orcamento_e_rodizio_nunca_lidos_primeiro_e_recentes_nao_voltam(tmp_path, log, respostas):
    _universo(tmp_path, [f"x@d{i}.com.br" for i in range(6)])
    write_json_gz(tmp_path / "normalized" / "2026-11-30" / "summary" / fonte.ARQUIVO, {"dominios": {
        "d0.com.br": {"em": "2026-11-30", "tentou_em": "2026-11-30", "status": "ok", "documento": CNPJ},      # recente: não volta
        "d1.com.br": {"em": "2026-08-01", "tentou_em": "2026-08-01", "status": "ok", "documento": CNPJ}}})      # velho: volta depois dos nunca lidos
    m, pedidos = _mock(lambda d: httpx.Response(200, json=respostas["pj"]))
    with m:
        med = _run(tmp_path, log, dominios_por_execucao=3)
    assert pedidos == ["d2.com.br", "d3.com.br", "d4.com.br"] and med["requisicoes_gastas"] == 3
    assert "orçamento" not in (med["parou"] or "")                     # a lista do rodízio já veio limitada
    assert _doc(tmp_path)["dominios"]["d0.com.br"]["em"] == "2026-11-30"


def test_orcamento_de_tempo_encerra_a_rodada(tmp_path, log, respostas):
    _universo(tmp_path, [f"x@d{i}.com.br" for i in range(5)])
    t = {"v": 0.0}

    def relogio():
        t["v"] += 100.0
        return t["v"]

    m, pedidos = _mock(lambda d: httpx.Response(200, json=respostas["pj"]))
    with m:
        med = _run(tmp_path, log, tempo_max_s=250, relogio=relogio)
    assert len(pedidos) < 5 and "tempo máximo" in med["parou"]


def test_respeita_o_intervalo_entre_consultas(tmp_path, log, respostas):
    _universo(tmp_path, ["x@a.com.br", "x@b.com.br", "x@c.com.br"])
    dormidas, t = [], {"v": 0.0}

    def dormir(s):
        dormidas.append(s)
        t["v"] += s

    m, _ = _mock(lambda d: httpx.Response(200, json=respostas["pj"]))
    with m:
        fonte.run("2026-12-01", tmp_path, log, intervalo_s=10, dormir=dormir, relogio=lambda: t["v"])
    assert len(dormidas) == 2 and all(s == 10 for s in dormidas)       # nada antes da primeira; 10 s antes de cada uma das outras


def test_bloqueio_encerra_sem_insistir(tmp_path, log, respostas):
    _universo(tmp_path, ["x@a.com.br", "x@b.com.br", "x@c.com.br"])
    m, pedidos = _mock(lambda d: httpx.Response(429))
    with m:
        med = _run(tmp_path, log)
    assert len(pedidos) == 1 and "bloqueio" in med["parou"]


def test_falhas_de_rede_seguidas_encerram(tmp_path, log):
    _universo(tmp_path, [f"x@d{i}.com.br" for i in range(6)])
    m, pedidos = _mock(lambda d: httpx.ConnectError("derrubada"))
    with m:
        med = _run(tmp_path, log)
    assert len(pedidos) == 3 and "falhas seguidas" in med["parou"]


def test_universo_vazio_falha_alto(tmp_path, log):
    with pytest.raises(RuntimeError):
        _run(tmp_path, log)


def test_cnpj_valido_e_extrair_cnpjs():
    assert dom.cnpj_valido("11.111.111/0001-91") == CNPJ and dom.cnpj_valido("11111111000192") is None
    assert dom.cnpj_valido("00000000000000") is None and dom.cnpj_valido("123") is None
