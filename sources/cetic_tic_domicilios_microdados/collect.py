# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Cetic.br: TIC Domicílios, microdados → estimativas por UF com erro-padrão.

Fonte:       https://cetic.br/pt/pesquisa/domicilios/microdados/ (base de domicílios da edição vigente, desidentificada, CC BY 4.0; sem API). Desde
             2026-12-08 a página publica um ZIP com toda a edição (131 MB) no lugar do CSV solto; o CSV vem de dentro dele.
Bruto:       data/raw/{date}/summary/<arquivo da edição>.csv.gz (a base inteira, comprimida; é de domicílios sem identificação, e não é publicada).
             Só é gravado na data em que o CSV foi baixado.
Normalizado: data/normalized/{date}/summary/cetic_tic_domicilios_uf.json.gz   {grupos: {BR, região, UF: {n, domicilios, indicadores: {...}}}, metodo, ...}
A base só muda numa edição nova ou numa revisão (v1.0 → v1.1), mas a coleta é semanal. Por isso o coletor lê só o índice do ZIP (uma requisição
com `Range` pela cauda, core/zip_remoto.py) e compara nome, tamanho e CRC-32 do CSV com o bruto mais recente em `raw/`. Iguais, as estimativas são
recalculadas a partir dele, sem baixar nada; diferentes (ou sem bruto anterior, ou com `--force`), baixa só o CSV de dentro do ZIP.
O cálculo (200 pesos de réplica, margem = 1,96 × erro-padrão, supressão por amostra mínima) está em core/cetic_microdados.py.

Uso:
    python -m sources.cetic_tic_domicilios_microdados.collect --date 2026-11-01
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import re
import sys
import time
import zlib
from pathlib import Path
from typing import Callable, Optional

import httpx

from core import cetic, cetic_microdados as md
from core.common import configure_logging, data_dir, normalized_path, now_iso, raw_path, today_str, write_json_gz
from core.zip_remoto import ZipRemoto

PESQUISA, PREFIXO = "domicilios", "tic_domicilios"
SUFIXO_ZIP = r"microdados\.zip"                       # tic_domicilios_AAAA_microdados.zip: a edição inteira (desde 2026-12-08)
SUFIXO_CSV = r"domicilios_base_de_microdados_v[\d.]+\.csv"
MEMBRO = re.compile(r"(?:^|/)(tic_domicilios_(\d{4})_domicilios_base_de_microdados_v[\d.]+\.csv)$")
MINIMO_LINHAS = 10000                                  # a base tem ~27 mil domicílios; bem menos que isso é download truncado


def _descobrir(html: str) -> tuple[str, int, str]:
    """(url, edição, nome) do arquivo da edição mais recente: o ZIP da edição ou, como antes de 2026-12-08, o CSV solto. Na mesma edição, o ZIP."""
    achados = []
    for sufixo in (SUFIXO_ZIP, SUFIXO_CSV):
        try:
            achados.append(cetic.descobrir(html, PREFIXO, sufixo))
        except RuntimeError:
            pass
    if not achados:
        raise RuntimeError("cetic microdados: a página não lista o ZIP da edição nem o CSV da base de domicílios (o padrão do nome mudou?)")
    return max(achados, key=lambda a: (a[1], a[2].endswith(".zip")))


def _membro(z: ZipRemoto, ano: int):
    achados = [(i, m) for i in z.membros() if (m := MEMBRO.search(i.filename)) and int(m.group(2)) == ano]
    if len(achados) != 1:
        nomes = [i.filename for i, _ in achados] or "nenhum"
        raise RuntimeError(f"cetic microdados: esperado um CSV da base de domicílios de {ano} no ZIP, achado: {nomes}")
    return achados[0]


def _bruto_anterior(base: Path, date_str: str, nome: str, crc: int, tamanho: int) -> tuple[Optional[bytes], Optional[str]]:
    """O CSV do bruto mais recente até `date_str`, se for o mesmo (nome, tamanho e CRC-32) que o do ZIP; senão (None, motivo)."""
    raiz = base / "raw"
    datas = sorted((d.name for d in raiz.iterdir() if d.is_dir() and d.name <= date_str and (d / "summary" / f"{nome}.gz").is_file()),
                   reverse=True) if raiz.is_dir() else []
    if not datas:
        return None, "sem bruto anterior desta versão"
    try:
        conteudo = gzip.decompress((raiz / datas[0] / "summary" / f"{nome}.gz").read_bytes())
    except (OSError, EOFError, zlib.error) as e:
        return None, f"bruto de {datas[0]} ilegível ({e})"
    if len(conteudo) != tamanho or zlib.crc32(conteudo) != crc:
        return None, f"o CSV no ZIP difere do bruto de {datas[0]}"
    return conteudo, datas[0]


def run(date_str: str, base: Path, log, client: Optional[httpx.Client] = None, dormir: Callable[[float], None] = time.sleep,
        force: bool = False) -> dict:
    proprio = client is None
    client = client or httpx.Client(timeout=300, follow_redirects=True, headers=cetic.HEADERS)
    membro = reaproveitado = None
    transferidos = 0
    try:
        pagina = cetic.PAGINA.format(pesquisa=PESQUISA)
        resp = cetic._get(client, pagina, dormir)
        transferidos += len(resp.content)
        url, ano, arquivo = _descobrir(resp.text)
        dormir(cetic.PAUSA_S)
        if arquivo.endswith(".zip"):
            z = ZipRemoto(client, url, dormir, cetic.PAUSA_S)
            info, m = _membro(z, ano)
            nome, membro = m.group(1), info.filename
            conteudo, de = (None, "--force") if force else _bruto_anterior(base, date_str, nome, info.CRC, info.file_size)
            if conteudo is None:
                log.info("cetic microdados: baixando o CSV de dentro do ZIP", motivo=de, membro=membro, bytes_comprimidos=info.compress_size)
                conteudo = z.ler(info)
            else:
                reaproveitado = de
            transferidos += z.bytes_lidos
        else:
            nome = arquivo
            conteudo = cetic._get(client, url, dormir).content
            transferidos += len(conteudo)
    finally:
        if proprio:
            client.close()
    grupos, lidas = md.estimar(conteudo)
    if lidas < MINIMO_LINHAS:
        raise RuntimeError(f"cetic microdados: só {lidas} domicílios (esperado ≥ {MINIMO_LINHAS}); download truncado?")
    if len([g for g in grupos.values() if g["tipo"] == "uf"]) != 27:
        raise RuntimeError("cetic microdados: a base não traz as 27 UFs")
    if reaproveitado is None:
        bruto = raw_path(base, date_str, "summary")
        bruto.mkdir(parents=True, exist_ok=True)
        tmp = bruto / (nome + ".gz.tmp")
        with open(tmp, "wb") as arq, gzip.GzipFile(fileobj=arq, mode="wb", compresslevel=6, mtime=0) as f:
            f.write(conteudo)
        tmp.replace(bruto / (nome + ".gz"))
    destino = normalized_path(base, date_str, "summary")
    destino.mkdir(parents=True, exist_ok=True)
    write_json_gz(destino / "cetic_tic_domicilios_uf.json.gz", {
        "snapshot_date": date_str, "generated_at": now_iso(), "natureza": "estimativa_arandurape", "pesquisa": "TIC Domicílios", "edicao": ano,
        "fonte": f"Estimativa do Arandurapé a partir dos microdados da TIC Domicílios {ano} (Cetic.br|NIC.br)", "licenca": cetic.LICENCA,
        "pagina": pagina, "url": url, "arquivo": nome, "membro_zip": membro, "sha256": hashlib.sha256(conteudo).hexdigest(),
        "crc32": f"{zlib.crc32(conteudo):08x}", "bruto_reaproveitado_de": reaproveitado, "domicilios_entrevistados": lidas,
        "metodo": {"replicas": md.REPLICAS, "variancia": "média dos quadrados dos desvios das réplicas em torno da estimativa pontual", "margem": "1,96 × erro-padrão (95%)",
                   "supressao_n_minimo": md.N_MINIMO, "precisao_baixa_cv": md.CV_BAIXO},
        "indicadores": {i: {"rotulo": r, "definicao": d} for i, (_, _, r, d) in md.INDICADORES.items()},
        "grupos": grupos})
    log.info("cetic microdados written", edicao=ano, domicilios=lidas, grupos=len(grupos), reaproveitado_de=reaproveitado, bytes_transferidos=transferidos)
    return {"edicao": ano, "domicilios": lidas, "grupos": len(grupos), "reaproveitado_de": reaproveitado, "bytes_transferidos": transferidos}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="TIC Domicílios: estimativas por UF a partir dos microdados (Cetic.br)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="baixa o CSV mesmo que o do ZIP seja igual ao do bruto anterior")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        print(run(a.date, data_dir(), log, force=a.force))
    except Exception:
        log.exception("falha na coleta de cetic_tic_domicilios_microdados")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
