# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tabela pública de participantes do MANRS (programa de operadores de rede).

Lê o HTML de https://manrs.org/netops/participants/. O mesmo conteúdo sai no botão "CSV" da página, que é gerado no navegador a partir da tabela.
Dois formatos:
- desde 2026-11 (redesenho do site, visto em 2026-11-29): tabela sem `id`, colunas identificadas pelo `data-label` do cabeçalho e o valor de cada célula em `data-csv`
  (o mesmo do CSV: `Yes`, vazio para "não", `No data`, `NN%`); IRR e RPKI em colunas separadas; a data da medição do Observatório deixou de aparecer;
- até 2026-11-10 (`<table id="participant-table">`, com a legenda "Data last measured"): mantido para reprocessar os brutos já gravados.
Os termos (manrs.org/terms-of-service/) só permitem divulgar dados de outras redes de forma agregada e sem identificá-las: por isso o resultado daqui é insumo interno e nunca é publicado.
"""
from __future__ import annotations

import html
import re
from datetime import datetime, timezone
from typing import Optional

_TABELA_ATE_2026_11 = re.compile(r'<table id="participant-table".*?</table>', re.S)
_TABELA = re.compile(r"<table\b.*?</table>", re.S)
_LINHA = re.compile(r"<tr>(.*?)</tr>", re.S)
_LINHA_ATRIB = re.compile(r"<tr\b[^>]*>(.*?)</tr>", re.S)
_ASN = re.compile(r"\d+")
_PCT = re.compile(r"(\d+(?:[.,]\d+)?)\s*%")

# rótulo do cabeçalho (`data-label`, em minúsculas) → campo; todas são exigidas
_COLUNAS = {"organization": "org", "approved": "aprovado", "areas served": "areas", "asns": "asns", "action 1: filtering": "filtragem",
            "action 2: anti-spoofing": "anti_spoofing", "action 3: coordination": "coordenacao", "action 4: irr": "irr", "action 4: rpki": "rpki"}


def _celula(linha: str, classe: str) -> Optional[str]:
    m = re.search(r'<td class="%s"([^>]*)>(.*?)</td>' % classe, linha, re.S)
    return m.group(2) if m else None


def _texto(h: Optional[str]) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", h or ""))).strip()


def _acao(h: Optional[str]) -> dict:
    """Uma célula de ação: `marca` (a tabela mostra o visto de ação atendida), `pct` (pontuação medida pelo Observatório) ou nenhum dos dois (sem dado)."""
    t = _texto(h)
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*%", t)
    if m:
        return {"marca": None, "pct": float(m.group(1).replace(",", "."))}
    oculto = re.search(r'<span class="hidden">\s*([01])\s*</span>', h or "")
    return {"marca": (oculto.group(1) == "1") if oculto else None, "pct": None}


def _roteamento(h: Optional[str]) -> dict:
    out = {}
    for nome in ("irr", "rpki"):
        m = re.search(r'<span class="%s[^"]*">(.*?)</span>' % nome, h or "", re.S)
        p = re.search(r"(\d+(?:[.,]\d+)?)\s*%", _texto(m.group(1))) if m else None
        out[nome] = float(p.group(1).replace(",", ".")) if p else None
    out["marca"] = _acao(h)["marca"]
    return out


def medido_em(pagina: str) -> Optional[str]:
    """`Data last measured:` da legenda da tabela, como AAAA-MM-DD; `None` no formato desde 2026-11, que não informa a data da medição."""
    m = re.search(r"<caption>\s*Data last measured:\s*(.*?)</caption>", pagina, re.S)
    if not m:
        return None
    t = re.sub(r"(\d+)(st|nd|rd|th)", r"\1", _texto(m.group(1)))
    try:
        return datetime.strptime(t, "%d %B %Y").date().isoformat()
    except ValueError:
        return None


def _atributo(atribs: str, nome: str) -> Optional[str]:
    m = re.search(r'\b%s="([^"]*)"' % nome, atribs)
    return html.unescape(m.group(1)) if m else None


def _acao_csv(valor: Optional[str]) -> dict:
    """Célula de ação no formato de 2026-11, pelo `data-csv`: `Yes` é marca, vazio é "não" (a página mostra "– No"), `No data` é sem dado, `NN%` é a pontuação do Observatório.
    Valor fora disso é mudança de formato: falha em vez de adivinhar."""
    v = (valor or "").strip()
    if v == "Yes":
        return {"marca": True, "pct": None}
    if v == "":
        return {"marca": False, "pct": None}
    if v.lower() == "no data":
        return {"marca": None, "pct": None}
    m = _PCT.fullmatch(v)
    if m:
        return {"marca": None, "pct": float(m.group(1).replace(",", "."))}
    raise ValueError(f"valor de ação desconhecido na tabela do MANRS: {v!r}")


def _aprovado(csv: Optional[str], epoch: Optional[str]) -> Optional[str]:
    if csv and re.fullmatch(r"\d{4}-\d{2}-\d{2}", csv.strip()):
        return csv.strip()
    if epoch and epoch.strip().isdigit():
        return datetime.fromtimestamp(int(epoch), timezone.utc).date().isoformat()
    return None


def _participantes_data_label(tabela: str, rotulos: list[str]) -> list[dict]:
    """Formato desde 2026-11: cada célula traz `data-csv` (e `data-value`); a coluna é achada pelo rótulo do cabeçalho, não pela posição."""
    out = []
    for linha in _LINHA_ATRIB.findall(tabela):
        celulas = re.findall(r"<td\b([^>]*)>", linha)
        if not celulas:
            continue                                   # linha do cabeçalho
        if len(celulas) != len(rotulos):
            raise ValueError(f"linha com {len(celulas)} células e cabeçalho com {len(rotulos)}: o HTML do MANRS mudou?")
        c = {_COLUNAS[r]: a for r, a in zip(rotulos, celulas) if r in _COLUNAS}
        csv = lambda campo: _atributo(c[campo], "data-csv")
        irr, rpki = _acao_csv(csv("irr")), _acao_csv(csv("rpki"))
        marca = irr["marca"] and rpki["marca"] if irr["marca"] is not None and rpki["marca"] is not None else None
        out.append({
            "org": re.sub(r"\s+", " ", csv("org") or "").strip(),     # `data-csv` já é texto puro; desescapar de novo estragaria um "&amp;" literal
            "aprovado": _aprovado(csv("aprovado"), _atributo(c["aprovado"], "data-value")),
            "areas": [a.strip() for a in (csv("areas") or "").split(",") if a.strip()],
            "asns": sorted({int(a) for a in _ASN.findall(csv("asns") or "")}),
            "acoes": {"filtragem": _acao_csv(csv("filtragem")), "anti_spoofing": _acao_csv(csv("anti_spoofing")), "coordenacao": _acao_csv(csv("coordenacao")),
                      # `irr`/`rpki`/`marca` como no formato antigo; a marca de cada coluna é nova (antes a ação 4 era uma célula só)
                      "roteamento": {"irr": irr["pct"], "rpki": rpki["pct"], "marca": marca, "irr_marca": irr["marca"], "rpki_marca": rpki["marca"]}},
        })
    return out


def participantes(pagina: str) -> list[dict]:
    """Uma entrada por organização: `org`, `aprovado` (AAAA-MM-DD), `areas` (países), `asns` e as ações (1 filtragem, 2 anti-spoofing, 3 coordenação, 4 roteamento IRR/RPKI)."""
    m = _TABELA_ATE_2026_11.search(pagina)
    if m:
        return _participantes_ate_2026_11(m.group(0))
    faltando = None
    for tabela in _TABELA.findall(pagina):
        rotulos = [_texto(r).lower() for r in re.findall(r'<th\b[^>]*\bdata-label="([^"]*)"', tabela)]
        if "organization" not in rotulos or "asns" not in rotulos:
            continue
        faltando = sorted(set(_COLUNAS) - set(rotulos))
        if not faltando:
            return _participantes_data_label(tabela, rotulos)
    if faltando:
        raise ValueError(f"tabela de participantes sem as colunas {faltando}: o HTML do MANRS mudou?")
    raise ValueError("tabela de participantes ausente: o HTML do MANRS mudou?")


def _participantes_ate_2026_11(tabela: str) -> list[dict]:
    """Formato até 2026-11-10 (`<table id="participant-table">`, células com classe por coluna)."""
    out = []
    for linha in _LINHA.findall(tabela):
        if '<td class="org-name"' not in linha:
            continue
        data = re.search(r'data-sort="(\d+)"', linha)
        out.append({
            "org": _texto(_celula(linha, "org-name")),
            "aprovado": datetime.fromtimestamp(int(data.group(1)), timezone.utc).date().isoformat() if data else None,
            "areas": [a.strip() for a in _texto(_celula(linha, "areas")).split(",") if a.strip()],
            "asns": sorted({int(a) for a in _ASN.findall(_texto(_celula(linha, "asns")))}),
            "acoes": {"filtragem": _acao(_celula(linha, "action-1")), "anti_spoofing": _acao(_celula(linha, "action-2")), "coordenacao": _acao(_celula(linha, "action-3")),
                      "roteamento": _roteamento(_celula(linha, "action-4"))},
        })
    return out
