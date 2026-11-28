# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurapé.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""`serverInfo` do MCP: versão do site (VERSION) e endereço do site, não a versão do pacote `mcp`."""


def test_server_info_anuncia_versao_e_site():
    from core.common import app_version
    from core.site import SITE
    from mcp_server.contexto import mcp

    opcoes = mcp._mcp_server.create_initialization_options()
    assert opcoes.server_version == app_version()
    assert mcp._mcp_server.website_url == SITE.url
