# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — MANRS, tabela de participantes: HTML sintético nos dois formatos do site (o de 2026-11 e o anterior, para reprocessar brutos antigos), sem rede."""
import pytest

from core import manrs
from core.common import read_json_gz
from sources.manrs_participantes import collect as fonte


class _Log:
    def info(self, *a, **k): pass
    warning = info


def _html(fx):
    """Formato até 2026-11-10 (`<table id="participant-table">`)."""
    return fx("manrs_participantes", "participantes.sample.html").read_text(encoding="utf-8")


def _html_novo(fx):
    """Formato desde 2026-11 (colunas por `data-label`, valor em `data-csv`)."""
    return fx("manrs_participantes", "participantes-2026-11.sample.html").read_text(encoding="utf-8")


def test_formato_2026_11_le_organizacoes_asns_e_acoes_pelo_data_csv(fx):
    p = manrs.participantes(_html_novo(fx))
    assert len(p) == 6
    um, dois, mista, nova, exterior, vazio = p
    assert um["org"] == "Provedor Sintetico Um & Cia" and exterior["org"] == '"Foreign Synthetic", Org'           # entidades HTML decodificadas uma vez só
    assert um["asns"] == [64500] and um["areas"] == ["BR"] and um["aprovado"] == "2026-09-14"
    assert um["acoes"]["filtragem"] == {"marca": True, "pct": None} and um["acoes"]["anti_spoofing"] == {"marca": None, "pct": 100.0}
    assert um["acoes"]["roteamento"] == {"irr": 100.0, "rpki": 97.0, "marca": None, "irr_marca": None, "rpki_marca": None}
    assert dois["asns"] == [64501, 64502] and dois["acoes"]["anti_spoofing"] == {"marca": None, "pct": None}           # No data
    assert dois["acoes"]["roteamento"]["rpki"] == 0.0 and dois["acoes"]["roteamento"]["rpki_marca"] is None             # 0% medido não é "não"
    assert mista["areas"] == ["BR", "US"] and mista["asns"] == [15169, 64503] and mista["acoes"]["anti_spoofing"]["pct"] == 49.0
    assert mista["acoes"]["roteamento"] == {"irr": None, "rpki": None, "marca": True, "irr_marca": True, "rpki_marca": True}
    assert nova["acoes"]["anti_spoofing"] == {"marca": False, "pct": None}                                             # célula "– No" (data-csv vazio)
    assert vazio["asns"] == [64998, 64999] and vazio["acoes"]["roteamento"]["marca"] is False                           # lista de ASNs com vírgula no fim
    assert manrs.medido_em(_html_novo(fx)) is None                                                                     # a página nova não informa a medição


def test_formato_2026_11_falha_alto_em_vez_de_adivinhar(fx):
    html = _html_novo(fx)
    with pytest.raises(ValueError, match="colunas"):
        manrs.participantes(html.replace('data-label="Action 4: RPKI"', 'data-label="Action 4: ROA"'))
    with pytest.raises(ValueError, match="desconhecido"):
        manrs.participantes(html.replace('data-csv="49%"', 'data-csv="Partial"'))
    with pytest.raises(ValueError, match="células"):
        manrs.participantes(html.replace('<td class="px-4 py-3 align-top " data-value="BR, US" data-csv="BR, US">BR, US</td>', ""))
    so_epoch = manrs.participantes(html.replace('data-csv="2026-09-14"', 'data-csv="14 Sep 2026"'))
    assert so_epoch[0]["aprovado"] == "2026-09-14"                                                                     # data pelo `data-value` (epoch)


def test_formato_ate_2026_11_le_organizacoes_asns_e_acoes(fx):
    p = manrs.participantes(_html(fx))
    assert [x["org"] for x in p][:2] == ["Provedor Sintetico Um & Cia", "Provedor Sintetico Dois"]          # entidade HTML decodificada
    um, dois, mista, nova, exterior, vazio = p
    assert um["asns"] == [64500] and um["areas"] == ["BR"] and um["aprovado"] == "2026-09-14"
    assert um["acoes"]["filtragem"] == {"marca": True, "pct": None} and um["acoes"]["anti_spoofing"] == {"marca": None, "pct": 100.0}
    assert um["acoes"]["roteamento"]["irr"] == 100.0 and um["acoes"]["roteamento"]["rpki"] == 97.0
    assert dois["asns"] == [64501, 64502] and dois["acoes"]["anti_spoofing"] == {"marca": None, "pct": None}          # No data
    assert mista["areas"] == ["BR", "US"] and mista["asns"] == [15169, 64503] and mista["acoes"]["anti_spoofing"]["pct"] == 49.0
    assert nova["acoes"]["anti_spoofing"] == {"marca": False, "pct": None} and nova["acoes"]["roteamento"]["marca"] is True
    assert exterior["areas"] == ["US"] and vazio["acoes"]["roteamento"] == {"irr": None, "rpki": None, "marca": None}


def test_data_da_medicao_e_html_sem_tabela(fx):
    assert manrs.medido_em(_html(fx)) == "2026-10-01"
    with pytest.raises(ValueError):
        manrs.participantes("<html><body>Just a moment...</body></html>")


def test_coleta_grava_bruto_e_normalizado_e_falha_com_pagina_truncada(fx, base, monkeypatch):
    with pytest.raises(RuntimeError, match="truncada"):
        fonte.run("2026-11-29", base, _Log(), pagina=_html_novo(fx))                  # 6 organizações < mínimo
    monkeypatch.setattr(fonte, "MINIMO_ORGANIZACOES", 5)
    monkeypatch.setattr(fonte, "MINIMO_COM_BR", 3)
    r = fonte.run("2026-11-29", base, _Log(), pagina=_html_novo(fx))
    assert r == {"organizacoes": 6, "com_area_br": 4, "medido_em": None}
    doc = read_json_gz(base / "normalized" / "2026-11-29" / "summary" / "manrs_participantes.json.gz")
    assert len(doc["participantes"]) == 6 and doc["atribuicao"].startswith("Provided by the MANRS") and doc["medido_em"] is None
    assert (base / "raw" / "2026-11-29" / "summary" / "manrs-participantes-2026-11-29.html.gz").exists()
    r = fonte.run("2026-11-03", base, _Log(), pagina=_html(fx))                       # bruto antigo reprocessado
    assert r == {"organizacoes": 6, "com_area_br": 4, "medido_em": "2026-10-01"}
