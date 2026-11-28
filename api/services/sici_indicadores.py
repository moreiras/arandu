# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Rankings do SICI e outorgas sem declaração. Funções puras sobre os dois artefatos publicados.

Política editorial: os rankings são de dado declarado ou medido e mostram critério, valores e data, sem juízo; toda resposta
traz `criterio`, `mes_referencia` e o link da metodologia. A ausência de declaração é descrita como fato ("sem declaração no mês X; usuários estimados Y").
"""
from __future__ import annotations

from collections import defaultdict
from typing import Optional

from core.avisos_agregado import avisos
from core.hhi import faixa_hhi, hhi_de_acessos

METODOLOGIA = "/fontes"          # a página Fontes lista o produto; o texto de leitura está na página Rankings

#: abaixo disto a base da variação em 12 meses é "pequena" (D6): só um rótulo, nenhuma linha sai da lista nem muda de lugar
BASE_PEQUENA_ACESSOS = 1000

ORDENS_OPERADORA = {
    "acessos": ("Acessos declarados", lambda r: r["acessos"]),
    "share": ("Parcela dos acessos declarados", lambda r: r["share"]),
    "var_aa_pct": ("Variação percentual em 12 meses (acessos)", lambda r: r.get("var_aa_pct")),
    "var_aa_abs": ("Variação absoluta em 12 meses (acessos)", lambda r: r.get("var_aa_abs")),
    "var_mm_pct": ("Variação percentual no mês", lambda r: r.get("var_mm_pct")),
    "declinio": ("Meses seguidos de queda", lambda r: r["meses_declinio"]),
}
ORDENS_MUNICIPIO = {
    "acessos": ("Acessos declarados", lambda r: r["acessos"]),
    "hhi": ("Concentração (HHI) sobre acessos declarados", lambda r: r["hhi"]),
    "n_operadoras": ("Número de operadoras declarantes", lambda r: r["n_operadoras"]),
    "var_aa_pct": ("Variação percentual em 12 meses", lambda r: r.get("var_aa_pct")),
}
CLASSES = ("com_usuarios_apnic", "sem_usuarios", "nao_comparavel")


class IndicadoresErro(Exception):
    def __init__(self, status: int, mensagem: str):
        super().__init__(mensagem)
        self.status, self.mensagem = status, mensagem


def _ordenar(linhas: list[dict], chave, asc: bool) -> list[dict]:
    """Ordena pelo critério. Quem não tem o valor (por exemplo, variação percentual sem base de comparação) vai para o fim, nos dois
    sentidos: nenhuma linha sai da lista por não ter o valor (D6)."""
    com = [r for r in linhas if chave(r) is not None]
    sem = [r for r in linhas if chave(r) is None]
    com.sort(key=lambda r: (chave(r), r.get("cnpj") or r.get("ibge") or ""), reverse=not asc)
    sem.sort(key=lambda r: r.get("cnpj") or r.get("ibge") or "")
    return com + sem


def _meta(ind: dict) -> dict:
    return {"snapshot_date": ind["snapshot_date"], "mes_referencia": ind["mes_referencia"], "fonte": ind["fonte"], "metodologia": METODOLOGIA}


def _paginar(linhas: list[dict], limit: int, offset: int) -> list[dict]:
    return [{"posicao": offset + i + 1, **r} for i, r in enumerate(linhas[offset:offset + limit])]


def ranking_operadoras(ind: dict, uf: Optional[str], ordem: str, asc: bool, limit: int, offset: int) -> dict:
    if ordem not in ORDENS_OPERADORA:
        raise IndicadoresErro(400, f"ordem inválida: {ordem}. Use: {', '.join(ORDENS_OPERADORA)}")
    uf = uf.upper() if uf else None
    if uf and uf not in ind["ufs"]:
        raise IndicadoresErro(404, f"UF {uf} sem acessos declarados.")
    total_uf = ind["ufs"][uf]["acessos"] if uf else None
    linhas = []
    for cnpj, o in ind["operadoras"].items():
        if uf:
            ac = o["ufs"].get(uf)
            if not ac:
                continue
        else:
            ac = o["acessos"]
        r = {"cnpj": cnpj, "empresa": o["empresa"], "uf_sede": o["uf"], "acessos": ac,
             "share": round(100 * ac / total_uf, 3) if uf else o["share_br"],
             "meses_declinio": o["meses_declinio"], "em_declinio": o["em_declinio"]}
        if not uf:                                         # a variação é da operadora no país: não se divide por UF
            for k in ("var_mm", "var_aa"):
                if k in o:
                    r[f"{k}_abs"], r[f"{k}_pct"] = o[k]["abs"], o[k]["pct"]
            if "var_aa" in o:                                # a base da variação: acessos no mesmo mês do ano anterior (0 = entrou depois)
                r["base_aa"] = ac - o["var_aa"]["abs"]
                r["base_pequena"] = r["base_aa"] < BASE_PEQUENA_ACESSOS
        linhas.append(r)
    rotulo, chave = ORDENS_OPERADORA[ordem]
    if uf and ordem != "acessos" and ordem != "share" and ordem != "declinio":
        raise IndicadoresErro(400, "dentro de uma UF só se ordena por acessos, share ou declinio (a variação é da operadora no país).")
    linhas = _ordenar(linhas, chave, asc)
    return {**_meta(ind), "escopo": {"uf": uf} if uf else {"pais": "BR"}, "criterio": rotulo + (" (crescente)" if asc else " (decrescente)"),
            "base_pequena_abaixo_de": BASE_PEQUENA_ACESSOS, "total": len(linhas), "items": _paginar(linhas, limit, offset)}


def ranking_municipios(ind: dict, uf: Optional[str], ordem: str, asc: bool, limit: int, offset: int) -> dict:
    if ordem not in ORDENS_MUNICIPIO:
        raise IndicadoresErro(400, f"ordem inválida: {ordem}. Use: {', '.join(ORDENS_MUNICIPIO)}")
    uf = uf.upper() if uf else None
    linhas = [{"ibge": i, **m} for i, m in ind["municipios"].items() if not uf or m["uf"] == uf]
    if uf and not linhas:
        raise IndicadoresErro(404, f"UF {uf} sem acessos declarados.")
    rotulo, chave = ORDENS_MUNICIPIO[ordem]
    linhas = _ordenar(linhas, chave, asc)
    return {**_meta(ind), "escopo": {"uf": uf} if uf else {"pais": "BR"}, "criterio": rotulo + (" (crescente)" if asc else " (decrescente)"),
            "total": len(linhas), "items": _paginar(linhas, limit, offset)}


GRUPO_DECLARA = ("true", "false", "desconhecido")


def _filtro_grupo_declara(valor) -> Optional[object]:
    """`grupo_declara` com semântica exata (RANKINGS-E2): `true`, `false` ou `desconhecido` (CNPJ sem grupo societário, campo ausente).
    Aceita também bool (chamadas internas). None = sem filtro. O "false" de antes incluía os desconhecidos."""
    if valor is None or valor == "":
        return None
    if isinstance(valor, bool):
        return valor
    v = str(valor).strip().lower()
    if v in ("true", "1"):
        return True
    if v in ("false", "0"):
        return False
    if v == "desconhecido":
        return "desconhecido"
    raise IndicadoresErro(400, f"grupo_declara inválido: {valor}. Use: {' | '.join(GRUPO_DECLARA)}")


def sem_declaracao(om: dict, ind: dict, tipo: str, uf: Optional[str], classe: Optional[str], grupo_declara, limit: int, offset: int) -> dict:
    uf = uf.upper() if uf else None
    gd = _filtro_grupo_declara(grupo_declara)
    meta = {"snapshot_date": om["snapshot_date"], "mes_referencia": om["mes_referencia"], "fonte": om["fonte"], "metodologia": METODOLOGIA,
            "parametros": om["parametros"]}
    if tipo == "parou_de_declarar":
        linhas = [{"cnpj": c, **v} for c, v in ind["parou_de_declarar"].items()]
        if uf:
            # a UF (sede no cadastro SCM) só existe nos snapshots gerados depois da correção; sem ela, recusar em vez de devolver o
            # total nacional rotulado como da UF (RANKINGS-E4)
            if linhas and not any("uf" in r for r in linhas):
                raise IndicadoresErro(400, "este snapshot não tem a UF de quem parou de declarar; consulte sem `uf`.")
            linhas = [r for r in linhas if (r.get("uf") or "") == uf]
        if gd is not None:
            linhas = [r for r in linhas if (r.get("grupo_declara") is None if gd == "desconhecido" else r.get("grupo_declara") is gd)]
        linhas.sort(key=lambda r: (-r["acessos_no_ultimo_mes"], r["cnpj"]))
        return {**meta, "tipo": tipo, "escopo": {"uf": uf} if uf else {"pais": "BR"}, "criterio": "Acessos no último mês declarado (decrescente)",
                "total": len(linhas), "items": _paginar(linhas, limit, offset)}
    if tipo != "outorga_sem_declaracao":
        raise IndicadoresErro(400, "tipo inválido. Use: outorga_sem_declaracao | parou_de_declarar")
    if classe and classe not in CLASSES:
        raise IndicadoresErro(400, f"classe inválida: {classe}. Use: {', '.join(CLASSES)}")
    linhas = [{"cnpj": c, **v} for c, v in om["itens"].items()
              if (not uf or v["uf"] == uf) and (not classe or v["classe"] == classe)
              and (gd is None or (v.get("grupo_declara") is None if gd == "desconhecido" else v.get("grupo_declara") is gd))]
    linhas.sort(key=lambda r: (-(r["usuarios_apnic"] or 0), r["cnpj"]))
    por_uf = om["por_uf"] if not uf else {uf: om["por_uf"].get(uf, {})}
    return {**meta, "tipo": tipo, "escopo": {"uf": uf} if uf else {"pais": "BR"},
            "criterio": "Usuários estimados (APNIC) dos ASNs do CNPJ (decrescente)", "total": len(linhas), "por_uf": por_uf,
            "items": _paginar(linhas, limit, offset)}


def bloco_operadora(ind: Optional[dict], om: Optional[dict], cnpj: str) -> Optional[dict]:
    """Bloco `indicadores` do perfil da operadora: indicadores do mês e, se houver, o fato da ausência de declaração."""
    if not ind:
        return None
    out: dict = {"mes_referencia": ind["mes_referencia"], "metodologia": METODOLOGIA}
    if cnpj in ind["operadoras"]:
        out.update({k: v for k, v in ind["operadoras"][cnpj].items() if k != "ufs"})
    elif cnpj in ind["parou_de_declarar"]:
        out["parou_de_declarar"] = ind["parou_de_declarar"][cnpj]
    if om and cnpj in om["itens"]:
        out["sem_declaracao"] = om["itens"][cnpj]
    return out if len(out) > 2 else None


def bloco_municipio(ind: Optional[dict], ibge: str) -> Optional[dict]:
    if not ind or ibge not in ind["municipios"]:
        return None
    return {"mes_referencia": ind["mes_referencia"], "metodologia": METODOLOGIA, **ind["municipios"][ibge]}


def bloco_uf(ind: Optional[dict], om: Optional[dict], uf: str) -> Optional[dict]:
    if not ind or uf not in ind["ufs"]:
        return None
    out = {"mes_referencia": ind["mes_referencia"], "metodologia": METODOLOGIA, **ind["ufs"][uf]}
    if om:
        out["sem_declaracao"] = om["por_uf"].get(uf) or {"cnpjs_sem_declaracao": 0, "com_usuarios_apnic": 0, "sem_usuarios": 0, "nao_comparavel": 0, "usuarios_apnic": 0, "grupo_declarou": 0, "credenciadas_rede_virtual": 0}
    return out


def _meta_mg(doc: dict) -> dict:
    return {"snapshot_date": doc["snapshot_date"], "mes_referencia": doc["mes_referencia"], "natureza": doc["natureza"], "fonte": doc["fonte"], "limites": doc["limites"], "faixas": doc["faixas"]}


def bloco_mercado_municipio(doc: Optional[dict], ibge: str) -> Optional[dict]:
    """HHI por CNPJ e por grupo do município; `None` sem o artefato ou sem o município."""
    if not doc or ibge not in doc["municipios"]:
        return None
    return {**_meta_mg(doc), **doc["municipios"][ibge]}


def bloco_mercado_uf(doc: Optional[dict], uf: str) -> Optional[dict]:
    """HHI por CNPJ e por grupo da UF e quantos de seus municípios mudam de faixa ao juntar os CNPJs do grupo."""
    if not doc or uf not in doc["ufs"]:
        return None
    muns = [m for m in doc["municipios"].values() if m["uf"] == uf]
    mudam = [m for m in muns if m["faixa_cnpj"] != m["faixa_grupo"]]
    return {**_meta_mg(doc), **doc["ufs"][uf], "municipios": len(muns), "municipios_mudam_de_faixa": len(mudam)}


def bloco_sobreposicao_operadora(doc: Optional[dict], cnpj: str) -> Optional[dict]:
    """As operadoras que mais aparecem nos mesmos municípios que a operadora; presença conjunta, não rivalidade."""
    if not doc or cnpj not in doc["sobreposicao"]:
        return None
    return {**_meta_mg(doc), "concorrentes": doc["sobreposicao"][cnpj]}


FAIXAS = ("competitivo", "moderado", "concentrado")


def _por_faixa(muns: list[dict], chave: str) -> dict:
    """Quantos municípios caem em cada faixa de HHI (`sem_dado` quando o município não tem HHI); as faixas somam o total, nenhum município sai."""
    out = {f: 0 for f in FAIXAS}
    out["sem_dado"] = 0
    for m in muns:
        out[m.get(chave) or "sem_dado"] += 1
    return out


def hhi_nacional_grupo(operadoras: Optional[dict], grupos: Optional[list[dict]]) -> Optional[dict]:
    """HHI do país inteiro (banda larga fixa) por CNPJ e por **grupo econômico inferido**, calculado na leitura.

    `operadoras` é o `operadoras` de `sici_indicadores` (acessos nacionais por CNPJ) e `grupos` o `grupos` de `grupos_societarios`: a mesma regra de grupo de
    `calcular_mercado_grupos` (CNPJs de um grupo que não é `individual` contam como um; os demais valem por si). O HHI não soma entre recortes, por isso parte dos acessos
    nacionais de cada CNPJ, não dos HHI por UF. Lido na requisição, vale também para snapshots publicados antes de o campo existir; `None` sem operadoras ou sem grupos."""
    if not operadoras or grupos is None:
        return None
    grupo_de = {c: g["grupo_id"] for g in grupos if g.get("classificacao") != "individual" for c in g.get("cnpjs", [])}
    por_cnpj = {c: o["acessos"] for c, o in operadoras.items() if o.get("acessos")}
    por_grupo: dict[str, int] = defaultdict(int)
    for c, a in por_cnpj.items():
        por_grupo[grupo_de.get(c, c)] += a
    h_c, h_g = hhi_de_acessos(por_cnpj), hhi_de_acessos(por_grupo)
    if h_c is None or h_g is None:
        return None
    return {"hhi_cnpj": h_c, "hhi_grupo": h_g, "faixa_cnpj": faixa_hhi(h_c), "faixa_grupo": faixa_hhi(h_g), "acessos": sum(por_cnpj.values()),
            "n_cnpjs": len(por_cnpj), "n_grupos": len(por_grupo), "avisos_grupo": avisos(len(por_grupo), com_peso=False),
            "lider_grupo_share": round(100 * max(por_grupo.values()) / sum(por_grupo.values()), 2)}


def resumo_mercado_grupos(doc: dict, hhi_nacional_cnpj: Optional[dict] = None, nacional_grupo: Optional[dict] = None) -> dict:
    """O que o Panorama de mercado mostra: faixas, quantos municípios mudam de faixa e o HHI por UF (sem a lista de municípios).

    PT-23: acrescenta, no país e em cada UF, quantos municípios ficam em cada faixa de HHI local (por CNPJ e por grupo inferido), calculado sobre `municipios` do documento,
    e o HHI nacional por CNPJ (`brasil`, do produto de indicadores) como contraste: o HHI da UF soma operadoras de todos os municípios e não substitui o do município."""
    muns = list(doc["municipios"].values())
    ufs = {}
    for uf, v in doc["ufs"].items():
        mu = [m for m in muns if m["uf"] == uf]
        ufs[uf] = {**v, "municipios": len(mu), "municipios_por_faixa_cnpj": _por_faixa(mu, "faixa_cnpj"), "municipios_por_faixa_grupo": _por_faixa(mu, "faixa_grupo")}
    out = {**_meta_mg(doc), "resumo": {**doc["resumo"], "por_faixa_cnpj": _por_faixa(muns, "faixa_cnpj"), "por_faixa_grupo": _por_faixa(muns, "faixa_grupo")}, "ufs": ufs}
    if hhi_nacional_cnpj:
        out["brasil"] = {"hhi_cnpj": hhi_nacional_cnpj.get("hhi"), "acessos": hhi_nacional_cnpj.get("acessos"), "n_cnpjs": hhi_nacional_cnpj.get("n_operadoras"),
                         "nota": "HHI do mercado fixo do país inteiro por CNPJ (cálculo do projeto, método diferente do local); o município é onde o cliente escolhe a operadora."}
        if nacional_grupo:                                  # inferido; ausente se o snapshot não tem grupos societários
            out["brasil"].update({k: nacional_grupo[k] for k in ("hhi_grupo", "faixa_cnpj", "faixa_grupo", "n_grupos", "lider_grupo_share", "avisos_grupo")})
    return out


def bloco_serie_municipio(doc: Optional[dict], ibge: str) -> Optional[dict]:
    """Série mensal do município: acessos, HHI e a participação das maiores operadoras; `None` se o município não tem série."""
    if not doc or ibge not in doc.get("municipios", {}):
        return None
    return {"snapshot_date": doc["snapshot_date"], "mes_referencia": doc["mes_referencia"], "meses": doc["meses"], "fonte": doc["fonte"], "parametros": doc["parametros"], **doc["municipios"][ibge]}


def _grupo_de_e_nomes(grupos: list[dict], cadastro: dict) -> tuple[dict[str, str], dict[str, str]]:
    """Regra única de unidade de `/mercado/maiores`: grupo com mais de um CNPJ (`grupos_societarios_overview`); o nome é o da maior empresa do grupo."""
    grupo_de, nome_de = {}, {}
    for g in grupos:
        if g.get("tamanho", len(g.get("cnpjs", []))) >= 2:
            maior = max(g["cnpjs"], key=lambda x: (cadastro.get(x["cnpj"]) or {}).get("acessos", 0), default=None)
            nome_de[g["grupo_id"]] = (cadastro.get((maior or {}).get("cnpj")) or {}).get("empresa") or (maior or {}).get("empresa") or g["grupo_id"]
            for x in g["cnpjs"]:
                grupo_de[x["cnpj"]] = g["grupo_id"]
    return grupo_de, nome_de


def maiores(dados: dict, grupos: list[dict], n_ops: int = 8, meses: int = 24, n_unidades: int = 20) -> dict:
    """Os maiores do mercado fixo: a **posição mês a mês** das `n_ops` maiores operadoras de hoje (bump chart) e as `n_unidades` maiores
    empresas-ou-grupos pelo acesso declarado (treemap). A posição é entre TODOS os CNPJs que declararam no mês, não só entre as exibidas. A unidade do
    treemap é o grupo econômico (inferido do quadro societário) quando o CNPJ pertence a um com mais de um CNPJ, senão o próprio CNPJ."""
    series = dados.get("serie_por_cnpj", {})
    cadastro = dados.get("cnpjs", {})
    todos = sorted({l[0] for v in series.values() for l in v})
    janela = todos[-meses:]
    por_mes = {m: {} for m in janela}
    for cnpj, linhas in series.items():
        for mes, acessos, *_ in linhas:
            if mes in por_mes and acessos:
                por_mes[mes][cnpj] = acessos
    ultimo = janela[-1] if janela else None
    maiores_hoje = sorted(por_mes.get(ultimo, {}), key=lambda c: -por_mes[ultimo][c])[:n_ops] if ultimo else []
    ranks = {}
    for m in janela:
        ordem = sorted(por_mes[m], key=lambda c: (-por_mes[m][c], c))
        ranks[m] = {c: i + 1 for i, c in enumerate(ordem)}
    grupo_de, nome_de = _grupo_de_e_nomes(grupos, cadastro)
    por_mes_unidade: dict[str, dict[str, int]] = {m: {} for m in janela}
    cnpjs_da_unidade: dict[str, set[str]] = {}
    for m in janela:
        for c, a in por_mes[m].items():
            u = grupo_de.get(c, c)
            por_mes_unidade[m][u] = por_mes_unidade[m].get(u, 0) + a
            if m == ultimo:
                cnpjs_da_unidade.setdefault(u, set()).add(c)
    ranks_u = {m: {u: i + 1 for i, u in enumerate(sorted(por_mes_unidade[m], key=lambda u: (-por_mes_unidade[m][u], u)))} for m in janela}
    maiores_grupos = sorted(por_mes_unidade.get(ultimo, {}), key=lambda u: (-por_mes_unidade[ultimo][u], u))[:n_ops] if ultimo else []
    por_grupo = [{"id": u, "grupo": u in nome_de, "nome": nome_de.get(u) or (cadastro.get(u) or {}).get("empresa") or u, "cnpjs": len(cnpjs_da_unidade.get(u, ())),
                  "posicao": [ranks_u[m].get(u) for m in janela], "acessos": [por_mes_unidade[m].get(u) for m in janela]} for u in maiores_grupos]
    operadoras = [{"cnpj": c, "empresa": (cadastro.get(c) or {}).get("empresa") or c,
                   "posicao": [ranks[m].get(c) for m in janela], "acessos": [por_mes[m].get(c) for m in janela]} for c in maiores_hoje]
    unidades: dict[str, dict] = {}
    total = 0
    for cnpj, v in cadastro.items():
        ac = v.get("acessos") or 0
        if not ac:
            continue
        total += ac
        chave = grupo_de.get(cnpj, cnpj)
        u = unidades.setdefault(chave, {"id": chave, "grupo": chave in nome_de, "nome": nome_de.get(chave) or v.get("empresa") or cnpj, "acessos": 0, "cnpjs": 0})
        u["acessos"] += ac
        u["cnpjs"] += 1
    top = sorted(unidades.values(), key=lambda u: -u["acessos"])[:n_unidades]
    soma = sum(u["acessos"] for u in top)
    for u in top:
        u["share"] = round(100 * u["acessos"] / total, 2) if total else None
    return {"mes_referencia": ultimo, "meses": janela, "operadoras": operadoras,
            "por_grupo": {"operadoras": por_grupo, "unidades": len(ranks_u.get(ultimo, {})),
                          "aviso": "A composição de cada grupo é a do snapshot atual (quadro societário de hoje) aplicada a todos os meses da série: o que o grupo declarou antes de reunir as empresas aparece somado como se já fossem um só."},
            "unidades": top, "demais": {"acessos": total - soma, "share": round(100 * (total - soma) / total, 2) if total else None, "unidades": len(unidades) - len(top)},
            "total_acessos": total,
            "natureza": "fato (acessos declarados ao SICI) com agrupamento inferido",
            "aviso": "Posição por acessos declarados do mês, entre todos os CNPJs que declararam; não mede receita nem qualidade. O grupo econômico é inferido do quadro societário (Receita Federal) e pode juntar CNPJs que operam separados."}
