#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Avalia `core.contratos_classes.classificar` sobre o gabarito de editais do PNCP (`tests/fixtures/classificacao_editais/`), amostra estratificada.

A amostra não é aleatória simples: o estrato `previsto_telecom` é o censo do que a regra da versão 1 marcava como telecom, `vizinho` sorteia objetos com termo
vizinho de telecom e `aleatorio` sorteia o resto. Por isso as medidas brutas (precisão e revocação de "é telecom" e de "é conectividade", acerto da classe
principal entre os telecom do gabarito, falsos positivos e negativos por estrato) valem para a amostra, não para a população de editais. A estimativa para a
população pondera cada estrato pelo seu tamanho (`POPULACAO`): cada objeto do estrato h pesa N_h / n_h, e precisão e taxa de falso negativo são razões de
somas ponderadas (o cálculo sai em `ponderada.conta`). Uso: `python scripts/avaliar_classes_editais.py ARQUIVO.json [--json]`.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import contratos_classes as cc  # noqa: E402

#: tamanho de cada estrato no universo de 2.751 editais de onde a amostra saiu (ver o README do gabarito)
POPULACAO = {"previsto_telecom": 111, "vizinho": 235, "aleatorio": 2405}


def _razao(a: float, b: float) -> float | None:
    return round(a / b, 3) if b else None


def _binario(pares, f) -> dict:
    vp = sum(1 for g, p in pares if f(g) and f(p))
    fp = sum(1 for g, p in pares if not f(g) and f(p))
    fn = sum(1 for g, p in pares if f(g) and not f(p))
    return {"precisao": _razao(vp, vp + fp), "revocacao": _razao(vp, vp + fn), "vp": vp, "fp": fp, "fn": fn}


def _ponderada(itens: list[dict], prev: list[dict], f_gab, f_prev) -> dict:
    """Precisão e taxa de falso negativo estimadas para a população: soma de N_h/n_h sobre os objetos de cada célula."""
    n = Counter(i["estrato"] for i in itens)
    peso = {h: POPULACAO[h] / n[h] for h in n}
    vp = fp = fn = 0.0
    celulas = {}
    for h in sorted(n, key=list(POPULACAO).index):
        c = Counter()
        for i, p in zip(itens, prev):
            if i["estrato"] != h:
                continue
            g, q = f_gab(i), f_prev(p)
            c["vp" if g and q else "fp" if q else "fn" if g else "vn"] += 1
        vp, fp, fn = vp + c["vp"] * peso[h], fp + c["fp"] * peso[h], fn + c["fn"] * peso[h]
        celulas[h] = {"populacao": POPULACAO[h], "n": n[h], "peso": round(peso[h], 3), "vp": c["vp"], "fp": c["fp"], "fn": c["fn"]}
    termo = lambda k: " + ".join(f"{x[k]}×{x['peso']}" for x in celulas.values())      # noqa: E731
    return {"precisao": _razao(vp, vp + fp), "taxa_falso_negativo": _razao(fn, vp + fn), "vp": round(vp, 1), "fp": round(fp, 1), "fn": round(fn, 1),
            "por_estrato": celulas,
            "conta": f"VP = {termo('vp')} = {vp:.1f}; FP = {termo('fp')} = {fp:.1f}; FN = {termo('fn')} = {fn:.1f}; "
                     f"precisão = VP/(VP+FP); taxa de falso negativo = FN/(VP+FN)"}


def avaliar(itens: list[dict]) -> dict:
    prev = [cc.classificar(i["objeto"]) for i in itens]
    pares = [(i["classe"], p["classe"]) for i, p in zip(itens, prev)]
    conect = lambda cl: cl in cc.grupo_conectividade()      # noqa: E731
    gab_tel = [(i, p) for i, p in zip(itens, prev) if cc.eh_telecom(i["classe"])]
    estratos = {}
    for h in POPULACAO:
        sub = [(i, p) for i, p in zip(itens, prev) if i["estrato"] == h]
        if sub:
            estratos[h] = {"n": len(sub), "gabarito_telecom": sum(cc.eh_telecom(i["classe"]) for i, _ in sub),
                           "falsos_positivos": sum(1 for i, p in sub if not cc.eh_telecom(i["classe"]) and cc.eh_telecom(p["classe"])),
                           "falsos_negativos": sum(1 for i, p in sub if cc.eh_telecom(i["classe"]) and not cc.eh_telecom(p["classe"]))}
    erros = [{"id": i["id"], "estrato": i["estrato"], "gabarito": i["classe"], "previsto": p["classe"], "classes": p["classes"], "objeto": i["objeto"][:200]}
             for i, p in zip(itens, prev) if i["classe"] != p["classe"]]
    return {"n": len(itens), "estratos": estratos,
            "telecom": _binario(pares, cc.eh_telecom), "conectividade": _binario(pares, conect),
            "acuracia_classe_telecom": _razao(sum(1 for i, p in gab_tel if i["classe"] == p["classe"]), len(gab_tel)), "n_telecom": len(gab_tel),
            "ponderada": {"telecom": _ponderada(itens, prev, lambda i: cc.eh_telecom(i["classe"]), lambda p: cc.eh_telecom(p["classe"])),
                          "conectividade": _ponderada(itens, prev, lambda i: conect(i["classe"]), lambda p: conect(p["classe"]))},
            "confusao": dict(Counter(f"{g} -> {p}" for g, p in pares if g != p).most_common()), "erros": erros}


def imprimir(r: dict) -> None:
    pc = lambda v: "n/d" if v is None else f"{v * 100:.1f}%"      # noqa: E731
    print(f"objetos: {r['n']} (amostra estratificada; as medidas brutas não são a taxa na população)")
    for h, x in r["estratos"].items():
        print(f"  {h:18s} n {x['n']:4d}  telecom no gabarito {x['gabarito_telecom']:3d}  falsos positivos {x['falsos_positivos']:3d}  falsos negativos {x['falsos_negativos']:3d}")
    for k, nome in (("telecom", "é telecom"), ("conectividade", "é conectividade")):
        x = r[k]
        print(f"{nome}: precisão {pc(x['precisao'])}, revocação {pc(x['revocacao'])} (vp {x['vp']}, fp {x['fp']}, fn {x['fn']})")
    print(f"acerto da classe principal entre os {r['n_telecom']} telecom do gabarito: {pc(r['acuracia_classe_telecom'])}")
    print("\nestimativa ponderada pela população dos estratos " + ", ".join(f"{h} {n}" for h, n in POPULACAO.items()) + ":")
    for k, nome in (("telecom", "é telecom"), ("conectividade", "é conectividade")):
        x = r["ponderada"][k]
        print(f"  {nome}: precisão {pc(x['precisao'])}, taxa de falso negativo {pc(x['taxa_falso_negativo'])}\n    {x['conta']}")
    print("\nmatriz de confusão (gabarito -> previsto: n), só divergências:")
    for k, n in r["confusao"].items():
        print(f"  {k}: {n}")
    print(f"\ndivergências: {len(r['erros'])}")
    for e in r["erros"]:
        print(f"  [{e['id']}] ({e['estrato']}) {e['gabarito']} -> {e['previsto']} {e['classes'][1:]} | {e['objeto']}")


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
