# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Classificação por regras do objeto de uma contratação pública (`siasg_contratos`): classe principal, demais classes e marcadores.

Função pura, sem rede e sem modelo de linguagem. Regras, exclusões, precedência e grupo "conectividade" ficam em `config/contratos_classes.yaml`
(carregado uma vez). O texto é normalizado (minúsculas, sem acento) e o objeto pode vir truncado em `siasg.OBJETO_MAX` caracteres terminando em "…".
O resultado é inferido: erra, e objeto genérico ou truncado cai em classe menos específica.
"""
from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

CONFIG = Path(__file__).resolve().parent.parent / "config" / "contratos_classes.yaml"
FORA = "fora_telecom"
NAO_CLASSIFICADA = "nao_classificada"
INTERNET = ("internet_dedicada", "banda_larga", "internet_nao_especificada")


def normalizar(texto: Optional[str]) -> str:
    """Minúsculas, sem acento, espaços colapsados e sem o "…" de truncamento."""
    t = unicodedata.normalize("NFKD", texto or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower().replace("…", " ").replace("–", "-").replace("—", "-")
    return " ".join(t.split())


def normalizar_caractere(c: str) -> str:
    """O que `normalizar` faz com um caractere, sem colapsar espaços (para quem precisa da posição no original, como `core.precos_servicos`)."""
    t = "".join(x for x in unicodedata.normalize("NFKD", c) if not unicodedata.combining(x)).lower()
    return t.replace("…", " ").replace("–", "-").replace("—", "-")


def _rx(padroes) -> list[re.Pattern]:
    return [re.compile(p) for p in padroes]


@lru_cache(maxsize=1)
def config() -> dict:
    """Parâmetros e regras compilados, carregados uma vez."""
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}
    est = []
    for e in cfg["estagios"]:
        if e.get("interno"):
            est.append(e)
        else:
            est.append({**e, "rx": _rx(e["padroes"])})
    i = cfg["internet"]
    cfg["_estagios"] = est
    cfg["_exclusoes"] = _rx([x["padrao"] for x in cfg["exclusoes"]])
    cfg["_reserva"] = _rx(cfg["reserva_outros_telecom"])
    cfg["_marcadores"] = {k: _rx(v) for k, v in cfg["marcadores"].items()}
    cfg["_int"] = {"contexto": _rx(i["contexto"]), "dedicada_propria": _rx(i["dedicada_propria"]), "dedicada_contextual": _rx(i["dedicada_contextual"]),
                   "perto_de": re.compile(r"\b(" + "|".join(i["dedicada_perto_de"]) + r")\b"), "banda_larga": _rx(i["banda_larga"]), "separador": re.compile(i["separador"]),
                   "janela": int(i["janela_contradicao"]), "negacao": re.compile(i["negacao"])}
    cfg["_conectividade"] = frozenset(cfg["conectividade"])
    return cfg


def _brancos(m: re.Match) -> str:
    """Troca por espaços o trecho casado (ou só o grupo `x`, se a regra o nomeia), preservando as posições."""
    if "x" in m.re.groupindex:
        a, z = m.span("x")
        return m.group(0)[:a - m.start()] + " " * (z - a) + m.group(0)[z - m.start():]
    return " " * (m.end() - m.start())


def _achados(rxs: list[re.Pattern], texto: str) -> list[re.Match]:
    return sorted((m for rx in rxs for m in rx.finditer(texto)), key=lambda m: m.start())


def _internet(cfg: dict, texto: str, marcadores: list[str]) -> dict[str, int]:
    """Classes de acesso à Internet com a posição da primeira pista. Dedicado junto de banda larga, no mesmo serviço, é contradição: sem tipo."""
    c = cfg["_int"]
    ctx = _achados(c["contexto"], texto)
    bl = _achados(c["banda_larga"], texto)
    ded = _achados(c["dedicada_propria"], texto)
    if ctx or bl or ded:
        for m in _achados(c["dedicada_contextual"], texto):
            if c["perto_de"].search(texto[max(0, m.start() - 40):m.end() + 40]):
                ded.append(m)
        if "bgp_as" in marcadores and ctx:
            ded.append(ctx[0])
    ded = sorted((m for m in ded if not c["negacao"].search(texto[max(0, m.start() - 6):m.start()])), key=lambda m: m.start())
    if not (ctx or bl or ded):
        return {}
    if ded and bl:
        for b in bl:
            d = min(ded, key=lambda x: abs(x.start() - b.start()))
            a, z = sorted((d, b), key=lambda x: x.start())
            gap = texto[a.end():z.end()]
            if a.end() <= z.start() and len(gap) - (z.end() - z.start()) <= c["janela"] and not c["separador"].search(gap):
                return {"internet_nao_especificada": min(d.start(), b.start())}
    out: dict[str, int] = {}
    if ded:
        out["internet_dedicada"] = ded[0].start()
    if bl:
        out["banda_larga"] = bl[0].start()
    if not out:
        out["internet_nao_especificada"] = ctx[0].start()
    return out


def classificar(objeto: Optional[str]) -> dict:
    """{'classe', 'classes' (principal primeiro), 'marcadores' (ordenados)} para o texto do objeto. Sem texto: `nao_classificada`."""
    cfg = config()
    t = normalizar(objeto)
    if not t:
        return {"classe": NAO_CLASSIFICADA, "classes": [NAO_CLASSIFICADA], "marcadores": []}
    for rx in cfg["_exclusoes"]:
        t = rx.sub(_brancos, t)
    marcadores = {k for k, rxs in cfg["_marcadores"].items() if any(rx.search(t) for rx in rxs)}
    achou: dict[str, int] = {}
    absorvidas: set[str] = set()
    for e in cfg["_estagios"]:
        if e.get("interno") == "internet":
            for k, v in _internet(cfg, t, sorted(marcadores)).items():
                achou.setdefault(k, v)
            continue
        for rx in e["rx"]:
            for m in list(rx.finditer(t)):
                achou[e["classe"]] = min(achou.get(e["classe"], m.start()), m.start())
                marcadores.update(e.get("marcadores") or [])
                absorvidas.update(e.get("absorve") or [])
        if e.get("consome"):
            for rx in e["rx"]:
                t = rx.sub(_brancos, t)
    for k in absorvidas:
        achou.pop(k, None)
    if not achou:
        m = _achados(cfg["_reserva"], t)
        if m:
            achou["outros_telecom"] = m[0].start()
    if any(k in cfg["_conectividade"] for k in achou):
        for k in cfg["suprimida_por_conectividade"]:
            achou.pop(k, None)
    if not achou:
        return {"classe": FORA, "classes": [FORA], "marcadores": sorted(marcadores)}
    ultimas = set(cfg["principal_por_ultimo"])
    classes = sorted(achou, key=lambda k: (k in ultimas, achou[k], k))
    return {"classe": classes[0], "classes": classes, "marcadores": sorted(marcadores)}


def rotulo(classe: str) -> str:
    return config()["rotulos"]["classes"].get(classe, classe)


def rotulo_marcador(marcador: str) -> str:
    return config()["rotulos"]["marcadores"].get(marcador, marcador)


def rotulos_classes() -> dict[str, str]:
    return dict(config()["rotulos"]["classes"])


def rotulos_marcadores() -> dict[str, str]:
    return dict(config()["rotulos"]["marcadores"])


def grupo_conectividade() -> list[str]:
    return list(config()["conectividade"])


def metodo_versao() -> int:
    return int(config()["metodo_versao"])


def eh_telecom(classe: Optional[str]) -> bool:
    """Classe principal de telecomunicações (nem `fora_telecom` nem `nao_classificada`)."""
    return bool(classe) and classe not in (FORA, NAO_CLASSIFICADA)


def eh_conectividade(classes) -> bool:
    """Alguma das classes está no grupo conectividade. Aceita a lista de classes, uma classe ou o dicionário de `classificar`."""
    if isinstance(classes, dict):
        classes = classes.get("classes") or []
    elif isinstance(classes, str):
        classes = [classes]
    g = config()["_conectividade"]
    return any(c in g for c in classes or [])


#: universos medidos em `avaliacao` do config: contratos de fornecedores de telecom (Compras.gov.br) e editais de todo tipo (PNCP)
UNIVERSOS = ("contratos", "editais")


def avaliacao(universo: str = "contratos") -> Optional[dict]:
    """Medição do método no universo pedido (o gabarito e a metade de teste de cada um diferem; ver `config/contratos_classes.yaml`)."""
    if universo not in UNIVERSOS:
        raise ValueError(f"universo desconhecido: {universo}")
    return (config().get("avaliacao") or {}).get(universo)


def metadados(universo: str = "contratos") -> dict:
    """Bloco `classificacao` dos arquivos publicados, com a medição do universo do produto (`contratos` ou `editais`)."""
    cfg = config()
    return {"natureza": "inferido", "metodo": "regras sobre o objeto da contratação", "metodo_versao": metodo_versao(), "classes": rotulos_classes(), "marcadores": rotulos_marcadores(),
            "conectividade": grupo_conectividade(), "universo": universo, "avaliacao": avaliacao(universo), "limites": " ".join(str(cfg["limites"]).split())}
