# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
`vinculos_contato` — produtor de vínculos por contato em comum (plano-melhoria-vinculos.md, seção 5.4).

Entradas (todas opcionais), em normalized/{date}/summary/:
  anatel_{scm,smp,stfc,seac}.json.gz   e-mail, telefone, endereço e município das outorgas (cadastral)
  receita_cnpj.json.gz                 nomes; receita_cnpj_contatos.json.gz: e-mail, telefones e endereço dos estabelecimentos e `contatos_frequencia` (cadastral)
  rdap_contatos.json.gz                e-mails dos contatos RDAP do ASN (operacional)
  peeringdb_contacts.json.gz           e-mails dos contatos PeeringDB (operacional)
  peeringdb_networks.json.gz           site da rede (só o domínio; operacional)
  registro_br.json.gz                  ASN -> CNPJ
  sici_acessos.json.gz                 nome da empresa (coerência entre domínio e nome)
Saídas:
  summary/vinculos_contato.json.gz     arestas `contato` e `dominio` entre raízes de CNPJ (contrato em core/vinculos.py)
  summary/contatos_frequentes.json.gz  INTERNO, para a revisão: domínios frequentes e contagens agregadas (nunca valor de e-mail ou telefone)

Um contato (e-mail, telefone, endereço, domínio) só vira sinal se passa, em ordem, por: raridade no universo (o e-mail herda a frequência do
seu domínio), frequência na Receita inteira, coerência entre o núcleo do domínio e o nome das empresas, e e-mail gratuito (o domínio nunca
conta; o e-mail exato é só reforço). Termo de escritório só rebaixa a indício. O grau é decidido por par de raízes:
  forte      dois tipos de contato independentes (e-mail/domínio, telefone, endereço), com ao menos um operacional (RDAP, PeeringDB)
             ou um da Receita e outro da Anatel;
  provavel   um sinal que passou nas regras e um reforço (núcleo de nome raro em comum, mesmo município ou até 50 km, e-mail gratuito igual);
  indicio    o resto (sinal sem reforço, termo de escritório, e-mail gratuito sozinho).
Tipo `dominio`: domínio cadastral de uma raiz (outorga, Receita) igual ao domínio operacional de um ASN de outra raiz (RDAP, PeeringDB), em
poucas raízes: provável; forte só com outro tipo de contato (telefone ou endereço) entre as mesmas raízes.

As evidências levam só tipo, fonte, data e frequência: o valor do contato nunca sai daqui.

Uso:
    python -m sources.vinculos_contato.enrich --date 2026-12-01
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from urllib.parse import urlparse

from core import contatos, vinculos
from core.common import configure_logging, data_dir, normalized_path, now_iso, read_json_gz, today_str, write_json_gz

CAMINHO_CENTROIDES = Path(__file__).resolve().parent.parent.parent / "config" / "municipios-centroides.json"

_ANATEL = ("anatel_scm", "anatel_smp", "anatel_stfc", "anatel_seac")
RECEITA = "receita_cnpj"
CADASTRAIS = frozenset({RECEITA, *_ANATEL})
OPERACIONAIS = frozenset({"rdap_contatos", "peeringdb_contacts", "peeringdb_networks"})

#: Parâmetros sem chave em config/vinculos.yaml (valem como padrão; a chave, se existir, vence).
_PADROES = {"max_raizes_token_nome": 5, "km_reforco_municipio": 50, "tamanho_min_token_nome": 4}
#: Palavras de razão social que não identificam ninguém.
_PALAVRAS_COMUNS = {"LTDA", "EIRELI", "EPP", "SERVICOS", "COMUNICACAO", "COMUNICACOES", "MULTIMIDIA", "TELECOMUNICACOES", "TELECOM",
                    "INTERNET", "PROVEDOR", "COMERCIO", "EMPRESA", "BRASIL", "SOLUCOES", "TECNOLOGIA", "INFORMATICA", "REDES", "FIBRA",
                    "OPTICA", "BANDA", "LARGA", "SISTEMAS", "GRUPO", "SOCIEDADE", "ANONIMA", "PARTICIPACOES", "DISTRIBUIDORA"}
#: Domínios que o site de uma rede costuma apontar mas que não são da empresa.
_DOMINIOS_SOCIAIS = {"facebook.com", "instagram.com", "linktr.ee", "wa.me", "whatsapp.com", "linkedin.com", "twitter.com", "x.com",
                     "youtube.com", "google.com", "sites.google.com", "wixsite.com", "wordpress.com", "blogspot.com"}
_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_EVIDENCIA = {"email": "email_comum", "gratuito": "email_comum", "dominio": "dominio_comum", "telefone": "telefone_comum",
              "endereco": "endereco_comum"}


# --- normalização -------------------------------------------------------------------------------------------------------------------

def _compacto(s: str | None) -> str:
    return contatos.norm(s).replace(" ", "")


def emails(texto) -> list[str]:
    """E-mails em minúsculas de um campo que pode trazer vários separados por ponto e vírgula, vírgula ou espaço."""
    out: list[str] = []
    for t in re.split(r"[;,\s]+", str(texto or "").lower()):
        t = t.strip("<>()[]\"'.")
        if _RE_EMAIL.match(t) and t not in out:
            out.append(t)
    return out


def dominio_do_site(url: str | None) -> str:
    u = (url or "").strip()
    if not u:
        return ""
    try:
        host = urlparse(u if "//" in u else "//" + u).hostname or ""
    except ValueError:
        return ""
    return contatos.dominio_registravel(host)


def _telefones(texto) -> list[str]:
    return [t for t in (contatos.telefone(x) for x in re.split(r"[;,/]+", str(texto or ""))) if t]


nucleo_dominio = contatos.nucleo_dominio


def km(a: list[float], b: list[float]) -> float:
    """Distância em km entre dois centroides [lon, lat]."""
    (lo1, la1), (lo2, la2) = a, b
    p1, p2 = math.radians(la1), math.radians(la2)
    h = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lo2 - lo1) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


# --- leitura ------------------------------------------------------------------------------------------------------------------------

class _Universo:
    """Os sinais de cada raiz e os nomes, lidos das fontes que existirem."""

    def __init__(self):
        self.sinais: dict[str, dict[tuple[str, str], set[str]]] = defaultdict(lambda: defaultdict(set))
        self.nomes: dict[str, set[str]] = defaultdict(set)
        self.ibge: dict[str, set[str]] = defaultdict(set)
        self.freq_receita: dict = {}
        self.entradas: dict[str, int] = {}
        self.descartes: Counter = Counter()

    def sinal(self, raiz: str, tipo: str, valor: str, fonte: str) -> None:
        if valor:
            self.sinais[raiz][(tipo, valor)].add(fonte)

    def email(self, raiz: str, texto, fonte: str, gratuitos: set[str]) -> None:
        for e in emails(texto):
            host = e.split("@", 1)[1]
            dom = contatos.dominio_registravel(host)
            if dom in gratuitos or host in gratuitos:
                self.sinal(raiz, "gratuito", e, fonte)   # só o e-mail exato, como reforço; o domínio gratuito nunca conta
                self.descartes["dominio_gratuito_nunca_conta"] += 1
            else:
                self.sinal(raiz, "email", e, fonte)
                self.sinal(raiz, "dominio", dom, fonte)

    def nome(self, raiz: str, *nomes) -> None:
        for n in nomes:
            if contatos.norm(n):
                self.nomes[raiz].add(contatos.norm(n))


def _raiz(cnpj) -> str | None:
    d = re.sub(r"\D", "", str(cnpj or ""))
    return d[:8] if len(d) >= 8 else None


def _ler(base: Path, date_str: str, nome: str, log):
    p = normalized_path(base, date_str, "summary", nome)
    if not p.exists():
        log.info("vinculos_contato: entrada ausente", entrada=nome)
        return None
    return read_json_gz(p) or {}


def _carregar(base: Path, date_str: str, cfg: dict, log) -> _Universo:
    u = _Universo()
    gratuitos = {d.lower() for d in cfg.get("dominios_gratuitos") or []}
    for fonte in _ANATEL:
        doc = _ler(base, date_str, fonte + ".json.gz", log)
        if doc is None:
            continue
        u.entradas[fonte] = 0
        for cnpj, regs in (doc.get("by_cnpj") or {}).items():
            raiz = _raiz(cnpj)
            if not raiz:
                continue
            u.entradas[fonte] += 1
            for r in regs if isinstance(regs, list) else [regs]:
                if not isinstance(r, dict):
                    continue
                u.nome(raiz, r.get("razao_social"), r.get("nome_fantasia"))
                u.email(raiz, r.get("email"), fonte, gratuitos)
                for t in _telefones(r.get("telefone")):
                    u.sinal(raiz, "telefone", t, fonte)
                u.sinal(raiz, "endereco", contatos.chave_endereco(r.get("cep"), r.get("logradouro"), r.get("numero")) or "", fonte)
                if re.fullmatch(r"\d{7}", str(r.get("codigo_ibge") or "")):
                    u.ibge[raiz].add(str(r["codigo_ibge"]))
    rec = _ler(base, date_str, "receita_cnpj.json.gz", log)
    if rec is not None:
        u.entradas[RECEITA] = len(rec.get("estabelecimentos") or {})
        for raiz, e in (rec.get("empresa") or {}).items():
            u.nome(raiz, (e or {}).get("razao"))
        for raiz, ests in (rec.get("estabelecimentos") or {}).items():
            for est in ests:
                u.nome(raiz, est.get("n"))
        # Desde o esquema 3 o contato vem num arquivo à parte (com `c` e `m`); até o esquema 2, nos próprios estabelecimentos. Esquema 1 não tem
        # contato: só não gera sinal.
        if rec.get("arquivo_contatos"):
            rec = None                                   # o cadastro sai da memória antes de o arquivo de contato entrar
            cont = _ler(base, date_str, "receita_cnpj_contatos.json.gz", log) or {}
            por_raiz, u.freq_receita = cont.get("contatos"), cont.get("contatos_frequencia") or {}
        else:
            por_raiz, u.freq_receita = rec.get("estabelecimentos"), rec.get("contatos_frequencia") or {}
        for raiz, ests in (por_raiz or {}).items():
            for est in ests:
                if est.get("m", 1) != 1:
                    # Só a matriz: filial de rede (agência bancária dentro de um tribunal, loja num shopping) divide endereço e telefone
                    # do prédio com outra empresa sem ligação nenhuma (medido em 2026-11-29: bancos, tribunais e supermercados num grupo só).
                    continue
                u.email(raiz, est.get("em"), RECEITA, gratuitos)
                for t in est.get("t") or []:
                    u.sinal(raiz, "telefone", contatos.telefone(t) or "", RECEITA)
                en = est.get("en") or {}
                u.sinal(raiz, "endereco", contatos.chave_endereco(en.get("cep"), f"{en.get('tl') or ''} {en.get('lg') or ''}", en.get("nu")) or "", RECEITA)
    sici = _ler(base, date_str, "sici_acessos.json.gz", log)
    if sici is not None:
        for cnpj, v in (sici.get("cnpjs") or {}).items():
            if _raiz(cnpj):
                u.nome(_raiz(cnpj), (v or {}).get("empresa"))
    reg = _ler(base, date_str, "registro_br.json.gz", log)
    asn_raiz: dict[str, str] = {}
    for a in (reg or {}).get("asns") or []:
        raiz = _raiz(a.get("cnpj"))
        if raiz and a.get("asn") is not None:
            asn_raiz[str(a["asn"])] = raiz
            u.nome(raiz, a.get("name"))
    rdap = _ler(base, date_str, "rdap_contatos.json.gz", log)
    if rdap is not None:
        u.entradas["rdap_contatos"] = 0
        for asn, v in (rdap.get("contatos") or {}).items():
            if asn_raiz.get(str(asn)):
                u.entradas["rdap_contatos"] += 1
                for c in (v or {}).get("contatos") or []:
                    u.email(asn_raiz[str(asn)], c.get("email"), "rdap_contatos", gratuitos)
    pdc = _ler(base, date_str, "peeringdb_contacts.json.gz", log)
    if pdc is not None:
        u.entradas["peeringdb_contacts"] = 0
        for asn, pocs in (pdc.get("contacts") or {}).items():
            if asn_raiz.get(str(asn)):
                u.entradas["peeringdb_contacts"] += 1
                for c in pocs or []:
                    u.email(asn_raiz[str(asn)], c.get("email"), "peeringdb_contacts", gratuitos)
    pdn = _ler(base, date_str, "peeringdb_networks.json.gz", log)
    if pdn is not None:
        u.entradas["peeringdb_networks"] = 0
        for asn, rede in (pdn.get("networks") or {}).items():
            raiz = asn_raiz.get(str(asn))
            if not raiz:
                continue
            u.nome(raiz, (rede or {}).get("name"))
            dom = dominio_do_site((rede or {}).get("website"))
            if dom and dom not in gratuitos and dom not in _DOMINIOS_SOCIAIS:
                u.entradas["peeringdb_networks"] += 1
                u.sinal(raiz, "dominio", dom, "peeringdb_networks")
    return u


# --- regras -------------------------------------------------------------------------------------------------------------------------

def _familia(tipo: str) -> str:
    return "email" if tipo in ("email", "dominio") else tipo


def _freq_receita(freq: dict, tipo: str, *valores: str) -> int | None:
    """Maior contagem da Receita inteira entre as chaves dadas; None sem a contagem (arquivo antigo)."""
    tab = freq.get(tipo) or {}
    achados = [tab[v] for v in valores if v in tab]
    return max(achados) if achados else None


def _termo_escritorio(texto: str, termos: list[str]) -> bool:
    c = _compacto(texto)
    return any(_compacto(t) in c for t in termos if t)


def _tokens_raros(u: _Universo, cfg: dict) -> dict[str, set[str]]:
    """{raiz: tokens de nome que aparecem em poucas raízes}, o IDF alto do plano."""
    comuns = {_compacto(g) for g in cfg.get("termos_genericos_dominio") or []} | {_compacto(p) for p in _PALAVRAS_COMUNS}
    por_raiz = {r: {t for n in nomes for t in n.split() if len(t) >= cfg["tamanho_min_token_nome"] and _compacto(t) not in comuns and not t.isdigit()}
                for r, nomes in u.nomes.items()}
    contagem = Counter(t for ts in por_raiz.values() for t in ts)
    return {r: {t for t in ts if contagem[t] <= cfg["max_raizes_token_nome"]} for r, ts in por_raiz.items()}


def _reforco_municipio(u: _Universo, a: str, b: str, centroides: dict, limite_km: float) -> bool:
    for ca in u.ibge.get(a, ()):
        for cb in u.ibge.get(b, ()):
            if ca == cb or (ca in centroides and cb in centroides and km(centroides[ca], centroides[cb]) <= limite_km):
                return True
    return False


def _sinais_dos_pares(u: _Universo, cfg: dict, raizes_de: dict, descartes: Counter) -> dict[tuple[str, str], list[dict]]:
    """Aplica as regras de raridade, Receita, coerência e escritório a cada contato compartilhado; devolve {(a, b): sinais}."""
    max_contato, max_dominio, max_receita = cfg["max_raizes_contato"], cfg["max_raizes_dominio"], cfg["max_empresas_receita"]
    termos, genericos = cfg.get("termos_escritorio") or [], cfg.get("termos_genericos_dominio") or []
    pares: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for (tipo, valor), raizes in sorted(raizes_de.items()):
        if len(raizes) < 2:
            continue
        dom = contatos.dominio_registravel(valor.split("@", 1)[1] if tipo in ("email", "gratuito") else valor) if tipo != "telefone" and tipo != "endereco" else ""
        if tipo == "email":   # o e-mail herda a frequência do domínio (o funcionário da consultoria atende vários clientes)
            freq, limite = max(len(raizes), len(raizes_de.get(("dominio", dom), ()))), max_contato
            recv = max([x for x in (_freq_receita(u.freq_receita, "email", valor), _freq_receita(u.freq_receita, "dominio", dom)) if x is not None],
                       default=None)
        elif tipo == "dominio":
            freq, limite, recv = len(raizes), max_dominio, _freq_receita(u.freq_receita, "dominio", valor)
        elif tipo == "gratuito":
            freq, limite, recv = len(raizes), max_contato, _freq_receita(u.freq_receita, "email", valor)
        else:
            freq, limite, recv = len(raizes), max_contato, _freq_receita(u.freq_receita, tipo, valor)
        # Domínio da própria marca, usado só por empresas com essa marca no nome (as de um mesmo grupo): a frequência não indica
        # terceiro, porque consultoria e contador não têm o nome do cliente no domínio. Medido em 2026-11-29: o e-mail corporativo da
        # Redfox estava em três raízes (as duas do grupo e a dona do ASN) e o limite de duas descartava o vínculo.
        limite_receita = max_receita
        if tipo in ("email", "dominio"):
            nucleo_m = nucleo_dominio(dom, genericos, cfg["tamanho_min_nucleo_dominio"])
            todos = {r for t in (("email", valor), ("dominio", dom)) for r in raizes_de.get(t, ())} if tipo == "email" else set(raizes)
            if nucleo_m and len(todos) <= cfg["max_raizes_marca"] and all(any(nucleo_m in n.replace(" ", "") for n in u.nomes.get(r, ())) for r in todos):
                limite, limite_receita = max(limite, freq), max(max_receita, cfg["max_raizes_marca"])
        if freq > limite:
            descartes["frequencia_no_universo"] += 1
            continue
        if recv is not None and recv > limite_receita:
            descartes["frequencia_na_receita"] += 1
            continue
        escritorio = tipo in ("email", "dominio") and _termo_escritorio(valor, termos)
        nucleo = nucleo_dominio(dom, genericos, cfg["tamanho_min_nucleo_dominio"]) if tipo in ("email", "dominio") else None
        gerou = False
        for a, b in combinations(sorted(raizes), 2):
            if tipo in ("email", "dominio") and not (nucleo and any(nucleo in n.replace(" ", "") for r in (a, b) for n in u.nomes.get(r, ()))):
                continue   # domínio de terceiro: o núcleo não está no nome de nenhuma das duas
            fa, fb = u.sinais[a][(tipo, valor)], u.sinais[b][(tipo, valor)]
            cruzado = tipo == "dominio" and ((fa <= CADASTRAIS and fb <= OPERACIONAIS) or (fb <= CADASTRAIS and fa <= OPERACIONAIS))
            dos_dois = bool(nucleo) and all(any(nucleo in n.replace(" ", "") for n in u.nomes.get(r, ())) for r in (a, b))
            pares[(a, b)].append({"tipo": tipo, "fam": _familia(tipo), "fontes": fa | fb, "freq": freq, "escritorio": escritorio,
                                  "cruzado": cruzado, "n_raizes": len(raizes), "marca_dos_dois": dos_dois})
            gerou = True
        if not gerou:
            descartes["dominio_sem_relacao_com_o_nome"] += 1
        elif escritorio:
            descartes["termo_de_escritorio_rebaixa_a_indicio"] += 1
    for sinais in pares.values():   # e-mail de escritório rebaixa também o domínio que veio dele
        em = [s for s in sinais if s["tipo"] == "email"]
        if em and all(s["escritorio"] for s in em):
            for s in sinais:
                if s["tipo"] == "dominio" and not s["cruzado"]:
                    s["escritorio"] = True
    return pares


def calcular(u: _Universo, cfg: dict, date_str: str, centroides: dict | None = None) -> tuple[list[dict], dict, dict]:
    """(arestas, métricas, contatos frequentes para a revisão)."""
    centroides = centroides or {}
    raizes_de: dict[tuple[str, str], set[str]] = defaultdict(set)
    for raiz, ss in u.sinais.items():
        for k in ss:
            raizes_de[k].add(raiz)
    descartes: Counter = Counter(u.descartes)
    pares = _sinais_dos_pares(u, cfg, raizes_de, descartes)
    tokens = _tokens_raros(u, cfg)
    dom_asn_max = cfg["dominio_max_raizes_asn"]

    def evidencias(ss: list[dict], dominio_asn: bool = False) -> list[dict]:
        evs, vistos = [], set()
        for s in ss:
            tipo_ev = ("dominio_rdap_asn" if "rdap_contatos" in s["fontes"] else "dominio_peeringdb_asn") if dominio_asn else _EVIDENCIA[s["tipo"]]
            for f in sorted(s["fontes"]):
                if (tipo_ev, f) not in vistos:
                    vistos.add((tipo_ev, f))
                    evs.append({"tipo": tipo_ev, "fonte": f, "data": date_str, "frequencia": s["freq"]})
        return evs

    arestas: list[dict] = []
    for (a, b), sinais in sorted(pares.items()):
        validos = [s for s in sinais if s["tipo"] != "gratuito" and not s["escritorio"] and not s["cruzado"]]
        gratuitos = [s for s in sinais if s["tipo"] == "gratuito"]
        rebaixados = [s for s in sinais if s["escritorio"] and not s["cruzado"] and s["tipo"] != "gratuito"]
        cruzados = [s for s in sinais if s["cruzado"]]
        # O mesmo município não reforça um sinal de endereço: endereço igual já implica o mesmo município (seria contar duas vezes).
        so_endereco = all(s["tipo"] == "endereco" for s in sinais if s["tipo"] != "gratuito")
        reforcos = [r for r, ok in (("nome", bool(tokens.get(a, set()) & tokens.get(b, set()))),
                                    ("municipio", not so_endereco and _reforco_municipio(u, a, b, centroides, cfg["km_reforco_municipio"])),
                                    ("email_gratuito", bool(gratuitos))) if ok]
        if validos or gratuitos or rebaixados:
            fams = {s["fam"] for s in validos}
            fontes_v = set().union(*(s["fontes"] for s in validos)) if validos else set()
            operacional = bool(fontes_v & OPERACIONAIS)
            if len(fams) >= 2 and (operacional or (RECEITA in fontes_v and fontes_v & set(_ANATEL))):
                grau = "forte"
            elif validos and reforcos:
                grau = "provavel"
            else:
                grau = "indicio"
            extra = {"termo_de_escritorio": True} if rebaixados else {}
            arestas.append(vinculos.aresta(a, b, "contato", grau, evidencias(validos + gratuitos + (rebaixados if grau == "indicio" else [])),
                                           reforcos=reforcos, tipos_de_contato=len(fams), operacional=operacional, **extra))
        if cruzados:
            ok = [s for s in cruzados if not s["escritorio"] and s["n_raizes"] <= dom_asn_max]
            if ok:
                outro = any(s["fam"] in ("telefone", "endereco") for s in validos)
                # Sozinho, o domínio do ASN só é provável quando é a marca das duas empresas: na amostra real de 2026-11-29, metade dos
                # casos em que o domínio tinha o nome de um lado só era consultoria de ASN registrando a rede do cliente com o próprio domínio.
                marca = any(s["marca_dos_dois"] for s in ok)
                grau = "forte" if outro else "provavel" if marca else "indicio"
                arestas.append(vinculos.aresta(a, b, "dominio", grau, evidencias(ok, True),
                                               reforcos=reforcos, com_outro_contato=outro, marca_dos_dois=marca))
            elif any(s["escritorio"] for s in cruzados):
                arestas.append(vinculos.aresta(a, b, "dominio", "indicio", evidencias(cruzados, True), termo_de_escritorio=True))
            else:
                descartes["dominio_asn_em_raizes_demais"] += 1
    metricas = {"arestas": {t: {g: sum(1 for x in arestas if x["tipo"] == t and x["grau"] == g) for g in vinculos.GRAUS}
                            for t in ("contato", "dominio")},
                "descartes": dict(sorted(descartes.items())), "raizes_com_sinal": len(u.sinais), "entradas": dict(sorted(u.entradas.items())),
                "frequencia_receita_disponivel": bool(u.freq_receita)}
    return arestas, metricas, _frequentes(u, raizes_de, cfg)


def _frequentes(u: _Universo, raizes_de: dict, cfg: dict) -> dict:
    """Material interno da revisão (plano 5.4, regra 7): domínios frequentes com contagens; e-mails e telefones só em histograma."""
    freq_rec = u.freq_receita.get("dominio") or {}
    dominios = [{"dominio": v, "raizes": len(rs), "empresas_receita": freq_rec.get(v),
                 "termo_de_escritorio": _termo_escritorio(v, cfg.get("termos_escritorio") or [])}
                for (t, v), rs in raizes_de.items() if t == "dominio" and len(rs) > cfg["max_raizes_dominio"]]
    dominios.sort(key=lambda d: (-d["raizes"], d["dominio"]))

    def histograma(tipo: str) -> dict[str, int]:
        c = Counter(min(len(rs), 10) for (t, _), rs in raizes_de.items() if t == tipo and len(rs) > cfg["max_raizes_contato"])
        return {(str(k) if k < 10 else "10+"): n for k, n in sorted(c.items())}
    return {"dominios": dominios,
            "contatos_acima_do_limite_por_numero_de_raizes": {t: histograma(t) for t in ("email", "telefone", "endereco")}}


# --- execução -----------------------------------------------------------------------------------------------------------------------

def _config(caminho=None) -> dict:
    todo = vinculos.carregar_config(caminho)
    cfg = {**_PADROES, **(todo.get("contato") or {})}
    cfg["dominio_max_raizes_asn"] = (todo.get("dominio") or {}).get("max_raizes_dominio_asn", 2)
    cfg.setdefault("max_raizes_marca", 6)
    return cfg


def ler_centroides() -> dict:
    try:
        return json.loads(CAMINHO_CENTROIDES.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def run(date_str: str, base: Path, log, config: dict | None = None, centroides: dict | None = None) -> dict:
    cfg = config or _config()
    u = _carregar(base, date_str, cfg, log)
    if not u.entradas:
        log.warning("vinculos_contato: nenhuma entrada disponível; o produtor grava lista vazia", data=date_str)
    arestas, metricas, frequentes = calcular(u, cfg, date_str, ler_centroides() if centroides is None else centroides)
    dst = vinculos.gravar_produtor(base, date_str, "contato", arestas, fontes={f: date_str for f in sorted(u.entradas)}, metricas=metricas)
    write_json_gz(normalized_path(base, date_str, "summary", "contatos_frequentes.json.gz"),
                  {"snapshot_date": date_str, "generated_at": now_iso(), "uso": "interno: revisão dos contatos frequentes; não publicar",
                   "limite_dominio": cfg["max_raizes_dominio"], **frequentes})
    log.info("vinculos_contato: gravado", caminho=str(dst), arestas=len(arestas), por_tipo=metricas["arestas"], descartes=metricas["descartes"])
    return {"arestas": arestas, "metricas": metricas}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="`vinculos_contato` — vínculos entre empresas por contato em comum")
    parser.add_argument("--date", default=today_str())
    args = parser.parse_args(argv)
    log = configure_logging()
    try:
        run(args.date, data_dir(), log)
    except Exception:
        log.exception("unexpected error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
