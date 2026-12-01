# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Domínios e CNPJs dos sinais de vínculo (plano-melhoria-vinculos.md, F4): validação do CNPJ pelo dígito verificador, extração de CNPJ de
texto, domínio registrável de e-mail ou URL e o universo de domínios corporativos das outorgas, dos contatos RDAP de ASN e do PeeringDB.

Nada daqui grava e-mail: o universo devolve só domínios.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable, Optional
from urllib.parse import urlsplit

from core import rodizio

#: Candidato a CNPJ no texto (formatado ou só dígitos).
_CNPJ_RE = re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/?\d{4}-?\d{2}\b")
_PALAVRA_CNPJ = re.compile(r"cnpj\W{0,12}$", re.I)
_SO_DIGITOS = re.compile(r"\D")

#: Categorias de segundo nível de `.br` em que o domínio registrável tem três rótulos (`empresa.com.br`). Lista das mais usadas por
#: empresas; o que não está aqui conta como `.br` de dois rótulos (`empresa.br`).
SLD_BR = frozenset({"com", "net", "org", "ind", "eti", "tur", "art", "blog", "edu", "emp", "eco", "esp", "far", "fnd", "inf", "mus", "ong",
                    "pro", "psc", "rec", "srv", "tmp", "tv", "vet", "wiki", "adm", "adv", "agr", "arq", "bio", "cim", "cng", "cnt", "coop",
                    "ecn", "eng", "etc", "fot", "fst", "ggf", "jor", "lel", "mat", "med", "mp", "odo", "ppg", "qsl", "slg", "taxi", "teo",
                    "trd", "zlg", "gov", "mil", "jus", "leg"})
#: Governo e instituições públicas: o titular é órgão público, não operadora; não entram no universo.
_PUBLICOS = ("gov.br", "jus.br", "leg.br", "mil.br", "mp.br", "edu.br")
_HOST_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")

_OUTORGAS = ("anatel_scm.json.gz", "anatel_smp.json.gz", "anatel_stfc.json.gz", "anatel_seac.json.gz")


def digitos(valor) -> str:
    return _SO_DIGITOS.sub("", str(valor or ""))


def cnpj_valido(valor) -> Optional[str]:
    """Os 14 dígitos do CNPJ se o dígito verificador confere (e não é sequência repetida); senão None. Aceita máscara."""
    d = digitos(valor)
    if len(d) != 14 or len(set(d)) == 1:
        return None

    def dv(base: str, pesos: list[int]) -> str:
        r = sum(int(c) * p for c, p in zip(base, pesos)) % 11
        return "0" if r < 2 else str(11 - r)

    d1 = dv(d[:12], [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    d2 = dv(d[:12] + d1, [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2])
    return d if d[12:] == d1 + d2 else None


def extrair_cnpjs(texto: str, maximo: int = 50) -> list[str]:
    """CNPJs de DV válido encontrados no texto, sem repetição, em ordem. Número só com dígitos (sem `.`, `/` nem `-`) conta apenas se vem
    logo depois da palavra "CNPJ": 14 dígitos soltos costumam ser identificador de rastreamento, e 1 em cada 100 teria DV válido ao acaso."""
    achados: list[str] = []
    for m in _CNPJ_RE.finditer(texto or ""):
        bruto = m.group(0)
        if bruto.isdigit() and not _PALAVRA_CNPJ.search(texto[max(0, m.start() - 20):m.start()]):
            continue
        c = cnpj_valido(bruto)
        if c and c not in achados:
            achados.append(c)
            if len(achados) >= maximo:
                break
    return achados


def dominio_registravel(host: str) -> Optional[str]:
    """Domínio registrável (`mail.empresa.com.br` → `empresa.com.br`). Em `.br`, conhece as categorias de segundo nível; nos outros TLDs
    fica com os dois últimos rótulos (basta aqui: o que importa é a igualdade entre domínios, não a lista pública de sufixos)."""
    h = (host or "").strip().lower().rstrip(".")
    if not _HOST_RE.match(h):
        return None
    r = h.split(".")
    if r[-1] == "br" and len(r) >= 3 and r[-2] in SLD_BR:
        return ".".join(r[-3:])
    return ".".join(r[-2:])


def dominio_de_email(email: str) -> Optional[str]:
    e = (email or "").strip().lower()
    return dominio_registravel(e.rsplit("@", 1)[1]) if e.count("@") == 1 else None


def host_de_url(url: str) -> Optional[str]:
    """Host de uma URL de site (aceita `empresa.com.br/pagina` sem esquema); None se não houver host de nome."""
    u = (url or "").strip()
    if not u:
        return None
    try:
        h = (urlsplit(u if "://" in u else "http://" + u).hostname or "").lower().rstrip(".")
    except ValueError:
        return None
    return h if _HOST_RE.match(h) else None


def e_br(dominio: str) -> bool:
    return dominio.endswith(".br")


def e_publico(dominio: str) -> bool:
    return any(dominio == s or dominio.endswith("." + s) for s in _PUBLICOS)


def corporativo(dominio: Optional[str], gratuitos: Iterable[str]) -> bool:
    """Domínio que identifica uma organização: não é provedor de e-mail gratuito nem órgão público."""
    return bool(dominio) and dominio not in set(gratuitos) and not e_publico(dominio)


# ── leitura dos normalizados ───────────────────────────────────────────────────────────────────────────────────────────────────

def ler_recente(base: Path, date_str: str, arquivo: str) -> dict:
    """`summary/{arquivo}` da data ou da mais recente antes dela ({} se não houver): as coletas em rodízio vivem na última rodada."""
    return rodizio.anterior_normalizado(base, date_str, arquivo, incluir_data=True)


def dominios_das_outorgas(base: Path, date_str: str, gratuitos: Iterable[str]) -> dict[str, set[str]]:
    """{raiz de CNPJ: {domínios corporativos dos e-mails das outorgas}}."""
    gr = set(gratuitos)
    saida: dict[str, set[str]] = {}
    for nome in _OUTORGAS:
        for cnpj, recs in (ler_recente(base, date_str, nome).get("by_cnpj") or {}).items():
            raiz = digitos(cnpj)[:8]
            for rec in recs or []:
                d = dominio_de_email((rec or {}).get("email") or "")
                if len(raiz) == 8 and corporativo(d, gr):
                    saida.setdefault(raiz, set()).add(d)
    return saida


def raiz_por_asn(base: Path, date_str: str) -> dict[str, str]:
    """{asn: raiz do CNPJ do titular} pelo Registro.br."""
    saida: dict[str, str] = {}
    for rec in ler_recente(base, date_str, "registro_br.json.gz").get("asns") or []:
        raiz = digitos(rec.get("cnpj"))[:8]
        if len(raiz) == 8 and rec.get("asn") is not None:
            saida[str(rec["asn"])] = raiz
    return saida


def dominios_dos_asns(base: Path, date_str: str, gratuitos: Iterable[str]) -> tuple[dict[str, set[str]], dict[str, str]]:
    """Domínios corporativos de cada ASN, dos e-mails de contato do RDAP e do website do PeeringDB.

    Devolve ({asn: {domínios}}, {domínio: host do website no PeeringDB}); o segundo diz qual host consultar para ler o site."""
    gr = set(gratuitos)
    por_asn: dict[str, set[str]] = {}
    sites: dict[str, str] = {}
    for asn, reg in (ler_recente(base, date_str, "rdap_contatos.json.gz").get("contatos") or {}).items():
        for c in (reg or {}).get("contatos") or []:
            d = dominio_de_email(c.get("email") or "")
            if corporativo(d, gr):
                por_asn.setdefault(str(asn), set()).add(d)
    for asn, net in (ler_recente(base, date_str, "peeringdb_networks.json.gz").get("networks") or {}).items():
        h = host_de_url((net or {}).get("website") or "")
        d = dominio_registravel(h) if h else None
        if corporativo(d, gr):
            por_asn.setdefault(str(asn), set()).add(d)
            sites.setdefault(d, h)
    return por_asn, sites


def universo_dominios(base: Path, date_str: str, gratuitos: Iterable[str]) -> tuple[set[str], dict[str, str]]:
    """Domínios corporativos a consultar (outorgas e ASNs) e, para os que vêm do PeeringDB, o host do website. Nenhum e-mail."""
    dominios: set[str] = set()
    for doms in dominios_das_outorgas(base, date_str, gratuitos).values():
        dominios |= doms
    por_asn, sites = dominios_dos_asns(base, date_str, gratuitos)
    for doms in por_asn.values():
        dominios |= doms
    return dominios, sites


def nomes_por_raiz(base: Path, date_str: str) -> dict[str, set[str]]:
    """{raiz: nomes compactados} (razão social e nome fantasia das outorgas, nome do ASN no Registro.br), para a coerência domínio × nome."""
    from core.contatos import compacto
    saida: dict[str, set[str]] = {}
    for nome in _OUTORGAS:
        for cnpj, recs in (ler_recente(base, date_str, nome).get("by_cnpj") or {}).items():
            raiz = digitos(cnpj)[:8]
            for rec in recs or []:
                for campo in ("razao_social", "nome_fantasia"):
                    c = compacto((rec or {}).get(campo))
                    if len(raiz) == 8 and c:
                        saida.setdefault(raiz, set()).add(c)
    for rec in ler_recente(base, date_str, "registro_br.json.gz").get("asns") or []:
        raiz, c = digitos(rec.get("cnpj"))[:8], compacto(rec.get("name"))
        if len(raiz) == 8 and c:
            saida.setdefault(raiz, set()).add(c)
    return saida
