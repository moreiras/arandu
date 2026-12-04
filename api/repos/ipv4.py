# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Mercado de IPv4 publicado: `ipv4/{transferencias,mercado,recuperacao,blocos_br}.json.gz` e os eventos do `delegated` com o Brasil até a data do snapshot (`interno/ipv4/eventos_br.jsonl.gz`)."""
from __future__ import annotations

import ipaddress
from pathlib import Path
from typing import Callable, Optional

from api.repos.base import ArtifactRepo
from core import autocontido


class Ipv4Repo(ArtifactRepo):
    def __init__(self, pub: Callable[[str], Path], base: Path):
        super().__init__(pub)
        self._base = Path(base)
        self._eventos: dict[str, list[dict]] = {}          # data → eventos; só as 2 últimas lidas

    def transferencias_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/transferencias.json.gz")

    def mercado_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/mercado.json.gz")

    def recuperacao_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/recuperacao.json.gz")

    def blocos_br_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/blocos_br.json.gz")

    def espaco_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/ips_sem_uso.json.gz")

    def uso_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/uso_por_terceiros.json.gz")

    def subasig_doc(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "ipv4/subasignacoes.json.gz")

    def eventos_br(self, date_str: str) -> list[dict]:
        """Eventos do `delegated` que envolvem o Brasil (país de um dos lados) até a data do snapshot, do mais recente ao mais antigo, com o intervalo
        de endereços já em inteiros (`_i0`, `_i1`)."""
        if date_str not in self._eventos:
            out = autocontido.ler_jsonl(autocontido.caminho(self._base, date_str, autocontido.IPV4_EVENTOS))
            for e in out:
                i0 = int(ipaddress.IPv4Address(e["inicio"]))
                e["_i0"], e["_i1"] = i0, i0 + e["quantidade"] - 1
            out.sort(key=lambda e: (e["data"], e["id"]), reverse=True)
            while len(self._eventos) >= 2:
                self._eventos.pop(next(iter(self._eventos)))
            self._eventos[date_str] = out
        return self._eventos[date_str]
