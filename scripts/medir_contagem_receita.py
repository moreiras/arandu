# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Mede o custo da contagem de contatos em todas as linhas de Estabelecimentos (sem rede, com arquivo sintético).

Gera um ZIP com N linhas no layout da Receita (30 colunas, aspas, `;`, latin-1; ~1,2 estabelecimento por empresa, e-mail em ~65% das linhas, dois
telefones em ~40%) e roda `sources.receita_cnpj.collect._estabelecimentos` com o sketch da configuração, em duas variantes: com contagem e sem
(`sketch=None`, que só filtra o recorte). Imprime linhas/s, o custo extrapolado para 60 milhões de linhas e o pico de memória do processo.

Uso:  python scripts/medir_contagem_receita.py [N_LINHAS]   (padrão 1.000.000)
"""
from __future__ import annotations

import random
import resource
import sys
import tempfile
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sources.receita_cnpj import collect as rc  # noqa: E402

TOTAL_REAL = 60_000_000


def _gerar(caminho: Path, n: int) -> None:
    rnd = random.Random(1)
    with zipfile.ZipFile(caminho, "w", zipfile.ZIP_DEFLATED) as z, z.open("K.ESTABELE", "w") as f:
        basico, ordem = 0, 0
        buf = []
        for i in range(n):
            if ordem == 0 or rnd.random() < 0.15:
                basico, ordem = basico + 1, 0
            ordem += 1
            email = f"contato{rnd.randrange(n)}@dominio{rnd.randrange(n // 4 + 1)}.exemplo" if rnd.random() < 0.65 else ""
            tel2 = f"9{rnd.randrange(10**8):08d}" if rnd.random() < 0.4 else ""
            c = [f"{basico:08d}", f"{ordem:04d}", "00", "1" if ordem == 1 else "2", "", "02", "20200101", "01", "", "", "20200101",
                 "4711301" if rnd.random() < 0.99 else "6110803", "", "RUA", f"RUA NUMERO {rnd.randrange(n // 3 + 1)} DO TESTE", str(rnd.randrange(1, 2000)), "",
                 "CENTRO", f"{rnd.randrange(10**8):08d}", "SP", "7107", "11", f"{rnd.randrange(10**8):08d}", "21" if tel2 else "", tel2, "", "", email, "", ""]
            buf.append(";".join(f'"{x}"' for x in c))
            if len(buf) == 50_000:
                f.write(("\n".join(buf) + "\n").encode("latin-1"))
                buf = []
        if buf:
            f.write(("\n".join(buf) + "\n").encode("latin-1"))


def main() -> None:
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1_000_000
    with tempfile.TemporaryDirectory() as d:
        z = Path(d) / "Estabelecimentos0.zip"
        t0 = time.perf_counter()
        _gerar(z, n)
        print(f"arquivo sintético: {n} linhas, {z.stat().st_size / 1_048_576:.1f} MiB zip, gerado em {time.perf_counter() - t0:.1f} s")
        for nome, sketch in (("sem contagem (só recorte)", None), ("com contagem (sketch)", rc._novo_sketch())):
            achados: dict = {}
            t0 = time.perf_counter()
            lidas, guardadas = rc._estabelecimentos(z, set(), achados, sketch)
            dt = time.perf_counter() - t0
            extra = dt / lidas * TOTAL_REAL / 60
            print(f"{nome}: {lidas} linhas em {dt:.1f} s ({lidas / dt:,.0f} linhas/s); guardadas {guardadas}; extrapolado para {TOTAL_REAL:,} linhas: {extra:.0f} min de CPU")
        if sketch is not None:
            t0 = time.perf_counter()
            f = rc._frequencias(achados, sketch)
            print(f"frequências de {sum(len(v) for v in f.values())} valores consultadas em {time.perf_counter() - t0:.1f} s; sketch {sketch.bytes / 1_048_576:.0f} MiB")
    pico = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    print(f"pico de memória do processo: {pico / (1_048_576 if sys.platform == 'darwin' else 1024):.0f} MiB")


if __name__ == "__main__":
    main()
