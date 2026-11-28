# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
UF da sede quando a BrasilAPI não a entrega (etapa `cnpj_geo`).

Ordem de precedência, aplicada a cada ASN depois da consulta ao cadastro:

  1. BrasilAPI (cadastro do CNPJ)                  uf_fonte: "brasilapi"
  2. UF de mais acessos declarados ao SICI pelo
     CNPJ (ou pela raiz), no detalhe por município  uf_fonte: "sici"
  3. UF majoritária dos prefixos alocados ao ASN,
     geolocalizados pelo DB-IP (inferida)          uf_fonte: "dbip_prefixos"
  4. identificador que não é CNPJ válido           sede_exterior: true (sem UF)

Nada daqui entra no cache do CNPJ (`geo_cache/cnpj.json.gz`): é derivado a cada execução das fontes do próprio snapshot.
Coordenadas não mudam: SICI e DB-IP dão só a UF; `lat`/`lon` e `geo_source` seguem os da geocodificação do endereço.
"""

from __future__ import annotations

from collections import Counter

UFS = frozenset({
    "AC", "AL", "AP", "AM", "BA", "CE", "DF", "ES", "GO", "MA", "MT", "MS", "MG", "PA", "PB", "PR", "PE", "PI", "RJ", "RN", "RS", "RO",
    "RR", "SC", "SP", "SE", "TO",
})

_PESOS_13 = (5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2)
_PESOS_14 = (6,) + _PESOS_13


def normalizar_cnpj(bruto: object) -> str:
    return "".join(c for c in str(bruto or "").upper() if c.isalnum())


def _dv(base: str, pesos: tuple[int, ...]) -> int:
    resto = sum((ord(c) - 48) * p for c, p in zip(base, pesos)) % 11
    return 0 if resto < 2 else 11 - resto


def cnpj_valido(bruto: object) -> bool:
    """CNPJ de 14 posições com dígitos verificadores corretos. Aceita o formato alfanumérico (IN RFB 2.229/2024), em que cada caractere
    vale `ord(c) - 48` no módulo 11; o numérico é o caso particular só de dígitos."""
    c = normalizar_cnpj(bruto)
    if len(c) != 14 or not all(("0" <= x <= "9") or ("A" <= x <= "Z") for x in c) or not c[12:].isdigit():
        return False
    if len(set(c)) == 1:
        return False
    d1 = _dv(c[:12], _PESOS_13)
    d2 = _dv(c[:12] + str(d1), _PESOS_14)
    return c[12:] == f"{d1}{d2}"


def uf_do_sici(cnpj: str, sici_cnpjs: dict) -> tuple[str, int, int] | None:
    """(UF, acessos na UF, acessos com UF) pela UF de mais acessos declarados no detalhe por município (`por_municipio`) do CNPJ exato;
    sem ele no SICI, somando os CNPJs da raiz (8 primeiros dígitos). O campo `uf` do CNPJ não serve (é o da primeira linha do CSV).
    Sem detalhe por município, ou com empate na UF de mais acessos, devolve None."""
    chaves = [cnpj] if cnpj in sici_cnpjs else ([k for k in sici_cnpjs if k[:8] == cnpj[:8]] if len(cnpj) >= 8 else [])
    cont: Counter[str] = Counter()
    for k in chaves:
        for mun in ((sici_cnpjs.get(k) or {}).get("por_municipio") or {}).values():
            uf = str(mun.get("uf") or "").strip().upper()
            if uf in UFS:
                cont[uf] += mun.get("acessos") or 0
    cont = Counter({u: n for u, n in cont.items() if n > 0})
    if not cont:
        return None
    ranking = cont.most_common(2)
    if len(ranking) > 1 and ranking[0][1] == ranking[1][1]:
        return None
    return ranking[0][0], ranking[0][1], sum(cont.values())


def uf_dos_prefixos(prefixos: list[str], geo_prefixos: dict) -> tuple[str, int, int] | None:
    """(UF, prefixos na UF, prefixos com UF) pela pluralidade estrita dos prefixos do ASN no DB-IP; empate, ou sem UF, devolve None."""
    cont: Counter[str] = Counter()
    for p in prefixos:
        g = geo_prefixos.get(p) or {}
        uf = str(g.get("uf") or "").strip().upper()
        if uf in UFS and (g.get("country") or "BR") == "BR":
            cont[uf] += 1
    if not cont:
        return None
    ranking = cont.most_common(2)
    if len(ranking) > 1 and ranking[0][1] == ranking[1][1]:
        return None
    return ranking[0][0], ranking[0][1], sum(cont.values())


def resolver_sede(geo: dict, cnpj: str, asn: str, sici_cnpjs: dict, prefixos_por_asn: dict[str, list[str]], geo_prefixos: dict) -> dict:
    """Cópia de `geo` (a entrada de cache não é alterada) com `uf`/`uf_fonte` ou `sede_exterior`, conforme a ordem do módulo."""
    out = dict(geo)
    if cnpj and not cnpj_valido(cnpj):
        out["sede_exterior"] = True
        out["uf_fonte"] = None
        return out
    if str(out.get("uf") or "").strip():
        out["uf_fonte"] = "brasilapi"
        return out
    achado_sici = uf_do_sici(normalizar_cnpj(cnpj), sici_cnpjs) if cnpj else None
    if achado_sici:
        uf, acessos_na_uf, acessos = achado_sici
        out["uf"], out["uf_fonte"] = uf, "sici"
        out["uf_evidencia"] = {"acessos": acessos, "na_uf": acessos_na_uf}
        return out
    achado = uf_dos_prefixos(prefixos_por_asn.get(asn, []), geo_prefixos)
    if achado:
        uf, na_uf, com_uf = achado
        out["uf"], out["uf_fonte"] = uf, "dbip_prefixos"
        out["uf_evidencia"] = {"prefixos": com_uf, "na_uf": na_uf}
        return out
    out["uf_fonte"] = None
    return out
