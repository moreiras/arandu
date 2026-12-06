# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações de telecomunicações com recebimento de propostas em aberto (PNCP), a partir de `licitacoes/abertas.json.gz` (snapshot) ou do estado atual em `cache/`.

Só leitura do documento já montado. As linhas saem na ordem do arquivo (data de encerramento do recebimento de propostas, depois o número de controle): não há ordenação por valor.
**Não filtra pelo relógio do servidor**: o documento vale para o instante da coleta (`coletado_em`) e a API o devolve como está; quem exibe decide o que já passou. O texto nunca diz que a licitação
está aberta: diz até quando a fonte informava o recebimento de propostas e quando foi a coleta.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

from api.services.empresas import EmpresasErro
from core import licitacoes_abertas as la

#: o que o resumo e a lista levam do topo do documento
META = ("snapshot_date", "estado", "generated_at", "coletado_em", "referencia", "natureza", "fonte", "licenca", "aviso", "limites", "ordem")
GRUPOS = ("telecom", "conectividade")
#: texto-modelo: como a licitação deve ser descrita (nunca "aberta" como fato presente)
FRASE = "com recebimento de propostas até {encerramento}, segundo o PNCP em {coletado_em}"


def _norm(s: Optional[str]) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").strip().casefold()) if not unicodedata.combining(c))


def sigla(uf: Optional[str]) -> Optional[str]:
    s = (uf or "").strip()
    if not s:
        return None
    if not re.fullmatch(r"[A-Za-z]{2}", s):
        raise EmpresasErro(400, "UF inválida: informe a sigla de 2 letras.")
    return s.upper()


def filtros(*, uf=None, regiao=None, ibge=None, classe=None, grupo=None, esfera=None, modalidade=None, srp=None) -> dict:
    """Os filtros validados; só os informados. Pedido inválido é 400."""
    f: dict = {"uf": sigla(uf)}
    if (regiao or "").strip():
        achada = next((r for r in la.REGIOES if _norm(r) == _norm(regiao)), None)
        if achada is None:
            raise EmpresasErro(400, f"Região inválida: use uma de {', '.join(la.REGIOES)}.")
        f["regiao"] = achada
    if (str(ibge) if ibge is not None else "").strip():
        i = str(ibge).strip()
        if not re.fullmatch(r"\d{7}", i):
            raise EmpresasErro(400, "Código IBGE inválido: informe os 7 dígitos.")
        f["ibge"] = i
    if (classe or "").strip():
        f["classe"] = classe.strip().lower()
    if (grupo or "").strip():
        g = grupo.strip().lower()
        if g not in GRUPOS:
            raise EmpresasErro(400, f"Grupo inválido: use um de {', '.join(GRUPOS)}.")
        f["grupo"] = g
    if (esfera or "").strip():
        e = esfera.strip().lower()
        if e not in la.ESFERAS:
            raise EmpresasErro(400, f"Esfera inválida: use uma de {', '.join(la.ESFERAS)}.")
        f["esfera"] = e
    if modalidade is not None:
        f["modalidade"] = int(modalidade)
    if srp is not None:
        f["srp"] = bool(srp)
    return {k: v for k, v in f.items() if v is not None}


def _casa(x: dict, f: dict) -> bool:
    return ((f.get("uf") is None or x.get("uf") == f["uf"]) and (f.get("regiao") is None or x.get("regiao") == f["regiao"])
            and (f.get("ibge") is None or str(x.get("ibge") or "") == f["ibge"]) and (f.get("classe") is None or x.get("classe") == f["classe"])
            and (f.get("grupo") != "conectividade" or x.get("conectividade")) and (f.get("esfera") is None or x.get("esfera") == f["esfera"])
            and (f.get("modalidade") is None or x.get("modalidade_id") == f["modalidade"]) and (f.get("srp") is None or x.get("srp") is f["srp"]))


def selecionar(linhas: list[dict], f: dict) -> list[dict]:
    """As linhas que casam com todos os filtros, na ordem do arquivo."""
    return [x for x in linhas if _casa(x, f)] if f else list(linhas)


def resumo(doc: dict, f: dict) -> dict:
    """O resumo publicado, quando não há filtro; com filtro, o recalculado das linhas do recorte (a mesma função do documento).
    `fora_da_lista` é contagem nacional da coleta, sem recorte: no recorte vai nulo, para não passar por número da UF."""
    if not f:
        return doc.get("resumo") or {}
    r = la.resumo_das_linhas(selecionar(doc.get("licitacoes") or [], f))
    r["fora_da_lista"] = None
    return r


def meta(doc: dict) -> dict:
    return {k: doc[k] for k in META if k in doc}


def resumo_doc(doc: dict, f: dict) -> dict:
    """Metadados, método e precisão da classificação, cobertura da coleta e o resumo (do recorte, se houver); sem linhas."""
    return {**meta(doc), "frase_modelo": FRASE, "classificacao": doc.get("classificacao"), "metodo": doc.get("metodo"), "cobertura": doc.get("cobertura"),
            "filtros": f, "resumo": resumo(doc, f)}


def lista(doc: dict, f: dict, limit: int, offset: int, suspensas: bool = False) -> dict:
    """Uma página das linhas filtradas, na ordem do arquivo; `suspensas` troca a lista pelas licitações suspensas. `total` é o do filtro."""
    sel = selecionar(doc.get("suspensas" if suspensas else "licitacoes") or [], f)
    return {**meta(doc), "frase_modelo": FRASE, "lista": "suspensas" if suspensas else "com_propostas_ate_a_data", "filtros": f, "total": len(sel), "limit": limit, "offset": offset,
            "licitacoes": sel[offset:offset + limit]}
