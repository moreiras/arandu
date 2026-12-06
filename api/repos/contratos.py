# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contratos públicos publicados: `contratos/operadoras.json.gz`, `municipios.json.gz`, `resumo.json.gz`, `servicos.json.gz`, `ufs.json.gz`, `precos.json.gz` e `precos_observacoes.json.gz`, mais os quatro do PNCP (`pncp_servicos`, `pncp_ufs`, `pncp_precos`, `pncp_precos_observacoes`)."""
from __future__ import annotations

from typing import Optional

from api.repos.base import ArtifactRepo


class ContratosRepo(ArtifactRepo):
    def operadoras_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "contratos/operadoras.json.gz")

    def municipios_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "contratos/municipios.json.gz")

    def resumo_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "contratos/resumo.json.gz")

    def servicos_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/servicos.json.gz`: contratações por classe de serviço, região e UF (nacional), com a tabela plana `linhas`."""
        return self.ler(date_str, "contratos/servicos.json.gz")

    def ufs_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/ufs.json.gz`: por UF, o resumo, os fornecedores de telecom (com `cnpj` e `empresa`) e os grupos econômicos."""
        return self.ler(date_str, "contratos/ufs.json.gz")

    def precos_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/precos.json.gz`: metadados, funil, descartes e agregados do preço homologado por Mbps por mês."""
        return self.ler(date_str, "contratos/precos.json.gz")

    def precos_observacoes_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/precos_observacoes.json.gz`: uma linha por observação utilizável (com `cnpj` e `empresa`), por data da compra decrescente."""
        return self.ler(date_str, "contratos/precos_observacoes.json.gz")

    def pncp_servicos_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/pncp_servicos.json.gz`: o mesmo que `servicos.json.gz`, lido dos itens e resultados do PNCP (todas as esferas e plataformas)."""
        return self.ler(date_str, "contratos/pncp_servicos.json.gz")

    def pncp_ufs_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/pncp_ufs.json.gz`: o mesmo que `ufs.json.gz`, do PNCP."""
        return self.ler(date_str, "contratos/pncp_ufs.json.gz")

    def pncp_precos_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/pncp_precos.json.gz`: o mesmo que `precos.json.gz`, do PNCP, com a cobertura e a divisão por plataforma."""
        return self.ler(date_str, "contratos/pncp_precos.json.gz")

    def pncp_precos_observacoes_doc(self, date_str: str) -> Optional[dict]:
        """`contratos/pncp_precos_observacoes.json.gz`: o mesmo que `precos_observacoes.json.gz`, do PNCP."""
        return self.ler(date_str, "contratos/pncp_precos_observacoes.json.gz")
