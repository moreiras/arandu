# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Snapshot autocontido: o que a API e o MCP leem em tempo de execução mora em `published/<data>/interno/`.

Cada snapshot depende só da própria pasta: a retenção de `normalized/` e `raw/` (`arandu gc`) não tira função de um snapshot antigo, e a leitura
de uma data é a mesma em qualquer dia. `interno/` é insumo de leitura da API, não contrato público: nenhuma rota serve arquivo de `published/`
pelo nome, e o que sai de cada arquivo passa pelas mesmas regras (máscara de pessoa natural, contatos só nas rotas de contato, com conta e cota).

Quem grava é `publish.autocontido` (passo `interno` do pipeline e retropreenchimento dos snapshots já publicados). Este módulo guarda os caminhos
e os formatos, para o gravador e os leitores não montarem caminho à mão.

    interno/ptt/<ptt>/rotas-{v4,v6}.json.gz          rotas do looking glass só com prefixo e AS_PATH (`compactar_rotas`), na ordem original
    interno/ptt/<ptt>/{peers,prefix-set,origin-prefixes}-{v4,v6}.json.gz   índices do `bgp_ixp`, como no normalizado
    interno/ptt/membros.json.gz                      {ptt: [asn…]} do cadastro de membros do IX.br
    interno/tabela_global/{origin-prefixes-v4,origin-prefixes-v6,prefix-set-v4}.json.gz   índices da tabela global
    interno/registro_br/prefixos-v4.json.gz          {asns: [{asn, prefixes_v4}]} do Registro.br
    interno/orgs/geo_orgs.json.gz                    cadastro por ASN, com a máscara de CPF e a regra de pessoa natural aplicadas, sem contato
    interno/privacidade/pessoa_natural.json.gz       índice dos titulares EI/MEI (`core.pessoa_natural.Indice`), nomes civis como hash
    interno/contatos/{peeringdb,rdap,cadastro_cnpj}.json.gz   contatos (PeeringDB só `Public`); servidos só pelas rotas e tools de contato
    interno/ipv4/eventos_br.jsonl.gz                 eventos do `delegated` com o Brasil num dos lados, até a data
    interno/geoip/<base>.mmdb + base.json            a base de geolocalização por IP que o snapshot usou, copiada inteira
    interno/fontes_legado.json                       `sources[]` de snapshot antigo (índice lateral), quando houver
    interno/autocontido.json                         o que foi gravado (SHA-256), de onde e o que faltou; escrito por último

Fora de `published/`, a API e o MCP só leem `auth/`, `ops/` e `cache/` (da instância, não de uma data). Os arquivos de `cache/` que um passo do pipeline ou
da trilha contínua grava para a leitura ficam declarados aqui:

    cache/licitacoes/abertas_atual.json.gz           estado atual das licitações de telecom com propostas em aberto (`core.licitacoes_abertas`), regravado ao
                                                     fim de cada rodada da trilha contínua (`pncp_contratacoes`); o snapshot do dia leva a cópia imutável
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path
from typing import Any, Optional

from core.common import codigo_valido, published_path

PASTA = "interno"
#: versão do conjunto; vai para `manifest.autocontido` dos snapshots que já nascem com ele
VERSAO = 1
SIDECAR = "autocontido.json"
FAMILIAS = ("v4", "v6")

ROTAS = "rotas-{afi}.json.gz"
INDICES_PTT = ("peers-{afi}.json.gz", "prefix-set-{afi}.json.gz", "origin-prefixes-{afi}.json.gz")
MEMBROS = "ptt/membros.json.gz"
TABELA_GLOBAL = ("tabela_global/origin-prefixes-v4.json.gz", "tabela_global/origin-prefixes-v6.json.gz", "tabela_global/prefix-set-v4.json.gz")
REGISTRO_BR = "registro_br/prefixos-v4.json.gz"
GEO_ORGS = "orgs/geo_orgs.json.gz"
PESSOA_NATURAL = "privacidade/pessoa_natural.json.gz"
CONTATOS_PEERINGDB = "contatos/peeringdb.json.gz"
CONTATOS_RDAP = "contatos/rdap.json.gz"
CONTATOS_CADASTRO = "contatos/cadastro_cnpj.json.gz"
IPV4_EVENTOS = "ipv4/eventos_br.jsonl.gz"
GEOIP = "geoip"
GEOIP_META = "geoip/base.json"
FONTES_LEGADO = "fontes_legado.json"
CACHE = "cache"
LICITACOES_ABERTAS_ATUAL = "licitacoes/abertas_atual.json.gz"

#: só prefixos, ASNs e coordenadas: a máscara de CPF e de pessoa natural do fechamento (`core.cpf.mascarar_snapshot`) não tem o que fazer aqui e
#: as rotas dos PTTs grandes custariam segundos por arquivo
SEM_NOMES = tuple(f"{PASTA}/{p}/" for p in ("ptt", "tabela_global", "registro_br", "ipv4", "privacidade", GEOIP))


def caminho(base: Path, date_str: str, *partes: str) -> Path:
    """`published/<data>/interno/<partes>`."""
    return published_path(base, date_str, PASTA, *partes)


def caminho_cache(base: Path, *partes: str) -> Path:
    """`cache/<partes>`: o que a instância guarda fora das datas e a API pode ler (estado atual de uma coleta contínua)."""
    return base / CACHE / Path(*partes)


def pasta_ptt(base: Path, date_str: str, code: str) -> Optional[Path]:
    """`interno/ptt/<ptt>/`; None se o código não vale (vira nome de pasta)."""
    if not codigo_valido(code):
        return None
    return caminho(base, date_str, "ptt", code)


def ptts(base: Path, date_str: str) -> list[str]:
    """PTTs com pasta em `interno/ptt/`, em ordem."""
    raiz = caminho(base, date_str, "ptt")
    if not raiz.is_dir():
        return []
    return sorted(p.name for p in raiz.iterdir() if p.is_dir() and codigo_valido(p.name))


def ler(arquivo: Optional[Path]) -> Any:
    """JSON (`.json` ou `.json.gz`) ou None se faltar ou não abrir. Componente longo demais no nome (código vindo da URL) também é ausência."""
    if arquivo is None:
        return None
    try:
        if arquivo.name.endswith(".gz"):
            with gzip.open(arquivo, "rt", encoding="utf-8") as f:
                return json.load(f)
        return json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError, EOFError):
        return None


def ler_jsonl(arquivo: Path) -> list[dict]:
    try:
        with gzip.open(arquivo, "rt", encoding="utf-8") as f:
            return [json.loads(ln) for ln in f if ln.strip()]
    except (OSError, ValueError, EOFError):
        return []


# ── rotas do looking glass ────────────────────────────────────────────────────────────────────

def compactar_rotas(rotas: list[dict]) -> dict:
    """Do `routes-{afi}.json.gz` do `bgp_ixp` só o que a API usa: prefixo e AS_PATH, na ordem original (ordem de empate dos caminhos e das
    cidades no mapa). Os AS_PATHs se repetem muito (no SP, 830 mil rotas e 70 mil caminhos): ficam numa lista e cada rota aponta para um."""
    caminhos: list[list[int]] = []
    indice: dict[tuple, int] = {}
    saida: list[list] = []
    for r in rotas:
        prefixo = r.get("prefix")
        if not prefixo:
            continue
        ap = tuple(r.get("aspath") or ())
        i = indice.get(ap)
        if i is None:
            i = indice[ap] = len(caminhos)
            caminhos.append(list(ap))
        saida.append([prefixo, i])
    return {"formato": "rotas-enxutas-1", "caminhos": caminhos, "rotas": saida}


def expandir_rotas(doc: Any) -> Optional[dict]:
    """`{"routes": [{"prefix", "aspath"}…]}`, a forma que os leitores do `routes-{afi}.json.gz` esperam. A mesma lista de AS_PATH é compartilhada
    entre as rotas que a repetem (ninguém a altera)."""
    if not isinstance(doc, dict) or "rotas" not in doc:
        return None
    caminhos = doc.get("caminhos") or []
    return {"routes": [{"prefix": p, "aspath": caminhos[i]} for p, i in doc["rotas"]]}


# ── base de geolocalização ────────────────────────────────────────────────────────────────────

def mmdb(base: Path, date_str: str) -> Optional[Path]:
    """A base de IP do snapshot (`interno/geoip/`), pela descrição em `base.json`; None se o snapshot não tem."""
    meta = ler(caminho(base, date_str, GEOIP_META))
    if not isinstance(meta, dict) or not meta.get("arquivo"):
        return None
    nome = Path(str(meta["arquivo"])).name                     # só o nome: o arquivo mora na própria pasta
    arq = caminho(base, date_str, GEOIP, nome)
    return arq if arq.is_file() else None


def sidecar(base: Path, date_str: str) -> Optional[dict]:
    doc = ler(caminho(base, date_str, SIDECAR))
    return doc if isinstance(doc, dict) else None
