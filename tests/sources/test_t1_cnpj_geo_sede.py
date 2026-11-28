# SPDX-License-Identifier: AGPL-3.0-or-later
"""T1 — `cnpj_geo`: expiração do `brasilapi_not_found` e UF da sede sem BrasilAPI (SICI, prefixos no DB-IP, sede fora do Brasil). Fixtures sintéticas, sem rede."""
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import respx

from sources.cnpj_geo import enrich as cnpj_geo
from sources.cnpj_geo import sede
from tests.sources.conftest import read_gz, write_gz

CNPJ_SICI = "11222333000181"        # válido; BrasilAPI não encontra, SICI declara RS no detalhe por município
CNPJ_RAIZ = "12345678000276"        # outra filial da mesma raiz (válido); só a raiz está no SICI
CNPJ_PREFIXOS = "00000000000191"    # válido; sem BrasilAPI, sem SICI: decide a maioria dos prefixos
CNPJ_EMPATE = "11444777000161"      # válido; prefixos empatados entre duas UFs: sem UF
CNPJ_API = "33000167000101"         # válido; BrasilAPI responde com UF
ISC = "10996639"                    # identificador de 8 dígitos, não é CNPJ


@pytest.fixture(autouse=True)
def sem_pausas(monkeypatch):
    monkeypatch.setattr(cnpj_geo, "NOMINATIM_DELAY", 0.0)
    monkeypatch.setattr(cnpj_geo, "BRASILAPI_DELAY", 0.0)
    monkeypatch.setattr(cnpj_geo, "NOMINATIM_URL", "https://nominatim.test/search")


def _resumo(base, date_str, nome):
    return base / "normalized" / date_str / "summary" / nome


@pytest.fixture()
def cenario(base, date_str):
    write_gz(_resumo(base, date_str, "orgs.json.gz"), {"orgs": {
        "64500": {"name": "BrasilAPI com UF", "cnpj": CNPJ_API},
        "64501": {"name": "SICI exato", "cnpj": CNPJ_SICI},
        "64502": {"name": "SICI pela raiz", "cnpj": CNPJ_RAIZ},
        "64503": {"name": "Prefixos", "cnpj": CNPJ_PREFIXOS},
        "64504": {"name": "Internet Systems Consortium", "cnpj": ISC},
        "64505": {"name": "Empate", "cnpj": CNPJ_EMPATE},
        "64506": {"name": "Sem nada", "cnpj": ""},
    }})
    mun = lambda uf, n: {"uf": uf, "acessos": n}
    write_gz(_resumo(base, date_str, "sici_acessos.json.gz"), {"cnpjs": {
        # `uf` do CNPJ é o da primeira linha do CSV (SC, errado de propósito): decide o detalhe por município (RS, 80 de 100 acessos)
        CNPJ_SICI: {"uf": "SC", "acessos": 100, "por_municipio": {"1": mun("RS", 50), "2": mun("RS", 30), "3": mun("SC", 20)}},
        "12345678000195": {"uf": "SC", "acessos": 5, "por_municipio": {"4": mun("SC", 5)}},     # mesma raiz de CNPJ_RAIZ
        "12345678000357": {"uf": "SC", "acessos": 20, "por_municipio": {"5": mun("PR", 20)}},   # mesma raiz: PR soma 20 contra SC 5
        CNPJ_PREFIXOS: {"uf": "RJ", "acessos": 1},                                              # só o `uf` arbitrário: não infere, cai no DB-IP
        CNPJ_EMPATE: {"uf": "BA", "acessos": 10, "por_municipio": {"6": mun("BA", 5), "7": mun("PE", 5)}},   # empate no SICI: cai no DB-IP
    }})

    def reg(asn, v4, v6=()):
        return {"asn": asn, "prefixes_v4": list(v4), "prefixes_v6": list(v6)}

    write_gz(_resumo(base, date_str, "registro_br.json.gz"), {"asns": [
        reg(64503, ["200.0.0.0/24", "200.0.1.0/24"], ["2804:1::/32"]),
        reg(64505, ["201.0.0.0/24", "201.0.1.0/24"]),
        reg(64506, ["202.0.0.0/24"]),
        reg(64504, ["203.0.0.0/24"]),
    ]})
    g = lambda uf: {"uf": uf, "country": "BR", "lat": -1.0, "lon": -1.0}
    write_gz(_resumo(base, date_str, "geo_prefixes.json.gz"), {"prefixes": {
        "200.0.0.0/24": g("MG"), "200.0.1.0/24": g("MG"), "2804:1::/32": g("SP"),
        "201.0.0.0/24": g("BA"), "201.0.1.0/24": g("PE"),
        "202.0.0.0/24": g("CE"),
        "203.0.0.0/24": g("SP"),
    }})


def _brasilapi(respx_mock, so_o_cnpj_api=True):
    def handler(request):
        cnpj = request.url.path.rsplit("/", 1)[-1]
        if cnpj == CNPJ_API:
            return httpx.Response(200, json={"cnpj": cnpj, "uf": "PA", "municipio": "BELEM", "razao_social": "X"})
        return httpx.Response(404, json={"message": "CNPJ não encontrado"})
    return respx_mock.get(url__regex=r"https://brasilapi\.com\.br/api/cnpj/v1/\w+").mock(side_effect=handler)


@respx.mock
def test_precedencia_brasilapi_sici_prefixos_e_sede_exterior(base, log, date_str, cenario):
    route = _brasilapi(respx)
    respx.get("https://nominatim.test/search").respond(200, json=[])
    r = cnpj_geo.run(date_str, base, False, log)["orgs"]
    assert (r["64500"]["uf"], r["64500"]["uf_fonte"]) == ("PA", "brasilapi")
    assert (r["64501"]["uf"], r["64501"]["uf_fonte"]) == ("RS", "sici")                     # exato, pela UF de mais acessos
    assert r["64501"]["uf_evidencia"] == {"acessos": 100, "na_uf": 80}
    assert (r["64502"]["uf"], r["64502"]["uf_fonte"]) == ("PR", "sici")                     # raiz: soma dos CNPJs irmãos
    assert r["64502"]["uf_evidencia"] == {"acessos": 25, "na_uf": 20}
    assert (r["64503"]["uf"], r["64503"]["uf_fonte"]) == ("MG", "dbip_prefixos")
    assert r["64503"]["uf_evidencia"] == {"prefixos": 3, "na_uf": 2}
    assert not r["64505"].get("uf") and r["64505"]["uf_fonte"] is None                      # empate no SICI e nos prefixos: não infere
    assert r["64506"]["uf"] == "CE"
    assert r["64506"]["uf_fonte"] == "dbip_prefixos"                                        # sem CNPJ, ainda decide pelos prefixos
    assert r["64504"]["sede_exterior"] is True and not r["64504"].get("uf") and r["64504"]["uf_fonte"] is None
    assert "sede_exterior" not in r["64501"]
    consultados = {c.request.url.path.rsplit("/", 1)[-1] for c in route.calls}
    assert ISC not in consultados and CNPJ_API in consultados                               # identificador inválido não vai à BrasilAPI
    # coordenadas só vêm da geocodificação do endereço: SICI e DB-IP não as inventam
    assert all(r[a].get("lat") is None for a in ("64501", "64502", "64503", "64504"))


@respx.mock
def test_fontes_da_sede_nao_entram_no_cache_do_cnpj(base, log, date_str, cenario):
    _brasilapi(respx)
    respx.get("https://nominatim.test/search").respond(200, json=[])
    cnpj_geo.run(date_str, base, False, log)
    cache = read_gz(base / "normalized" / "geo_cache" / "cnpj.json.gz")
    assert cache[CNPJ_SICI].get("uf") is None and "uf_fonte" not in cache[CNPJ_SICI]
    assert ISC not in cache


@respx.mock
def test_sem_as_fontes_opcionais_so_a_brasilapi_decide(base, log, date_str, cenario):
    for nome in ("sici_acessos.json.gz", "registro_br.json.gz", "geo_prefixes.json.gz"):
        _resumo(base, date_str, nome).unlink()
    _brasilapi(respx)
    respx.get("https://nominatim.test/search").respond(200, json=[])
    r = cnpj_geo.run(date_str, base, False, log)["orgs"]
    assert r["64500"]["uf"] == "PA" and not r["64501"].get("uf") and r["64501"]["uf_fonte"] is None
    assert r["64504"]["sede_exterior"] is True


def _cache_com_nao_encontrado(base, cnpj, ha_dias):
    quando = (datetime.now(timezone.utc) - timedelta(days=ha_dias)).isoformat()
    write_gz(base / "normalized" / "geo_cache" / "cnpj.json.gz", {cnpj: {
        "lat": None, "lon": None, "geo_confidence": "unknown", "geo_source": None,
        "error": "brasilapi_not_found", "cached_at": quando, "cache_version": cnpj_geo.CACHE_VERSION}})


@respx.mock
def test_nao_encontrado_dentro_do_prazo_nao_e_reconsultado(base, log, date_str, cenario):
    route = _brasilapi(respx)
    _cache_com_nao_encontrado(base, CNPJ_SICI, ha_dias=5)
    cnpj_geo.run(date_str, base, False, log)
    assert CNPJ_SICI not in {c.request.url.path.rsplit("/", 1)[-1] for c in route.calls}


@respx.mock
def test_nao_encontrado_vencido_e_reconsultado_e_o_sucesso_nao_expira(base, log, date_str, cenario):
    route = _brasilapi(respx)
    respx.get("https://nominatim.test/search").respond(200, json=[])
    _cache_com_nao_encontrado(base, CNPJ_SICI, ha_dias=31)
    cache = read_gz(base / "normalized" / "geo_cache" / "cnpj.json.gz")
    antigo = (datetime.now(timezone.utc) - timedelta(days=400)).isoformat()
    cache[CNPJ_API] = {"lat": 1.0, "lon": 2.0, "uf": "PA", "geo_confidence": "city_centroid", "geo_source": "nominatim",
                       "cached_at": antigo, "cache_version": cnpj_geo.CACHE_VERSION}
    write_gz(base / "normalized" / "geo_cache" / "cnpj.json.gz", cache)
    cnpj_geo.run(date_str, base, False, log)
    chamados = [c.request.url.path.rsplit("/", 1)[-1] for c in route.calls]
    assert CNPJ_SICI in chamados                    # vencido: reconsulta
    assert CNPJ_API not in chamados                 # sucesso de 400 dias: segue do cache
    assert read_gz(base / "normalized" / "geo_cache" / "cnpj.json.gz")[CNPJ_SICI]["cached_at"] > cache[CNPJ_SICI]["cached_at"]


def test_prazo_vem_da_configuracao(monkeypatch):
    monkeypatch.setattr(cnpj_geo, "load_settings", lambda: {"enrichment": {"cnpj_geo": {"nao_encontrado_ttl_days": 7}}})
    assert cnpj_geo._ttl_nao_encontrado() == timedelta(days=7)
    monkeypatch.setattr(cnpj_geo, "load_settings", lambda: {})
    assert cnpj_geo._ttl_nao_encontrado() == timedelta(days=30)
    entrada = {"error": "brasilapi_not_found", "cache_version": cnpj_geo.CACHE_VERSION}
    assert cnpj_geo._cache_valid(entrada) is False                       # sem cached_at: expirou


def test_respeita_pausa_entre_requisicoes_a_brasilapi(monkeypatch):
    dormiu = []
    monkeypatch.setattr(cnpj_geo, "BRASILAPI_DELAY", 5.0)
    monkeypatch.setattr(cnpj_geo.time, "sleep", dormiu.append)

    class Cliente:
        def get(self, *a, **k):
            return httpx.Response(404, request=httpx.Request("GET", "https://brasilapi.com.br"))

    cnpj_geo._fetch_brasilapi(CNPJ_API, Cliente())
    cnpj_geo._fetch_brasilapi(CNPJ_API, Cliente())
    assert dormiu and 0 < dormiu[-1] <= 5.0


def test_cnpj_valido_numerico_e_alfanumerico():
    assert sede.cnpj_valido("11.222.333/0001-81") and sede.cnpj_valido("12ABC34501DE35")
    assert not sede.cnpj_valido(ISC) and not sede.cnpj_valido("11222333000182") and not sede.cnpj_valido("11111111111111")
    assert not sede.cnpj_valido("") and not sede.cnpj_valido(None)
