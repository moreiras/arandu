# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Dados abertos do CNPJ (Receita Federal): layout dos arquivos e regras de recorte.

Layout conferido em 2026-11-07 contra o arquivo real `Estabelecimentos1.zip` do mês 2026-10 (30 colunas, aspas, `;`, latin-1, sem cabeçalho) e
contra `https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf`. O recorte é o universo de telecom: CNPJs das outorgas, do SICI, dos titulares
de ASN do Registro.br e das holdings sócias, e todo estabelecimento com CNAE 61 (principal ou secundário). Sócios não passam por aqui (ficam no
`receita_socios`). Empresário individual (natureza 213-5) não leva razão social nem nome fantasia: o nome é o da pessoa.

Contato e endereço (decisão M4 do mantenedor, 2026-12-01, plano de vínculos): cada estabelecimento guardado leva `em` (e-mail em minúsculas), `t`
(telefones DDD+número, só dígitos) e `en` (tipo do logradouro, logradouro, número, complemento, bairro e CEP), inclusive de pessoa natural, para casar
empresas pelo contato. Esses campos existem SÓ no normalizado, em `receita_cnpj_contatos.json.gz` (até o esquema 2, dentro de `receita_cnpj.json.gz`):
nunca vão para `published/`, API nem MCP. Quem publica a partir do cadastro passa pela lista branca `CAMPOS_PUBLICAVEIS` / `publicavel()`.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

from core import contatos

NATUREZA_EI = "2135"                     # Empresário (Individual): razão social = nome da pessoa física
TELECOM = "61"                           # divisão 61 da CNAE: telecomunicações
MAX_CNAES_SECUNDARIOS = 20
SITUACAO = {"01": "nula", "02": "ativa", "03": "suspensa", "04": "inapta", "08": "baixada"}
PORTE = {"00": "nao_informado", "01": "micro", "03": "pequeno", "05": "demais"}
#: Situações em que a empresa deixou de existir (baixada ou nula): o quadro de sócios dela fica congelado na data da baixa
SITUACOES_EXTINTAS = frozenset({"01", "08"})

# colunas de Estabelecimentos*.csv
E_BASICO, E_ORDEM, E_DV, E_MATRIZ, E_FANTASIA, E_SITUACAO, E_DATA_SITUACAO, E_INICIO, E_CNAE, E_CNAE_SEC, E_UF, E_MUNICIPIO = 0, 1, 2, 3, 4, 5, 6, 10, 11, 12, 19, 20
E_TIPO_LOG, E_LOGRADOURO, E_NUMERO, E_COMPLEMENTO, E_BAIRRO, E_CEP = 13, 14, 15, 16, 17, 18
E_DDD1, E_TEL1, E_DDD2, E_TEL2, E_EMAIL = 21, 22, 23, 24, 27
E_COLUNAS = 30

#: Campos de um estabelecimento que podem sair em `published/`. Tudo o que não está aqui (em especial `em`, `t`, `en`) é interno.
CAMPOS_PUBLICAVEIS = frozenset({"c", "m", "s", "d", "ds", "u", "mu", "p", "x", "n"})
CAMPOS_DE_CONTATO = ("em", "t", "en")


def dia(valor: str) -> Optional[str]:
    """AAAAMMDD → AAAA-MM-DD; a Receita usa 0 e 00000000 para "sem data"."""
    v = (valor or "").strip()
    if len(v) != 8 or not v.isdigit() or v == "00000000":
        return None
    return f"{v[:4]}-{v[4:6]}-{v[6:]}"


def cnaes_secundarios(valor: str) -> list[str]:
    return [c for c in (valor or "").replace(" ", "").split(",") if c][:MAX_CNAES_SECUNDARIOS]


def eh_telecom(cnae_principal: str, cnaes_sec: list[str]) -> bool:
    return (cnae_principal or "").startswith(TELECOM) or any(c.startswith(TELECOM) for c in cnaes_sec)


def publicavel(est: dict) -> dict:
    """O estabelecimento só com os campos de `CAMPOS_PUBLICAVEIS` (lista branca): sem e-mail, telefone nem endereço."""
    return {k: v for k, v in est.items() if k in CAMPOS_PUBLICAVEIS}


def _digitos(valor: str) -> str:
    return "".join(c for c in (valor or "") if c.isdigit())


def telefones(row: list[str]) -> list[str]:
    """Telefones DDD+número (só dígitos) dos dois pares DDD/telefone; o fax não entra. Sem número de 7 a 9 dígitos, o par é descartado."""
    out: list[str] = []
    for i_ddd, i_tel in ((E_DDD1, E_TEL1), (E_DDD2, E_TEL2)):
        ddd, tel = _digitos(row[i_ddd]), _digitos(row[i_tel])
        if 7 <= len(tel) <= 9 and ddd:
            t = ddd + tel
            if t not in out:
                out.append(t)
    return out


def contato(row: list[str]) -> dict:
    """Contato e endereço de uma linha de Estabelecimentos (só as chaves não vazias de `em` e `t`; `en` quando há algum campo)."""
    out: dict = {}
    email = row[E_EMAIL].strip().lower()
    if email:
        out["em"] = email
    tel = telefones(row)
    if tel:
        out["t"] = tel
    en = {"tl": row[E_TIPO_LOG].strip(), "lg": row[E_LOGRADOURO].strip(), "nu": row[E_NUMERO].strip(), "co": row[E_COMPLEMENTO].strip(),
          "ba": row[E_BAIRRO].strip(), "cep": _digitos(row[E_CEP])}
    if any(en.values()):
        out["en"] = en
    return out


_ESPACOS = re.compile(r"\s+")


def _sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def chave_endereco(cep: str, logradouro: str, numero: str) -> Optional[str]:
    """Chave canônica de endereço (`core.contatos.chave_endereco`), a mesma do produtor de vínculos por contato."""
    return contatos.chave_endereco(cep, logradouro, numero)


def dominio_do_email(email: str) -> Optional[str]:
    """Domínio registrável do e-mail (`core.contatos`), ou None."""
    return contatos.dominio_do_email(email) or None


def chaves_de_contato(row: list[str]) -> list[tuple[str, str]]:
    """[(tipo, valor normalizado)] de uma linha: `email`, `dominio`, `telefone` (um por telefone) e `endereco`. Vazios não entram."""
    out: list[tuple[str, str]] = []
    email = row[E_EMAIL].strip().lower()
    if email:
        out.append(("email", email))
        d = dominio_do_email(email)
        if d:
            out.append(("dominio", d))
    for t in telefones(row):
        c = contatos.telefone(t)
        if c and ("telefone", c) not in out:
            out.append(("telefone", c))
    ch = chave_endereco(row[E_CEP], row[E_LOGRADOURO], row[E_NUMERO])
    if ch:
        out.append(("endereco", ch))
    return out


def estabelecimento(row: list[str]) -> dict:
    """Linha de Estabelecimentos → registro compacto. Leva contato e endereço (`em`, `t`, `en`; só interno, ver docstring do módulo)."""
    sec = cnaes_secundarios(row[E_CNAE_SEC])
    out = {"c": row[E_BASICO].strip() + row[E_ORDEM].strip() + row[E_DV].strip(),
           "m": 1 if row[E_MATRIZ].strip() == "1" else 2,
           "s": row[E_SITUACAO].strip(), "d": dia(row[E_INICIO]), "ds": dia(row[E_DATA_SITUACAO]),
           "u": row[E_UF].strip(), "mu": row[E_MUNICIPIO].strip(), "p": row[E_CNAE].strip(), "x": sec}
    fantasia = row[E_FANTASIA].strip()
    if fantasia:
        out["n"] = fantasia
    out.update(contato(row))
    return out


def extincao(estabelecimentos: list[dict]) -> Optional[dict]:
    """`{"situacao": "baixada" | "nula", "data": AAAA-MM-DD | None}` se a empresa está extinta, senão None. Vale a situação da matriz; sem matriz
    no recorte, todos os estabelecimentos precisam estar extintos (a data é a mais recente). Sem estabelecimento, None: sem dado não se presume
    extinção."""
    matriz = [e for e in estabelecimentos or [] if e.get("m") == 1]
    alvo = matriz or list(estabelecimentos or [])
    if not alvo or not all(e.get("s") in SITUACOES_EXTINTAS for e in alvo):
        return None
    datas = [e["ds"] for e in alvo if e.get("ds")]
    return {"situacao": SITUACAO[alvo[0]["s"]], "data": max(datas) if datas else None}


#: Campos da empresa extinta numa linha de `grupos_societarios` (by_cnpj e membros): saem na API e no MCP para a etiqueta "Baixada"
CAMPOS_EXTINCAO = ("situacao_cadastral", "data_situacao", "atividade_apos_baixa")


def campos_de_extincao(registro: Optional[dict]) -> dict:
    """Os campos de `CAMPOS_EXTINCAO` presentes no registro (vazio para empresa que não está baixada nem nula)."""
    return {k: registro[k] for k in CAMPOS_EXTINCAO if (registro or {}).get(k)}


def extinta(estabelecimentos: list[dict]) -> bool:
    """A empresa está baixada ou nula (ver `extincao`)."""
    return extincao(estabelecimentos) is not None


def capital(valor: str) -> Optional[float]:
    try:
        return float((valor or "").strip().replace(".", "").replace(",", "."))
    except ValueError:
        return None


def empresa(row: list[str]) -> dict:
    """Linha de Empresas (7 colunas). Empresário individual: sem razão social."""
    natureza = row[2].strip()
    out = {"nat": natureza, "capital": capital(row[4]), "porte": row[5].strip()}
    if natureza != NATUREZA_EI:
        out["razao"] = row[1].strip()
    return out


def simples(row: list[str]) -> dict:
    """Linha de Simples (7 colunas): opção pelo Simples e pelo MEI, com as datas."""
    return {"simples": row[1].strip() == "S", "simples_in": dia(row[2]), "simples_out": dia(row[3]),
            "mei": row[4].strip() == "S", "mei_in": dia(row[5]), "mei_out": dia(row[6])}
