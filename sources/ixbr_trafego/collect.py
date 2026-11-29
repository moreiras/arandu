# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tráfego agregado semanal dos PTTs do IX.br, lido do gráfico semanal publicado em old.ix.br.

Fonte:       https://old.ix.br/trafego/agregado/{code} (HTML com os gráficos; o caminho de cada gráfico tem um código próprio por período)
             e o PNG semanal `agregado_bps-weekly.png` que ela aponta. Só o semanal é lido. Sem robots.txt (404 em 2026-11-28).
Bruto:       data/raw/{date}/summary/ixbr-trafego/{code}.png (o PNG lido, para auditoria)
Normalizado: data/normalized/{date}/summary/ixbr_trafego.json.gz
             {coletado_em, ixps: {code: {maximo_bps, media_bps, atual_bps, p95_bps, erro_media_pct, colunas, colunas_sem_dado, url, lido_em}}, falhas: {code: motivo}}
A leitura do PNG (legenda por gabarito de glifos e p95 pela altura das colunas) está em `core.ixbr_trafego`.
Uma requisição por vez, com pausa de PAUSA_S, e User-Agent identificado.

Uso:
    python -m sources.ixbr_trafego.collect --date 2026-11-29 [--ixp sp rj]
    python -m sources.ixbr_trafego.collect --treinar IMAGEM.png "TrafSum Maximum: 14.26 Gbps Average: 5.99 Gbps Current: 10.79 Gbps"
"""
from __future__ import annotations

import argparse
import sys
import time
import urllib.request
from pathlib import Path
from typing import Callable, Optional

from core import ixbr_trafego as it
from core.common import configure_logging, data_dir, load_ixps, normalized_path, now_iso, raw_path, today_str
from core.jsonio import gravar_json_gz
from core.site import USER_AGENT

BASE = "https://old.ix.br"
PAGINA = BASE + "/trafego/agregado/{code}"
PAUSA_S = 1.2
FRACAO_MINIMA_OK = 0.8          # menos que isso lido é mudança de formato ou do site: a etapa falha


def baixar(url: str, tentativas: int = 2) -> bytes:
    """GET com User-Agent identificado; uma nova tentativa, depois de uma pausa, se a leitura estourar o tempo."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    for n in range(tentativas):
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read()
        except TimeoutError:
            if n == tentativas - 1:
                raise
            time.sleep(10 * PAUSA_S)
    raise AssertionError("inalcançável")


def run(date_str: str, base: Path, log, ixp_codes: Optional[list[str]] = None, obter: Callable[[str], bytes] = baixar,
        pausa: float = PAUSA_S, gabarito: Optional[dict] = None) -> dict:
    gab = gabarito if gabarito is not None else it.carregar_gabarito()
    ixps = [ix["code"] for ix in load_ixps() if not ixp_codes or ix["code"] in ixp_codes]
    bruto = raw_path(base, date_str, "summary") / "ixbr-trafego"
    bruto.mkdir(parents=True, exist_ok=True)
    lidos, falhas = {}, {}
    primeira = True
    for code in ixps:
        try:
            if not primeira:
                time.sleep(pausa)
            primeira = False
            pagina = obter(PAGINA.format(code=code)).decode("latin-1", "replace")
            caminho = it.url_semanal(pagina, code)
            if not caminho:
                falhas[code] = "página sem o gráfico semanal agregado"
                continue
            time.sleep(pausa)
            png = obter(BASE + caminho)
            (bruto / f"{code}.png").write_bytes(png)
            lidos[code] = {**it.medir(png, gab), "url": BASE + caminho, "lido_em": now_iso()}
        except it.LegendaIlegivel as e:
            falhas[code] = f"legenda ilegível: {e}"
        except Exception as e:                            # página fora do ar, PNG truncado: registra e segue para o próximo PTT
            falhas[code] = f"{type(e).__name__}: {e}"
    for code, motivo in falhas.items():
        log.warning("ixbr_trafego: PTT sem leitura", ixp=code, motivo=motivo)
    if not ixps or len(lidos) < FRACAO_MINIMA_OK * len(ixps):
        raise RuntimeError(f"ixbr_trafego: {len(lidos)} de {len(ixps)} PTTs lidos (mínimo {FRACAO_MINIMA_OK:.0%}); formato do gráfico ou do site mudou?")
    destino = normalized_path(base, date_str, "summary")
    destino.mkdir(parents=True, exist_ok=True)
    gravar_json_gz(destino / "ixbr_trafego.json.gz", {
        "snapshot_date": date_str, "coletado_em": now_iso(), "fonte": PAGINA.format(code="{code}"),
        "periodo": "gráfico semanal do IX.br: 7 dias, cada ponto é a média de 30 minutos", "limite_erro_media_pct": it.LIMITE_ERRO_MEDIA_PCT,
        "ixps": lidos, "falhas": falhas})
    sem_p95 = sorted(c for c, v in lidos.items() if v["p95_bps"] is None)
    log.info("ixbr_trafego: lido", ptts=len(lidos), falhas=len(falhas), sem_p95=sem_p95)
    return {"ptts": len(lidos), "falhas": len(falhas), "sem_p95": len(sem_p95)}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Tráfego agregado semanal dos PTTs do IX.br (gráfico semanal de old.ix.br)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--ixp", nargs="+", metavar="CODE")
    p.add_argument("--treinar", nargs=2, metavar=("PNG", "TEXTO"),
                   help="acrescenta ao gabarito os glifos de uma legenda cujo texto exato foi conferido por uma pessoa")
    a = p.parse_args(argv)
    log = configure_logging()
    if a.treinar:
        gab = it.carregar_gabarito()
        novos = it.treinar(it.Imagem(Path(a.treinar[0]).read_bytes()), a.treinar[1], gab)
        it.GABARITO.write_text(it.json.dumps(gab, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
        log.info("ixbr_trafego: gabarito", novos=novos, glifos=len(gab), caracteres="".join(sorted(set(gab.values()))))
        return 0
    try:
        print(run(a.date, data_dir(), log, a.ixp))
    except Exception:
        log.exception("falha na coleta de ixbr_trafego")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
