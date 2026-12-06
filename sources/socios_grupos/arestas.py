# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Arestas de gestão e de titular (empresário individual) do agrupamento (`sources.socios_grupos.enrich`; plano-melhoria-vinculos.md, F2).

Funções puras sobre `quadro[raiz][chave] = {códigos de qualificação}`, onde a chave é a de `enrich._socio_chave` (`pf:NOME|***XXXXXX**` ou `cnpj:RAIZ`).
Nenhuma aresta leva nome de pessoa, CPF ou razão social: só contagens, códigos de qualificação e o tipo da evidência (`core.vinculos.aresta` confere).
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from core.vinculos import aresta
from sources.socios_grupos.qualificacoes import liga_por_gestao, participa_ou_administra

#: CPF no fim da razão social do empresário individual: 11 dígitos (com ou sem pontuação) ou já mascarado (`***XXXXXX**`)
_CPF_NO_FIM = re.compile(r"(?:(?<!\d)(\d{3})[.\s]?(\d{3})[.\s]?(\d{3})[-\s]?(\d{2})|\*{3}(\d{6})\*{2})\s*$")


def _par(a: str, b: str) -> tuple[str, str]:
    return (a, b) if a < b else (b, a)


def digitos6_da_chave(chave: str) -> str | None:
    """Os 6 dígitos visíveis do CPF de uma chave `pf:NOME|***XXXXXX**` (None se não há exatamente 6)."""
    d = re.sub(r"\D", "", chave.split("|", 1)[1]) if "|" in chave else ""
    return d if len(d) == 6 else None


def nome_da_chave(chave: str) -> str:
    return chave[3:].split("|", 1)[0]


def cpf_da_razao(razao: str, normalizar) -> tuple[str | None, str]:
    """(6 dígitos centrais do CPF no fim da razão social, nome normalizado sem dígitos). Sem CPF: (None, nome normalizado sem dígitos)."""
    texto = razao or ""
    m = _CPF_NO_FIM.search(texto)
    cpf6 = None
    if m:
        cpf6 = m.group(5) or "".join(m.groups()[:4])[3:9]
        texto = texto[:m.start()]
    nome = normalizar(re.sub(r"[\d*]+", " ", texto))
    return cpf6, re.sub(r"[^A-Z ]", " ", nome).strip()


def _partes(nome: str) -> list[str]:
    return [t for t in re.sub(r"[^A-Z ]", " ", nome).split() if t]


def nomes_compativeis(a: str, b: str, similaridade_min: float) -> bool:
    """Similaridade >= o mínimo, ou iniciais compatíveis (a razão do MEI abrevia: "A R SILVA" x "ANA RITA SILVA"): mesmo número de partes, a última
    igual e cada parte igual ou inicial da outra."""
    if not a or not b:
        return False
    if SequenceMatcher(None, a, b).ratio() >= similaridade_min:
        return True
    pa, pb = _partes(a), _partes(b)
    if len(pa) != len(pb) or len(pa) < 2 or pa[-1] != pb[-1] or len(pa[-1]) < 2:
        return False
    return all(x == y or (len(x) == 1 and y.startswith(x)) or (len(y) == 1 and x.startswith(y)) for x, y in zip(pa, pb))


def arestas_gestao(quadro: dict[str, dict[str, set[str]]], grau_max: int, fonte: str, data: str | None,
                   extintas: frozenset[str] | set[str] = frozenset()) -> tuple[list[dict], int]:
    """Arestas `gestao` (grau forte): a mesma pessoa com cargo de administração (classe `administracao`) numa empresa e qualquer qualificação de participação
    ou administração na outra, inclusive no quadro de S.A. Representação (procurador, inventariante, liquidante...) não conta. Chave de pessoa presente em mais
    de `grau_max` raízes (com participação ou administração) não liga (devolve a contagem de chaves cortadas).
    O quadro de uma raiz em `extintas` (baixada ou nula) não entra: a Receita não registra a saída de quem administrava, e o quadro congelado na baixa
    ligaria a empresa para onde a pessoa foi depois (caso Eletronet x Vero, via America Net incorporada)."""
    por_chave: dict[str, dict[str, set[str]]] = {}
    for raiz, chaves in quadro.items():
        if raiz in extintas:
            continue
        for chave, codigos in chaves.items():
            if chave.startswith("pf:"):
                rel = {c for c in codigos if participa_ou_administra(c)}
                if rel:
                    por_chave.setdefault(chave, {})[raiz] = rel
    pares: dict[tuple[str, str], dict] = {}
    cortadas = 0
    for chave, por_raiz in por_chave.items():
        if len(por_raiz) < 2:
            continue
        adm = {r for r, cods in por_raiz.items() if any(liga_por_gestao(c) for c in cods)}
        if not adm:
            continue
        if len(por_raiz) > grau_max:
            cortadas += 1
            continue
        vistos = set()
        for a in adm:
            for b in por_raiz:
                if a == b or _par(a, b) in vistos:
                    continue
                vistos.add(_par(a, b))
                p = pares.setdefault(_par(a, b), {"pessoas": 0, "codigos": set()})
                p["pessoas"] += 1
                p["codigos"] |= por_raiz[a] | por_raiz[b]
    saida = [aresta(a, b, "gestao", "forte", [{"tipo": "administrador_em_comum", "fonte": fonte, "data": data, "frequencia": p["pessoas"]}],
                    pessoas_em_comum=p["pessoas"], qualificacoes=sorted(p["codigos"]))
             for (a, b), p in sorted(pares.items())]
    return saida, cortadas


def arestas_titular(meis: dict[str, list[tuple[str, str]]], quadro: dict[str, dict[str, set[str]]], normalizar, *, grau_max: int, max_raizes_nome: int,
                    similaridade_min: float, fonte_quadro: str, data_quadro: str | None) -> tuple[list[dict], int]:
    """Arestas `titular` do empresário individual (natureza 2135). `meis`: {raiz: [(fonte da razão social, razão social)]}.
    Com CPF na razão social: os 6 dígitos centrais iguais aos visíveis de um sócio PF (participação ou administração) de outra empresa e o nome compatível
    (similaridade >= o mínimo) dão grau forte. Sem CPF: nome normalizado idêntico ao de um sócio PF dá grau provável, se o nome é pouco frequente."""
    por6: dict[str, list[tuple[str, str]]] = {}
    por_nome: dict[str, set[str]] = {}
    for raiz, chaves in quadro.items():
        for chave, codigos in chaves.items():
            if not chave.startswith("pf:") or not any(participa_ou_administra(c) for c in codigos):
                continue
            nome = nome_da_chave(chave)
            por_nome.setdefault(nome, set()).add(raiz)
            d6 = digitos6_da_chave(chave)
            if d6:
                por6.setdefault(d6, []).append((raiz, nome))
    achados: dict[tuple[str, str], dict] = {}
    cortadas = 0
    for mei, razoes in sorted(meis.items()):
        for fonte, razao in razoes:
            cpf6, nome = cpf_da_razao(razao, normalizar)
            if not nome:
                continue
            if cpf6:
                alvos = {r for r, n in por6.get(cpf6, []) if r != mei and nomes_compativeis(nome, n, similaridade_min)}
                grau, tipo = "forte", "titular_mei_cpf"
            else:
                grau, tipo = "provavel", "titular_mei_nome"
                alvos = por_nome.get(nome, set()) - {mei} if len(_partes(nome)) >= 2 else set()
                if len(por_nome.get(nome, set())) > max_raizes_nome:
                    alvos = set()
            if len(alvos) > grau_max:
                cortadas += 1
                continue
            for r in sorted(alvos):
                atual = achados.get(_par(mei, r))
                if atual and atual["grau"] == "forte" and grau == "provavel":
                    continue
                achados[_par(mei, r)] = {"grau": grau, "tipo": tipo, "fonte": fonte}
    saida = [aresta(a, b, "titular", x["grau"], [{"tipo": x["tipo"], "fonte": x["fonte"]}, {"tipo": "socio_pf_do_quadro", "fonte": fonte_quadro, "data": data_quadro}])
             for (a, b), x in sorted(achados.items())]
    return saida, cortadas
