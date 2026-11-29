# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — tráfego semanal dos PTTs (old.ix.br): gráficos reais, legenda por gabarito de glifos e p95 pela altura das colunas, sem rede."""
import pytest

from core import ixbr_trafego as it
from core.common import read_json_gz
from sources.ixbr_trafego import collect as fonte

G, T, M = 10**9, 10**12, 10**6
# legendas conferidas por uma pessoa (ver o README da amostra); bel e the ficaram fora do treino do gabarito
LEGENDAS = {
    "se": (14.26 * G, 5.99 * G, 10.79 * G), "pr": (1.03 * T, 555.27 * G, 805.75 * G), "ap": (29.36 * M, 2.24 * M, 1.18 * M),
    "rao": (9.37 * G, 4.94 * G, 7.84 * G), "bel": (62.96 * G, 22.98 * G, 52.80 * G), "the": (44.56 * G, 15.56 * G, 40.29 * G),
}


class _Log:
    def info(self, *a, **k): pass
    warning = info


def _png(fx, code):
    return fx("ixbr_trafego", f"{code}_semanal.png").read_bytes()


@pytest.mark.parametrize("code", sorted(LEGENDAS))
def test_legenda_das_tres_variantes_bate_com_a_conferencia_humana(fx, code):
    leg = it.ler_legenda(it.Imagem(_png(fx, code)), it.carregar_gabarito())
    assert (leg["maximo_bps"], leg["media_bps"], leg["atual_bps"]) == tuple(round(v) for v in LEGENDAS[code])


@pytest.mark.parametrize("code", ["se", "pr", "rao", "bel", "the"])
def test_p95_entre_media_e_maximo_e_media_reconstruida_confere(fx, code):
    m = it.medir(_png(fx, code), it.carregar_gabarito())
    assert m["colunas"] >= 390 and m["colunas_sem_dado"] == 0
    assert abs(m["erro_media_pct"]) <= it.LIMITE_ERRO_MEDIA_PCT
    assert m["media_bps"] < m["p95_bps"] <= m["maximo_bps"]


def test_p95_descartado_quando_a_media_reconstruida_nao_confere(fx):
    m = it.medir(_png(fx, "ap"), it.carregar_gabarito())             # tráfego baixo e com picos: a resolução do gráfico não acompanha
    assert m["p95_bps"] is None and abs(m["erro_media_pct"]) > it.LIMITE_ERRO_MEDIA_PCT and "limite" in m["p95_motivo"]
    assert m["maximo_bps"] == round(29.36 * M)                          # a legenda continua valendo


def test_glifo_desconhecido_em_numero_nao_e_adivinhado(fx):
    gab = it.carregar_gabarito()
    img = it.Imagem(_png(fx, "bel"))
    seis = {g for g, ch in gab.items() if ch == "6"}
    with pytest.raises(it.LegendaIlegivel):
        it.ler_legenda(img, {g: ch for g, ch in gab.items() if g not in seis})          # "62.96" sem o 6 no gabarito
    letras = {g for g, ch in gab.items() if ch in "Mx"}
    assert it.ler_legenda(img, {g: ch for g, ch in gab.items() if g not in letras})["maximo_bps"] == round(62.96 * G)   # rótulo ilegível não impede


def test_treino_acrescenta_glifos_e_recusa_conflito(fx):
    img = it.Imagem(_png(fx, "se"))
    gab: dict = {}
    assert it.treinar(img, "TrafSum Maximum: 14.26 Gbps Average: 5.99 Gbps Current: 10.79 Gbps", gab) > 20
    assert it.ler_legenda(img, gab)["media_bps"] == round(5.99 * G)
    with pytest.raises(it.LegendaIlegivel, match="conflito"):
        it.treinar(img, "TrafSum Maximum: 14.26 Gbps Average: 5.99 Gbps Current: 10.79 Tbps", gab)
    with pytest.raises(it.LegendaIlegivel, match="palavras"):
        it.treinar(img, "Maximum: 14.26 Gbps", gab)


def test_url_do_grafico_semanal_na_pagina(fx):
    pagina = fx("ixbr_trafego", "agregado_se.html").read_text(encoding="latin-1")
    assert it.url_semanal(pagina, "se") == "/stats/c708bb5c3fe29877ade751f68a5bc40e/se/images/pix/agregado_bps-weekly.png"
    assert it.url_semanal(pagina, "sp") is None


def test_coleta_grava_bruto_e_normalizado_e_falha_alto_com_poucos_ptts(fx, base, monkeypatch):
    pagina = fx("ixbr_trafego", "agregado_se.html").read_bytes()
    monkeypatch.setattr(fonte, "load_ixps", lambda: [{"code": "se"}, {"code": "xx"}])

    def obter(url):
        if url.endswith("/trafego/agregado/se"):
            return pagina
        if url.endswith("agregado_bps-weekly.png"):
            return _png(fx, "se")
        return b"<html>sem graficos</html>"

    with pytest.raises(RuntimeError, match="1 de 2"):
        fonte.run("2026-11-29", base, _Log(), obter=obter, pausa=0)
    monkeypatch.setattr(fonte, "FRACAO_MINIMA_OK", 0.5)
    r = fonte.run("2026-11-29", base, _Log(), obter=obter, pausa=0)
    assert r == {"ptts": 1, "falhas": 1, "sem_p95": 0}
    doc = read_json_gz(base / "normalized" / "2026-11-29" / "summary" / "ixbr_trafego.json.gz")
    se = doc["ixps"]["se"]
    assert se["maximo_bps"] == round(14.26 * G) and se["p95_bps"] and se["url"].endswith("agregado_bps-weekly.png")
    assert doc["falhas"] == {"xx": "página sem o gráfico semanal agregado"}
    assert (base / "raw" / "2026-11-29" / "summary" / "ixbr-trafego" / "se.png").read_bytes() == _png(fx, "se")
