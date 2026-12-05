#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Avalia `core.contratos_classes.classificar` sobre um gabarito rotulado (JSON: lista de {id, estrato, objeto, classe, classes, marcadores}).

Imprime a acurácia da classe principal (geral e no estrato aleatório), a acurácia em quatro níveis agregados, precisão e revocação de "é telecom" e de "é conectividade",
precisão e revocação por classe e por marcador e a matriz de confusão compacta. `--json` imprime o mesmo em JSON.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import contratos_classes as cc  # noqa: E402

VOZ = ("telefonia_fixa", "telefonia_movel")
OUTROS = ("nuvem_datacenter", "seguranca_ddos", "tv", "outros_telecom")


def nivel(classe: str) -> str:
    if classe in cc.grupo_conectividade():
        return "conectividade"
    if classe in VOZ:
        return "voz"
    if classe in OUTROS:
        return "outros_telecom"
    return "fora_telecom"


def _pr(tp: int, fp: int, fn: int) -> dict:
    return {"precisao": round(tp / (tp + fp), 3) if tp + fp else None, "revocacao": round(tp / (tp + fn), 3) if tp + fn else None, "vp": tp, "fp": fp, "fn": fn}


def _binario(pares, pred) -> dict:
    tp = sum(1 for g, p in pares if pred(g) and pred(p))
    fp = sum(1 for g, p in pares if not pred(g) and pred(p))
    fn = sum(1 for g, p in pares if pred(g) and not pred(p))
    return _pr(tp, fp, fn)


def avaliar(itens: list[dict]) -> dict:
    prev = [cc.classificar(i["objeto"]) for i in itens]
    pares = [(i["classe"], p["classe"]) for i, p in zip(itens, prev)]
    alea = [(i["classe"], p["classe"]) for i, p in zip(itens, prev) if i.get("estrato") == "aleatorio"]
    acc = lambda ps, f=lambda x: x: round(sum(1 for g, p in ps if f(g) == f(p)) / len(ps), 3) if ps else None      # noqa: E731
    classes = sorted({g for g, _ in pares} | {p for _, p in pares})
    por_classe = {c: _pr(sum(1 for g, p in pares if g == c and p == c), sum(1 for g, p in pares if g != c and p == c), sum(1 for g, p in pares if g == c and p != c)) for c in classes}
    marc = {}
    for m in sorted({x for i in itens for x in i.get("marcadores") or []} | {x for p in prev for x in p["marcadores"]}):
        g = [m in (i.get("marcadores") or []) for i in itens]
        p = [m in x["marcadores"] for x in prev]
        marc[m] = _pr(sum(a and b for a, b in zip(g, p)), sum((not a) and b for a, b in zip(g, p)), sum(a and (not b) for a, b in zip(g, p)))
    erros = [{"id": i["id"], "gabarito": i["classe"], "previsto": p["classe"], "classes": p["classes"], "objeto": i["objeto"][:200]} for i, p in zip(itens, prev) if i["classe"] != p["classe"]]
    return {"n": len(itens), "n_aleatorio": len(alea), "acuracia": acc(pares), "acuracia_aleatorio": acc(alea), "acuracia_4_niveis": acc(pares, nivel), "acuracia_4_niveis_aleatorio": acc(alea, nivel),
            "telecom": _binario(pares, cc.eh_telecom), "conectividade": _binario(pares, lambda c: c in cc.grupo_conectividade()),
            "por_classe": por_classe, "marcadores": marc, "confusao": dict(Counter(f"{g} -> {p}" for g, p in pares if g != p).most_common()), "erros": erros}


def imprimir(r: dict) -> None:
    pc = lambda v: "n/d" if v is None else f"{v * 100:.1f}%"      # noqa: E731
    print(f"objetos: {r['n']} (estrato aleatório: {r['n_aleatorio']})")
    print(f"acurácia da classe principal: {pc(r['acuracia'])} (só aleatório: {pc(r['acuracia_aleatorio'])})")
    print(f"acurácia em 4 níveis: {pc(r['acuracia_4_niveis'])} (só aleatório: {pc(r['acuracia_4_niveis_aleatorio'])})")
    for k, nome in (("telecom", "é telecom"), ("conectividade", "é conectividade")):
        x = r[k]
        print(f"{nome}: precisão {pc(x['precisao'])}, revocação {pc(x['revocacao'])} (vp {x['vp']}, fp {x['fp']}, fn {x['fn']})")
    print("\npor classe (precisão, revocação, vp/fp/fn):")
    for c, x in r["por_classe"].items():
        print(f"  {c:28s} {pc(x['precisao']):>7s} {pc(x['revocacao']):>7s}  {x['vp']}/{x['fp']}/{x['fn']}")
    print("\nmarcadores:")
    for c, x in r["marcadores"].items():
        print(f"  {c:28s} {pc(x['precisao']):>7s} {pc(x['revocacao']):>7s}  {x['vp']}/{x['fp']}/{x['fn']}")
    print("\nmatriz de confusão (gabarito -> previsto: n), só divergências:")
    for k, n in r["confusao"].items():
        print(f"  {k}: {n}")
    print(f"\ndivergências: {len(r['erros'])}")
    for e in r["erros"]:
        print(f"  [{e['id']}] {e['gabarito']} -> {e['previsto']} {e['classes'][1:]} | {e['objeto']}")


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
