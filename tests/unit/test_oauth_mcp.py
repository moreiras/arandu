# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""OAuth 2.1 do MCP (api/auth/oauth*.py): metadados, registro dinâmico, PKCE, `iss`, `resource`, uso único do código, rotação do refresh,
revogação, aplicativos no perfil, exclusão de conta e o lado do MCP. Sem rede; os tokens só existem na memória do teste."""
import asyncio
import base64
import hashlib
import json
import sqlite3
import time
from urllib.parse import parse_qs, unquote, urlsplit

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.auth import contas, oauth, oauth_config, sessao
from api.auth.config import AuthConfig
from api.auth.jwt_utils import create_token

ISS = "https://site.example"
MCP = f"{ISS}/mcp"
CB = "https://chatgpt.com/connector_platform_oauth_redirect"
SEGREDO = "s" * 40
VERIF = "v" * 50
DESAFIO = base64.urlsafe_b64encode(hashlib.sha256(VERIF.encode()).digest()).rstrip(b"=").decode()


@pytest.fixture()
def ambiente(monkeypatch, tmp_path):
    return montar(monkeypatch, tmp_path)


def montar(monkeypatch, tmp_path):
    """API mínima (OAuth, perfil, rotas internas) sobre `tmp_path`, com uma conta. Também usada por `test_chave_mcp_nao_vaza`."""
    monkeypatch.setenv("OAUTH_ATIVO", "1")
    monkeypatch.setenv("OAUTH_PEPPER", "p" * 40)
    monkeypatch.setenv("OAUTH_ISSUER", ISS)
    monkeypatch.delenv("OAUTH_RECURSOS", raising=False)
    monkeypatch.setenv("INTERNAL_API_TOKEN", "interno")
    monkeypatch.setenv("OAUTH_REGISTRO_POR_HORA", "50")
    from api.auth import internas, oauth_router, perfil
    from api.ratelimit import limiter

    oauth_router.janela_registro._t.clear()
    monkeypatch.setattr(internas, "limite", type(internas.limite)())
    sessao.limpar_cache()
    app = FastAPI()
    app.state.limiter = limiter
    app.state.auth_config = AuthConfig(jwt_secret=SEGREDO, google_client_id="", google_client_secret="", linkedin_client_id="",
                                       linkedin_client_secret="", peeringdb_client_id="", peeringdb_client_secret="",
                                       app_base_url=ISS, allowed_ips=[], data_dir=tmp_path)
    app.include_router(oauth_router.router)
    app.include_router(perfil.router)
    app.include_router(internas.router)
    cli = TestClient(app, base_url=ISS, follow_redirects=False)
    conta = contas.registrar_login(tmp_path, "a@example.org", "A", "google")
    return cli, tmp_path, conta


def _logar(cli, conta):
    cli.cookies.set("auth_token", create_token(conta.email, "A", "google", SEGREDO, conta.conta_id))


def _registrar(cli, uris=(CB,), **extra):
    return cli.post("/oauth/register", json={"redirect_uris": list(uris), "client_name": "ChatGPT", **extra})


def _authorize(cli, client_id, **trocas):
    p = {"response_type": "code", "client_id": client_id, "redirect_uri": CB, "code_challenge": DESAFIO, "code_challenge_method": "S256",
         "state": "st1", "resource": MCP, "scope": "mcp"}
    p.update(trocas)
    return cli.get("/oauth/authorize", params={k: v for k, v in p.items() if v is not None})


def _q(url):
    return {k: v[0] for k, v in parse_qs(urlsplit(url).query).items()}


def _codigo(cli, conta, client_id):
    _logar(cli, conta)
    r = _authorize(cli, client_id)
    pid = _q(r.headers["location"])["pedido"]
    d = cli.post("/oauth/consentimento", json={"pedido": pid, "autorizar": True}, headers={"X-Arandu-Acao": "1"}).json()
    return _q(d["redirect"])


def _token(cli, client_id, code, verif=VERIF, **extra):
    return cli.post("/oauth/token", data={"grant_type": "authorization_code", "code": code, "client_id": client_id, "redirect_uri": CB,
                                          "code_verifier": verif, "resource": MCP, **extra})


def _fluxo(cli, conta):
    cid = _registrar(cli).json()["client_id"]
    q = _codigo(cli, conta, cid)
    return cid, _token(cli, cid, q["code"]).json()


# ── metadados ───────────────────────────────────────────────────────────────

def test_metadados_do_servidor_de_autorizacao(ambiente):
    cli, _, _ = ambiente
    m = cli.get("/.well-known/oauth-authorization-server").json()
    assert m["issuer"] == ISS and m["code_challenge_methods_supported"] == ["S256"]
    assert m["authorization_response_iss_parameter_supported"] is True
    assert m["token_endpoint_auth_methods_supported"] == ["none"] and m["registration_endpoint"] == f"{ISS}/oauth/register"
    assert m["grant_types_supported"] == ["authorization_code", "refresh_token"] and m["response_types_supported"] == ["code"]


def test_metadados_do_recurso_na_raiz_e_com_o_caminho(ambiente):
    cli, _, _ = ambiente
    for url in ("/.well-known/oauth-protected-resource", "/.well-known/oauth-protected-resource/mcp"):
        m = cli.get(url).json()
        assert m["resource"] == MCP and m["authorization_servers"] == [ISS]
    assert cli.get("/.well-known/oauth-protected-resource/outro").status_code == 404
    assert oauth_config.url_metadados_recurso(MCP) == f"{ISS}/.well-known/oauth-protected-resource/mcp"


def test_desligado_responde_404(ambiente, monkeypatch):
    cli, _, _ = ambiente
    monkeypatch.setenv("OAUTH_ATIVO", "0")
    assert cli.get("/.well-known/oauth-authorization-server").status_code == 404
    assert _registrar(cli).status_code == 404


# ── registro dinâmico ──────────────────────────────────────────────────────

@pytest.mark.parametrize("uri", [CB, "https://chatgpt.com/connector/oauth/abc_DEF-1", "https://claude.ai/api/mcp/auth_callback",
                                 "http://127.0.0.1:33418/callback", "http://localhost:6274/oauth/callback", "http://[::1]:8080/cb"])
def test_registro_aceita_a_lista_branca(ambiente, uri):
    cli, _, _ = ambiente
    r = _registrar(cli, (uri,))
    assert r.status_code == 201 and r.json()["redirect_uris"] == [uri] and r.json()["token_endpoint_auth_method"] == "none"


@pytest.mark.parametrize("uri", ["https://evil.example/cb", "https://chatgpt.com/connector/oauth/../x", "https://chatgpt.com/connector/oauth/a/b",
                                 CB + "?x=1", CB + "#f", "https://chatgpt.com.evil.example/connector_platform_oauth_redirect",
                                 "http://127.0.0.1/cb", "https://127.0.0.1:8080/cb", "http://127.0.0.2:8080/cb", "javascript:alert(1)",
                                 "https://user@chatgpt.com/connector_platform_oauth_redirect"])
def test_registro_recusa_redirect_fora_da_lista(ambiente, uri):
    cli, _, _ = ambiente
    r = _registrar(cli, (uri,))
    assert r.status_code == 400 and r.json()["error"] == "invalid_redirect_uri"


def test_registro_so_cliente_publico_e_nome_saneado(ambiente):
    cli, _, _ = ambiente
    assert _registrar(cli, token_endpoint_auth_method="client_secret_basic").json()["error"] == "invalid_client_metadata"
    assert _registrar(cli, grant_types=["client_credentials"]).json()["error"] == "invalid_client_metadata"
    r = cli.post("/oauth/register", json={"redirect_uris": [CB], "client_name": "  <b>Ap\x00p</b>\n  x" + "y" * 100})
    assert r.status_code == 201 and "<" not in r.json()["client_name"] and len(r.json()["client_name"]) <= 60


def test_registro_limitado_por_rede(ambiente, monkeypatch):
    cli, _, _ = ambiente
    monkeypatch.setenv("OAUTH_REGISTRO_POR_HORA", "2")
    lb = ["http://127.0.0.1:%d/cb" % p for p in (1001, 1002, 1003)]
    assert [_registrar(cli, (u,)).status_code for u in lb] == [201, 201, 429]
    assert _registrar(cli, ("https://chatgpt.com/connector/oauth/zz",)).status_code == 429          # prefixo também é limitado
    # IPv6: outro endereço no mesmo /64 é a mesma rede
    from api.limites import hash_da_rede
    assert hash_da_rede("2001:db8:1:2::1") == hash_da_rede("2001:db8:1:2:ffff::9") != hash_da_rede("2001:db8:1:3::1")


# ── authorize ──────────────────────────────────────────────────────────────

def test_authorize_cliente_ou_redirect_invalido_nao_redireciona_ao_cliente(ambiente):
    cli, _, conta = ambiente
    _logar(cli, conta)
    assert _authorize(cli, "cdesconhecido").headers["location"] == "/autorizar?erro=cliente"
    cid = _registrar(cli).json()["client_id"]
    for outra in (CB + "/", "https://chatgpt.com/connector/oauth/x"):
        assert _authorize(cli, cid, redirect_uri=outra).headers["location"] == "/autorizar?erro=redirect"


@pytest.mark.parametrize("trocas,erro", [({"code_challenge": None}, "invalid_request"), ({"code_challenge_method": "plain"}, "invalid_request"),
                                          ({"code_challenge_method": None}, "invalid_request"), ({"response_type": "token"}, "unsupported_response_type"),
                                          ({"resource": "https://outro.example/mcp"}, "invalid_target")])
def test_authorize_erros_voltam_ao_cliente_com_iss_e_state(ambiente, trocas, erro):
    cli, _, conta = ambiente
    _logar(cli, conta)
    cid = _registrar(cli).json()["client_id"]
    loc = _authorize(cli, cid, **trocas).headers["location"]
    assert loc.startswith(CB + "?")
    q = _q(loc)
    assert q["error"] == erro and q["iss"] == ISS and q["state"] == "st1" and "code" not in q


def test_authorize_sem_login_vai_ao_login_com_next_relativo(ambiente):
    cli, _, _ = ambiente
    cid = _registrar(cli).json()["client_id"]
    loc = _authorize(cli, cid).headers["location"]
    assert loc.startswith("/login?next=")
    from api.auth.router import _safe_next
    nxt = unquote(loc.split("next=", 1)[1])
    assert nxt.startswith("/oauth/authorize?") and _safe_next(nxt) == nxt


def test_next_externo_nao_vira_open_redirect():
    from api.auth.router import _safe_next
    for ruim in ("//evil.example/x", "https://evil.example", "/\\evil.example", "/\tx"):
        assert _safe_next(ruim) == "/"


def test_consentimento_negado_volta_access_denied_com_iss(ambiente):
    cli, _, conta = ambiente
    _logar(cli, conta)
    cid = _registrar(cli).json()["client_id"]
    pid = _q(_authorize(cli, cid).headers["location"])["pedido"]
    info = cli.post("/oauth/pedido", json={"pedido": pid}).json()
    assert info["cliente"] == "ChatGPT" and info["host"] == "chatgpt.com" and info["recurso"] == MCP
    assert info["registrado_em"] == time.strftime("%Y-%m-%d", time.gmtime()) and info["aviso_nome"] is False
    assert cli.post("/oauth/consentimento", json={"pedido": pid, "autorizar": False}).status_code == 400       # sem X-Arandu-Acao
    d = cli.post("/oauth/consentimento", json={"pedido": pid, "autorizar": False}, headers={"X-Arandu-Acao": "1"}).json()
    q = _q(d["redirect"])
    assert q["error"] == "access_denied" and q["iss"] == ISS and q["state"] == "st1" and "code" not in q
    assert cli.post("/oauth/consentimento", json={"pedido": pid, "autorizar": True}, headers={"X-Arandu-Acao": "1"}).status_code == 404


def test_pedido_de_outra_conta_nao_serve(ambiente):
    cli, dp, conta = ambiente
    _logar(cli, conta)
    cid = _registrar(cli).json()["client_id"]
    pid = _q(_authorize(cli, cid).headers["location"])["pedido"]
    outra = contas.registrar_login(dp, "b@example.org", "B", "google")
    _logar(cli, outra)
    assert cli.post("/oauth/pedido", json={"pedido": pid}).status_code == 404


def test_sucesso_traz_code_state_e_iss(ambiente):
    cli, _, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    q = _codigo(cli, conta, cid)
    assert q["iss"] == ISS and q["state"] == "st1" and len(q["code"]) >= 40


# ── token ──────────────────────────────────────────────────────────────────

def test_fluxo_completo_e_token_resolve_para_a_conta(ambiente):
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    assert t["token_type"] == "Bearer" and t["expires_in"] == 3600 and t["scope"] == "mcp"
    assert t["access_token"].startswith(("arandurape_oat_",)) or "_oat_" in t["access_token"]
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) == conta.conta_id
    assert oauth.verificar_acesso(dp, t["access_token"], MCP + "/") == conta.conta_id
    assert oauth.verificar_acesso(dp, t["access_token"], "https://outro.example/mcp") is None       # outro recurso
    assert oauth.verificar_acesso(dp, t["refresh_token"], MCP) is None                               # refresh não é bearer
    r = cli.post("/internal/oauth/verificar", json={"token": t["access_token"], "recurso": MCP}, headers={"X-Internal-Token": "interno"})
    assert r.json() == {"valida": True, "conta_id": conta.conta_id}
    assert cli.post("/internal/oauth/verificar", json={"token": t["access_token"], "recurso": MCP}).status_code == 403


def test_resposta_do_token_nao_vai_para_cache(ambiente):
    cli, _, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    r = _token(cli, cid, _codigo(cli, conta, cid)["code"])
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("verif", ["", "x" * 50, "v" * 42, VERIF + "!"])
def test_pkce_errado_ou_ausente_recusa_e_queima_o_codigo(ambiente, verif):
    cli, _, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    code = _codigo(cli, conta, cid)["code"]
    r = _token(cli, cid, code, verif=verif)
    assert r.status_code == 400 and r.json()["error"] == "invalid_grant"
    assert _token(cli, cid, code).json()["error"] == "invalid_grant"                # uma tentativa só


def test_codigo_reusado_revoga_a_familia(ambiente):
    cli, dp, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    code = _codigo(cli, conta, cid)["code"]
    t = _token(cli, cid, code).json()
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) == conta.conta_id
    assert _token(cli, cid, code).json()["error"] == "invalid_grant"
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) is None


def test_codigo_expira_em_60_s(ambiente):
    _, dp, conta = ambiente
    c = oauth.registrar_cliente(dp, "x", [CB])
    agora = time.time()
    code = oauth.emitir_codigo(dp, client_id=c["client_id"], conta_id=conta.conta_id, redirect_uri=CB, desafio=DESAFIO, recurso=MCP, escopo="mcp", agora=agora)
    with pytest.raises(oauth.ErroOAuth):
        oauth.trocar_codigo(dp, codigo=code, client_id=c["client_id"], redirect_uri=CB, verificador=VERIF, recurso=MCP, agora=agora + 61)


def test_codigo_com_outro_cliente_redirect_ou_recurso(ambiente):
    cli, _, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    outro = _registrar(cli, client_name="Outro").json()["client_id"]
    assert _token(cli, outro, _codigo(cli, conta, cid)["code"]).json()["error"] == "invalid_grant"
    assert _token(cli, cid, _codigo(cli, conta, cid)["code"], redirect_uri=CB + "x").json()["error"] == "invalid_grant"
    assert _token(cli, cid, _codigo(cli, conta, cid)["code"], resource="https://outro.example/mcp").json()["error"] == "invalid_target"
    assert _token(cli, "cnaoexiste", "x").status_code == 401


def test_refresh_com_rotacao_e_reuso_revoga_a_familia(ambiente):
    cli, dp, conta = ambiente
    cid, t1 = _fluxo(cli, conta)
    r2 = cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": t1["refresh_token"], "client_id": cid, "resource": MCP})
    t2 = r2.json()
    assert r2.status_code == 200 and t2["refresh_token"] != t1["refresh_token"] and oauth.verificar_acesso(dp, t2["access_token"], MCP)
    reuso = cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": t1["refresh_token"], "client_id": cid})
    assert reuso.json()["error"] == "invalid_grant"
    assert oauth.verificar_acesso(dp, t2["access_token"], MCP) is None
    assert cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": t2["refresh_token"], "client_id": cid}).json()["error"] == "invalid_grant"


def test_token_expirado_e_revogado(ambiente):
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    assert oauth.verificar_acesso(dp, t["access_token"], MCP, agora=time.time() + 3601) is None
    assert cli.post("/oauth/revoke", data={"token": t["refresh_token"], "client_id": cid}).status_code == 200
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) is None
    assert cli.post("/oauth/revoke", data={"token": "lixo"}).status_code == 200


def test_grant_sem_suporte_e_parametro_repetido(ambiente):
    cli, _, _ = ambiente
    cid = _registrar(cli).json()["client_id"]
    assert cli.post("/oauth/token", data={"grant_type": "client_credentials", "client_id": cid}).json()["error"] == "unsupported_grant_type"
    r = cli.post("/oauth/token", content=f"grant_type=refresh_token&client_id={cid}&client_id={cid}",
                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert r.json()["error"] == "invalid_request"


def test_nenhum_token_ou_codigo_fica_gravado(ambiente):
    cli, dp, conta = ambiente
    cid = _registrar(cli).json()["client_id"]
    code = _codigo(cli, conta, cid)["code"]
    t = _token(cli, cid, code).json()
    bruto = b"".join(p.read_bytes() for p in (dp / "auth").glob("oauth.db*"))
    for segredo in (code, t["access_token"].rsplit("_", 1)[1], t["refresh_token"].rsplit("_", 1)[1]):
        assert segredo.encode() not in bruto


# ── perfil, exclusão e manutenção ──────────────────────────────────────────

def test_aplicativos_conectados_no_perfil_e_revogacao(ambiente):
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    apps = cli.get("/auth/perfil").json()["aplicativos"]
    assert apps["disponivel"] and len(apps["lista"]) == 1
    app = apps["lista"][0]
    assert app["cliente"] == "ChatGPT" and app["host"] == "chatgpt.com" and "token" not in json.dumps(app)
    assert cli.delete(f"/auth/perfil/aplicativos/{app['id']}").status_code == 400                      # sem X-Arandu-Acao
    assert cli.delete(f"/auth/perfil/aplicativos/{app['id']}", headers={"X-Arandu-Acao": "1"}).json() == {"revogada": True}
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) is None
    assert cli.get("/auth/perfil").json()["aplicativos"]["lista"] == []


def test_exclusao_de_conta_revoga_e_a_manutencao_apaga(ambiente):
    from datetime import datetime, timedelta, timezone

    from api.auth.manutencao import executar
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    assert cli.post("/auth/perfil/excluir", headers={"X-Arandu-Acao": "1"}).status_code == 200
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) is None
    executar(dp, datetime.now(timezone.utc) + timedelta(days=31))
    with sqlite3.connect(dp / "auth" / "oauth.db") as con:
        assert con.execute("SELECT COUNT(*) FROM concessoes WHERE conta_id=?", (conta.conta_id,)).fetchone()[0] == 0
        assert con.execute("SELECT COUNT(*) FROM codigos WHERE conta_id=?", (conta.conta_id,)).fetchone()[0] == 0


def test_limpeza_tira_vencidos_e_clientes_ociosos(ambiente):
    cli, dp, conta = ambiente
    cid, _ = _fluxo(cli, conta)
    ocioso = _registrar(cli, client_name="Ocioso").json()["client_id"]
    out = oauth.limpeza(dp, time.time() + 91 * 86400)
    assert out["oauth_tokens"] == 2 and out["oauth_concessoes"] == 1
    assert oauth.cliente(dp, ocioso) is None


# ── lado do MCP ────────────────────────────────────────────────────────────

def _mw(monkeypatch, conta_id="conta-1"):
    from mcp_server import chave as m
    monkeypatch.setenv("MCP_KEY_ATIVA", "0")
    vistos = []

    def api(req: httpx.Request) -> httpx.Response:
        corpo = json.loads(req.content)
        if req.url.path == "/internal/oauth/verificar":
            vistos.append(corpo["recurso"])
            return httpx.Response(200, json={"valida": True, "conta_id": conta_id} if corpo["token"].endswith("A" * 52) else {"valida": False})
        return httpx.Response(200, json={})
    return m.ChaveMiddleware(None, api_url="http://api", token="t", cliente=httpx.AsyncClient(transport=httpx.MockTransport(api))), vistos


def _chamar(mw, headers):
    resp, estado = {}, {}

    async def app(scope, receive, send):
        estado.update(scope.get("state", {}))
        await send({"type": "http.response.start", "status": 200, "headers": []})
        await send({"type": "http.response.body", "body": b"ok"})

    mw.app = app

    async def send(msg):
        if msg["type"] == "http.response.start":
            resp["status"] = msg["status"]
            resp["headers"] = {k.decode(): v.decode() for k, v in msg["headers"]}

    scope = {"type": "http", "method": "POST", "path": "/mcp", "headers": [(k.lower().encode(), v.encode()) for k, v in headers.items()], "client": ("2001:db8::1", 1)}
    asyncio.run(mw(scope, lambda: None, send))
    return resp, estado


def test_mcp_aceita_token_oauth_e_vira_user(ambiente, monkeypatch):
    mw, vistos = _mw(monkeypatch)
    r, estado = _chamar(mw, {"Authorization": "Bearer x_oat_AAAAAAAA_" + "A" * 52})
    assert r["status"] == 200 and estado == {"access_tier": "user", "conta_id": "conta-1"} and vistos == [MCP]


def test_mcp_401_aponta_os_metadados_do_recurso(ambiente, monkeypatch):
    mw, _ = _mw(monkeypatch)
    r, _ = _chamar(mw, {"Authorization": "Bearer x_oat_AAAAAAAA_" + "B" * 52})
    cab = r["headers"]["www-authenticate"]
    assert r["status"] == 401 and f'resource_metadata="{ISS}/.well-known/oauth-protected-resource/mcp"' in cab and 'error="invalid_token"' in cab
    # chave desligada: bearer que não é `_oat_` é ignorado (anônimo), como antes do OAuth
    for token in ("x_ort_AAAAAAAA_" + "A" * 52, "qualquer"):
        r, estado = _chamar(mw, {"Authorization": f"Bearer {token}"})
        assert r["status"] == 200 and estado == {}
    # chave ligada: o mesmo bearer é 401 com o desafio
    monkeypatch.setenv("MCP_KEY_ATIVA", "1")
    r, _ = _chamar(mw, {"Authorization": "Bearer qualquer"})
    assert r["status"] == 401 and "resource_metadata=" in r["headers"]["www-authenticate"]
    r, estado = _chamar(mw, {})
    assert r["status"] == 200 and estado == {}                                           # sem token: prévia anônima, como antes


def test_tools_declaram_securityschemes_so_com_oauth(ambiente, monkeypatch):
    from mcp_server import esquemas_auth

    class T:
        meta = None

    class M:
        pass
    m = M()
    m._tool_manager = M()
    m._tool_manager._tools = {"asn_contatos": T(), "asn_detalhe": T()}
    assert esquemas_auth.aplicar(m) == 2
    assert m._tool_manager._tools["asn_contatos"].meta["securitySchemes"] == [{"type": "oauth2", "scopes": ["mcp"]}]
    assert {"type": "noauth"} in m._tool_manager._tools["asn_detalhe"].meta["securitySchemes"]
    monkeypatch.setenv("OAUTH_ATIVO", "0")
    assert esquemas_auth.aplicar(m) == 0


def test_tool_que_exige_conta_devolve_o_desafio(ambiente):
    from mcp_server.esquemas_auth import sem_conta
    r = sem_conta({"contatos_liberados": False}, "Vincule a conta.")
    d = r.model_dump(by_alias=True)
    assert d["isError"] is True and d["structuredContent"] == {"contatos_liberados": False}
    desafio = d["_meta"]["mcp/www_authenticate"][0]
    assert desafio.startswith("Bearer ") and "resource_metadata=" in desafio and 'error="invalid_token"' in desafio


@pytest.mark.parametrize("client_id", ["cliente-ç", "\u00e9" * 10, "\U0001F600"])
def test_client_id_nao_ascii_nao_gera_500(ambiente, client_id):
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    assert cli.post("/oauth/revoke", data={"token": t["refresh_token"], "client_id": client_id}).status_code == 200
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) == conta.conta_id          # de outro cliente: não revoga
    r = cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": t["refresh_token"], "client_id": client_id})
    assert r.status_code == 401 and r.json()["error"] == "invalid_client"
    assert oauth.ler_pedido(dp, "x", client_id) is None


def test_registro_repetido_devolve_o_mesmo_client_id_sem_linha_nova(ambiente):
    cli, dp, _ = ambiente
    uris = ("https://claude.ai/api/mcp/auth_callback", CB)
    a = _registrar(cli, uris).json()
    b = _registrar(cli, tuple(reversed(uris)) + (CB,)).json()
    assert a["client_id"] == b["client_id"] and a["client_id_issued_at"] == b["client_id_issued_at"]
    assert _registrar(cli, uris, client_name="Outro").json()["client_id"] != a["client_id"]
    with sqlite3.connect(dp / "auth" / "oauth.db") as con:
        assert con.execute("SELECT COUNT(*) FROM clientes").fetchone()[0] == 2


def test_callbacks_fixos_fora_dos_limites_e_os_outros_limitados(ambiente, monkeypatch):
    cli, _, _ = ambiente
    monkeypatch.setenv("OAUTH_REGISTRO_POR_HORA", "1")
    monkeypatch.setenv("OAUTH_REGISTRO_GLOBAL_POR_HORA", "1")
    assert all(_registrar(cli, (CB,), client_name=f"n{i}").status_code == 201 for i in range(5))    # exatos: sem limite
    assert _registrar(cli, ("http://127.0.0.1:9/cb",)).status_code == 201
    assert _registrar(cli, ("http://127.0.0.1:10/cb",)).status_code == 429
    assert _registrar(cli, ("http://127.0.0.1:9/cb",)).status_code == 201                           # repetido: não gasta limite


@pytest.mark.parametrize("nome,uri,aviso", [("ChatGPT", CB, False), ("Chat GPT", "https://chatgpt.com/connector/oauth/abc", True),
                                            ("Open-AI connector", "http://127.0.0.1:9/cb", True), ("Meu app", "https://chatgpt.com/connector/oauth/abc", False),
                                            ("CLAUDE", "https://chatgpt.com/connector/oauth/abc", True), (None, "https://chatgpt.com/connector/oauth/abc", False)])
def test_aviso_de_nome_que_imita_cliente_conhecido(nome, uri, aviso):
    from api.auth.oauth_router import nome_imita_conhecido
    assert nome_imita_conhecido(nome, uri) is aviso


def test_sair_de_todos_desconecta_os_aplicativos(ambiente):
    cli, dp, conta = ambiente
    cid, t = _fluxo(cli, conta)
    assert cli.post("/auth/perfil/sair-de-todos", headers={"X-Arandu-Acao": "1"}).status_code == 200
    assert oauth.verificar_acesso(dp, t["access_token"], MCP) is None
    assert cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": t["refresh_token"], "client_id": cid}).json()["error"] == "invalid_grant"
    assert oauth.concessoes_da_conta(dp, conta.conta_id) == []
