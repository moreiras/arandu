#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Avalia `core.precos_servicos.extrair` sobre um gabarito rotulado (JSON: lista de registros no formato da API, com `estrato` e `rotulo`).

Entre as observações que o extrator declara utilizáveis: a fração cujo preço por Mbps por mês bate com o gabarito (tolerância de 2%) e a fração que o gabarito diz não
utilizável (falso utilizável, o erro grave: publica número errado). Cobertura: dos utilizáveis do gabarito, quantos o extrator aproveitou com o preço certo. Tudo também só no
estrato aleatório. Mais a capacidade certa, a concordância da classe e a lista de divergências. `--json` imprime em JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import precos_servicos as ps  # noqa: E402

TOLERANCIA = 0.02


def _bate(a, b) -> bool:
    return a is not None and b is not None and b != 0 and abs(a - b) / abs(b) <= TOLERANCIA


def _r(n: int, d: int):
    return round(n / d, 3) if d else None


def _medidas(pares: list[tuple[dict, dict]]) -> dict:
    util = [(g, e) for g, e in pares if e["utilizavel"]]
    certo = sum(1 for g, e in util if g["utilizavel"] and _bate(e["preco_mbps_mes"], g["preco_mbps_mes"]))
    falso = sum(1 for g, e in util if not g["utilizavel"])
    gab = [(g, e) for g, e in pares if g["utilizavel"]]
    cobertos = sum(1 for g, e in gab if e["utilizavel"] and _bate(e["preco_mbps_mes"], g["preco_mbps_mes"]))
    return {"n": len(pares), "utilizaveis_extrator": len(util), "utilizaveis_gabarito": len(gab), "preco_certo": certo, "falso_utilizavel": falso,
            "preco_errado_utilizavel": len(util) - certo - falso, "precisao_preco": _r(certo, len(util)), "falso_utilizavel_fracao": _r(falso, len(util)),
            "cobertura": _r(cobertos, len(gab))}


def avaliar(itens: list[dict]) -> dict:
    prev = [ps.extrair(ps.de_api(i)) for i in itens]
    pares = [(i["rotulo"], p) for i, p in zip(itens, prev)]
    alea = [(i["rotulo"], p) for i, p in zip(itens, prev) if i.get("estrato") == "aleatorio"]
    com_cap = [(g, e) for g, e in pares if g.get("capacidade_mbps") and e["capacidade_mbps"] is not None]
    erros = []
    for i, (g, e) in zip(itens, pares):
        if e["utilizavel"] != g["utilizavel"] or (e["utilizavel"] and not _bate(e["preco_mbps_mes"], g["preco_mbps_mes"])):
            erros.append({"id": i.get("idItemCompra"), "estrato": i.get("estrato"), "gabarito": {k: g.get(k) for k in ("utilizavel", "motivo_nao_utilizavel", "papel_quantidade",
                          "capacidade_mbps", "meses", "preco_mbps_mes")}, "extrator": {k: e.get(k) for k in ("utilizavel", "descartado_por", "regra", "capacidade_mbps", "meses",
                          "preco_mbps_mes")}, "q": i.get("quantidade"), "p": i.get("precoUnitario"), "unidade": i.get("nomeUnidadeMedida")})
    return {"n": len(itens), "n_aleatorio": len(alea), "geral": _medidas(pares), "aleatorio": _medidas(alea),
            "capacidade_certa": _r(sum(1 for g, e in com_cap if _bate(e["capacidade_mbps"], g["capacidade_mbps"])), len(com_cap)), "capacidade_n": len(com_cap),
            "classe_concorda": _r(sum(1 for g, e in pares if g.get("servico") == e["classe"]), len(pares)),
            "descartes": dict(Counter(e["descartado_por"] for _g, e in pares if e["descartado_por"]).most_common()), "erros": erros}


def imprimir(r: dict) -> None:
    pc = lambda v: "n/d" if v is None else f"{v * 100:.1f}%"      # noqa: E731
    print(f"registros: {r['n']} (estrato aleatório: {r['n_aleatorio']})")
    for nome in ("geral", "aleatorio"):
        x = r[nome]
        print(f"[{nome}] utilizáveis pelo extrator {x['utilizaveis_extrator']} (gabarito {x['utilizaveis_gabarito']}); preço certo {pc(x['precisao_preco'])} ({x['preco_certo']}), "
              f"falso utilizável {pc(x['falso_utilizavel_fracao'])} ({x['falso_utilizavel']}), preço errado {x['preco_errado_utilizavel']}; cobertura {pc(x['cobertura'])}")
    print(f"capacidade certa: {pc(r['capacidade_certa'])} de {r['capacidade_n']}; classe concorda: {pc(r['classe_concorda'])}")
    print(f"descartes: {r['descartes']}")
    print(f"\ndivergências: {len(r['erros'])}")
    for e in r["erros"]:
        print(f"  [{e['id']} {e['estrato']}] q={e['q']} p={e['p']} un={e['unidade']}\n     gabarito {e['gabarito']}\n     extrator {e['extrator']}")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("arquivo")
    p.add_argument("--json", action="store_true", help="saída em JSON")
    a = p.parse_args(argv)
    r = avaliar(json.loads(Path(a.arquivo).read_text(encoding="utf-8")))
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=2))
    else:
        imprimir(r)
    return 0


if __name__ == "__main__":
    sys.exit(main())
