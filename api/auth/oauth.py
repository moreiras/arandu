# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Armazém do OAuth 2.1 do MCP: clientes (RFC 7591), pedidos de consentimento, códigos, concessões e tokens, em `{data}/auth/oauth.db`.

Mesmo desenho da chave de MCP (`chaves_mcp.py`): só o HMAC-SHA-256 com pepper (`OAUTH_PEPPER`) de código e token é guardado, nunca o valor.
Uma *concessão* (família) nasce de um código trocado e reúne os tokens dele; refresh reusado ou código reusado revoga a família inteira
(OAuth 2.1 §4.3.1 e §4.1.3: o reuso indica vazamento). A concessão fica presa ao cliente, à conta e ao recurso (RFC 8707).
Nada aqui registra token, código, IP nem e-mail.
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from api.auth import oauth_config as cfg
from core.site import FORMATO_TOKEN_OAUTH, prefixo_token_oauth

_SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes (
    client_id TEXT PRIMARY KEY,
    nome TEXT,
    redirect_uris TEXT NOT NULL,
    criado_em REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS pedidos (
    id TEXT PRIMARY KEY,
    conta_id TEXT NOT NULL,
    dados TEXT NOT NULL,
    expira_em REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS codigos (
    hash TEXT PRIMARY KEY,
    client_id TEXT NOT NULL,
    conta_id TEXT NOT NULL,
    redirect_uri TEXT NOT NULL,
    desafio TEXT NOT NULL,
    recurso TEXT NOT NULL,
    escopo TEXT NOT NULL,
    expira_em REAL NOT NULL,
    usado INTEGER NOT NULL DEFAULT 0,
    familia TEXT
);
CREATE TABLE IF NOT EXISTS concessoes (
    familia TEXT PRIMARY KEY,
    client_id TEXT NOT NULL,
    conta_id TEXT NOT NULL,
    recurso TEXT NOT NULL,
    escopo TEXT NOT NULL,
    criada_em REAL NOT NULL,
    ultimo_uso_dia TEXT,
    revogada_em REAL
);
CREATE INDEX IF NOT EXISTS ix_concessoes_conta ON concessoes(conta_id);
CREATE TABLE IF NOT EXISTS tokens (
    id TEXT PRIMARY KEY,
    familia TEXT NOT NULL,
    tipo TEXT NOT NULL,
    hash TEXT NOT NULL,
    expira_em REAL NOT NULL,
    usado INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS ix_tokens_familia ON tokens(familia);
"""


class ErroOAuth(Exception):
    """Erro do protocolo (RFC 6749 §5.2): `codigo` vai no campo `error` da resposta."""

    def __init__(self, codigo: str, descricao: str = ""):
        super().__init__(codigo)
        self.codigo = codigo
        self.descricao = descricao


def _pepper() -> bytes:
    p = os.environ.get("OAUTH_PEPPER", "")
    if len(p) < 32:
        raise RuntimeError("OAUTH_PEPPER ausente ou curto (mínimo 32 caracteres): o OAuth do MCP fica desligado.")
    return p.encode()


def _hash(valor: str) -> str:
    return hmac.new(_pepper(), valor.encode(), hashlib.sha256).hexdigest()


def _igual(a: Optional[str], b: Optional[str]) -> bool:
    """Comparação em tempo constante sobre bytes: `compare_digest` com `str` não ASCII levanta `TypeError` (500 com client_id qualquer)."""
    return hmac.compare_digest((a or "").encode("utf-8", "surrogatepass"), (b or "").encode("utf-8", "surrogatepass"))


def _b32(n: int) -> str:
    return base64.b32encode(secrets.token_bytes(n)).decode().rstrip("=")


def _dia(agora: float) -> str:
    return datetime.fromtimestamp(agora, timezone.utc).strftime("%Y-%m-%d")


@contextmanager
def _db(data_path: Path) -> Iterator[sqlite3.Connection]:
    d = Path(data_path) / "auth"
    d.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(d / "oauth.db", timeout=10, isolation_level=None)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA journal_mode=WAL")
        con.executescript(_SCHEMA)
        yield con
    finally:
        con.close()


@contextmanager
def _transacao(con: sqlite3.Connection) -> Iterator[None]:
    con.execute("BEGIN IMMEDIATE")
    try:
        yield
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


# ── clientes ──────────────────────────────────────────────────────────────────

def _uris_canonicas(redirect_uris: list[str]) -> list[str]:
    return sorted(set(redirect_uris))


def cliente_igual(data_path: Path, nome: Optional[str], redirect_uris: list[str]) -> Optional[dict]:
    """Cliente já registrado com o mesmo nome e o mesmo conjunto de `redirect_uris`: o registro repetido devolve o mesmo `client_id`."""
    with _db(data_path) as con:
        r = con.execute("SELECT * FROM clientes WHERE redirect_uris=? AND nome IS ? ORDER BY criado_em LIMIT 1",
                        (json.dumps(_uris_canonicas(redirect_uris)), nome)).fetchone()
    return {"client_id": r["client_id"], "nome": r["nome"], "redirect_uris": json.loads(r["redirect_uris"]), "criado_em": r["criado_em"]} if r else None


def registrar_cliente(data_path: Path, nome: Optional[str], redirect_uris: list[str], agora: Optional[float] = None) -> dict:
    """Registra (ou devolve o já registrado com o mesmo nome e as mesmas URIs, sem linha nova)."""
    existente = cliente_igual(data_path, nome, redirect_uris)
    if existente:
        return {**existente, "novo": False}
    uris = _uris_canonicas(redirect_uris)
    client_id = "c" + _b32(15).lower()
    criado = agora or time.time()
    with _db(data_path) as con:
        con.execute("INSERT INTO clientes (client_id, nome, redirect_uris, criado_em) VALUES (?,?,?,?)", (client_id, nome, json.dumps(uris), criado))
    return {"client_id": client_id, "nome": nome, "redirect_uris": uris, "criado_em": criado, "novo": True}


def cliente(data_path: Path, client_id: str) -> Optional[dict]:
    if not client_id or len(client_id) > 64:
        return None
    with _db(data_path) as con:
        r = con.execute("SELECT * FROM clientes WHERE client_id=?", (client_id,)).fetchone()
    return {"client_id": r["client_id"], "nome": r["nome"], "redirect_uris": json.loads(r["redirect_uris"]), "criado_em": r["criado_em"]} if r else None


# ── pedido de consentimento (entre o /authorize e o clique em Autorizar) ─────

def criar_pedido(data_path: Path, conta_id: str, dados: dict, agora: Optional[float] = None) -> str:
    """Guarda os parâmetros validados do /authorize e devolve um id aleatório: a URL da tela de consentimento não leva conta nem parâmetros."""
    agora = agora or time.time()
    pid = secrets.token_urlsafe(24)
    with _db(data_path) as con:
        con.execute("DELETE FROM pedidos WHERE expira_em < ?", (agora,))
        con.execute("INSERT INTO pedidos (id, conta_id, dados, expira_em) VALUES (?,?,?,?)", (pid, conta_id, json.dumps(dados), agora + cfg.TTL_PEDIDO_S))
    return pid


def ler_pedido(data_path: Path, pid: str, conta_id: str, consumir: bool = False, agora: Optional[float] = None) -> Optional[dict]:
    """Os dados do pedido, se é desta conta e não expirou. `consumir` apaga (a decisão é única)."""
    if not pid or len(pid) > 64:
        return None
    agora = agora or time.time()
    with _db(data_path) as con:
        r = con.execute("SELECT * FROM pedidos WHERE id=?", (pid,)).fetchone()
        if r is None or r["expira_em"] < agora or not _igual(r["conta_id"], conta_id):
            return None
        if consumir:
            if con.execute("DELETE FROM pedidos WHERE id=?", (pid,)).rowcount != 1:
                return None                                 # dois cliques ao mesmo tempo: só um passa
        return json.loads(r["dados"])


# ── código de autorização ─────────────────────────────────────────────────────

def emitir_codigo(data_path: Path, *, client_id: str, conta_id: str, redirect_uri: str, desafio: str, recurso: str, escopo: str,
                  agora: Optional[float] = None) -> str:
    codigo = secrets.token_urlsafe(32)
    with _db(data_path) as con:
        con.execute("INSERT INTO codigos (hash, client_id, conta_id, redirect_uri, desafio, recurso, escopo, expira_em) VALUES (?,?,?,?,?,?,?,?)",
                    (_hash(codigo), client_id, conta_id, redirect_uri, desafio, recurso, escopo, (agora or time.time()) + cfg.TTL_CODIGO_S))
    return codigo


_VERIFICADOR = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~")


def desafio_s256(verificador: str) -> str:
    return base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()


def _novo_token(con: sqlite3.Connection, familia: str, tipo: str, ttl: float, agora: float) -> str:
    while True:
        tid = _b32(5)[:8]
        if con.execute("SELECT 1 FROM tokens WHERE id=?", (tid,)).fetchone() is None:
            break
    segredo = _b32(32)
    con.execute("INSERT INTO tokens (id, familia, tipo, hash, expira_em) VALUES (?,?,?,?,?)", (tid, familia, tipo, _hash(segredo), agora + ttl))
    return f"{prefixo_token_oauth(tipo)}{tid}_{segredo}"


def _par_de_tokens(con: sqlite3.Connection, familia: str, escopo: str, agora: float) -> dict:
    return {
        "access_token": _novo_token(con, familia, "oat", cfg.TTL_ACESSO_S, agora),
        "token_type": "Bearer",
        "expires_in": cfg.TTL_ACESSO_S,
        "refresh_token": _novo_token(con, familia, "ort", cfg.refresh_dias() * 86400, agora),
        "scope": escopo,
    }


def _revogar_familia(con: sqlite3.Connection, familia: Optional[str], agora: float) -> None:
    if not familia:
        return
    con.execute("UPDATE concessoes SET revogada_em=COALESCE(revogada_em, ?) WHERE familia=?", (agora, familia))
    con.execute("DELETE FROM tokens WHERE familia=?", (familia,))


def trocar_codigo(data_path: Path, *, codigo: str, client_id: str, redirect_uri: str, verificador: str, recurso: Optional[str],
                  agora: Optional[float] = None) -> dict:
    """`grant_type=authorization_code`. Uso único: a segunda apresentação do mesmo código revoga a concessão que a primeira criou."""
    agora = agora or time.time()
    if not codigo or len(codigo) > 128:
        raise ErroOAuth("invalid_grant", "Código inválido.")
    with _db(data_path) as con, _transacao(con):
        res = _trocar(con, codigo, client_id, redirect_uri, verificador, recurso, agora)
    if isinstance(res, ErroOAuth):          # levantado fora da transação: a marca de uso e a revogação ficam gravadas
        raise res
    return res


def _trocar(con: sqlite3.Connection, codigo: str, client_id: str, redirect_uri: str, verificador: str, recurso: Optional[str], agora: float):
    r = con.execute("SELECT * FROM codigos WHERE hash=?", (_hash(codigo),)).fetchone()
    if r is None:
        return ErroOAuth("invalid_grant", "Código inválido.")
    if r["usado"]:
        _revogar_familia(con, r["familia"], agora)
        return ErroOAuth("invalid_grant", "Código já usado.")
    con.execute("UPDATE codigos SET usado=1 WHERE hash=?", (r["hash"],))       # uma tentativa só, inclusive quando falha abaixo
    if r["expira_em"] < agora:
        return ErroOAuth("invalid_grant", "Código expirado.")
    if not _igual(r["client_id"], client_id) or r["redirect_uri"] != redirect_uri:
        return ErroOAuth("invalid_grant", "Código emitido para outro cliente ou outra redirect_uri.")
    if not verificador or not 43 <= len(verificador) <= 128 or not set(verificador) <= _VERIFICADOR \
            or not hmac.compare_digest(desafio_s256(verificador), r["desafio"]):
        return ErroOAuth("invalid_grant", "code_verifier não confere (PKCE).")
    if recurso is not None and cfg.recurso_canonico(recurso) != r["recurso"]:
        return ErroOAuth("invalid_target", "resource diferente do autorizado.")
    familia = secrets.token_urlsafe(12)
    con.execute("INSERT INTO concessoes (familia, client_id, conta_id, recurso, escopo, criada_em) VALUES (?,?,?,?,?,?)",
                (familia, r["client_id"], r["conta_id"], r["recurso"], r["escopo"], agora))
    con.execute("UPDATE codigos SET familia=? WHERE hash=?", (familia, r["hash"]))
    return _par_de_tokens(con, familia, r["escopo"], agora)


def _token_partes(token: str, tipo: str) -> tuple[str, str]:
    m = FORMATO_TOKEN_OAUTH.fullmatch(token or "")
    if not m or m.group(2) != tipo:
        return "", ""
    return m.group(3), m.group(4)


def _linha_do_token(con: sqlite3.Connection, token: str, tipo: str) -> Optional[sqlite3.Row]:
    """A linha do token se o HMAC confere (tempo constante na comparação, como na chave de MCP)."""
    tid, segredo = _token_partes(token, tipo)
    calculado = _hash(segredo or "x")
    r = con.execute("SELECT * FROM tokens WHERE id=? AND tipo=?", (tid, tipo)).fetchone() if tid else None
    if not hmac.compare_digest(calculado, r["hash"] if r else "0" * 64) or r is None:
        return None
    return r


def renovar(data_path: Path, *, refresh: str, client_id: str, recurso: Optional[str], agora: Optional[float] = None) -> dict:
    """`grant_type=refresh_token` com rotação: o refresh apresentado deixa de valer; apresentado de novo, revoga a família."""
    agora = agora or time.time()
    with _db(data_path) as con, _transacao(con):
        res = _renovar(con, refresh, client_id, recurso, agora)
    if isinstance(res, ErroOAuth):
        raise res
    return res


def _renovar(con: sqlite3.Connection, refresh: str, client_id: str, recurso: Optional[str], agora: float):
    r = _linha_do_token(con, refresh, "ort")
    if r is None:
        return ErroOAuth("invalid_grant", "Refresh token inválido.")
    c = con.execute("SELECT * FROM concessoes WHERE familia=?", (r["familia"],)).fetchone()
    if r["usado"]:
        _revogar_familia(con, r["familia"], agora)
        return ErroOAuth("invalid_grant", "Refresh token já usado.")
    if c is None or c["revogada_em"] is not None or r["expira_em"] < agora:
        return ErroOAuth("invalid_grant", "Refresh token expirado ou revogado.")
    if not _igual(c["client_id"], client_id):
        return ErroOAuth("invalid_grant", "Refresh token de outro cliente.")
    if recurso is not None and cfg.recurso_canonico(recurso) != c["recurso"]:
        return ErroOAuth("invalid_target", "resource diferente do autorizado.")
    con.execute("UPDATE tokens SET usado=1 WHERE id=?", (r["id"],))
    return _par_de_tokens(con, c["familia"], c["escopo"], agora)


def verificar_acesso(data_path: Path, token: str, recurso: Optional[str], agora: Optional[float] = None) -> Optional[str]:
    """`conta_id` do access token válido, não expirado, de concessão ativa e emitido para `recurso`; senão `None`."""
    agora = agora or time.time()
    alvo = cfg.recurso_canonico(recurso) if recurso else None
    with _db(data_path) as con:
        r = _linha_do_token(con, token, "oat")
        if r is None or r["expira_em"] < agora:
            return None
        c = con.execute("SELECT * FROM concessoes WHERE familia=?", (r["familia"],)).fetchone()
        if c is None or c["revogada_em"] is not None or alvo is None or c["recurso"] != alvo:
            return None
        if c["ultimo_uso_dia"] != _dia(agora):                  # no máximo uma escrita por concessão por dia
            con.execute("UPDATE concessoes SET ultimo_uso_dia=? WHERE familia=?", (_dia(agora), c["familia"]))
        return c["conta_id"]


def revogar_token(data_path: Path, token: str, client_id: Optional[str] = None, agora: Optional[float] = None) -> None:
    """RFC 7009: revoga a concessão do token (acesso ou renovação). Token desconhecido não é erro. Com `client_id`, só a do próprio cliente."""
    agora = agora or time.time()
    m = FORMATO_TOKEN_OAUTH.fullmatch(token or "")
    if not m:
        return
    with _db(data_path) as con, _transacao(con):
        r = _linha_do_token(con, token, m.group(2))
        if r is None:
            return
        c = con.execute("SELECT client_id FROM concessoes WHERE familia=?", (r["familia"],)).fetchone()
        if client_id and c is not None and not _igual(c["client_id"], client_id):
            return
        _revogar_familia(con, r["familia"], agora)


# ── perfil, exclusão e manutenção ────────────────────────────────────────────

def concessoes_da_conta(data_path: Path, conta_id: str) -> list[dict]:
    """Aplicativos conectados: concessões ativas com nome do cliente, host de retorno, data e último uso (sem token)."""
    with _db(data_path) as con:
        linhas = con.execute("""SELECT c.familia, c.client_id, c.criada_em, c.ultimo_uso_dia, k.nome, k.redirect_uris FROM concessoes c
                                LEFT JOIN clientes k ON k.client_id = c.client_id
                                WHERE c.conta_id=? AND c.revogada_em IS NULL ORDER BY c.criada_em DESC""", (conta_id,)).fetchall()
    from urllib.parse import urlsplit
    out = []
    for r in linhas:
        uris = json.loads(r["redirect_uris"] or "[]")
        out.append({"id": r["familia"], "cliente": r["nome"] or "Aplicativo sem nome", "host": urlsplit(uris[0]).hostname if uris else None,
                    "criada_em": _dia(r["criada_em"]), "ultimo_uso": r["ultimo_uso_dia"]})
    return out


def revogar_concessao(data_path: Path, conta_id: str, familia: str) -> bool:
    with _db(data_path) as con, _transacao(con):
        c = con.execute("SELECT conta_id, revogada_em FROM concessoes WHERE familia=?", (familia,)).fetchone()
        if c is None or c["revogada_em"] is not None or not _igual(c["conta_id"], conta_id):
            return False
        _revogar_familia(con, familia, time.time())
        return True


def revogar_da_conta(data_path: Path, conta_id: str) -> int:
    """Pedido de exclusão: nenhum aplicativo continua entrando pela conta desativada."""
    agora = time.time()
    with _db(data_path) as con, _transacao(con):
        fams = [r["familia"] for r in con.execute("SELECT familia FROM concessoes WHERE conta_id=? AND revogada_em IS NULL", (conta_id,))]
        for f in fams:
            _revogar_familia(con, f, agora)
        con.execute("DELETE FROM codigos WHERE conta_id=?", (conta_id,))
        con.execute("DELETE FROM pedidos WHERE conta_id=?", (conta_id,))
    return len(fams)


def apagar_da_conta(data_path: Path, conta_id: str) -> None:
    """Exclusão efetiva (30 dias depois do pedido): concessões, tokens, códigos e pedidos da conta. Os clientes não são da conta."""
    with _db(data_path) as con, _transacao(con):
        con.execute("DELETE FROM tokens WHERE familia IN (SELECT familia FROM concessoes WHERE conta_id=?)", (conta_id,))
        con.execute("DELETE FROM concessoes WHERE conta_id=?", (conta_id,))
        con.execute("DELETE FROM codigos WHERE conta_id=?", (conta_id,))
        con.execute("DELETE FROM pedidos WHERE conta_id=?", (conta_id,))


CLIENTE_OCIOSO_DIAS = 90
REVOGADA_GUARDA_DIAS = 30


def limpeza(data_path: Path, agora: Optional[float] = None) -> dict:
    """Manutenção diária: apaga códigos e pedidos vencidos, tokens expirados, concessões sem token válido (ou revogadas há 30 dias) e
    clientes sem concessão registrados há mais de 90 dias."""
    agora = agora or time.time()
    out = {}
    with _db(data_path) as con, _transacao(con):
        out["oauth_codigos"] = con.execute("DELETE FROM codigos WHERE expira_em < ?", (agora - 86400,)).rowcount
        con.execute("DELETE FROM pedidos WHERE expira_em < ?", (agora,))
        out["oauth_tokens"] = con.execute("DELETE FROM tokens WHERE expira_em < ?", (agora,)).rowcount
        out["oauth_concessoes"] = con.execute(
            "DELETE FROM concessoes WHERE (revogada_em IS NOT NULL AND revogada_em < ?) OR (revogada_em IS NULL AND familia NOT IN (SELECT familia FROM tokens) AND criada_em < ?)",
            (agora - REVOGADA_GUARDA_DIAS * 86400, agora - 60)).rowcount
        out["oauth_clientes"] = con.execute(
            "DELETE FROM clientes WHERE criado_em < ? AND client_id NOT IN (SELECT client_id FROM concessoes)",
            (agora - CLIENTE_OCIOSO_DIAS * 86400,)).rowcount
    return out
