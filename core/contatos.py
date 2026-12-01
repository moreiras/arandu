# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Normalização canônica de contato (e-mail, domínio, telefone, endereço) para o casamento de vínculos entre empresas.

Fonte única: o coletor da Receita (`core.receita_cnpj`, frequência em todas as linhas) e o produtor de vínculos por contato
(`sources.vinculos_contato`) precisam chegar à MESMA chave. Se divergirem, a consulta de frequência na Receita não acha o valor e um
contato de escritório passa como raro (erro na direção insegura). Uso interno: nada daqui vai para `published/`, API ou MCP.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

SEGUNDO_NIVEL_BR = {"com", "net", "org", "gov", "edu", "eng", "ind", "inf", "tec", "srv", "eco", "art", "mil", "blog", "app", "dev", "log"}
TIPOS_LOGRADOURO = {"RUA", "R", "AVENIDA", "AV", "AVE", "TRAVESSA", "TV", "TRAV", "ESTRADA", "EST", "RODOVIA", "ROD", "PRACA", "PCA",
                    "ALAMEDA", "AL", "LARGO", "VIA", "BECO"}


def norm(s: Optional[str]) -> str:
    """Maiúsculas, sem acento, só letras e dígitos separados por um espaço."""
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9]+", " ", s)).strip()


def dominio_registravel(host: Optional[str]) -> str:
    """`mail.empresa.com.br` → `empresa.com.br`; `x.empresa.com` → `empresa.com`. Vazio se não há dois rótulos."""
    partes = [p for p in (host or "").strip().lower().strip(".").split(".") if p]
    if len(partes) < 2:
        return ""
    if partes[-1] == "br" and len(partes) >= 3 and partes[-2] in SEGUNDO_NIVEL_BR:
        return ".".join(partes[-3:])
    return ".".join(partes[-2:])


def dominio_do_email(email: Optional[str]) -> str:
    """Domínio registrável do e-mail, ou vazio."""
    e = (email or "").strip().lower()
    return dominio_registravel(e.rpartition("@")[2]) if "@" in e else ""


def telefone(texto) -> Optional[str]:
    """DDD + 8 últimos dígitos, ou None se não há DDD (menos de 10 dígitos), o DDD não existe ou o número é degenerado.

    Os 8 últimos dígitos descartam o nono dígito do celular: o mesmo celular cadastrado antes (8 dígitos) e depois da mudança (9) dá a mesma chave.
    Fixo e celular raramente colidem por isso: o fixo começa por 2 a 5, e o celular de 8 dígitos começava, em regra, por 6 a 9. DDD
    brasileiro não tem zero (11 a 99): isso descarta 0800, 0300 e 0500, que viram "80", "30" e "50" quando o zero inicial sai."""
    d = re.sub(r"\D", "", str(texto or ""))
    if len(d) in (12, 13) and d.startswith("55"):
        d = d[2:]
    if len(d) in (11, 12) and d.startswith("0"):
        d = d[1:]
    if len(d) not in (10, 11) or "0" in d[:2] or len(set(d[2:])) < 2:
        return None
    return d[:2] + d[-8:]


def chave_endereco(cep, logradouro, numero) -> Optional[str]:
    """`CEP|LOGRADOURO|NÚMERO` sem acento, em maiúsculas e sem o tipo do logradouro (rua, avenida...). None sem CEP, rua ou número."""
    c = re.sub(r"\D", "", str(cep or ""))
    palavras = norm(logradouro).split()
    nu = re.search(r"\d+", str(numero or ""))
    if len(c) != 8 or not palavras or not nu or int(nu.group()) == 0:
        return None
    if len(palavras) > 1 and palavras[0] in TIPOS_LOGRADOURO:
        palavras = palavras[1:]
    return f"{c}|{' '.join(palavras)}|{nu.group()}"


def compacto(s: Optional[str]) -> str:
    return norm(s).replace(" ", "")


def nucleo_dominio(dominio: str, genericos: list[str], tamanho_min: int) -> Optional[str]:
    """Primeiro rótulo do domínio sem os termos genéricos nas pontas; None se sobra menos que `tamanho_min`."""
    nucleo = compacto((dominio or "").split(".")[0])
    ordenados = sorted({compacto(g) for g in genericos if g}, key=len, reverse=True)
    mudou = True
    while mudou and nucleo:
        mudou = False
        for g in ordenados:
            if len(nucleo) > len(g) and nucleo.startswith(g):
                nucleo, mudou = nucleo[len(g):], True
            elif len(nucleo) > len(g) and nucleo.endswith(g):
                nucleo, mudou = nucleo[:-len(g)], True
    return nucleo if len(nucleo) >= tamanho_min and nucleo not in ordenados else None


def dominio_bate_com_nome(dominio: str, nomes: set[str], genericos: list[str], tamanho_min: int) -> bool:
    """O núcleo do domínio aparece em algum dos nomes (já compactados com `compacto`): o domínio é da própria empresa, não de terceiro."""
    n = nucleo_dominio(dominio, genericos, tamanho_min)
    return bool(n) and any(n in x for x in nomes if x)
