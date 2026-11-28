# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Configuração do OAuth 2.1 do MCP, lida pela API (servidor de autorização) e pelo MCP (servidor de recurso).

Desligado por padrão: `OAUTH_ATIVO=1` e `OAUTH_PEPPER` com 32+ caracteres ligam. O emissor (`issuer`) é `OAUTH_ISSUER` ou `SITE_URL`; os
recursos aceitos são `OAUTH_RECURSOS` (lista separada por vírgula) ou `<issuer>/mcp`. Nada de domínio no código: tudo vem do `.env`.
A lista branca de `redirect_uri` fica em `config/oauth.yaml`.
"""
from __future__ import annotations

import functools
import ipaddress
import os
import re
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

import yaml

from core.site import carregar

ESCOPO = "mcp"
TTL_CODIGO_S = 60
TTL_ACESSO_S = 3600
TTL_PEDIDO_S = 600
REFRESH_DIAS_PADRAO = 30
_RAIZ = Path(__file__).resolve().parents[2]


def ligado() -> bool:
    """Só a chave `OAUTH_ATIVO`: é o que o MCP lê (ele não tem o pepper)."""
    return os.environ.get("OAUTH_ATIVO", "0").strip().lower() in ("1", "true", "sim")


def ativo() -> bool:
    """Na API: ligado e com pepper."""
    return ligado() and len(os.environ.get("OAUTH_PEPPER", "")) >= 32


def refresh_dias() -> int:
    try:
        return min(365, max(1, int(os.environ.get("OAUTH_REFRESH_DIAS", str(REFRESH_DIAS_PADRAO)))))
    except ValueError:
        return REFRESH_DIAS_PADRAO


def issuer() -> str:
    """Identificador do servidor de autorização (RFC 8414): origem pública do site, sem barra final. É o `iss` da RFC 9207, exato."""
    return (os.environ.get("OAUTH_ISSUER", "").strip() or carregar().url).rstrip("/")


def _canon(url: str) -> str:
    return (url or "").strip().rstrip("/")


def recursos() -> list[str]:
    """URLs dos servidores de recurso (RFC 8707) para os quais se emite token: a URL pública do MCP."""
    brutos = [r for r in (os.environ.get("OAUTH_RECURSOS", "") or "").split(",") if r.strip()]
    return [_canon(r) for r in brutos] or [f"{issuer()}/mcp"]


def recurso_canonico(valor: Optional[str]) -> Optional[str]:
    """O recurso configurado que `valor` designa (com ou sem a barra final) ou `None`. Sem `resource`, só vale se há um recurso só."""
    if not valor:
        r = recursos()
        return r[0] if len(r) == 1 else None
    v = _canon(valor)
    return v if v in recursos() else None


def url_metadados_recurso(recurso: Optional[str] = None) -> str:
    """URL do documento RFC 9728 do recurso: `/.well-known/oauth-protected-resource` inserido entre a origem e o caminho (§3.1)."""
    p = urlsplit(recurso or recursos()[0])
    return f"{p.scheme}://{p.netloc}/.well-known/oauth-protected-resource{p.path.rstrip('/')}"


@functools.lru_cache(maxsize=1)
def _lista_branca() -> dict:
    with open(_RAIZ / "config" / "oauth.yaml", encoding="utf-8") as f:
        return (yaml.safe_load(f) or {}).get("redirect_uris") or {}


_SEGMENTO = re.compile(r"[A-Za-z0-9_-]{1,128}")
_LOOPBACK = {"127.0.0.1", "localhost", "::1"}


def redirect_exato(uri: str) -> bool:
    """`uri` é um dos callbacks fixos (`exatos`) da lista branca: o código só pode ir para o próprio ChatGPT/claude.ai/claude.com."""
    return isinstance(uri, str) and uri in (_lista_branca().get("exatos") or [])


def redirect_permitido(uri: str) -> bool:
    """`uri` casa com a lista branca? Sem fragmento, sem credenciais, sem caractere de controle; prefixo só com um segmento simples depois."""
    if not isinstance(uri, str) or not uri or len(uri) > 512 or any(ord(c) <= 0x20 or ord(c) == 0x7f for c in uri) or "\\" in uri:
        return False
    try:
        p = urlsplit(uri)
        porta = p.port
    except ValueError:
        return False
    if p.fragment or "#" in uri or p.username or p.password:
        return False
    lb = _lista_branca()
    if uri in (lb.get("exatos") or []):
        return True
    for pref in lb.get("prefixos") or []:
        if uri.startswith(pref) and _SEGMENTO.fullmatch(uri[len(pref):]):
            return True
    if lb.get("loopback") and p.scheme == "http" and (p.hostname or "") in _LOOPBACK and porta is not None and not p.query:
        if p.hostname != "localhost":
            ipaddress.ip_address(p.hostname)            # valida a forma literal
        return True
    return False
