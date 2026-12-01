# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Count-min sketch: nunca subestima, mesmo apertado; satura em 255."""
import random

import pytest

from core.count_min import SATURA, CountMin


def test_nunca_subestima_mesmo_com_tabela_apertada():
    rnd = random.Random(7)
    sk = CountMin(8, 3)                                                  # 256 posições por linha para 2.000 chaves: colisões de sobra
    real: dict[str, int] = {}
    for _ in range(6000):
        k = f"k{rnd.randrange(2000)}"
        real[k] = real.get(k, 0) + 1
        sk.adicionar(k)
    assert all(sk.estimar(k) >= min(n, SATURA) for k, n in real.items())
    assert any(sk.estimar(k) > n for k, n in real.items())               # e de fato superestima quando aperta (o teste não é vacuamente verdadeiro)


def test_exato_quando_ha_folga_e_zero_para_ausente():
    sk = CountMin(20, 3)
    for _ in range(5):
        sk.adicionar("a")
    sk.adicionar("b")
    assert sk.estimar("a") == 5 and sk.estimar("b") == 1 and sk.estimar("nunca") == 0


def test_satura_no_teto_sem_estourar():
    sk = CountMin(10, 3)
    for _ in range(1000):
        sk.adicionar("x")
    assert sk.estimar("x") == SATURA


def test_memoria_e_parametros_invalidos():
    assert CountMin(10, 3).bytes == 3 * 1024
    with pytest.raises(ValueError):
        CountMin(2, 3)
    with pytest.raises(ValueError):
        CountMin(10, 0)
