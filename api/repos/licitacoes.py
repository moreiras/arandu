# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações com propostas em aberto: o estado atual (`cache/licitacoes/abertas_atual.json.gz`, sem data) e a cópia imutável de cada snapshot (`licitacoes/abertas.json.gz`).

O estado atual é regravado de forma atômica pelo coletor a cada rodada: a leitura guarda o documento junto da assinatura do arquivo (mtime e tamanho) e só relê quando ela muda.
Fica numa tupla (não num mapeamento por data), por isso a guarda de memória (`api/memoria.py`) não o trata como cache de data antiga: é um arquivo pequeno e único.
"""
from __future__ import annotations

import gzip
import json
import logging
from pathlib import Path
from typing import Optional

from api.repos.base import ArtifactRepo
from core import licitacoes_abertas as la

_log = logging.getLogger("arandurape")


class LicitacoesRepo(ArtifactRepo):
    def __init__(self, pub, base: Path):
        super().__init__(pub)
        self._base = base
        self._atual: Optional[tuple] = None        # (assinatura do arquivo, documento)

    def abertas_doc(self, date_str: str) -> Optional[dict]:
        """`licitacoes/abertas.json.gz` do snapshot: o que estava com propostas em aberto na coleta daquela data."""
        return self.ler(date_str, la.ARQUIVO)

    def atual_doc(self) -> Optional[dict]:
        """O estado atual de `cache/`; `None` se ainda não há coleta. Relê só quando o arquivo muda; se a nova leitura falhar, fica o último documento bom."""
        caminho = la.caminho_atual(self._base)
        try:
            st = caminho.stat()
        except OSError:
            return None
        assinatura = (st.st_mtime_ns, st.st_size)
        guardado = self._atual
        if guardado is not None and guardado[0] == assinatura:
            return guardado[1]
        try:
            with gzip.open(caminho, "rt", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception:
            _log.warning("failed to load %s", caminho.name)
            return guardado[1] if guardado is not None else None
        self._atual = (assinatura, doc)
        return doc
