# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Acha um arquivo dentro de um zip pelo nome, em qualquer pasta.

Em 2026-12-15 a Anatel passou a pôr os CSVs dos zips de dados abertos em subpastas (`FUST/Base_FUST.csv`), e as fontes que pediam
o nome na raiz pararam. O zip de arrecadação traz dois `multas_constituidas.csv`: o da pasta `arrecadacao/`, do dia, e um em
`arrecadacao/multas_constituidas/`, de 2024. Com mais de um candidato vale o mais recente pela data gravada no zip e, empatada a
data, o mais raso; empate nos dois é ambíguo e falha alto, em vez de escolher às cegas.
"""
from __future__ import annotations

import zipfile
from typing import Iterable


def localizar(z: zipfile.ZipFile, nomes: Iterable[str], fonte: str) -> dict[str, str]:
    """{nome procurado: caminho dentro do zip}. RuntimeError se algum faltar ou for ambíguo."""
    membros = [i for i in z.infolist() if not i.is_dir()]
    achados: dict[str, str] = {}
    faltam: list[str] = []
    for nome in nomes:
        cands = [i for i in membros if i.filename.rsplit("/", 1)[-1] == nome]
        if not cands:
            faltam.append(nome)
            continue
        cands.sort(key=lambda i: (tuple(-x for x in i.date_time), i.filename.count("/")))
        if len(cands) > 1 and cands[0].date_time == cands[1].date_time and cands[0].filename.count("/") == cands[1].filename.count("/"):
            raise RuntimeError(f"{fonte}: {nome} ambíguo no zip ({[i.filename for i in cands]})")
        achados[nome] = cands[0].filename
    if faltam:
        raise RuntimeError(f"{fonte}: {faltam} ausente(s) do zip ({z.namelist()})")
    return achados
