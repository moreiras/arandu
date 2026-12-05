# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — contratos: a classe do objeto chega às contratações, aos totais por raiz, município e resumo, e telecom + fora de telecom + sem objeto lido = total."""
from core import siasg
from products.contratos import build


def _doc():
    def it(i, compra, valor):
        return {"id": str(i), "seq": 1, "compra": compra, "un": "1", "uf": "DF", "org": "1", "cnpj": "11222333000181", "valor": valor, "sit": "Informado", "data": f"2026-0{i}-01"}
    compras = {"A": {"objeto": "Link dedicado de internet com anti-DDoS", "ibge": "5300108", "municipio": "Brasília", "uf": "DF", "esfera": "federal", "v": 2},
               "B": {"objeto": "Aquisição de material de expediente", "ibge": "5300108", "municipio": "Brasília", "uf": "DF", "esfera": "federal", "v": 2},
               "C": {"objeto": "Telefonia fixa e internet banda larga", "ibge": "5300108", "municipio": "Brasília", "uf": "DF", "esfera": "federal", "v": 2}}
    return {"faixas": {"11222333": "A"}, "compras": compras, "uasg": {},
            "fornecedores": {"11222333": {"cnpj": "11222333000181", "lida_em": "2026-12-05", "itens": [it(1, "A", 100.0), it(2, "B", 10.0), it(3, "C", 50.0), it(4, "D", 5.0)]}}}


def test_classes_nos_tres_arquivos_e_totais_fecham():
    ops, mun, res = build.calcular(_doc(), {}, "2026-12-05")
    op = ops["11222333"]
    assert {r["contratacao"]: r["classe"] for r in op["recentes"]} == {"A": "internet_dedicada", "B": "fora_telecom", "C": "telefonia_fixa", "D": "nao_classificada"}
    assert [r["marcadores"] for r in op["recentes"] if r["contratacao"] == "A"] == [["anti_ddos"]]
    for doc in (op, res):
        assert [x["classe"] for x in doc["por_classe"]] == sorted(x["classe"] for x in doc["por_classe"])
        assert doc["telecom"]["contratacoes"] + doc["fora_telecom"]["contratacoes"] + doc["nao_classificada"]["contratacoes"] == 4
        assert round(doc["telecom"]["valor"] + doc["fora_telecom"]["valor"] + doc["nao_classificada"]["valor"], 2) == 165.0
        assert doc["telecom"]["contratacoes"] == 2 and doc["conectividade"] == {"itens": 2, "contratacoes": 2, "valor": 150.0}
    m = mun["5300108"]
    assert m["telecom"]["contratacoes"] == 2 and m["conectividade"]["contratacoes"] == 2
    f = m["fornecedores"][0]
    assert f["contratacoes_telecom"] == 2 and f["contratacoes_conectividade"] == 2
    uf = res["por_uf"][0]
    assert uf["contratacoes_telecom"] == 2 and uf["valor_telecom"] == 150.0 and uf["contratacoes_conectividade"] == 2


def test_classe_usa_o_objeto_inteiro_e_publicacao_continua_resumindo():
    longo = "x " * 200 + "link dedicado de internet"
    assert len(longo) > siasg.OBJETO_MAX
    compras = {"A": {"objeto": longo, "v": 2}}
    reg = {"cnpj": "11222333000181", "lida_em": "2026-12-05", "itens": [{"id": "1", "seq": 1, "compra": "A", "un": "1", "uf": "DF", "org": "1", "valor": 1.0, "sit": "Informado", "data": "2026-01-01"}]}
    doc, _ = build.operadora("11222333", reg, "A", compras, {}, "E", "2026-12-05")
    assert doc["recentes"][0]["classe"] == "internet_dedicada" and doc["recentes"][0]["objeto"].endswith("…") and "link dedicado" not in doc["recentes"][0]["objeto"]
