# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contrato do vínculo entre empresas e o combinador que monta o grupo econômico (plano-melhoria-vinculos.md, decisões M1 a M6).

Uma **aresta** liga duas raízes de CNPJ (8 dígitos) e diz o tipo da ligação, o grau de certeza e as evidências, nunca o valor que a
sustenta: nada de nome de pessoa física, CPF, e-mail, telefone ou endereço. Cada família de sinal é um **produtor** que grava as suas
arestas em `normalized/{date}/summary/vinculos_<produtor>.json.gz` (`gravar_produtor`); o agrupamento (`sources.socios_grupos.enrich`)
lê todos (`ler_produtores`), junta às arestas que calcula do quadro de sócios e chama `combinar`.

Graus (M2): `forte` e `provavel` entram no grupo, sempre rotulados; `indicio` fica fora, só na fila de revisão.

Combinação:
  1. As arestas fortes unem componentes sem restrição.
  2. As prováveis, em ordem determinística (grau, tipo, raízes), unem componentes, salvo se os dois já têm cada um ao menos
     `limite_fusao_provavel` raízes: aí a fusão fica bloqueada e registrada (`fusoes_bloqueadas`).
  3. O grau de cada membro é `forte` se ele está ligado à âncora do grupo só por arestas fortes; senão, `provavel`. A âncora é o maior
     núcleo forte do grupo (empate: o que contém a menor raiz). Isso é o "elo mais fraco do melhor caminho" com dois níveis.
  4. `grupo_id` = `grp_` + menor raiz do componente (estável entre snapshots para o mesmo conjunto); componente de uma raiz não é grupo.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable

import yaml

from core.common import normalized_path, now_iso, read_json_gz, write_json_gz

CAMINHO_CONFIG = Path(__file__).resolve().parent.parent / "config" / "vinculos.yaml"

#: Tipos de ligação, na ordem em que aparecem na tela (a ordem não é de força: a força é o grau).
TIPOS = ("societaria", "gestao", "titular", "curada", "contato", "dominio", "site")
#: Graus, do mais forte ao mais fraco. `fato` (mesmo CNPJ ou mesma raiz) não é grau de aresta entre raízes diferentes.
GRAUS = ("forte", "provavel", "indicio")
GRAUS_NO_GRUPO = ("forte", "provavel")
#: Rótulos em texto (interface, API e MCP usam os mesmos).
ROTULO_TIPO = {
    "societaria": "participação societária",
    "gestao": "mesma administração",
    "titular": "mesmo titular (empresário individual)",
    "curada": "vínculo conferido em fonte pública (tabela curada)",
    "contato": "contato em comum",
    "dominio": "mesmo domínio",
    "site": "site de uma empresa publica o CNPJ da outra",
}
ROTULO_GRAU = {"forte": "forte", "provavel": "provável", "indicio": "indício"}

_RAIZ = re.compile(r"^\d{8}$")
_PREFIXO_ARQ = "vinculos_"
#: Chaves que uma evidência pode ter. Nada de valor de contato nem nome: a varredura de privacidade confere.
_CHAVES_EVIDENCIA = {"tipo", "fonte", "data", "frequencia"}


def carregar_config(caminho: Path | None = None) -> dict:
    with open(caminho or CAMINHO_CONFIG, encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def aresta(a: str, b: str, tipo: str, grau: str, evidencias: Iterable[dict], **detalhe) -> dict:
    """Uma aresta validada, com as raízes em ordem (`a` < `b`). `detalhe` leva só contagens e códigos (ex.: `socios_em_comum`,
    `qualificacoes`), nunca nome nem contato."""
    if not (_RAIZ.match(a or "") and _RAIZ.match(b or "")) or a == b:
        raise ValueError(f"aresta com raízes inválidas: {a!r}, {b!r}")
    if tipo not in TIPOS:
        raise ValueError(f"tipo de ligação desconhecido: {tipo!r}")
    if grau not in GRAUS:
        raise ValueError(f"grau desconhecido: {grau!r}")
    evs = []
    for e in evidencias:
        extra = set(e) - _CHAVES_EVIDENCIA
        if extra or not e.get("tipo") or not e.get("fonte"):
            raise ValueError(f"evidência inválida (só {sorted(_CHAVES_EVIDENCIA)}; tipo e fonte obrigatórios): {e!r}")
        evs.append({k: e[k] for k in ("tipo", "fonte", "data", "frequencia") if e.get(k) is not None})
    if not evs:
        raise ValueError("aresta sem evidência")
    a, b = sorted((a, b))
    return {"a": a, "b": b, "tipo": tipo, "grau": grau, "evidencias": evs, **({"detalhe": detalhe} if detalhe else {})}


def validar(arestas: Iterable[dict]) -> list[dict]:
    """Revalida arestas lidas de arquivo (falha alto na primeira inválida)."""
    return [aresta(x["a"], x["b"], x["tipo"], x["grau"], x.get("evidencias") or [], **(x.get("detalhe") or {})) for x in arestas]


def gravar_produtor(base: Path, date_str: str, produtor: str, arestas: list[dict], *, fontes: dict[str, str], metricas: dict | None = None) -> Path:
    """Grava `summary/vinculos_<produtor>.json.gz`. `fontes`: {fonte: data ou referência do dado usado}."""
    if not re.match(r"^[a-z][a-z0-9_]*$", produtor):
        raise ValueError(f"nome de produtor inválido: {produtor!r}")
    doc = {"snapshot_date": date_str, "generated_at": now_iso(), "produtor": produtor, "versao_contrato": 1, "fontes": fontes,
           "metricas": metricas or {}, "arestas": sorted(validar(arestas), key=lambda x: (x["a"], x["b"], x["tipo"]))}
    dst = normalized_path(base, date_str, "summary", f"{_PREFIXO_ARQ}{produtor}.json.gz")
    write_json_gz(dst, doc)
    return dst


def ler_produtores(base: Path, date_str: str, log=None) -> tuple[list[dict], dict[str, dict]]:
    """(todas as arestas dos produtores da data, {produtor: cabeçalho sem as arestas}). Produtor ausente não é erro (fonte opcional)."""
    pasta = normalized_path(base, date_str, "summary", "x").parent
    arestas: list[dict] = []
    cabecalhos: dict[str, dict] = {}
    for p in sorted(pasta.glob(f"{_PREFIXO_ARQ}*.json.gz")):
        doc = read_json_gz(p) or {}
        nome = doc.get("produtor") or p.name[len(_PREFIXO_ARQ):-len(".json.gz")]
        lidas = validar(doc.get("arestas") or [])
        arestas.extend(lidas)
        cabecalhos[nome] = {k: v for k, v in doc.items() if k != "arestas"} | {"arestas": len(lidas)}
        if log:
            log.info("vinculos: produtor lido", produtor=nome, arestas=len(lidas))
    return arestas, cabecalhos


class _UF:
    def __init__(self, itens: Iterable[str]):
        self.pai = {i: i for i in itens}
        self.tam = {i: 1 for i in self.pai}

    def achar(self, x: str) -> str:
        while self.pai[x] != x:
            self.pai[x] = self.pai[self.pai[x]]
            x = self.pai[x]
        return x

    def unir(self, a: str, b: str) -> str:
        ra, rb = self.achar(a), self.achar(b)
        if ra == rb:
            return ra
        if ra > rb:
            ra, rb = rb, ra
        self.pai[rb] = ra
        self.tam[ra] += self.tam.pop(rb)
        return ra


def _ordem(x: dict) -> tuple:
    return (GRAUS.index(x["grau"]), TIPOS.index(x["tipo"]), x["a"], x["b"])


def combinar(nos: Iterable[str], arestas: Iterable[dict], *, limite_fusao_provavel: int, fora_do_id: set[str] | None = None) -> dict:
    """Monta os grupos. Devolve:
      `grupo_de` {raiz: grupo_id} (só raízes em grupo de 2 ou mais);
      `grupos` {grupo_id: {"membros": {raiz: {"grau", "tipos"}}, "ancora": [raízes do núcleo forte âncora], "arestas": [arestas internas]}};
      `fusoes_bloqueadas` [arestas prováveis que a guarda impediu]; `indicios` [arestas de grau indício, fora do grupo].
    `tipos` de um membro: os tipos das arestas do grupo que tocam nele com grau igual ou maior que o dele.
    `fora_do_id`: raízes que não dão nome ao grupo (holdings sem outorga): o id vem da menor raiz entre as demais, para não mudar
    quando uma holding de número baixo entra no grupo."""
    arestas = sorted(arestas, key=_ordem)
    todos = set(nos) | {r for x in arestas for r in (x["a"], x["b"])}
    uf = _UF(sorted(todos))
    forte = _UF(sorted(todos))           # só arestas fortes: núcleos
    bloqueadas, indicios, aceitas = [], [], []
    for x in arestas:
        if x["grau"] == "indicio":
            indicios.append(x)
            continue
        if x["grau"] == "forte":
            uf.unir(x["a"], x["b"])
            forte.unir(x["a"], x["b"])
            aceitas.append(x)
    for x in arestas:
        if x["grau"] != "provavel":
            continue
        ra, rb = uf.achar(x["a"]), uf.achar(x["b"])
        if ra != rb and min(uf.tam[ra], uf.tam[rb]) >= limite_fusao_provavel:
            bloqueadas.append(x)
            continue
        uf.unir(ra, rb)
        aceitas.append(x)

    comps: dict[str, list[str]] = {}
    for r in sorted(todos):
        comps.setdefault(uf.achar(r), []).append(r)
    grupo_de: dict[str, str] = {}
    grupos: dict[str, dict] = {}
    por_comp: dict[str, list[dict]] = {}
    for x in aceitas:
        por_comp.setdefault(uf.achar(x["a"]), []).append(x)
    for raiz_uf, membros in comps.items():
        if len(membros) < 2:
            continue
        nomeaveis = [m for m in membros if m not in (fora_do_id or ())]
        gid = f"grp_{min(nomeaveis or membros)}"
        nucleos: dict[str, list[str]] = {}
        for m in membros:
            nucleos.setdefault(forte.achar(m), []).append(m)
        ancora = sorted(max(nucleos.values(), key=lambda ms: (len(ms), -int(min(ms)))))
        conj_ancora = set(ancora)
        internas = por_comp.get(raiz_uf, [])
        info: dict[str, dict] = {}
        for m in membros:
            grau = "forte" if m in conj_ancora else "provavel"
            tipos = sorted({x["tipo"] for x in internas if m in (x["a"], x["b"]) and GRAUS.index(x["grau"]) <= GRAUS.index(grau)},
                           key=TIPOS.index)
            info[m] = {"grau": grau, "tipos": tipos}
            grupo_de[m] = gid
        grupos[gid] = {"membros": info, "ancora": ancora, "arestas": internas}
    return {"grupo_de": grupo_de, "grupos": grupos, "fusoes_bloqueadas": bloqueadas, "indicios": indicios}


def contagem_por_grau(membros: dict[str, dict]) -> dict[str, int]:
    return {g: sum(1 for v in membros.values() if v["grau"] == g) for g in GRAUS_NO_GRUPO}
