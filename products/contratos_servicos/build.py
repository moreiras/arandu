# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Quem vende conectividade e telecom ao poder público, por classe de serviço, UF, região e esfera.

Entrada: `normalized/{date}/summary/siasg_contratos.json.gz` (a mesma do produto `contratos`: resultados de itens da Lei 14.133 do Compras.gov.br por raiz de CNPJ) e, de `published/{date}/`, o que
só este projeto cruza com a compra pública: `grupos_societarios.json.gz` (grupo econômico), os documentos de ASN (`cnpj` do titular), `ixps/{code}.json` (`asn_direct`, sessão própria no route server do PTT) e
`sici_municipios.json.gz` (acessos de banda larga fixa por município). Saídas: `contratos/servicos.json.gz` (contagens nacionais, por classe, região, UF e esfera, sem nome de ninguém) e
`contratos/ufs.json.gz` (por UF, as empresas que venderam telecom a órgãos da UF e os grupos econômicos, sem valor por fornecedor). Parâmetros em `config/contratos_servicos.yaml`.

Conta contratações, não participação de mercado: a contratação é o conjunto de itens de uma compra (`_contratacoes` de `products.contratos.build`) e vale uma vez, mesmo com itens de duas empresas. A classe de serviço é inferida
por regra sobre o objeto (`core.contratos_classes`). A unidade é o grupo econômico (membros fortes e prováveis; raiz sem grupo é a própria unidade) e as contagens só com vínculo de fato e de grau forte saem ao lado.

Uso:
    python -m products.contratos_servicos.build --date 2026-12-01
    python -m products.contratos_servicos.build --retropreencher        # datas publicadas que têm os insumos e ainda não têm o arquivo
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Optional

import yaml

from core import contratos_classes, siasg
from core.cetic_microdados import REGIOES_UF
from core.common import configure_logging, data_dir, normalized_path, now_iso, published_path, today_str
from core.jsonio import carregar_json_gz, gravar_json_gz
from products.contratos.build import _contratacoes, _nomes
from products.influencia_ptt.build import _documentos_asn

_CONFIG = Path(__file__).resolve().parent.parent.parent / "config"
ARQUIVO = "contratos/servicos.json.gz"
ARQUIVO_UFS = "contratos/ufs.json.gz"
RECORTES = ("telecom", "conectividade", "fora_telecom", "nao_classificada")
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
SEM_DETALHE = "nao_detalhada"
LIMITES = (
    "Só contratações realizadas no sistema Compras.gov.br (órgãos federais e os estaduais e municipais que o usam); contratação publicada no PNCP por outra plataforma não aparece.",
    "Só o CNPJ de matriz de cada raiz foi consultado: contrato em nome de filial não aparece.",
    "O universo consultado é o de empresas de telecomunicações (outorga na Anatel, acessos no SICI ou CNAE 61): fornecedor de telecom fora desse universo não aparece.",
    "A esfera federal está sobre-representada: os órgãos federais usam o Compras.gov.br quase todos, os estaduais e municipais só em parte.",
    "A UF é a do órgão comprador, não a do local de entrega do serviço.",
    "São contagens de contratações, não participação de mercado: o número de contratações não mede receita nem quota de mercado.",
    "A classe de serviço vem de regra automática sobre o objeto da contratação e erra (ver `classificacao.avaliacao`); contratação sem detalhe ou sem objeto fica em `nao_classificada` e é contada à parte.",
    "O grupo econômico é inferido e tem grau; as contagens só com vínculo de fato e de grau forte saem ao lado.",
    "Sessão própria é a vista no route server do PTT do IX.br; acordo bilateral sem sessão com o route server não aparece.",
    "Ausência não é zero: fornecedor não lido pelo rodízio da coleta, ou fora do universo, não tem número.",
)
METODO = {
    "contratacao": "O conjunto dos itens não cancelados de uma compra (número da contratação); vale uma vez mesmo que os itens sejam de empresas diferentes. Valor é a soma do homologado dos itens, sem correção.",
    "classe": "Classe principal do objeto por regra (`core.contratos_classes`): telecom é toda classe que não é `fora_telecom` nem `nao_classificada`; conectividade é a contratação que tem alguma classe do grupo de conectividade.",
    "unidade": "Grupo econômico da raiz de CNPJ (membros fortes e prováveis); raiz sem grupo é a própria unidade. As contagens `fortes` só consideram a raiz como parte do grupo quando o vínculo é de fato e de grau forte.",
    "uf": "UF do órgão comprador (detalhe da contratação; na falta, a unidade de compra da tabela UASG). Contratação sem UF não entra nos recortes territoriais e é contada em `cobertura`.",
    "fornecedores": "Em `ufs`, toda raiz com ao menos uma contratação de telecom de órgão da UF, em ordem alfabética pelo nome da empresa; não há valor por fornecedor.",
    "cruzamentos": "ASN: o do titular (documento do ASN) e o declarado no SICI com o mesmo CNPJ. PTT: aquele em que algum ASN da raiz é vizinho direto do route server. Acessos na UF: banda larga fixa declarada ao SICI pela raiz em municípios da UF.",
}


def carregar_parametros(caminho: Optional[Path] = None) -> dict:
    return yaml.safe_load((caminho or _CONFIG / "contratos_servicos.yaml").read_text(encoding="utf-8")) or {}


def _r2(v: float) -> float:
    return round(v, 2)


def _mediana(valores: list[float]) -> Optional[float]:
    return _r2(statistics.median(valores)) if valores else None


def _ordem_esfera(par: dict):
    ordem = {e: i for i, e in enumerate(par.get("esferas") or [])}
    return lambda e: (ordem.get(e, len(ordem)), e)


class Grupos:
    """Grupo econômico de cada raiz: {raiz: (grupo_id, grau)} e os membros de cada grupo."""

    def __init__(self, grupos_doc: Optional[dict]) -> None:
        self.de: dict[str, tuple[str, str]] = {}
        self.membros: dict[str, list[str]] = {}
        for g in (grupos_doc or {}).get("grupos") or []:
            gid = g.get("grupo_id")
            if not gid:
                continue
            for m in g.get("membros") or []:
                if m.get("cnpj_basico"):
                    self.de[m["cnpj_basico"]] = (gid, m.get("grau") or "")
                    self.membros.setdefault(gid, []).append(m["cnpj_basico"])

    def unidade(self, raiz: str) -> str:
        return self.de[raiz][0] if raiz in self.de else raiz

    def unidade_forte(self, raiz: str) -> str:
        g = self.de.get(raiz)
        return g[0] if g and g[1] == "forte" else raiz

    def provavel(self, raiz: str) -> bool:
        g = self.de.get(raiz)
        return bool(g) and g[1] != "forte"


class _Soma:
    """Contagens de um conjunto de contratações: cada contratação entra uma vez."""

    __slots__ = ("g", "contratacoes", "itens", "orgaos", "raizes", "unidades", "fortes", "valores")

    def __init__(self, grupos: Grupos) -> None:
        self.g = grupos
        self.contratacoes = self.itens = 0
        self.orgaos: set[str] = set()
        self.raizes: set[str] = set()
        self.unidades: set[str] = set()
        self.fortes: set[str] = set()
        self.valores: list[float] = []

    def add(self, c: dict) -> None:
        self.contratacoes += 1
        self.itens += c["itens"]
        self.valores.append(c["valor"])
        if c["org"]:
            self.orgaos.add(c["org"])
        for r in c["raizes"]:
            self.raizes.add(r)
            self.unidades.add(self.g.unidade(r))
            self.fortes.add(self.g.unidade_forte(r))

    def valor(self) -> float:
        return _r2(sum(self.valores))

    def basico(self) -> dict:
        return {"contratacoes": self.contratacoes, "itens": self.itens, "orgaos": len(self.orgaos), "fornecedores": len(self.raizes), "valor": self.valor(),
                "valor_mediano_por_contratacao": _mediana(self.valores)}

    def nacional(self) -> dict:
        b = self.basico()
        return {**{k: b[k] for k in ("contratacoes", "itens", "orgaos", "fornecedores")}, "grupos": len(self.unidades), "grupos_fortes": len(self.fortes),
                "valor": b["valor"], "valor_mediano_por_contratacao": b["valor_mediano_por_contratacao"]}


def contratacoes_unicas(doc: dict) -> dict[str, dict]:
    """Contratações não canceladas de todas as raízes, uma por número de compra: itens e valor somados, e em `raizes` o que cada empresa vendeu nela.

    Funciona com o normalizado em formato antigo (objeto truncado, sem `v`): a classe sai do objeto que houver."""
    compras, uasg = doc.get("compras") or {}, doc.get("uasg") or {}
    por: dict[str, dict] = {}
    for raiz, reg in sorted((doc.get("fornecedores") or {}).items()):
        validos = [i for i in reg.get("itens") or [] if i.get("sit") != siasg.CANCELADO]
        for numero, c in _contratacoes(validos, compras, uasg).items():
            u = por.setdefault(numero, {"itens": 0, "valor": 0.0, "data": c["data"], "uf": c["uf"], "org": c["org"], "esfera": c["esfera"], "classe": c["classe"], "classes": c["classes"],
                                        "marcadores": c["marcadores"], "raizes": {}})
            u["itens"] += c["itens"]
            u["valor"] += c["valor"]
            if c["data"] and (not u["data"] or c["data"] > u["data"]):
                u["data"] = c["data"]
            u["uf"], u["org"] = u["uf"] or c["uf"], u["org"] or c["org"]
            u["raizes"][raiz] = {"itens": c["itens"], "valor": c["valor"], "data": c["data"], "cnpj": reg.get("cnpj")}
    for u in por.values():
        u["esfera"] = u["esfera"] or SEM_DETALHE
        u["uf"] = u["uf"] if u["uf"] in REGIOES_UF else None
        u["telecom"] = contratos_classes.eh_telecom(u["classe"])
        u["conectividade"] = contratos_classes.eh_conectividade(u["classes"])
    return por


def _recortes(c: dict) -> list[str]:
    out = ["telecom"] if c["telecom"] else [c["classe"]]
    return out + (["conectividade"] if c["conectividade"] else [])


def _servicos(por: dict[str, dict], grupos: Grupos, par: dict) -> dict:
    nac = {r: _Soma(grupos) for r in RECORTES}
    classes: dict[str, _Soma] = {}
    marc = {k: 0 for k in contratos_classes.rotulos_marcadores()}
    uf_tel, uf_con, uf_todas = (defaultdict(lambda: _Soma(grupos)) for _ in range(3))
    reg_tel, reg_con, reg_todas = (defaultdict(lambda: _Soma(grupos)) for _ in range(3))
    linhas: dict[tuple, _Soma] = {}
    for c in por.values():
        for r in _recortes(c):
            nac[r].add(c)
        classes.setdefault(c["classe"], _Soma(grupos)).add(c)
        for m in c["marcadores"]:
            marc[m] = marc.get(m, 0) + 1
        uf = c["uf"]
        if not uf:
            continue
        reg = REGIOES_UF[uf]
        uf_todas[uf].add(c)
        reg_todas[reg].add(c)
        linhas.setdefault((uf, c["esfera"], c["classe"]), _Soma(grupos)).add(c)
        if c["telecom"]:
            uf_tel[uf].add(c)
            reg_tel[reg].add(c)
        if c["conectividade"]:
            uf_con[uf].add(c)
            reg_con[reg].add(c)

    def territorio(chave: str, nome: str, todas: dict, tel: dict, con: dict) -> dict:
        vazio = _Soma(grupos)
        out = []
        for k in sorted(todas):
            t, c = tel.get(k, vazio), con.get(k, vazio)
            v = c.valor()
            out.append({chave: k, **({"regiao": REGIOES_UF[k]} if chave == "uf" else {}), "contratacoes_telecom": t.contratacoes, "contratacoes_conectividade": c.contratacoes,
                        "orgaos_conectividade": len(c.orgaos), "fornecedores_conectividade": len(c.raizes), "grupos_conectividade": len(c.unidades),
                        "grupos_conectividade_fortes": len(c.fortes), "valor_conectividade": v,
                        "maior_contratacao_parcela_do_valor": round(max(c.valores) / v, 4) if c.valores and v > 0 else None})
        return {nome: out}

    ordem_esfera = _ordem_esfera(par)
    ordenadas = sorted(linhas.items(), key=lambda kv: (kv[0][0], ordem_esfera(kv[0][1]), kv[0][2]))
    return {"nacional": {r: nac[r].nacional() for r in RECORTES},
            "por_classe": [{"classe": k, **s.basico()} for k, s in sorted(classes.items())],
            "marcadores": {k: {"contratacoes": v} for k, v in marc.items()},
            **territorio("regiao", "por_regiao", reg_todas, reg_tel, reg_con),
            **territorio("uf", "por_uf", uf_todas, uf_tel, uf_con),
            "linhas": [{"uf": uf, "regiao": REGIOES_UF[uf], "esfera": e, "classe": cl, **{k: b[k] for k in ("contratacoes", "itens", "orgaos", "fornecedores", "valor")}}
                       for (uf, e, cl), s in ordenadas for b in (s.basico(),)]}


def _chave_nome(nome: Optional[str], raiz: str) -> tuple:
    return (nome is None, contratos_classes.normalizar(nome), raiz)


def _soma_do_grupo(grupos: Grupos, raizes: list[str], forn: dict[str, dict]) -> tuple[_Soma, _Soma]:
    """(telecom, conectividade) das contratações das raízes, cada contratação uma vez mesmo que duas raízes do grupo tenham itens nela."""
    tel, con = _Soma(grupos), _Soma(grupos)
    vistas: set[int] = set()
    for r in raizes:
        for c in forn[r]["compras"]:
            if id(c) not in vistas:
                vistas.add(id(c))
                tel.add(c)
                if c["conectividade"]:
                    con.add(c)
    return tel, con


def _ufs(por: dict[str, dict], grupos: Grupos, nomes: dict[str, str], asns_raiz: dict[str, set[int]], diretos: dict[str, set[int]],
         acessos: dict[str, dict[str, int]], par: dict) -> dict:
    ordem_esfera = _ordem_esfera(par)
    teto = int(par.get("asns_grupo_max") or 50)
    ptts_de = lambda asns: sorted(c for c, d in diretos.items() if asns & d)       # noqa: E731
    por_uf: dict[str, list[dict]] = defaultdict(list)
    for c in por.values():
        if c["uf"]:
            por_uf[c["uf"]].append(c)
    saida = {}
    for uf in sorted(por_uf):
        cs = por_uf[uf]
        tel, con = _Soma(grupos), _Soma(grupos)
        esfera: dict[str, tuple[_Soma, _Soma]] = {}
        classe: dict[str, _Soma] = {}
        forn: dict[str, dict] = {}
        for c in cs:
            if not c["telecom"]:
                continue
            tel.add(c)
            e = esfera.setdefault(c["esfera"], (_Soma(grupos), _Soma(grupos)))
            e[0].add(c)
            classe.setdefault(c["classe"], _Soma(grupos)).add(c)
            if c["conectividade"]:
                con.add(c)
                e[1].add(c)
            for raiz, v in c["raizes"].items():
                f = forn.setdefault(raiz, {"cnpj": v["cnpj"], "telecom": 0, "conect": 0, "orgaos": set(), "esferas": set(), "classes": set(), "marcadores": set(), "ultimo": None, "compras": []})
                f["telecom"] += 1
                f["conect"] += 1 if c["conectividade"] else 0
                if c["org"]:
                    f["orgaos"].add(c["org"])
                f["esferas"].add(c["esfera"])
                f["classes"].add(c["classe"])
                f["marcadores"].update(c["marcadores"])
                if v["data"] and (not f["ultimo"] or v["data"] > f["ultimo"]):
                    f["ultimo"] = v["data"]
                f["compras"].append(c)
        fornecedores = []
        for raiz, f in forn.items():
            g = grupos.de.get(raiz)
            asns = asns_raiz.get(raiz, set())
            ac = (acessos.get(raiz) or {}).get(uf)
            fornecedores.append({"raiz": raiz, "cnpj": f["cnpj"], "empresa": nomes.get(raiz), "grupo_id": g[0] if g else None, "vinculo_provavel": grupos.provavel(raiz), "asns": sorted(asns),
                                 "ptts": ptts_de(asns), "acessos_uf": ac if ac else None, "contratacoes_telecom": f["telecom"], "contratacoes_conectividade": f["conect"], "orgaos": len(f["orgaos"]),
                                 "esferas": sorted(f["esferas"], key=ordem_esfera), "classes": sorted(f["classes"]), "marcadores": sorted(f["marcadores"]), "ultimo_resultado": f["ultimo"]})
        fornecedores.sort(key=lambda x: _chave_nome(x["empresa"], x["raiz"]))
        lista = []
        for gid in sorted({x["grupo_id"] for x in fornecedores if x["grupo_id"]}):
            membros = [x["raiz"] for x in fornecedores if x["grupo_id"] == gid]
            if len(membros) < 2 and len(grupos.membros.get(gid, ())) < 2:
                continue
            asns = set().union(*(asns_raiz.get(r, set()) for r in grupos.membros.get(gid, membros)))
            fortes = {r for r in membros if not grupos.provavel(r)}
            tg, cg = _soma_do_grupo(grupos, membros, forn)
            tf, cf = _soma_do_grupo(grupos, sorted(fortes), forn)
            lista.append({"grupo_id": gid, "empresas": len(membros), "asns": sorted(asns)[:teto], "asns_total": len(asns), "ptts": ptts_de(asns), "contratacoes_telecom": tg.contratacoes,
                          "contratacoes_conectividade": cg.contratacoes, "orgaos": len(tg.orgaos), "vinculo_provavel": any(grupos.provavel(r) for r in membros),
                          "fortes": {"empresas": len(fortes), "contratacoes_telecom": tf.contratacoes, "contratacoes_conectividade": cf.contratacoes, "orgaos": len(tf.orgaos)}})
        resumo = {"contratacoes_telecom": tel.contratacoes, "contratacoes_conectividade": con.contratacoes, "orgaos_conectividade": len(con.orgaos), "fornecedores_conectividade": len(con.raizes),
                  "grupos_conectividade": len(con.unidades), "grupos_conectividade_fortes": len(con.fortes),
                  "por_esfera": [{"esfera": e, "contratacoes_telecom": t.contratacoes, "contratacoes_conectividade": k.contratacoes, "orgaos_conectividade": len(k.orgaos),
                                  "fornecedores_conectividade": len(k.raizes)} for e, (t, k) in sorted(esfera.items(), key=lambda kv: ordem_esfera(kv[0]))],
                  "por_classe": [{"classe": k, "contratacoes": s.contratacoes, "orgaos": len(s.orgaos), "fornecedores": len(s.raizes)} for k, s in sorted(classe.items())]}
        saida[uf] = {"regiao": REGIOES_UF[uf], "resumo": resumo, "fornecedores": fornecedores, "grupos": lista}
    return saida


def calcular(doc: dict, nomes: dict[str, str], grupos_doc: Optional[dict], asns_raiz: dict[str, set[int]], diretos: dict[str, set[int]], acessos: dict[str, dict[str, int]],
             par: Optional[dict] = None) -> tuple[dict, dict, dict]:
    """(servicos, ufs, cobertura). Função pura sobre o normalizado de `siasg_contratos` e os insumos já lidos.

    `asns_raiz`: {raiz: ASNs}; `diretos`: {PTT: ASNs com sessão própria}; `acessos`: {raiz: {UF: acessos SICI de banda larga fixa}}."""
    par = par or carregar_parametros()
    grupos = Grupos(grupos_doc)
    por = contratacoes_unicas(doc)
    servicos = _servicos(por, grupos, par)
    ufs = _ufs(por, grupos, nomes, asns_raiz, diretos, acessos, par)
    faixas = doc.get("faixas") or {}
    cobertura = {"raizes_no_universo": len(faixas), "raizes_com_leitura": len(doc.get("fornecedores") or {}), "raizes_com_contratacao": len({r for c in por.values() for r in c["raizes"]}),
                 "contratacoes": len(por), "contratacoes_com_uf": sum(1 for c in por.values() if c["uf"]), "contratacoes_sem_uf": sum(1 for c in por.values() if not c["uf"]),
                 "contratacoes_nao_classificadas": sum(1 for c in por.values() if c["classe"] == contratos_classes.NAO_CLASSIFICADA),
                 "contratacoes_com_esfera": sum(1 for c in por.values() if c["esfera"] != SEM_DETALHE)}
    return servicos, ufs, cobertura


def _acessos_sici(municipios: dict) -> tuple[dict[str, dict[str, int]], dict[int, str], dict[str, str]]:
    """({raiz: {UF: acessos}}, {ASN declarado: CNPJ}, {raiz: nome no SICI})."""
    acessos: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    do_sici: dict[int, str] = {}
    nome_de: dict[str, str] = {}
    for m in municipios.values():
        for op in m.get("operadores") or []:
            cnpj = str(op.get("cnpj") or "")
            if not cnpj:
                continue
            for a in op.get("asns") or []:
                do_sici[int(a)] = cnpj
            if op.get("empresa"):
                nome_de.setdefault(cnpj[:8], op["empresa"])
            if int(op.get("acessos") or 0) > 0 and m.get("uf"):
                acessos[cnpj[:8]][m["uf"]] += int(op["acessos"])
    return {r: dict(v) for r, v in acessos.items()}, do_sici, nome_de


def _nomes_publicados(base: Path, date_str: str) -> dict[str, str]:
    """Nome da empresa por raiz, o mesmo que o produto `contratos` publicou (`contratos/operadoras.json.gz`, que roda antes). Evita reabrir o cadastro inteiro da Receita
    (`receita_cnpj.json.gz` ocupa perto de 2 GiB em memória, medido em 2026-12-05); só na falta do arquivo publicado é que se recorre a ele."""
    ops = carregar_json_gz(published_path(base, date_str) / "contratos" / "operadoras.json.gz")
    if ops and ops.get("operadoras"):
        return {r: o["nome"] for r, o in ops["operadoras"].items() if o.get("nome")}
    return _nomes(base, date_str)


def insumos_publicados(base: Path, date_str: str) -> dict:
    """O que o projeto cruza com a compra pública, lido do publicado da data: `sici` (documento), `acessos` ({raiz: {UF: acessos}}), `nome_sici` ({raiz: nome}),
    `grupos_doc`, `asns_raiz` ({raiz: ASNs}, do titular do documento do ASN e do declarado no SICI) e `diretos` ({PTT: ASNs com sessão própria no route server}).
    Usado também por `pncp_servicos`."""
    pub = published_path(base, date_str)
    sici = carregar_json_gz(pub / "sici_municipios.json.gz") or {}
    acessos, do_sici, nome_sici = _acessos_sici(sici.get("municipios") or {})
    grupos_doc = carregar_json_gz(pub / "grupos_societarios.json.gz")
    cnpj_de = {int(a): str(d["cnpj"]) for a, d in _documentos_asn(base, date_str, set(do_sici)) if d.get("cnpj")}
    for a, c in do_sici.items():                              # o CNPJ declarado no SICI vale mesmo se o documento do ASN não trouxer o titular
        cnpj_de.setdefault(a, c)
    asns_raiz: dict[str, set[int]] = defaultdict(set)
    for a, c in cnpj_de.items():
        asns_raiz[c[:8]].add(a)
    diretos: dict[str, set[int]] = {}
    idx_p = pub / "ixps" / "index.json"
    for e in (json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else []):
        p = pub / "ixps" / f"{e['code']}.json"
        d = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        fam = [d.get(f) or {} for f in ("v6", "v4")]
        if any("asn_direct" in f for f in fam):
            diretos[e["code"]] = {int(a) for f in fam for a in f.get("asn_direct") or []}
    return {"sici": sici, "acessos": acessos, "nome_sici": nome_sici, "grupos_doc": grupos_doc, "asns_raiz": dict(asns_raiz), "diretos": diretos}


def publicar_contratos_servicos(base: Path, date_str: str, log, par: Optional[dict] = None) -> dict:
    par = par or carregar_parametros()
    doc = carregar_json_gz(normalized_path(base, date_str, "summary") / "siasg_contratos.json.gz")
    if not doc:
        log.info("siasg_contratos.json.gz ausente: contratos_servicos não gerado", date=date_str)
        return {}
    pub = published_path(base, date_str)
    ins = insumos_publicados(base, date_str)
    sici, acessos, nome_sici, grupos_doc, asns_raiz, diretos = (ins[k] for k in ("sici", "acessos", "nome_sici", "grupos_doc", "asns_raiz", "diretos"))
    raizes = set((doc.get("fornecedores") or {}))
    nomes = {**{r: n for r, n in nome_sici.items() if r in raizes}, **_nomes_publicados(base, date_str)}      # a Receita primeiro; o SICI só onde ela não traz razão (empresário individual)
    servicos, ufs, cobertura = calcular(doc, nomes, grupos_doc, dict(asns_raiz), diretos, acessos, par)
    insumos = {"grupos_societarios": bool((grupos_doc or {}).get("grupos")), "asns_de_raizes_fornecedoras": sum(1 for r in raizes if asns_raiz.get(r)), "ptts_com_sessoes": len(diretos),
               "sici": bool(sici.get("municipios")), "sici_mes_referencia": sici.get("mes_referencia")}
    meta = {"snapshot_date": date_str, "generated_at": now_iso(), "coletado_em": doc.get("fetched_at"), "natureza": "inferido", "metodo_versao": par.get("metodo_versao"),
            "fonte": {"nome": "Compras.gov.br (dados abertos), Lei 14.133", "url": doc.get("fonte") or siasg.FONTE_URL, "api": doc.get("api"), "licenca": siasg.LICENCA,
                      "consultado_em": (doc.get("fetched_at") or "")[:10] or date_str},
            "licenca": siasg.LICENCA, "aviso": "Contagens de contratações do poder público por classe de serviço (inferida do objeto), não participação de mercado nem valor pago. Cada contratação é um resultado de compra realizado no "
            "Compras.gov.br, consultado na data indicada; o valor é o homologado nos itens, sem itens cancelados e sem correção.",
            "limites": LIMITES, "metodo": METODO, "cobertura": cobertura, "classificacao": contratos_classes.metadados(), "insumos": insumos}
    destino = pub / "contratos"
    destino.mkdir(parents=True, exist_ok=True)
    _gravar(destino / "servicos.json.gz", {**meta, "regioes": list(REGIOES), **servicos})
    _gravar(destino / "ufs.json.gz", {**meta, "ordem": "alfabética pelo nome da empresa", "criterio_fornecedor": "raiz de CNPJ com ao menos uma contratação de telecom de órgão da UF", "ufs": ufs})
    log.info("contratos_servicos written", date=date_str, ufs=len(ufs), contratacoes=cobertura["contratacoes"], **{f"insumo_{k}": v for k, v in insumos.items()})
    return {"ufs": len(ufs), "contratacoes": cobertura["contratacoes"]}


def _gravar(destino: Path, doc: dict) -> None:
    """Escrita atômica: grava ao lado e troca."""
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        gravar_json_gz(tmp, doc)
        tmp.replace(destino)
    finally:
        if tmp.exists():
            tmp.unlink()


def datas_para_retropreencher(base: Path) -> list[str]:
    """Datas publicadas que têm o normalizado de `siasg_contratos` e os insumos (grupos, SICI, índice de PTTs) e ainda não têm o arquivo. Aditivo: nada do que já existe é tocado."""
    raiz = base / "published"
    return sorted(d.name for d in raiz.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "ixps" / "index.json").exists() and (d / "sici_municipios.json.gz").exists()
                  and (d / "grupos_societarios.json.gz").exists() and (normalized_path(base, d.name, "summary") / "siasg_contratos.json.gz").exists()
                  and not (d / ARQUIVO).exists()) if raiz.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Quem vende conectividade e telecom ao poder público, por classe, UF, região e esfera")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produto é sempre recalculado")
    p.add_argument("--retropreencher", action="store_true", help="gera os arquivos nas datas já publicadas que têm os insumos e ainda não os têm (aditivo)")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    datas = datas_para_retropreencher(base) if a.retropreencher and not a.date else [a.date or today_str()]
    falhou = False
    for d in datas:
        try:
            publicar_contratos_servicos(base, d, log)
        except Exception:
            log.exception("falha no cálculo dos contratos por classe de serviço", date=d)
            falhou = True
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
