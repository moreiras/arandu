# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contratações do poder público por classe de serviço, a partir de `contratos/servicos.json.gz` (nacional) e `contratos/ufs.json.gz` (por UF).

Só leitura dos artefatos publicados (nada é calculado na hora). O documento nacional tem `linhas` (a tabela plana classe × UF × esfera), que só sai a pedido;
a página de uma UF traz os fornecedores na ordem publicada (alfabética pelo nome da empresa, sem ranking) e os grupos econômicos com mais de um fornecedor."""
from __future__ import annotations

import re
from typing import Optional

from api.services.empresas import EmpresasErro

#: metadados do documento nacional, repetidos na rota e na tool do MCP
META_NACIONAL = ("snapshot_date", "coletado_em", "natureza", "metodo_versao", "metodo", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "insumos", "regioes")
#: metadados da página de uma UF
META_UF = ("snapshot_date", "natureza", "fonte", "licenca", "aviso", "limites", "cobertura", "classificacao", "ordem", "criterio_fornecedor")
_CORPO_NACIONAL = ("nacional", "por_classe", "marcadores", "por_regiao", "por_uf")
#: o documento nacional do PNCP (`contratos/pncp_servicos.json.gz`): o mesmo formato, sem `marcadores`, com os recortes por esfera, modalidade e ano
META_NACIONAL_PNCP = tuple(k for k in META_NACIONAL if k != "regioes") + ("grupos_classe", "regioes")
_CORPO_NACIONAL_PNCP = ("nacional", "por_classe", "por_regiao", "por_uf", "por_esfera", "por_modalidade", "por_ano")
# o que a tool do MCP resume da medição do classificador
_MEDIDA = ("medida_em", "n", "amostra", "acuracia_classe", "acuracia_4_niveis")


def sigla(uf: str) -> str:
    """A sigla em maiúsculas; qualquer coisa que não seja 2 letras é pedido inválido (400), não UF sem contratação (404)."""
    s = (uf or "").strip()
    if not re.fullmatch(r"[A-Za-z]{2}", s):
        raise EmpresasErro(400, "UF inválida: informe a sigla de 2 letras.")
    return s.upper()


def nacional(doc: dict, com_linhas: bool = False, pncp: bool = False) -> dict:
    """O documento nacional sem `linhas` (a tabela plana só a pedido). `pncp`: o do PNCP, com os recortes dele (`por_esfera`, `por_modalidade`, `por_ano`)."""
    meta, corpo = (META_NACIONAL_PNCP, _CORPO_NACIONAL_PNCP) if pncp else (META_NACIONAL, _CORPO_NACIONAL)
    out = {**{k: doc.get(k) for k in meta}, **{k: doc.get(k) for k in corpo}}
    if com_linhas:
        out["linhas"] = doc.get("linhas") or []
    return out


def uf(doc: dict, sig: str, limit: int, offset: int, pncp: bool = False) -> dict:
    """A UF, com o resumo, uma página dos fornecedores e os grupos. 404 se a UF não consta (não tem contratação de telecom nas leituras)."""
    d = (doc.get("ufs") or {}).get(sig)
    if not d:
        onde = "nas leituras do PNCP do snapshot (o histórico está em construção; ausência não prova que não haja)" if pncp else "nas leituras do snapshot (a leitura é parcial; ausência não prova que não haja)"
        raise EmpresasErro(404, f"UF {sig} sem contratação de telecomunicações de órgão da UF {onde}.")
    forn = d.get("fornecedores") or []
    return {**{k: doc.get(k) for k in META_UF}, "uf": sig, "regiao": d.get("regiao"), "resumo": d.get("resumo"),
            "fornecedores": forn[offset:offset + limit], "total_fornecedores": len(forn), "limit": limit, "offset": offset, "grupos": d.get("grupos") or []}


def medida_do_classificador(classificacao: Optional[dict]) -> Optional[dict]:
    """A medição do classificador resumida: acurácia da classe e dos 4 níveis, precisão e revocação de telecom e de conectividade."""
    a = (classificacao or {}).get("avaliacao")
    if not a:
        return None
    out = {**{k: a.get(k) for k in _MEDIDA}, "telecom": a.get("telecom"), "conectividade": a.get("conectividade")}
    if "acuracia_classe_telecom" in a:      # a medição em editais do PNCP (universo `editais`) traz a acurácia entre os objetos de telecom
        out["acuracia_classe_telecom"] = a["acuracia_classe_telecom"]
    return out
