# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""HHI sobre acessos e as faixas do projeto, usados pelo produto `sici_indicadores` (na publicação) e pela API (na leitura)."""
from __future__ import annotations

from typing import Optional

FAIXAS_HHI = ((1500, "competitivo"), (2500, "moderado"))      # método do projeto (D11): abaixo de 1.500, de 1.500 a 2.499, 2.500 ou mais; os mesmos limiares do Guia H do CADE (2016), sem número de seção; os nomes dos valores são só chaves, a interface mostra a faixa numérica


def faixa_hhi(hhi: Optional[int]) -> Optional[str]:
    if hhi is None:
        return None
    for limite, nome in FAIXAS_HHI:
        if hhi < limite:
            return nome
    return "concentrado"


def hhi_de_acessos(acessos: dict[str, int]) -> Optional[int]:
    """HHI (0 a 10.000) das parcelas em %, arredondado; `None` sem acessos."""
    tot = sum(acessos.values())
    return round(sum((100 * a / tot) ** 2 for a in acessos.values())) if tot else None
