# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import io
import zipfile

import pytest

from core.zip_membros import localizar


def _zip(membros):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome, data in membros:
            z.writestr(zipfile.ZipInfo(nome, date_time=data), b"x")
    return zipfile.ZipFile(io.BytesIO(buf.getvalue()))


def test_acha_na_raiz_e_em_subpasta():
    z = _zip([("Base_FUST.csv", (2026, 12, 1, 0, 0, 0)), ("FUST/outro.csv", (2026, 12, 1, 0, 0, 0))])
    assert localizar(z, ["Base_FUST.csv"], "f") == {"Base_FUST.csv": "Base_FUST.csv"}
    z = _zip([("FUST/Base_FUST.csv", (2026, 12, 19, 0, 0, 0))])                       # leiaute de 2026-12-15
    assert localizar(z, ["Base_FUST.csv"], "f") == {"Base_FUST.csv": "FUST/Base_FUST.csv"}


def test_com_dois_candidatos_vale_o_mais_recente_e_empate_falha():
    # O zip de arrecadação da Anatel: a cópia de 2024 na subpasta não pode ganhar da do dia.
    z = _zip([("arrecadacao/multas_constituidas.csv", (2026, 12, 19, 14, 15, 36)),
              ("arrecadacao/multas_constituidas/multas_constituidas.csv", (2024, 5, 20, 14, 15, 38))])
    assert localizar(z, ["multas_constituidas.csv"], "m")["multas_constituidas.csv"] == "arrecadacao/multas_constituidas.csv"
    z = _zip([("a/x.csv", (2026, 1, 1, 0, 0, 0)), ("a/b/x.csv", (2026, 1, 1, 0, 0, 0))])
    assert localizar(z, ["x.csv"], "m")["x.csv"] == "a/x.csv"                         # mesma data: o mais raso
    z = _zip([("a/x.csv", (2026, 1, 1, 0, 0, 0)), ("b/x.csv", (2026, 1, 1, 0, 0, 0))])
    with pytest.raises(RuntimeError, match="ambíguo"):
        localizar(z, ["x.csv"], "m")


def test_ausente_falha_com_a_lista_do_zip():
    z = _zip([("satelites/a.csv", (2026, 1, 1, 0, 0, 0))])
    with pytest.raises(RuntimeError, match=r"\['b.csv'\] ausente"):
        localizar(z, ["a.csv", "b.csv"], "anatel_satelites")
