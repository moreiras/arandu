# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Servidor de autorização OAuth 2.1 do MCP: o assistente (ChatGPT, claude.ai, clientes locais) obtém um bearer para a conta do site.

Rotas fora de `/api/v1` e do OpenAPI público, como as de `/auth`:

  GET  /.well-known/oauth-authorization-server     metadados (RFC 8414)
  GET  /.well-known/oauth-protected-resource[/…]   metadados do recurso MCP (RFC 9728)
  POST /oauth/register                             registro dinâmico de cliente público (RFC 7591), limitado por rede
  GET  /oauth/authorize                            código com PKCE S256 (RFC 7636), `resource` (RFC 8707) e `iss` (RFC 9207)
  POST /oauth/pedido · /oauth/consentimento        a tela de consentimento do site lê o pedido e devolve a decisão (cookie)
  POST /oauth/token                                authorization_code e refresh_token com rotação
  POST /oauth/revoke                               RFC 7009

A autenticação é o login federado que o site já tem (Google, LinkedIn, PeeringDB): sem cookie, o /authorize manda ao `/login` com `next=` relativo.
O token resolve para o mesmo `conta_id` e o mesmo nível *user* da chave de MCP, com as mesmas cotas. Nada aqui registra token, código, IP nem e-mail.
"""
from __future__ import annotations

import os
import re
import threading
import time
from collections import deque
from typing import Optional
from urllib.parse import parse_qsl, quote, urlencode, urlsplit, urlunsplit

import structlog
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, Field

from api.auth import oauth, oauth_config as cfg, sessao
from api.auth.config import get_auth_config

_log = structlog.get_logger(__name__)
router = APIRouter(tags=["oauth"], include_in_schema=False)
_SEM_CACHE = {"Cache-Control": "no-store", "Pragma": "no-cache"}
_DESAFIO = re.compile(r"[A-Za-z0-9_-]{43}")


def _ligado() -> None:
    if not cfg.ativo():
        raise HTTPException(404, "Not Found")


# ── metadados ────────────────────────────────────────────────────────────────

def metadados_servidor() -> dict:
    iss = cfg.issuer()
    return {
        "issuer": iss,
        "authorization_endpoint": f"{iss}/oauth/authorize",
        "token_endpoint": f"{iss}/oauth/token",
        "registration_endpoint": f"{iss}/oauth/register",
        "revocation_endpoint": f"{iss}/oauth/revoke",
        "response_types_supported": ["code"],
        "response_modes_supported": ["query"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none"],
        "revocation_endpoint_auth_methods_supported": ["none"],
        "authorization_response_iss_parameter_supported": True,
        "scopes_supported": [cfg.ESCOPO],
    }


@router.get("/.well-known/oauth-authorization-server")
def well_known_servidor() -> JSONResponse:
    _ligado()
    return JSONResponse(metadados_servidor(), headers={"Cache-Control": "public, max-age=300"})


def _metadados_recurso(recurso: str) -> JSONResponse:
    from core.site import carregar

    return JSONResponse({
        "resource": recurso,
        "authorization_servers": [cfg.issuer()],
        "scopes_supported": [cfg.ESCOPO],
        "bearer_methods_supported": ["header"],
        "resource_name": carregar().nome,
    }, headers={"Cache-Control": "public, max-age=300"})


@router.get("/.well-known/oauth-protected-resource")
def well_known_recurso() -> JSONResponse:
    _ligado()
    return _metadados_recurso(cfg.recursos()[0])


@router.get("/.well-known/oauth-protected-resource/{caminho:path}")
def well_known_recurso_caminho(caminho: str) -> JSONResponse:
    """Variante com o caminho do recurso (RFC 9728 §3.1), a que os clientes MCP tentam primeiro: `/…/oauth-protected-resource/mcp`."""
    _ligado()
    for r in cfg.recursos():
        if urlsplit(r).path.strip("/") == caminho.strip("/"):
            return _metadados_recurso(r)
    raise HTTPException(404, "Not Found")


# ── registro dinâmico (RFC 7591) ─────────────────────────────────────────────

class _Janela:
    """Contador por rede em janela deslizante de uma hora, em memória (o registro é raro; reiniciar a API zera, o que é aceitável)."""

    def __init__(self) -> None:
        self._t: dict[str, deque] = {}
        self._trava = threading.Lock()

    def permitir(self, chave: str, limite: int, agora: Optional[float] = None) -> bool:
        agora = agora or time.monotonic()
        with self._trava:
            fila = self._t.setdefault(chave, deque())
            while fila and fila[0] < agora - 3600:
                fila.popleft()
            if len(fila) >= limite:
                return False
            fila.append(agora)
            if len(self._t) > 10000:                               # teto de memória: descarta as redes sem uso recente
                for k in [k for k, f in self._t.items() if not f or f[-1] < agora - 3600]:
                    del self._t[k]
            return True


janela_registro = _Janela()


def _limite(nome: str, padrao: int) -> int:
    try:
        return max(1, int(os.environ.get(nome, str(padrao))))
    except ValueError:
        return padrao


def _nome_saneado(nome) -> Optional[str]:
    if not isinstance(nome, str):
        return None
    limpo = " ".join("".join(c for c in nome if c.isprintable() and c not in "<>\"'`").split())
    return limpo[:60] or None


_NOMES_CONHECIDOS = re.compile(r"chatgpt|openai|claude|anthropic")


def nome_imita_conhecido(nome: Optional[str], redirect_uri: str) -> bool:
    """Nome que cita ChatGPT, OpenAI, Claude ou Anthropic com retorno que não é um callback fixo deles. No prefixo
    chatgpt.com/connector/oauth/ qualquer conector do ChatGPT (inclusive o de terceiros) recebe o código, e o nome é declarado por quem
    registra: a tela mostra o aviso em vez de recusar, porque o ChatGPT legítimo sem RFC 9207 usa o mesmo prefixo e o mesmo nome."""
    if not nome or cfg.redirect_exato(redirect_uri):
        return False
    return bool(_NOMES_CONHECIDOS.search(re.sub(r"[^a-z]", "", nome.lower())))


def _erro_registro(codigo: str, descricao: str) -> JSONResponse:
    return JSONResponse({"error": codigo, "error_description": descricao}, status_code=400, headers=_SEM_CACHE)


@router.post("/oauth/register")
async def registrar(request: Request) -> JSONResponse:
    _ligado()
    from api.auth.deps import client_ip
    from api.limites import hash_da_rede

    corpo = await request.body()
    if len(corpo) > 8192:
        return _erro_registro("invalid_client_metadata", "Metadados grandes demais.")
    try:
        import json
        meta = json.loads(corpo or b"{}")
    except ValueError:
        return _erro_registro("invalid_client_metadata", "Corpo não é JSON.")
    if not isinstance(meta, dict):
        return _erro_registro("invalid_client_metadata", "Corpo não é um objeto JSON.")
    uris = meta.get("redirect_uris")
    if not isinstance(uris, list) or not 1 <= len(uris) <= 5 or not all(isinstance(u, str) for u in uris):
        return _erro_registro("invalid_redirect_uri", "redirect_uris deve ter de 1 a 5 URIs.")
    if not all(cfg.redirect_permitido(u) for u in uris):
        return _erro_registro("invalid_redirect_uri", "redirect_uri fora da lista de clientes aceitos por este servidor.")
    if meta.get("token_endpoint_auth_method", "none") != "none":
        return _erro_registro("invalid_client_metadata", "Só clientes públicos (token_endpoint_auth_method=none, com PKCE).")
    grants = meta.get("grant_types", ["authorization_code"])
    if not isinstance(grants, list) or not set(grants) <= {"authorization_code", "refresh_token"}:
        return _erro_registro("invalid_client_metadata", "grant_types aceitos: authorization_code e refresh_token.")
    if not isinstance(meta.get("response_types", ["code"]), list) or not set(meta.get("response_types", ["code"])) <= {"code"}:
        return _erro_registro("invalid_client_metadata", "response_types aceito: code.")
    dp, nome = get_auth_config(request).data_dir, _nome_saneado(meta.get("client_name"))
    # Registro repetido (mesmo nome e mesmas URIs) devolve o mesmo client_id sem linha nova e sem gastar limite. Callbacks fixos da lista
    # branca (ChatGPT, claude.ai, claude.com) ficam fora dos limites: esses clientes saem de poucos IPs e quem esgotasse o teto global
    # com poucas redes os deixaria sem conectar; o código só pode ir para eles. Loopback e prefixo seguem limitados por rede e no global.
    c = oauth.cliente_igual(dp, nome, uris)
    if c is None and not all(cfg.redirect_exato(u) for u in uris):
        if not janela_registro.permitir("rede:" + hash_da_rede(client_ip(request)), _limite("OAUTH_REGISTRO_POR_HORA", 10)) \
                or not janela_registro.permitir("global", _limite("OAUTH_REGISTRO_GLOBAL_POR_HORA", 300)):
            return JSONResponse({"error": "too_many_requests", "error_description": "Muitos registros desta rede. Tente mais tarde."},
                                status_code=429, headers={**_SEM_CACHE, "Retry-After": "3600"})
    if c is None:
        c = oauth.registrar_cliente(dp, nome, uris)
        _log.info("oauth_cliente_registrado", hosts=sorted({urlsplit(u).hostname or "" for u in uris}))
    resp = {"client_id": c["client_id"], "client_id_issued_at": int(c["criado_em"]), "redirect_uris": c["redirect_uris"],
            "grant_types": ["authorization_code", "refresh_token"], "response_types": ["code"], "token_endpoint_auth_method": "none"}
    if c["nome"]:
        resp["client_name"] = c["nome"]
    return JSONResponse(resp, status_code=201, headers=_SEM_CACHE)


# ── autorização ──────────────────────────────────────────────────────────────

def _com_parametros(uri: str, params: dict) -> str:
    """Acrescenta à query da `redirect_uri` (que pode já ter uma) sem duplicar parâmetros nossos."""
    p = urlsplit(uri)
    q = [(k, v) for k, v in parse_qsl(p.query, keep_blank_values=True) if k not in params]
    q += [(k, v) for k, v in params.items() if v is not None]
    return urlunsplit((p.scheme, p.netloc, p.path, urlencode(q), ""))


def _volta(uri: str, state: Optional[str], **params) -> RedirectResponse:
    """Resposta ao cliente, de sucesso ou de erro, sempre com `iss` (RFC 9207 §2)."""
    return RedirectResponse(_com_parametros(uri, {**params, "state": state, "iss": cfg.issuer()}), status_code=302, headers=_SEM_CACHE)


def _pagina_erro(motivo: str) -> RedirectResponse:
    """Erro em que não se pode voltar ao cliente (client_id ou redirect_uri inválidos, RFC 6749 §4.1.2.1): a tela do site explica."""
    return RedirectResponse(f"/autorizar?erro={motivo}", status_code=302, headers=_SEM_CACHE)


@router.get("/oauth/authorize")
def autorizar(request: Request) -> Response:
    _ligado()
    q = request.query_params
    if any(len(q.getlist(k)) > 1 for k in q.keys()):
        return _pagina_erro("pedido")
    a = get_auth_config(request)
    cliente = oauth.cliente(a.data_dir, q.get("client_id", ""))
    if cliente is None:
        return _pagina_erro("cliente")
    redirect_uri = q.get("redirect_uri") or (cliente["redirect_uris"][0] if len(cliente["redirect_uris"]) == 1 else "")
    if redirect_uri not in cliente["redirect_uris"] or not cfg.redirect_permitido(redirect_uri):
        return _pagina_erro("redirect")
    state = q.get("state")
    if state is not None and len(state) > 1024:
        return _pagina_erro("pedido")
    if q.get("response_type") != "code":
        return _volta(redirect_uri, state, error="unsupported_response_type", error_description="Só response_type=code.")
    if q.get("code_challenge_method") != "S256" or not _DESAFIO.fullmatch(q.get("code_challenge") or ""):
        return _volta(redirect_uri, state, error="invalid_request", error_description="PKCE obrigatório: code_challenge com code_challenge_method=S256.")
    recurso = cfg.recurso_canonico(q.get("resource"))
    if recurso is None:
        return _volta(redirect_uri, state, error="invalid_target", error_description="resource desconhecido para este servidor.")
    user = sessao.usuario_do_cookie(request.cookies.get("auth_token"), a.jwt_secret, a.data_dir)
    if not user:
        return RedirectResponse("/login?next=" + quote(f"/oauth/authorize?{request.url.query}", safe=""), status_code=302, headers=_SEM_CACHE)
    pid = oauth.criar_pedido(a.data_dir, user["conta_id"], {
        "client_id": cliente["client_id"], "redirect_uri": redirect_uri, "state": state, "desafio": q["code_challenge"],
        "recurso": recurso, "escopo": cfg.ESCOPO,                  # escopos desconhecidos são ignorados: o token só serve ao MCP
    })
    return RedirectResponse(f"/autorizar?pedido={pid}", status_code=302, headers=_SEM_CACHE)


def _conta(request: Request):
    a = get_auth_config(request)
    user = sessao.usuario_do_cookie(request.cookies.get("auth_token"), a.jwt_secret, a.data_dir)
    if not user:
        raise HTTPException(401, "Esta ação exige login. Faça login para continuar.")
    return a, user


class _Pedido(BaseModel):
    pedido: str = Field(max_length=64)


class _Decisao(_Pedido):
    autorizar: bool


@router.post("/oauth/pedido")
def ver_pedido(request: Request, corpo: _Pedido) -> JSONResponse:
    """O que a tela de consentimento mostra: o nome que o cliente declarou e o host para onde a resposta volta."""
    _ligado()
    a, user = _conta(request)
    d = oauth.ler_pedido(a.data_dir, corpo.pedido, user["conta_id"])
    if d is None:
        raise HTTPException(404, "Pedido de autorização inexistente ou expirado. Volte ao aplicativo e tente conectar de novo.")
    c = oauth.cliente(a.data_dir, d["client_id"]) or {}
    from datetime import datetime, timezone
    criado = c.get("criado_em")
    return JSONResponse({"cliente": c.get("nome"), "host": urlsplit(d["redirect_uri"]).hostname, "recurso": d["recurso"],
                         "registrado_em": datetime.fromtimestamp(criado, timezone.utc).strftime("%Y-%m-%d") if criado else None,
                         "aviso_nome": nome_imita_conhecido(c.get("nome"), d["redirect_uri"])}, headers=_SEM_CACHE)


@router.post("/oauth/consentimento")
def decidir(request: Request, corpo: _Decisao) -> JSONResponse:
    """Autorizar emite o código (60 s, uso único); negar devolve `access_denied`. As duas respostas levam `iss`."""
    _ligado()
    if not request.headers.get("X-Arandu-Acao"):
        raise HTTPException(400, "Cabeçalho X-Arandu-Acao ausente.")
    a, user = _conta(request)
    d = oauth.ler_pedido(a.data_dir, corpo.pedido, user["conta_id"], consumir=True)
    if d is None:
        raise HTTPException(404, "Pedido de autorização inexistente ou expirado. Volte ao aplicativo e tente conectar de novo.")
    if not corpo.autorizar:
        destino = _com_parametros(d["redirect_uri"], {"error": "access_denied", "error_description": "O titular da conta negou o acesso.",
                                                      "state": d.get("state"), "iss": cfg.issuer()})
        return JSONResponse({"redirect": destino}, headers=_SEM_CACHE)
    codigo = oauth.emitir_codigo(a.data_dir, client_id=d["client_id"], conta_id=user["conta_id"], redirect_uri=d["redirect_uri"],
                                 desafio=d["desafio"], recurso=d["recurso"], escopo=d["escopo"])
    _log.info("oauth_consentimento", conta=user["conta_id"][:8])
    return JSONResponse({"redirect": _com_parametros(d["redirect_uri"], {"code": codigo, "state": d.get("state"), "iss": cfg.issuer()})},
                        headers=_SEM_CACHE)


# ── token e revogação ────────────────────────────────────────────────────────

def _erro_token(codigo: str, descricao: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": codigo, "error_description": descricao}, status_code=status, headers=_SEM_CACHE)


async def _formulario(request: Request) -> Optional[dict]:
    """Corpo `application/x-www-form-urlencoded` (RFC 6749 §3.2) sem parâmetro repetido; `None` se não for isso."""
    if not (request.headers.get("content-type") or "").lower().startswith("application/x-www-form-urlencoded"):
        return None
    corpo = await request.body()
    if len(corpo) > 8192:
        return None
    try:
        pares = parse_qsl(corpo.decode("utf-8"), keep_blank_values=True, strict_parsing=False)
    except UnicodeDecodeError:
        return None
    d: dict = {}
    for k, v in pares:
        if k in d:
            return None
        d[k] = v
    return d


@router.post("/oauth/token")
async def token(request: Request) -> JSONResponse:
    _ligado()
    f = await _formulario(request)
    if f is None:
        return _erro_token("invalid_request", "Corpo application/x-www-form-urlencoded, sem parâmetro repetido.")
    a = get_auth_config(request)
    client_id = f.get("client_id", "")
    if oauth.cliente(a.data_dir, client_id) is None:
        return _erro_token("invalid_client", "client_id desconhecido.", 401)
    recurso = f.get("resource")
    if recurso is not None and cfg.recurso_canonico(recurso) is None:
        return _erro_token("invalid_target", "resource desconhecido para este servidor.")
    try:
        if f.get("grant_type") == "authorization_code":
            r = oauth.trocar_codigo(a.data_dir, codigo=f.get("code", ""), client_id=client_id, redirect_uri=f.get("redirect_uri", ""),
                                    verificador=f.get("code_verifier", ""), recurso=recurso)
        elif f.get("grant_type") == "refresh_token":
            r = oauth.renovar(a.data_dir, refresh=f.get("refresh_token", ""), client_id=client_id, recurso=recurso)
        else:
            return _erro_token("unsupported_grant_type", "grant_type aceitos: authorization_code e refresh_token.")
    except oauth.ErroOAuth as e:
        _log.info("oauth_token_recusado", erro=e.codigo, grant=f.get("grant_type"))
        return _erro_token(e.codigo, e.descricao)
    return JSONResponse(r, headers=_SEM_CACHE)


@router.post("/oauth/revoke")
async def revogar(request: Request) -> JSONResponse:
    _ligado()
    f = await _formulario(request)
    if f is None or not f.get("token"):
        return _erro_token("invalid_request", "Parâmetro token ausente.")
    oauth.revogar_token(get_auth_config(request).data_dir, f["token"], f.get("client_id") or None)
    return JSONResponse({}, headers=_SEM_CACHE)             # RFC 7009 §2.2: 200 também para token desconhecido
