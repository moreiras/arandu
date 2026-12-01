# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Count-min sketch de contadores de 8 bits, só com a biblioteca padrão.

Serve para contar a frequência de chaves em dezenas de milhões de linhas sem guardar as chaves. Garantia: `estimar(k)` NUNCA é menor que o número
de `adicionar(k)` (até a saturação em 255, que o resultado já indica como "255 ou mais"); o erro é só para cima. Atualização conservadora: só os
contadores no mínimo sobem, o que reduz a superestimação sem perder a garantia.

O hash é o `hash()` do `str` (64 bits), sorteado por processo: o sketch vale só dentro do processo que o preencheu e nunca é gravado. As
`profundidade` posições saem de um hash duplo (Kirsch-Mitzenmacher): `(h1 + i·h2) mod largura`.
"""
from __future__ import annotations

SATURA = 255


class CountMin:
    def __init__(self, largura_log2: int = 28, profundidade: int = 3):
        if not (4 <= largura_log2 <= 32) or profundidade < 1:
            raise ValueError("largura_log2 entre 4 e 32 e profundidade >= 1")
        self.largura = 1 << largura_log2
        self._mascara = self.largura - 1
        self.profundidade = profundidade
        self._tab = bytearray(self.largura * profundidade)

    @property
    def bytes(self) -> int:
        return len(self._tab)

    def _posicoes(self, chave: str) -> list[int]:
        h = hash(chave) & 0xFFFFFFFFFFFFFFFF
        h1, h2 = h & 0xFFFFFFFF, (h >> 32) | 1
        m, w = self._mascara, self.largura
        return [i * w + ((h1 + i * h2) & m) for i in range(self.profundidade)]

    def adicionar(self, chave: str) -> None:
        tab = self._tab
        pos = self._posicoes(chave)
        menor = min(tab[p] for p in pos)
        if menor >= SATURA:
            return
        for p in pos:
            if tab[p] == menor:
                tab[p] = menor + 1

    def estimar(self, chave: str) -> int:
        tab = self._tab
        return min(tab[p] for p in self._posicoes(chave))
