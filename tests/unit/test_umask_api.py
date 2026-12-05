# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Arquivo que a API ou a manutenção cria em data/ sai sem acesso para outros (0660/0770), qualquer que seja o umask herdado."""
import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def umask_restaurado():
    antigo = os.umask(0o022)
    yield
    os.umask(antigo)


def _umask() -> int:
    atual = os.umask(0)
    os.umask(atual)
    return atual


def test_api_main_fixa_umask():
    # em processo à parte: recarregar api.main aqui recriaria o app que outros testes já guardaram
    raiz = Path(__file__).resolve().parents[2]
    codigo = "import os; os.umask(0); import api.main; print(oct(os.umask(0)))"
    r = subprocess.run([sys.executable, "-c", codigo], cwd=raiz, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    assert r.stdout.strip().splitlines()[-1] == "0o7"


def test_manutencao_fixa_umask(umask_restaurado, monkeypatch, tmp_path):
    from api.auth import manutencao

    monkeypatch.setattr(manutencao, "executar", lambda d: {})
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    os.umask(0)
    assert manutencao.main() == 0
    assert _umask() == 0o007
    (tmp_path / "novo.db").write_bytes(b"")
    assert (tmp_path / "novo.db").stat().st_mode & 0o777 == 0o660
