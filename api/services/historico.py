# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Consultas ao histórico: uma implementação para a API REST, o MCP e o `/query`.

Cada função recebe o `HistoricoRepo` e devolve o corpo da resposta; erro de uso ou ausência levanta `HistoricoErro(status, mensagem)`, que a
rota converte em HTTP e o MCP em `ValueError`. Os eventos descrevem diferenças observadas entre snapshots, sem causa nem intenção e sem nome de
empresa; os de provedor (`provedor_novo`, `provedor_perdido`) vêm de uma inferência (ARC v1) e saem com `natureza: "inferido"`."""
from __future__ import annotations

import re
from typing import Callable, Optional
from urllib.parse import urlparse

from api.repos.historico import HistoricoRepo
from core import comparabilidade as comp
from core.site import SITE


def _autoridade_tag() -> str:
    """Autoridade dos `tag:` URIs do feed (RFC 4151): o host do `SITE_URL`, para os ids não apontarem para outra instância."""
    return urlparse(SITE.url).hostname or "localhost"


class HistoricoErro(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status = status
        self.mensagem = mensagem


# Colunas das séries de ASN. `metrics=` aceita os apelidos do plano (prefixes_v4, roa, ixps…) e as colunas; hashes não saem.
_METRICAS_ASN = {
    "users": ["users"], "v6users": ["v6users"], "prefixes_v4": ["p4"], "prefixes_v6": ["p6"], "prefixes": ["p4", "p6"],
    "ixps": ["n_ixd", "n_ixm"], "provedores": ["n_provedores"], "roa": ["n_roa"], "aspa": ["n_aspa"],
    "rpki": ["rpki_valid", "rpki_invalid", "rpki_not_found"], "alertas": ["n_alertas"],
}
_COLUNAS_ASN = ["users", "v6users", "p4", "p6", "n_ixd", "n_ixm", "n_provedores", "n_roa", "n_aspa", "rpki_valid", "rpki_invalid", "rpki_not_found", "n_alertas"]
_INFERIDOS = {"provedor_novo", "provedor_perdido"}
_ESTADOS = {"confirmado", "pendente", "revertido"}
_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _data(valor: Optional[str], nome: str) -> Optional[str]:
    if valor is not None and not _DATA.match(valor):
        raise HistoricoErro(400, f"`{nome}` deve ser uma data AAAA-MM-DD (ex.: 2026-11-06); recebido {valor!r}")
    return valor


def _recorte(datas: list[str], de: Optional[str], ate: Optional[str]) -> list[str]:
    return [d for d in datas if (de is None or d >= de) and (ate is None or d <= ate)]


def _colunas(metrics: Optional[str]) -> list[str]:
    if not metrics:
        return list(_COLUNAS_ASN)
    pedidas, colunas = [m.strip() for m in metrics.split(",") if m.strip()], []
    ruins = [m for m in pedidas if m not in _METRICAS_ASN and m not in _COLUNAS_ASN]
    if ruins:
        raise HistoricoErro(400, f"metrics inválidas: {ruins}; válidas: {sorted(_METRICAS_ASN) + _COLUNAS_ASN}")
    for m in pedidas:
        for c in _METRICAS_ASN.get(m, [m]):
            if c not in colunas:
                colunas.append(c)
    return colunas


def _serie(repo: HistoricoRepo, de, ate, leitor, projetar, entidade: dict, rotulo: str) -> dict:
    datas = _recorte(repo.datas(), _data(de, "from"), _data(ate, "to"))
    pontos = []
    for d in datas:
        linha = leitor(repo, d)
        if linha is not None:
            pontos.append({"date": d, **projetar(linha)})
    if not pontos:
        raise HistoricoErro(404, f"Sem histórico para {rotulo} no período (snapshots com histórico: {len(repo.datas())}).")
    return {**entidade, "total": len(pontos), "snapshots": pontos}


def serie_asn(repo: HistoricoRepo, asn: int, metrics: Optional[str] = None, de: Optional[str] = None, ate: Optional[str] = None) -> dict:
    cols = _colunas(metrics)
    return _serie(repo, de, ate, lambda r, d: r.linha_asn(d, asn),
                  lambda ln: {k: ln[k] for k in ["is_br", *cols] if k in ln}, {"asn": asn, "metrics": cols}, f"AS{asn}")


def serie_ixp(repo: HistoricoRepo, code: str, de: Optional[str] = None, ate: Optional[str] = None) -> dict:
    return _serie(repo, de, ate, lambda r, d: r.linha_ixp(d, code),
                  lambda ln: {k: v for k, v in ln.items() if k != "ixp"}, {"ixp": code}, f"o PTT {code}")


def serie_operadora(repo: HistoricoRepo, cnpj: str, de: Optional[str] = None, ate: Optional[str] = None) -> dict:
    digitos = re.sub(r"\D", "", cnpj)
    if len(digitos) != 14:
        raise HistoricoErro(400, "cnpj deve ter 14 dígitos")
    return _serie(repo, de, ate, lambda r, d: r.linha_operadora(d, digitos),
                  lambda ln: {k: v for k, v in ln.items() if k != "cnpj"}, {"cnpj": digitos}, f"o CNPJ {digitos}")


def serie_uf(repo: HistoricoRepo, uf: str, de: Optional[str] = None, ate: Optional[str] = None) -> dict:
    sigla = uf.strip().upper()
    return _serie(repo, de, ate, lambda r, d: r.linha_uf(d, sigla),
                  lambda ln: {k: v for k, v in ln.items() if k != "uf"}, {"uf": sigla}, f"a UF {sigla}")


def eventos_brutos(repo: HistoricoRepo, de, ate, tipos: Optional[set], uf, asn, estados: Optional[set], ixp: Optional[str] = None) -> list[dict]:
    out = []
    for d in _recorte(repo.datas(), _data(de, "from"), _data(ate, "to")):
        for e in repo.eventos(d):
            if tipos and e["tipo"] not in tipos:
                continue
            if estados and e["estado"] not in estados:
                continue
            if uf and e.get("uf") != uf:
                continue
            if asn is not None and e.get("asn") != asn:
                continue
            if ixp and (e.get("detalhe") or {}).get("ixp") != ixp:
                continue
            out.append({**e, "natureza": "inferido" if e["tipo"] in _INFERIDOS else "observado"})
    return out


def filtro_estados(estado: str) -> Optional[set]:
    if estado == "todos":
        return None
    sel = {x.strip() for x in estado.split(",") if x.strip()}
    if not sel or not sel <= _ESTADOS:
        raise HistoricoErro(400, f"estado inválido: use {sorted(_ESTADOS)} ou 'todos'")
    return sel


def mudancas(repo: HistoricoRepo, de=None, ate=None, tipo: Optional[str] = None, uf: Optional[str] = None, asn: Optional[int] = None,
             estado: str = "confirmado", limit: int = 100, offset: int = 0, ixp: Optional[str] = None) -> dict:
    tipos = {t.strip() for t in (tipo or "").split(",") if t.strip()} or None
    itens = eventos_brutos(repo, de, ate, tipos, uf.upper() if uf else None, asn, filtro_estados(estado), ixp.strip().lower() if ixp else None)
    itens.sort(key=lambda e: (e["data"], e["tipo"], e["entidade"], e["chave"]), reverse=True)
    return {"total": len(itens), "limit": limit, "offset": offset, "items": itens[offset:offset + limit]}


def mudancas_resumo(repo: HistoricoRepo, de=None, ate=None, tipo: Optional[str] = None, uf: Optional[str] = None,
                    asn: Optional[int] = None) -> dict:
    """Contagens por tipo, estado e data. `tipo`, `uf` e `asn` filtram como em `mudancas` (UF-E7: o MCP os recebia e ignorava); o estado
    não filtra, porque a contagem já sai por estado. Com filtro, `filtros` repete o que foi aplicado."""
    tipos = {t.strip() for t in (tipo or "").split(",") if t.strip()} or None
    sigla = uf.strip().upper() if uf else None
    itens = eventos_brutos(repo, de, ate, tipos, sigla, asn, None)
    por_tipo: dict[str, dict[str, int]] = {}
    por_data: dict[str, int] = {}
    for e in itens:
        t = por_tipo.setdefault(e["tipo"], {"confirmado": 0, "pendente": 0, "revertido": 0})
        t[e["estado"]] += 1
        por_data[e["data"]] = por_data.get(e["data"], 0) + 1
    out = {"total": len(itens), "por_tipo": dict(sorted(por_tipo.items())), "por_data": dict(sorted(por_data.items())),
           "snapshots_com_historico": len(_recorte(repo.datas(), de, ate))}
    atipicas = _datas_atipicas_eventos(por_data, itens)
    if atipicas:
        out["datas_atipicas"] = atipicas
    filtros = {k: v for k, v in (("tipo", ",".join(sorted(tipos)) if tipos else None), ("uf", sigla), ("asn", asn)) if v is not None}
    if filtros:
        out["filtros"] = filtros
    return out


def _datas_atipicas_eventos(por_data: dict[str, int], itens: list[dict]) -> dict[str, dict]:
    """Datas atípicas (D7) presentes na contagem, com os tipos de evento afetados que realmente têm eventos nelas: a data fica na série, marcada."""
    out: dict[str, dict] = {}
    for d in por_data:
        tipos = sorted({e["tipo"] for e in itens if e["data"] == d and comp.atipica_evento(d, e["tipo"])})
        if tipos:
            out[d] = {"motivo": comp.DATAS_ATIPICAS[d]["motivo"], "tipos": tipos}
    return out


_SOMAS_UF = ["n_asns", "users", "v6users", "p4", "p6", "n_roa", "rpki_valid", "rpki_invalid", "rpki_not_found"]


def diferenca(repo: HistoricoRepo, a: str, b: str) -> dict:
    _data(a, "a"), _data(b, "b")
    for d in (a, b):
        if d not in repo.entradas():
            raise HistoricoErro(404, f"Sem histórico em {d} (snapshots com histórico: {', '.join(repo.datas()) or 'nenhum'}).")

    def totais(d: str) -> dict:
        ufs, ixps = repo.linhas_uf(d), repo.linhas_ixp(d)
        t = {k: sum(u.get(k, 0) for u in ufs) for k in _SOMAS_UF}
        t["ptts_coletados"] = sum(1 for i in ixps if i.get("status") == "ok")
        t["ptts_membros"] = sum(i.get("n_membros") or 0 for i in ixps)
        return t

    ta, tb = totais(a), totais(b)
    de, ate = sorted((a, b))
    ev = [e for d in repo.datas() if de < d <= ate for e in repo.eventos(d)]
    resumo: dict[str, dict[str, int]] = {}
    for e in ev:
        resumo.setdefault(e["tipo"], {"confirmado": 0, "pendente": 0, "revertido": 0})[e["estado"]] += 1
    # Só o total que soma PTTs depende da cobertura da coleta (PTTs com status ok); os demais vêm das linhas de ASN
    tot: dict[str, dict] = {}
    for k in ta:
        meta = (lambda t: {"cobertura": {"ptts_coletados": t["ptts_coletados"]}}) if k == "ptts_membros" else (lambda t: {})
        v = comp.variacao({"date": a, "valor": ta[k], "meta": meta(ta)}, {"date": b, "valor": tb[k], "meta": meta(tb)}, k)
        tot[k] = {"a": ta[k], "b": tb[k], "variacao": v.get("absoluta"), "comparavel": v["calculada"],
                  **({"motivos": v["motivos"]} if v["motivos"] else {})}
    # Razão dentro da mesma base: a variação do percentual de usuários com IPv6 usa as duas pontas do `diff`, nunca um valor do `diff` contra
    # outro de uma base diferente (a base dos KPIs não é a das linhas de UF)
    razoes: dict[str, dict] = {}
    if ta["users"] and tb["users"]:
        pa, pb = {"date": a, "valor": round(100 * ta["v6users"] / ta["users"], 2)}, {"date": b, "valor": round(100 * tb["v6users"] / tb["users"], 2)}
        v = comp.variacao(pa, pb, "v6users", unidade="pp")
        razoes["ipv6_pct_usuarios"] = {"a": pa["valor"], "b": pb["valor"], "variacao_pp": v.get("absoluta"), "comparavel": v["calculada"],
                                       "base": "linhas de histórico por UF (usuários e usuários IPv6 estimados pela APNIC)"}
    atipicos = {t: [d for d in sorted({e["data"] for e in ev if e["tipo"] == t}) if comp.atipica_evento(d, t)] for t in resumo}
    atipicos = {t: ds for t, ds in atipicos.items() if ds}
    eventos = {"entre": [de, ate], "total": len(ev), "por_tipo": dict(sorted(resumo.items()))}
    if atipicos:
        eventos["datas_atipicas"] = {t: {"datas": ds, "motivo": comp.DATAS_ATIPICAS[ds[0]]["motivo"]} for t, ds in atipicos.items()}
    avisos = comp.avaliar({"date": de, "valor": 0}, {"date": ate, "valor": 0})["avisos"]
    return {"a": a, "b": b, "totais": tot, "razoes": razoes, "eventos": eventos,
            "comparabilidade": {"versao": comp.VERSAO_REGRA, "texto": list(comp.REGRA_COMO_LER), "avisos": avisos},
            "nota": "Totais por UF somam ASNs com sede na UF; usuários são estimativas da APNIC."}


def tendencia(repo: HistoricoRepo, escopo: str, metrica: str, de: Optional[str] = None, ate: Optional[str] = None) -> dict:
    """Série de UMA métrica num escopo (`brasil`, `uf:SP`, `ixp:sp`, `operadora:<cnpj>`, `asn:<n>`), com a variação do primeiro ao último ponto."""
    tipo, _, chave = escopo.partition(":")
    if tipo == "brasil":
        datas = _recorte(repo.datas(), _data(de, "from"), _data(ate, "to"))
        pontos = [{"date": d, **{k: sum(u.get(k, 0) for u in repo.linhas_uf(d)) for k in _SOMAS_UF}} for d in datas if repo.linhas_uf(d)]
        corpo = {"snapshots": pontos}
    else:
        leitor = {"uf": lambda: serie_uf(repo, chave, de, ate), "ixp": lambda: serie_ixp(repo, chave, de, ate),
                  "operadora": lambda: serie_operadora(repo, chave, de, ate), "asn": lambda: serie_asn(repo, int(chave) if chave.isdigit() else -1, None, de, ate)}.get(tipo)
        if leitor is None:
            raise HistoricoErro(400, "escopo deve ser brasil, uf:XX, ixp:código, operadora:cnpj ou asn:número")
        corpo = leitor()
    estrangeiro = tipo == "asn" and any(p.get("is_br") is False for p in corpo["snapshots"])
    pontos = [{"date": p["date"], "valor": p[metrica],
               "meta": {"coleta_ok": p.get("status") == "ok"} if tipo == "ixp" and "status" in p else {}} for p in corpo["snapshots"] if metrica in p]
    if not pontos:
        raise HistoricoErro(404, f"Sem a métrica '{metrica}' no escopo '{escopo}' (use uma coluna das séries, ex.: users, p4, n_roa).")
    a = comp.anotar_serie(pontos, metrica, estrangeiro)
    serie = [{"date": p["date"], "valor": p["valor"], "comparavel_com_anterior": p["comparavel_com_anterior"], "motivos": p["motivos"]} for p in a["pontos"]]
    v = a.get("variacao") or {"de": serie[0]["date"], "para": serie[-1]["date"], "calculada": False, "motivos": []}
    # `absoluta` e `pct` seguem a forma antiga, mas só existem quando os dois pontos são comparáveis (nunca atravessam um corte)
    variacao = {"de": v["de"], "para": v["para"], "absoluta": v.get("absoluta"), "pct": v.get("pct"), "calculada": v["calculada"],
                "motivos": [m["codigo"] for m in v["motivos"]]}
    out = {"escopo": escopo, "metrica": metrica, "total": len(serie), "serie": serie, "variacao": variacao,
           "segmentos": a["segmentos"], "desenhar_linha": a["desenhar_linha"], "comparabilidade": comp.regra()["texto"]}
    out.update({k: a[k] for k in ("nota", "cortes", "medida_desde", "medida_sem_desde") if k in a})
    return out


# ── bloco `historico` dos perfis consolidados (ASN, PTT, operadora, UF) ────────────────────────────────────────────────────────────
# Colunas por escopo. `n_provedores` fica de fora da interface (ARC v1 varia entre snapshots), embora a API de séries o traga.
_COLUNAS_PERFIL = {
    "asn": ["users", "v6users", "p4", "p6", "n_ixd", "n_ixm", "n_roa", "n_aspa", "rpki_valid", "rpki_invalid", "rpki_not_found", "n_alertas"],
    "ixp": ["status", "n_direct", "n_br_direct", "n_origin", "n_br_origin", "n_membros", "v4_rotas", "v4_prefixos", "v6_rotas", "v6_prefixos"],
    "operadora": ["n_asns", "users", "users_ma4", "n_ma4", "v6users", "p4", "p6", "n_ixd", "n_roa", "rpki_valid", "rpki_invalid", "rpki_not_found", "n_alertas"],
    "uf": ["n_asns", "n_cnpjs", "users", "users_ma4", "n_ma4", "v6users", "p4", "p6", "n_roa", "rpki_valid", "rpki_invalid", "rpki_not_found"],
}
LIMITE_EVENTOS_PERFIL = 30


def _metricas_perfil(escopo: str, serie: list[dict], colunas: list[str], estrangeiro: bool) -> list[dict]:
    """Anotação de comparabilidade (`core/comparabilidade.py`) de cada coluna numérica da série do perfil, na mesma regra de `tendencia`: o ponto marca
    se é comparável com o anterior, a série se corta onde não é e a variação só existe entre pontos comparáveis. Não repete os valores (estão em `serie`)."""
    out = []
    for c in colunas:
        if c == "status":
            continue
        pontos = [{"date": p["date"], "valor": p[c], "meta": {"coleta_ok": p.get("status") == "ok"} if escopo == "ixp" and "status" in p else {}}
                  for p in serie if isinstance(p.get(c), (int, float))]
        if not pontos:
            continue
        a = comp.anotar_serie(pontos, c, estrangeiro)
        v = a.get("variacao")
        m = {"id": c, "desenhar_linha": a["desenhar_linha"], "segmentos": a["segmentos"],
             "pontos": [{"date": p["date"], "comparavel_com_anterior": p["comparavel_com_anterior"], "motivos": p["motivos"]} for p in a["pontos"]]}
        if v:
            m["variacao"] = {"de": v["de"], "para": v["para"], "calculada": v["calculada"], "absoluta": v.get("absoluta"), "unidade": v.get("unidade"), "pct": v.get("pct"),
                             "motivos": [x["codigo"] for x in v["motivos"]]}
        m.update({k: a[k] for k in ("nota", "cortes", "medida_desde", "medida_sem_desde") if k in a})
        out.append(m)
    return out


def perfil(repo: HistoricoRepo, escopo: str, chave: str, completo: bool, recentes: list[str]) -> Optional[dict]:
    """O bloco `historico` do perfil de uma entidade: série e eventos recentes. `completo=False` (anônimo) limita às datas atuais (`recentes`),
    como a política de acesso exige para a série inteira. None se a entidade não tem linha em nenhuma data. Eventos de provedor ficam de fora."""
    datas = [d for d in repo.datas() if completo or d in recentes]
    leitor = {"asn": lambda d: repo.linha_asn(d, int(chave)), "ixp": lambda d: repo.linha_ixp(d, chave),
              "operadora": lambda d: repo.linha_operadora(d, chave), "uf": lambda d: repo.linha_uf(d, chave)}[escopo]
    cols = _COLUNAS_PERFIL[escopo]
    serie = []
    estrangeiro = False
    for d in datas:
        ln = leitor(d)
        if ln is not None:
            serie.append({"date": d, **{k: ln[k] for k in cols if k in ln}})
            estrangeiro = estrangeiro or (escopo == "asn" and ln.get("is_br") is False)
    if not serie:
        return None
    # Candidatos pelo índice do repositório (nada de varrer todos os eventos a cada perfil); o filtro `casa` continua valendo.
    if escopo == "operadora":
        asns = set(repo.asns_do_cnpj(datas[-1], chave))
        casa = lambda e: e.get("asn") in asns or e["entidade"] == f"cnpj:{chave}"      # noqa: E731
        vistos: set[int] = set()
        candidatos = []
        for e in [x for a in asns for x in repo.eventos_de("asn", a)] + repo.eventos_de("entidade", f"cnpj:{chave}"):
            if id(e) not in vistos:
                vistos.add(id(e))
                candidatos.append(e)
        candidatos.sort(key=repo.posicao)                    # a ordem de todos_eventos, inclusive entre empates da chave
    elif escopo == "asn":
        casa = lambda e: e.get("asn") == int(chave)                                     # noqa: E731
        candidatos = repo.eventos_de("asn", int(chave))
    elif escopo == "ixp":
        casa = lambda e: e["tipo"].startswith("ixp_") and e["chave"] == chave           # noqa: E731
        candidatos = repo.eventos_de("ixp", chave)
    else:
        # Em UF os alertas (centenas por snapshot) afogariam o resto; ficam na página do AS e em /changes
        casa = lambda e: e.get("uf") == chave and not e["tipo"].startswith("alerta_")   # noqa: E731
        candidatos = repo.eventos_de("uf", chave)
    eventos = []
    no_recorte = set(datas)
    todos = [e for e in candidatos if e["data"] in no_recorte and e["estado"] != "revertido" and e["tipo"] not in _INFERIDOS and casa(e)]
    for e in todos[:LIMITE_EVENTOS_PERFIL]:
        ev = {k: e[k] for k in ("data", "tipo", "entidade", "chave", "de", "para", "estado", "destaque") if k in e}
        atipico = comp.atipica_evento(e["data"], e["tipo"])
        if atipico:
            ev["atipico"] = atipico                 # D7: data marcada, evento mantido
        eventos.append(ev)
    colunas = [c for c in cols if any(c in p for p in serie)]
    return {"completo": completo, "snapshots_com_historico": len(repo.datas()), "colunas": colunas,
            "serie": serie, "metricas": _metricas_perfil(escopo, serie, colunas, estrangeiro), "regra": {"versao": comp.VERSAO_REGRA, "min_pontos_linha": comp.MIN_PONTOS_LINHA, "motivos": dict(comp.MOTIVOS), "texto": list(comp.REGRA_COMO_LER)},
            "eventos": eventos, "eventos_total": len(todos)}


# ── Feed Atom ─────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────
# Uma entrada por (data de confirmação, tipo) com as contagens e até ITENS_POR_ENTRADA eventos. Só eventos CONFIRMADOS cuja confirmação caiu numa
# das datas atuais (o feed é aberto: a série antiga exige login), e sem provedor (inferência do ARC v1). A entrada nasce na data em que o evento
# pôde ser afirmado (`confirmado_em`), nunca com `updated` retroativo. Linguagem de evidência: diferença observada, sem causa, intenção ou nome
# de empresa.
ITENS_POR_ENTRADA = 25
_DESCRICAO = {
    "asn_novo": "ASes passaram a aparecer na tabela de roteamento", "asn_sumido": "ASes deixaram de aparecer na tabela de roteamento",
    "mudanca_origem": "prefixos mudaram de origem", "roa_ganho": "ASes passaram a ter ROA", "roa_perdido": "ASes deixaram de ter ROA",
    "aspa_ganho": "ASes passaram a publicar ASPA", "aspa_perdido": "ASes deixaram de publicar ASPA",
    "rpki_invalido_novo": "ASes passaram a ter prefixo com RPKI inválido", "rpki_invalido_resolvido": "ASes deixaram de ter prefixo com RPKI inválido",
    "outorga_nova": "novas outorgas no cadastro da Anatel", "outorga_baixa": "outorgas deixaram de constar no cadastro da Anatel",
    "alerta_novo": "novos pontos de atenção", "alerta_resolvido": "pontos de atenção deixaram de aparecer",
}
# Tipos em que um AS gera um evento por PTT: o título conta eventos (pares AS-PTT) e, à parte, os ASes distintos.
_DESCRICAO_POR_PAR = {
    "ixp_entrada": "entradas de AS como membro de PTT", "ixp_saida": "saídas de AS do cadastro de membros de PTT",
    "ixp_entrada_observada": "entradas de AS com sessão no route server em PTT", "ixp_saida_observada": "saídas de AS com sessão no route server em PTT",
}
_TIPOS_FEED = set(_DESCRICAO) | set(_DESCRICAO_POR_PAR)
# Maior janela de confirmação entre os tipos do feed (2 snapshots): um evento confirmado numa data atual nasceu no máximo um snapshot antes.
_JANELA_MAX_FEED = 2


def _item_feed(e: dict) -> str:
    ent = e["entidade"]
    if e["tipo"] == "mudanca_origem":
        return f"{ent.replace('prefixo:', '')}: de AS{e.get('de')} para AS{e.get('para')}" + (" (novo estado: RPKI inválido)" if e.get("destaque") else "")
    base = ent.replace("asn:", "AS").replace("cnpj:", "CNPJ ")
    return f"{base} ({e['chave']})" if e["chave"] and e["tipo"] not in ("outorga_nova", "outorga_baixa") else base


def _link_entidade(entidade: str, base_url: str) -> Optional[str]:
    tipo, _, valor = entidade.partition(":")
    caminho = {"asn": "asn", "cnpj": "operadora", "prefixo": "prefixo", "ixp": "ixp"}.get(tipo)
    return f"{base_url}/{caminho}/{valor}" if caminho and valor else None


def feed_atom(repo: HistoricoRepo, recentes: list[str], base_url: str) -> str:
    from xml.sax.saxutils import escape, quoteattr

    todas = repo.datas()
    atuais = [d for d in todas if d in recentes]
    if atuais:
        i0 = todas.index(atuais[0])
        lidas = todas[max(0, i0 - (_JANELA_MAX_FEED - 1)):]
    else:
        lidas = []
    por_chave: dict[tuple[str, str], list[dict]] = {}
    for d in lidas:
        for e in repo.eventos(d):
            c = e.get("confirmado_em")
            if e["estado"] == "confirmado" and e["tipo"] in _TIPOS_FEED and c in atuais:
                por_chave.setdefault((c, e["tipo"]), []).append(e)
    entradas = []
    for c in reversed(atuais):
        for tipo in sorted(t for (dc, t) in por_chave if dc == c):
            evs = sorted(por_chave[(c, tipo)], key=lambda e: (e["entidade"], e["chave"]))
            entidades = sorted({e["entidade"] for e in evs})
            if tipo in _DESCRICAO_POR_PAR:
                titulo = f"{len(evs)} {_DESCRICAO_POR_PAR[tipo]} ({len(entidades)} ASes) ({c})"
            else:
                titulo = f"{len(evs)} {_DESCRICAO[tipo]} ({c})"

            def _li(e: dict) -> str:
                texto = escape(_item_feed(e)) + (f" (observado em {e['data']})" if e["data"] != c else "")
                href = _link_entidade(e["entidade"], base_url)
                return f"<li><a href={quoteattr(href)}>{texto}</a></li>" if href else f"<li>{texto}</li>"

            itens = "".join(_li(e) for e in evs[:ITENS_POR_ENTRADA])
            resto = f"<p>e mais {len(evs) - ITENS_POR_ENTRADA}.</p>" if len(evs) > ITENS_POR_ENTRADA else ""
            corpo = (f"<p>Diferença observada entre snapshots, confirmada no de {c}; não indica causa nem intenção.</p><ul>{itens}</ul>{resto}"
                     f"<p><a href=\"{base_url}/mudancas\">Ver em O que mudou</a></p>")
            link = (_link_entidade(entidades[0], base_url) if len(entidades) == 1 else None) or f"{base_url}/mudancas"
            entradas.append(
                f"<entry><title>{escape(titulo)}</title><id>tag:{_autoridade_tag()},{c}:mudancas/{tipo}</id>"
                f"<updated>{c}T00:00:00Z</updated><link href={quoteattr(link)}/><category term=\"{tipo}\"/>"
                f"<content type=\"html\">{escape(corpo)}</content></entry>")
    atualizado = f"{atuais[-1]}T00:00:00Z" if atuais else "1970-01-01T00:00:00Z"
    return ("<?xml version=\"1.0\" encoding=\"utf-8\"?>\n<feed xmlns=\"http://www.w3.org/2005/Atom\">"
            f"<title>{escape(SITE.nome)} — O que mudou</title><subtitle>Diferenças observadas entre snapshots da Internet brasileira, só as confirmadas. "
            "Sem causa nem intenção atribuída.</subtitle>"
            f"<id>tag:{_autoridade_tag()},2026:mudancas</id><updated>{atualizado}</updated>"
            f"<link rel=\"self\" href=\"{base_url}/api/v1/feed/mudancas.atom\"/><link href=\"{base_url}/mudancas\"/>"
            f"<author><name>{escape(SITE.nome)}</name></author>{''.join(entradas)}</feed>\n")
