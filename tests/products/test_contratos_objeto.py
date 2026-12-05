# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — contratos: o normalizado guarda o objeto inteiro e a publicação o resume (`siasg.OBJETO_MAX`), sem expor mais texto do que antes."""
from core import siasg
from products.contratos import build


def _reg():
    return {"cnpj": "11222333000181", "lida_em": "2026-12-05", "desde": "2025-01-01",
            "itens": [{"id": str(i), "seq": 1, "compra": c, "un": "1", "uf": "DF", "org": "1", "valor": 10.0, "sit": "Informado", "data": f"2026-0{i + 1}-01"} for i, c in enumerate("ABC")]}


def test_publicacao_resume_o_objeto_inteiro_e_mantem_o_antigo_truncado():
    inteiro = "w" * (siasg.OBJETO_MAX + 200)
    antigo = "v" * siasg.OBJETO_MAX + "…"
    compras = {"A": {"objeto": inteiro, "v": 2}, "B": {"objeto": antigo}, "C": {"objeto": "curto", "v": 2}}
    doc, _ = build.operadora("11222333", _reg(), "A", compras, {}, "EMPRESA", "2026-12-05")
    objetos = {r["contratacao"]: r["objeto"] for r in doc["recentes"]}
    assert objetos["A"] == "w" * siasg.OBJETO_MAX + "…"
    assert objetos["B"] == antigo and objetos["C"] == "curto"
    assert "w" * (siasg.OBJETO_MAX + 1) not in str(doc)


def test_contratacao_sem_detalhe_continua_sem_objeto():
    doc, _ = build.operadora("11222333", _reg(), "A", {}, {}, "EMPRESA", "2026-12-05")
    assert all(r["objeto"] is None for r in doc["recentes"])
