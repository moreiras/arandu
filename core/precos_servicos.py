# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Extração por regras do preço por Mbps por mês de um registro de preço homologado (`siasg_precos`): capacidade, papel da quantidade, mensalidade e classe.

Função pura, sem rede e sem modelo de linguagem. Regras e parâmetros em `config/precos_servicos.yaml` (carregado uma vez); códigos do catálogo em `config/siasg_precos.yaml`.
O registro traz quantidade, unidade e preço unitário, mas o que a quantidade conta (meses, Mbps, pontos, o contrato inteiro) muda de órgão para órgão: a regra só decide
quando a unidade, a quantidade, a capacidade e o texto concordam, e descarta o resto com o motivo. Cada etapa do funil (`ETAPAS`) é contada no produto.

Capacidade: a do texto do item (`detalhe`); se o item não traz nenhuma, a do objeto da compra só quando o objeto tem uma única capacidade de download (critério
declarado: objeto com duas velocidades diferentes é de lote com itens diferentes e não diz qual é a deste item). Velocidade de upload perto do número ("500 Mbps de download e
50 Mbps de upload", "500/50 Mbps") não conta; duas capacidades de download diferentes no texto do item: descartado (`varias_capacidades`), com as capacidades guardadas.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Optional

import yaml

from core import contratos_classes, siasg_precos

CONFIG = Path(__file__).resolve().parent.parent / "config" / "precos_servicos.yaml"
# Etapas do funil, na ordem: o registro para na primeira que não passa e o motivo do descarte é de uma delas.
ETAPAS = ("lidos", "e_link", "com_capacidade", "papel_decidido", "dentro_da_faixa")
MOTIVOS = {
    "codigo_sem_preco_por_mbps": "e_link", "nao_e_link": "e_link", "classe_fora_de_conectividade": "e_link",
    "sem_capacidade": "com_capacidade", "varias_capacidades": "com_capacidade",
    "preco_simbolico": "papel_decidido", "prazo_desconhecido": "papel_decidido", "quantidade_ambigua": "papel_decidido",
    "fora_da_faixa": "dentro_da_faixa",
}
GENERICA = "internet_nao_especificada"
UNIDADES_MENSAIS = ("fixo mensal", "mes / meses", "mes", "meses")
_NUM = r"(\d{1,3}(?:\.\d{3})+|\d+(?:,\d+)?)"


def _rx(padroes) -> list[re.Pattern]:
    return [re.compile(p) for p in padroes]


@lru_cache(maxsize=1)
def config() -> dict:
    cfg = yaml.safe_load(CONFIG.read_text(encoding="utf-8")) or {}
    c = cfg["capacidade"]
    uni = [(u, 1.0) for u in c["unidades_giga"]] + [(u, 0.001) for u in c["unidades_kilo"]] + [(u, None) for u in c["unidades_mega"]]
    alternativas = "|".join(f"(?P<u{i}>{u})" for i, (u, _f) in enumerate(uni))
    cfg["_cap"] = re.compile(_NUM + r"\s*(?:\([^()]{1,60}\)\s*)?(?:" + alternativas + r")(?:(?<=bps)|(?![a-z0-9]))")
    cfg["_fatores"] = [1000.0 if f == 1.0 else (f if f is not None else 1.0) for _u, f in uni]
    cfg["_barra"] = re.compile(_NUM + r"\s*/\s*" + _NUM + r"\s*(?:mbps|mb|mega|megas)\b")
    cfg["_ignorar"] = re.compile("|".join(c["ignorar_perto"]))
    cfg["_soltas"] = {i for i, (u, _f) in enumerate(uni) if u in c["unidades_soltas"]}
    cfg["_soltas_antes"] = re.compile("|".join(c["ignorar_soltas_antes"]))
    cfg["_soltas_depois"] = re.compile("|".join(re.escape(x) for x in c["ignorar_soltas_depois"]))
    cfg["_ignorar_antes"] = re.compile("|".join(c["ignorar_antes"]))
    up = "|".join(c["upload"])
    cfg["_upload_depois"] = re.compile(r"\s*(de |do |para |no )?(" + up + r")")
    cfg["_upload_antes"] = re.compile(r"(" + up + r")\s*(de|minimo de|minima de|:)?\s*(no minimo,?\s*)?(de\s*)?$")
    cfg["_respectivamente"] = re.compile(r"download (e|/) upload[^.;]{0,60}?\d[^.;]{0,40}?\be\b[^.;]{0,20}?\d[^.;]{0,30}?respectivamente")
    cfg["_outros_itens"] = re.compile("|".join(c["outros_itens"]))
    p = cfg["prazo"]
    cfg["_prazo"] = re.compile(r"\b(\d{1,3})\s*(?:\([^()]{1,30}\)\s*)?mes(?:es)?\b")
    cfg["_prazo_ignorar"] = re.compile(r"\b(" + "|".join(p["ignorar_antes"]) + r")\b")
    cfg["_mensal"] = _rx(cfg["mensal"])
    cfg["_total"] = _rx(cfg["total"]["com_prazo"])
    cfg["_anual"] = _rx(cfg["total"]["anual"])
    cfg["_nao_link"] = _rx(cfg["nao_e_link"])
    cfg["_locais"] = _rx(cfg["contagem_de_locais"])
    return cfg


def metodo_versao() -> int:
    return int(config()["metodo_versao"])


def _numero(txt: str) -> float:
    return float(txt.replace(".", "").replace(",", "."))


def capacidades(texto: Optional[str]) -> list[dict]:
    """Capacidades citadas no texto (já normalizado), em ordem: {mbps, inicio, fim, upload}. Exclui as de contexto que não é velocidade de link."""
    cfg = config()
    c = cfg["capacidade"]
    t = texto or ""
    out: list[dict] = []
    for m in cfg["_cap"].finditer(t):
        idx = next(i for i, g in enumerate(m.groups()[1:]) if g is not None)
        mbps = _numero(m.group(1)) * cfg["_fatores"][idx]
        if not (c["minimo_mbps"] <= mbps <= c["maximo_mbps"]):
            continue
        perto = t[max(0, m.start() - c["ignorar_janela"]):m.end() + c["ignorar_janela"]]
        if idx in cfg["_soltas"] and (cfg["_soltas_antes"].search(t[max(0, m.start() - c["ignorar_soltas_janela"]):m.start()])
                                      or cfg["_soltas_depois"].search(t[m.end():m.end() + c["ignorar_soltas_janela"] // 2])):
            continue
        if cfg["_ignorar"].search(perto) or cfg["_ignorar_antes"].search(t[max(0, m.start() - c["ignorar_antes_janela"]):m.start()]):
            continue
        if cfg["_outros_itens"].search(t[max(0, t.rfind(".", 0, m.start()) + 1):m.start()]):
            continue
        depois = re.sub(r"^\s*\([^()]{0,60}\)", "", t[m.end():m.end() + 90])
        antes = t[max(0, m.start() - c["upload_janela"]):m.start()]
        up = bool(cfg["_upload_depois"].match(depois))
        up = up or (bool(cfg["_upload_antes"].search(antes)) and not re.search(r"download\s*(e|/|x)\s*upload", antes))
        out.append({"mbps": round(mbps, 3), "inicio": m.start(), "fim": m.end(), "upload": up})
    for m in cfg["_respectivamente"].finditer(t):                # "download e upload de 100 Mbps e 50 Mbps, respectivamente": o segundo é a subida
        segundo = [x for x in out if m.start() <= x["inicio"] < m.end()]
        if len(segundo) >= 2:
            segundo[-1]["upload"] = True
    for m in cfg["_barra"].finditer(t):                         # "500/50 Mbps": o segundo é a subida
        a, b = _numero(m.group(1)), _numero(m.group(2))
        if a > b and not any(x["inicio"] <= m.start() < x["fim"] for x in out):
            out.append({"mbps": a, "inicio": m.start(), "fim": m.end(), "upload": False})
        for x in out:
            if m.start() <= x["inicio"] < m.end() and x["mbps"] == b and a > b:
                x["upload"] = True
    return sorted(out, key=lambda x: x["inicio"])


def _download(caps: list[dict]) -> list[float]:
    return sorted({x["mbps"] for x in caps if not x["upload"]})


def prazo_meses(texto: str) -> Optional[int]:
    """Prazo em meses citado no texto, se for um só (prorrogação e garantia não contam)."""
    cfg = config()
    p = cfg["prazo"]
    vistos = set()
    for m in cfg["_prazo"].finditer(texto or ""):
        n = int(m.group(1))
        if not (p["minimo"] <= n <= p["maximo"]):
            continue
        if cfg["_prazo_ignorar"].search(texto[max(0, m.start() - p["ignorar_janela"]):m.start()]):
            continue
        vistos.add(n)
    return vistos.pop() if len(vistos) == 1 else None


def _total_com_prazo(texto: str) -> Optional[int]:
    cfg = config()
    for rx in cfg["_total"]:
        m = rx.search(texto)
        if m:
            n = int([g for g in m.groups() if g and g.isdigit()][-1])
            if 1 <= n <= cfg["prazo"]["maximo"]:
                return n
    if any(rx.search(texto) for rx in cfg["_anual"]):
        return 12
    return None


def _sem_prefixo(det: str, descricao: Optional[str]) -> str:
    """Texto do item sem o nome do código repetido no começo (a fonte costuma abrir a descrição detalhada com ele, às vezes duas vezes)."""
    d = contratos_classes.normalizar(descricao)
    t = det
    while d and t.startswith(d):
        t = t[len(d):].lstrip(" .-:")
    return t


def normalizar_com_mapa(texto: Optional[str]) -> tuple[str, list[int]]:
    """O mesmo texto de `contratos_classes.normalizar` e, para cada caractere dele, a posição no original (para recortar o trecho publicado do texto original)."""
    saida: list[str] = []
    mapa: list[int] = []
    for i, c in enumerate(texto or ""):
        for x in contratos_classes.normalizar_caractere(c):
            if x.isspace():
                if not saida or saida[-1] == " ":
                    continue
                x = " "
            saida.append(x)
            mapa.append(i)
    while saida and saida[-1] == " ":
        saida.pop()
        mapa.pop()
    return "".join(saida), mapa


def _trecho(original: Optional[str], ini: int, fim: int, largura: int = 160) -> str:
    """Até `largura` caracteres do texto ORIGINAL em volta da capacidade achada no texto normalizado (posições `ini`..`fim`)."""
    _norm, mapa = normalizar_com_mapa(original)
    if not mapa:
        return ""
    a, z = mapa[min(ini, len(mapa) - 1)], mapa[min(fim, len(mapa)) - 1] + 1
    folga = max(0, (largura - (z - a)) // 2)
    texto = " ".join((original or "")[max(0, a - folga):z + folga].split())
    return texto[:largura].strip()


def classe_de_servico(item: dict, cod: Optional[dict] = None) -> str:
    """Classe de conectividade mais específica do texto do item (sem o nome do código repetido no começo) e, se ele só diz "Internet" ou nada, do objeto; sem classe
    de conectividade em nenhum dos dois, a do código. `classe_fixa` do código vale sempre, e só ela dá satélite: código de cabo ou rádio que cita satélite (em
    geral como alternativa) não vira satélite. Com mais de uma classe no mesmo texto, vale a ordem de
    `preferencia_classes` (um link de Internet que também cita "rede de dados" ou "satélite como alternativa" é de Internet)."""
    cod = cod if cod is not None else (siasg_precos.codigos().get(int(item.get("codigo") or 0)) or {})
    if cod.get("classe_fixa"):
        return cod["classe_fixa"]
    det = _sem_prefixo(contratos_classes.normalizar(item.get("detalhe")), item.get("descricao"))
    generica = None
    for texto in (det, item.get("objeto")):
        conect = [k for k in contratos_classes.classificar(texto)["classes"] if contratos_classes.eh_conectividade(k) and k != "satelite"]
        ordem = config()["preferencia_classes"]
        especificas = sorted((k for k in conect if k != GENERICA), key=lambda k: ordem.index(k) if k in ordem else len(ordem))
        if especificas:
            return especificas[0]
        generica = generica or (GENERICA if conect else None)
    return generica or cod.get("classe") or contratos_classes.NAO_CLASSIFICADA


def faixa_preco(classe: str) -> tuple[float, float]:
    f = config()["faixa_preco_mbps_mes"]
    a, b = f.get(classe) or f["padrao"]
    return float(a), float(b)


def faixa_capacidade(mbps: Optional[float]) -> Optional[str]:
    if mbps is None:
        return None
    for f in config()["faixas_capacidade"]:
        if f["ate"] is None or mbps <= f["ate"]:
            return f["id"]
    return None


def _vazio(classe: str) -> dict:
    return {"classe": classe, "capacidade_mbps": None, "capacidades": [], "fonte_capacidade": None, "trecho": None, "papel_quantidade": None, "meses": None,
            "mensalidade": None, "preco_mbps_mes": None, "regra": None, "descartado_por": None, "etapa": "lidos", "utilizavel": False}


def _fora(out: dict, motivo: str) -> dict:
    out["descartado_por"] = motivo
    i = ETAPAS.index(MOTIVOS[motivo])
    out["etapa"] = ETAPAS[i - 1]
    return out


def extrair(item: dict, cod: Optional[dict] = None) -> dict:
    """Preço por Mbps por mês de um item do normalizado de `siasg_precos` (ou de `de_api`). Sempre devolve o dicionário; `utilizavel` diz se entra nos agregados.

    `cod`: o papel do código do item (`preco_mbps`, `classe` ou `classe_fixa`), quando quem chama já o decidiu (item do PNCP sem código CATSER da lista); sem ele,
    vem de `config/siasg_precos.yaml` pelo `codigo` do item."""
    cfg = config()
    cod = cod if cod is not None else (siasg_precos.codigos().get(int(item.get("codigo") or 0)) or {})
    classe = classe_de_servico(item, cod)
    out = _vazio(classe)
    if not cod.get("preco_mbps"):
        return _fora(out, "codigo_sem_preco_por_mbps")
    det = contratos_classes.normalizar(item.get("detalhe"))
    obj = contratos_classes.normalizar(item.get("objeto"))
    if any(rx.search(_sem_prefixo(det, item.get("descricao"))) for rx in cfg["_nao_link"]):
        return _fora(out, "nao_e_link")
    if not contratos_classes.eh_conectividade(classe):
        return _fora(out, "classe_fora_de_conectividade")
    out["etapa"] = "e_link"
    caps_item = capacidades(det)
    caps_obj = capacidades(obj)
    down_item, down_obj = _download(caps_item), _download(caps_obj)
    out["capacidades"] = down_item or down_obj
    if len(down_item) > 1:
        return _fora(out, "varias_capacidades")
    if down_item:
        cap, fonte, base = down_item[0], "item", item.get("detalhe")
        achado = next(x for x in caps_item if x["mbps"] == cap and not x["upload"])
    elif len(down_obj) == 1:
        cap, fonte, base = down_obj[0], "objeto", item.get("objeto")
        achado = next(x for x in caps_obj if x["mbps"] == cap and not x["upload"])
    elif len(down_obj) > 1:
        return _fora(out, "varias_capacidades")
    else:
        return _fora(out, "sem_capacidade")
    out.update(capacidade_mbps=cap, fonte_capacidade=fonte, trecho=_trecho(base, achado["inicio"], achado["fim"]), etapa="com_capacidade")
    q, p = item.get("quantidade"), item.get("preco_unitario")
    if p is None or q is None or q <= 0 or p <= cfg["preco_simbolico"]:
        return _fora(out, "preco_simbolico")
    texto = det + " | " + obj
    mensal = any(rx.search(texto) for rx in cfg["_mensal"])
    total_n = _total_com_prazo(det) or _total_com_prazo(obj)
    prazo = prazo_meses(det) or prazo_meses(obj)
    unidade = contratos_classes.normalizar(item.get("unidade"))
    inteiro = float(q).is_integer()
    locais = sorted({int(m.group(1)) for rx in cfg["_locais"] for m in rx.finditer(_sem_prefixo(det, item.get("descricao")))})
    qi = int(q) if inteiro else None
    papel = regra = None
    mensalidade = meses = None
    if qi == 1:
        if mensal and not total_n:
            papel, regra, mensalidade = "meses", "q1_preco_mensal_no_texto", p
        elif unidade in UNIDADES_MENSAIS and not total_n:
            return _fora(out, "quantidade_ambigua")          # a unidade diz "mensal" e o prazo no texto diria "total": não se sabe qual vale
        elif total_n or prazo:
            meses = total_n or prazo
            papel, regra, mensalidade = "total", "q1_total_dividido_pelo_prazo", p / meses
        else:
            return _fora(out, "prazo_desconhecido")
    elif inteiro and abs(q - cap) < 1e-9:
        if total_n:
            meses = total_n
            papel, regra, mensalidade = "mbps", "quantidade_mbps_total_do_prazo", p * q / total_n
        elif mensal:
            papel, regra, mensalidade = "mbps", "quantidade_mbps_preco_mensal", p * q
        else:
            return _fora(out, "prazo_desconhecido")
    elif inteiro and prazo and abs(q - cap * prazo) < 1e-6:
        meses = prazo
        papel, regra, mensalidade = "mbps_meses", "quantidade_mbps_vezes_meses", p * cap
    elif inteiro and total_n:
        meses = total_n
        papel, regra, mensalidade = "pontos_total", "total_do_prazo_por_unidade", p / total_n
    elif inteiro and len(locais) == 1 and locais[0] >= 2:
        if qi != locais[0] * (prazo or 12):
            return _fora(out, "quantidade_ambigua")
        meses = prazo or 12
        papel, regra, mensalidade = "pontos_meses", "quantidade_pontos_citados_vezes_meses", p
    elif inteiro and len(locais) > 1:
        return _fora(out, "quantidade_ambigua")
    elif inteiro and 2 <= qi <= cfg["meses_maximo_na_quantidade"]:
        meses = qi
        papel, regra, mensalidade = "meses", "quantidade_em_meses", p
    elif inteiro and (mensal or unidade in UNIDADES_MENSAIS) and not total_n and qi % (prazo or 12) == 0:
        meses = prazo or 12
        papel, regra, mensalidade = "pontos_meses", "quantidade_pontos_vezes_meses", p
    else:
        return _fora(out, "quantidade_ambigua")
    out.update(papel_quantidade=papel, regra=regra, meses=meses, mensalidade=round(mensalidade, 4), preco_mbps_mes=round(mensalidade / cap, 4), etapa="papel_decidido")
    a, b = faixa_preco(classe)
    if not (a <= out["preco_mbps_mes"] <= b):
        return _fora(out, "fora_da_faixa")
    out.update(etapa="dentro_da_faixa", utilizavel=True)
    return out


def de_api(r: dict) -> dict:
    """Registro no formato da API (ou do gabarito) para o formato do normalizado, só com o que `extrair` lê."""
    return {"codigo": r.get("codigoItemCatalogo"), "descricao": r.get("descricaoItem"), "detalhe": r.get("descricaoDetalhadaItem"), "objeto": r.get("objetoCompra"),
            "unidade": r.get("nomeUnidadeMedida"), "quantidade": r.get("quantidade"), "preco_unitario": r.get("precoUnitario")}


def metadados() -> dict:
    """Bloco `metodo` dos arquivos publicados."""
    cfg = config()
    return {"natureza": "inferido", "metodo": "regras sobre o texto do item e do objeto, a unidade e a quantidade", "metodo_versao": metodo_versao(),
            "avaliacao": cfg.get("avaliacao"), "faixa_preco_mbps_mes": cfg["faixa_preco_mbps_mes"], "faixas_capacidade": cfg["faixas_capacidade"], "n_minimo": cfg["n_minimo"], "compras_minimo": cfg["compras_minimo"],
            "etapas": list(ETAPAS), "motivos": dict(MOTIVOS)}
