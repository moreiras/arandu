# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Privacidade da chave de MCP e do token OAuth: nenhum arquivo versionado (contratos, fixtures, docs, código) contém uma chave de MCP nem
um token OAuth (`<esquema>_oat_…`, `<esquema>_ort_…`) reais; e o fluxo OAuth não escreve token, código nem e-mail no log.

O padrão é `<esquema>_mcp_<8>_<52+>` em base32. Os testes que precisam de uma chave a montam em memória ou usam o valor de mentira de `tests/unit/test_mcp_chave.py`
(montado por concatenação, para o texto do arquivo não casar com o padrão).
"""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[2]
PADRAO = re.compile(rb"[a-z0-9-]+_(mcp|oat|ort)_[A-Z2-7]{8}_[A-Z2-7]{40,}")
ISENTOS: set[str] = set()


@pytest.mark.skipif(shutil.which("git") is None, reason="lista os arquivos por `git ls-files`; sem o git (python:3.12-slim do ci.sh --docker) não há o que varrer")
def test_nenhum_arquivo_versionado_tem_chave_de_mcp():
    arquivos = subprocess.run(["git", "ls-files"], cwd=RAIZ, capture_output=True, text=True, check=True).stdout.splitlines()
    achados = []
    for rel in arquivos:
        p = RAIZ / rel
        if rel in ISENTOS or not p.is_file() or p.stat().st_size > 5_000_000:
            continue
        if PADRAO.search(p.read_bytes()):
            achados.append(rel)
    assert achados == []


def test_fluxo_oauth_nao_registra_token_codigo_nem_email(monkeypatch, tmp_path, capsys, caplog):
    """Registro, consentimento, troca, renovação, verificação interna e revogação, com o log capturado: nenhum segredo nem e-mail aparece."""
    import logging

    from tests.unit import test_oauth_mcp as t

    caplog.set_level(logging.DEBUG)
    cli, dp, conta = t.montar(monkeypatch, tmp_path)
    cid = t._registrar(cli).json()["client_id"]
    q = t._codigo(cli, conta, cid)
    tok = t._token(cli, cid, q["code"]).json()
    novo = cli.post("/oauth/token", data={"grant_type": "refresh_token", "refresh_token": tok["refresh_token"], "client_id": cid}).json()
    cli.post("/internal/oauth/verificar", json={"token": novo["access_token"], "recurso": t.MCP}, headers={"X-Internal-Token": "interno"})
    t._token(cli, cid, q["code"])                                   # reuso do código: o caminho de erro também loga
    cli.post("/oauth/revoke", data={"token": novo["refresh_token"]})
    saida = capsys.readouterr()
    texto = saida.out + saida.err + caplog.text
    segredos = [q["code"], conta.email] + [v.rsplit("_", 1)[1] for v in (tok["access_token"], tok["refresh_token"], novo["access_token"], novo["refresh_token"])]
    assert [s for s in segredos if s in texto] == []
