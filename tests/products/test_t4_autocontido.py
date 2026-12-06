# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurapé.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T4/T5 — snapshot autocontido: a API e o MCP só leem `published/` (mais `auth/`, `ops/` e `cache/`, que são da instância).

Duas garantias, sobre todas as operações do OpenAPI e todas as tools do MCP:
1. nenhuma leitura fora dessas pastas (gancho de auditoria em `open`, `os.scandir` e `os.listdir`), nem com `normalized/` e `raw/` presentes;
2. com uma cópia que só tem `published/`, as respostas são as mesmas. Só a primeira não bastaria: os leitores falham em silêncio (devolvem vazio),
   então tirar `normalized/` sem comparar não reprovaria nada.
"""
import asyncio
import json
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

from tests.products.api_contract import ALLOWED, discover, request_for
from tests.products.conftest import fake_pix
from tests.products.mcp_contract import SEM_DADOS_NO_SINTETICO, args_for

PERMITIDAS = ("published", "auth", "ops", "cache")
_EVENTOS = ("open", "os.scandir", "os.listdir")
_ESTADO = {"raiz": None, "lidos": None}


def _gancho(evento, args):
    raiz = _ESTADO["raiz"]
    if raiz is None or evento not in _EVENTOS or not args:
        return
    p = args[0]
    if isinstance(p, int) or p is None:
        return
    try:
        p = os.path.realpath(os.fsdecode(p))
    except (TypeError, ValueError):
        return
    if p.startswith(raiz + os.sep):
        topo = p[len(raiz) + 1:].split(os.sep, 1)[0]
        if topo not in PERMITIDAS:
            _ESTADO["lidos"].add(p[len(raiz) + 1:])


sys.addaudithook(_gancho)                   # não se remove um gancho: fica inerte fora de `_auditando`


@contextmanager
def _auditando(base: Path):
    _ESTADO["raiz"], _ESTADO["lidos"] = os.path.realpath(base), set()
    try:
        yield _ESTADO["lidos"]
    finally:
        _ESTADO["raiz"] = None


@contextmanager
def _cliente(base: Path):
    """A mesma API do `api` do conftest, sobre `base` (a app é um singleton: um cliente por vez)."""
    from fastapi.testclient import TestClient

    with pytest.MonkeyPatch.context() as mp:
        for k, v in {"DATA_DIR": str(base), "JWT_SECRET": "x" * 32, "GOOGLE_CLIENT_ID": "a", "GOOGLE_CLIENT_SECRET": "b",
                     "ALLOWED_IPS": "203.0.113.128/25", "APP_BASE_URL": "http://localhost", "ANON_SESSION_LIMIT_MINUTES": "10",
                     "ACCESS_POLICY_MODE": "enforce", "ANON_API_CLIENT_COST_SECONDS": "0", "USAGE_LOG": "off",
                     "CONTATOS_ALLOWLIST": "1", "PREWARM_BUSCA": "0"}.items():
            mp.setenv(k, v)
        from api.main import app
        from api.ratelimit import limiter
        from api.store import Store
        from core import marcas as marcas_mod
        from tests.synth.qualidade import CURADA

        mp.setattr(Store, "_load_pix_config", lambda self: fake_pix())
        mp.setattr(marcas_mod, "CAMINHO_CURADA", CURADA)
        mp.setattr(limiter, "enabled", False)
        with TestClient(app, raise_server_exceptions=False) as c:
            yield c
        for attr in ("store", "latest_cache"):
            if hasattr(app.state, attr):
                delattr(app.state, attr)


def _sem_volateis(x):
    """O que muda de uma chamada para outra sem depender dos dados: a cota de contatos e o carimbo de hora da resposta."""
    if isinstance(x, dict):
        return {k: _sem_volateis(v) for k, v in x.items() if k not in ("cota", "generated_at", "gerado_em", "consultado_em")}
    if isinstance(x, list):
        return [_sem_volateis(v) for v in x]
    return x


def _respostas_rest(base: Path, ctx: dict | None = None) -> tuple[dict, dict, set]:
    with _cliente(base) as c:
        ctx = ctx or discover(c)
        spec = c.get("/api/v1/openapi.json").json()
        ops = sorted(f"{m.upper()} {p}" for p, metodos in spec["paths"].items() for m in metodos)
        out = {}
        with _auditando(base) as lidos:
            for k in ops:
                metodo, caminho = k.split(" ", 1)
                url, query, corpo = request_for(caminho, metodo, ctx)
                r = c.request(metodo, url, params=query, json=corpo, headers=ALLOWED)
                try:
                    out[k] = (r.status_code, _sem_volateis(r.json()))
                except ValueError:
                    out[k] = (r.status_code, r.text)
            lidos = set(lidos)
    return out, ctx, lidos


def _respostas_mcp(base: Path, ctx: dict) -> tuple[dict, set]:
    from api.store import Store
    from mcp_server import app as m

    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATA_DIR", str(base))
        mp.setattr(Store, "_load_pix_config", lambda self: fake_pix())
        mp.setattr(m, "_store", Store(base))
        tools = {t.name: t for t in asyncio.run(m.mcp.list_tools())}
        out = {}
        with _auditando(base) as lidos:
            for nome, t in sorted(tools.items()):
                try:
                    r = asyncio.run(m.mcp.call_tool(nome, args_for(nome, t.inputSchema or {}, ctx)))
                    blocos = r[0] if isinstance(r, tuple) else r
                    texto = "".join(getattr(b, "text", "") for b in blocos)
                    try:
                        out[nome] = _sem_volateis(json.loads(texto))
                    except ValueError:
                        out[nome] = texto
                except Exception as exc:  # noqa: BLE001
                    if nome not in SEM_DADOS_NO_SINTETICO:
                        raise
                    out[nome] = f"erro: {exc}"
            lidos = set(lidos)
    return out, lidos


@pytest.fixture(scope="module")
def so_publicado(pipeline, tmp_path_factory):
    """Cópia do dataset sintético processado só com o que a instância guarda para servir: `published/` (com `_historico/`) e o estado atual em `cache/licitacoes/`."""
    base, _ = pipeline
    iso = tmp_path_factory.mktemp("so_publicado") / "data"
    shutil.copytree(base / "published", iso / "published")
    if (base / "cache" / "licitacoes").is_dir():                       # `cache/` também é da instância: o estado atual das licitações com propostas em aberto
        shutil.copytree(base / "cache" / "licitacoes", iso / "cache" / "licitacoes")
    return iso


@pytest.fixture(scope="module")
def completo(pipeline):
    base, _ = pipeline
    rest, ctx, lidos_rest = _respostas_rest(base)
    mcp, lidos_mcp = _respostas_mcp(base, ctx)
    return {"rest": rest, "mcp": mcp, "ctx": ctx, "lidos": lidos_rest | lidos_mcp}


def test_com_normalized_e_raw_presentes_nada_e_lido_fora_de_published(completo, pipeline):
    base, _ = pipeline
    assert (base / "normalized").is_dir() and (base / "raw").is_dir()          # a tentação existe: o teste prova algo
    assert sorted(completo["lidos"]) == []


def test_so_com_published_as_respostas_da_api_sao_as_mesmas(completo, so_publicado):
    rest, _, lidos = _respostas_rest(so_publicado, completo["ctx"])
    assert sorted(lidos) == []
    assert set(rest) == set(completo["rest"])
    diferentes = sorted(k for k in rest if rest[k] != completo["rest"][k])
    assert diferentes == [], diferentes
    assert sum(1 for s, _ in rest.values() if s == 200) > 0.8 * len(rest)      # a comparação é sobre respostas de verdade


def test_so_com_published_as_tools_do_mcp_respondem_o_mesmo(completo, so_publicado):
    mcp, lidos = _respostas_mcp(so_publicado, completo["ctx"])
    assert sorted(lidos) == []
    diferentes = sorted(k for k in mcp if mcp[k] != completo["mcp"][k])
    assert diferentes == [], diferentes


def test_contatos_saem_de_interno_e_so_pela_rota_de_contato(completo):
    """Os contatos (PeeringDB `Public`, RDAP, cadastro) chegam à rota de contato lidos de `interno/contatos/`; o perfil público não os traz."""
    rest = completo["rest"]
    status, corpo = rest["GET /api/v1/asns/{asn}/contacts"]
    assert status == 200 and corpo["contacts"], corpo
    status, perfil = rest["GET /api/v1/asns/{asn}"]
    assert status == 200 and not any(c.get("email") and c["email"] in json.dumps(perfil) for c in corpo["contacts"])
