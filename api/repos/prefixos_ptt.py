# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Prefixos de cada AS nos PTTs do IX.br publicados: `prefixos_ptt/meta.json` e `prefixos_ptt/asns/{asn}.json.gz`."""
from __future__ import annotations

from collections import OrderedDict
from threading import Lock
from typing import Optional

from api.repos.base import ArtifactRepo

MAX_ASNS = 256          # arquivos de AS em memória: um por AS, então o cache por data da base cresceria com cada AS consultado


class PrefixosPttRepo(ArtifactRepo):
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self._asns: OrderedDict[tuple[str, int], Optional[dict]] = OrderedDict()
        self._trava = Lock()

    def meta(self, date_str: str) -> Optional[dict]:
        return self.ler(date_str, "prefixos_ptt/meta.json")

    def asn_doc(self, date_str: str, asn: int) -> Optional[dict]:
        """Documento do AS (LRU limitado; a chave leva a data). None se o snapshot não tem o artefato ou o AS não aparece em PTT algum."""
        if self.meta(date_str) is None:
            return None
        chave = (date_str, asn)
        with self._trava:
            if chave in self._asns:
                self._asns.move_to_end(chave)
                return self._asns[chave]
        doc = self._ler_do_disco(date_str, f"prefixos_ptt/asns/{asn}.json.gz")
        with self._trava:
            self._asns[chave] = doc
            while len(self._asns) > MAX_ASNS:
                self._asns.popitem(last=False)
        return doc

    def invalidar(self, date_str: str, arquivo: Optional[str] = None) -> None:
        super().invalidar(date_str, arquivo)
        with self._trava:
            for k in [k for k in self._asns if k[0] == date_str]:
                del self._asns[k]
