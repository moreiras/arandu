# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T0 — a regra única de "em operação" da outorga SCM (`core/em_operacao.py`): SICI fixo OU usuários APNIC num ASN de mesma raiz de CNPJ."""
import pytest

from core.em_operacao import classificar, contar, raiz_cnpj


@pytest.mark.parametrize("sici,usuarios,esperado", [
    (True, 0, ("sici", True)),
    (False, 120, ("apnic", True)),
    (True, 120, ("ambos", True)),
    (False, 0, ("nenhum", False)),
    (False, None, ("nenhum", False)),
])
def test_classificar_pelos_dois_criterios(sici, usuarios, esperado):
    r = classificar(sici, usuarios)
    assert (r["recorte"], r["em_operacao"]) == esperado


def test_raiz_sao_os_8_primeiros_digitos():
    assert raiz_cnpj("12.345.678/0001-95") == "12345678" and raiz_cnpj("12345678000195") == "12345678"
    assert raiz_cnpj("1234") == "" and raiz_cnpj(None) == ""


def test_contar_fecha_o_total_com_o_recorte():
    n = contar(["sici", "sici", "apnic", "ambos", "nenhum", "nenhum", "nenhum"])
    assert n == {"total": 4, "so_sici": 2, "so_apnic": 1, "ambos": 1, "fora": 3}
