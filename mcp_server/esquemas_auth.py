# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Autenticação por tool para clientes que a entendem (Apps SDK da OpenAI), sem mudar nada para os outros.

Com `OAUTH_ATIVO=1`, cada tool declara em `_meta.securitySchemes` se aceita anônimo (`noauth` e `oauth2`) ou exige conta (só `oauth2`). Quem
chama sem conta uma tool que exige conta recebe um resultado com `isError` e `_meta["mcp/www_authenticate"]`, o desafio que faz o ChatGPT
abrir a vinculação da conta. São campos de `_meta` (extensão da OpenAI, fora da especificação do MCP): cliente que não os conhece os ignora e
lê o texto do erro. A prévia anônima continua: as tools abertas respondem sem token, como antes.
"""
from __future__ import annotations

from mcp.types import CallToolResult, TextContent

from api.auth import oauth_config

#: Tools que só respondem com conta (chave de MCP ou token OAuth).
EXIGEM_CONTA = frozenset({"asn_contatos", "operadora_contatos"})
ABERTA = [{"type": "noauth"}, {"type": "oauth2", "scopes": [oauth_config.ESCOPO]}]
COM_CONTA = [{"type": "oauth2", "scopes": [oauth_config.ESCOPO]}]


def aplicar(mcp) -> int:
    """Põe `securitySchemes` no `_meta` de cada tool (inclusive os aliases ocultos). Sem OAuth ligado, não toca em nada."""
    if not oauth_config.ligado():
        return 0
    n = 0
    for nome, tool in mcp._tool_manager._tools.items():
        tool.meta = {**(tool.meta or {}), "securitySchemes": COM_CONTA if nome in EXIGEM_CONTA else ABERTA}
        n += 1
    return n


def sem_conta(estruturado: dict, texto: str) -> CallToolResult:
    """Resultado de tool que exige conta chamada sem ela. `invalid_token` (RFC 6750 §3.1) e não `insufficient_scope`: falta a credencial,
    não um escopo; o único escopo (`mcp`) já dá acesso a tudo."""
    from mcp_server.chave import www_authenticate

    return CallToolResult(
        content=[TextContent(type="text", text=texto)],
        structuredContent=estruturado,
        isError=True,
        _meta={"mcp/www_authenticate": [www_authenticate("invalid_token", "Esta ferramenta exige vincular uma conta do site.")]},
    )
