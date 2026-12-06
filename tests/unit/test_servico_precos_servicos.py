# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — leitura do preço homologado de links (`api.services.precos_servicos`): filtros, validação, página e o corte do texto livre."""
import pytest

from api.services import precos_servicos as ps
from api.services.empresas import EmpresasErro


def _doc():
    ag = lambda rec, t, classe, faixa, forma, ano: {"recorte": rec, "territorio": t, "classe": classe, "faixa_capacidade": faixa, "forma": forma, "ano": ano, "n": 10, "compras": 5, "preco_mbps_mes": None,
                                                    "sem_estatistica_por": "n"}
    return {"snapshot_date": "2026-12-01", "natureza": "inferido", "metodo": {"avaliacao": {"n": 1}}, "regioes": ["Norte", "Centro-Oeste", "Sudeste"], "formas": ["compra_firme", "registro_de_preco"],
            "faixas_capacidade": [{"id": "ate_10"}, {"id": "de_10_a_50"}], "n_minimo": 10, "compras_minimo": 5, "funil": {"lidos": 3}, "descartes": {"x": 1}, "coleta": {"codigos": {}},
            "agregados": [ag("brasil", "BR", "banda_larga", "ate_10", "compra_firme", 2026), ag("brasil", "BR", "satelite", "ate_10", "registro_de_preco", 2025),
                          ag("regiao", "Sudeste", "banda_larga", "ate_10", "compra_firme", 2026), ag("uf", "SP", "banda_larga", "de_10_a_50", "compra_firme", 2026)],
            "ordem": "data decrescente",
            "observacoes": [{"id": str(i), "uf": "SP" if i % 2 else "RJ", "regiao": "Sudeste", "classe": "banda_larga", "faixa_capacidade": "ate_10", "forma": "compra_firme", "ano": 2026 - i % 2,
                             "preco_mbps_mes": 9 - i, "objeto": "texto", "trecho_capacidade": "trecho", "empresa": "E"} for i in range(6)]}


def test_agregados_padrao_e_o_brasil_e_filtra_por_classe_faixa_forma_e_ano():
    d = _doc()
    assert [a["classe"] for a in ps.agregados(d)["agregados"]] == ["banda_larga", "satelite"] and ps.agregados(d)["filtros"] == {"recorte": "brasil"}
    r = ps.agregados(d, classe="Satelite", forma="registro_de_preco", faixa="ate_10", ano=2025)
    assert r["total_agregados"] == 1 and r["agregados"][0]["classe"] == "satelite" and r["filtros"]["classe"] == "satelite"
    assert ps.agregados(d, recorte="uf", territorio=" sp ")["filtros"]["territorio"] == "SP"
    assert ps.agregados(d, recorte="regiao", territorio="SUDESTE")["agregados"][0]["territorio"] == "Sudeste"
    assert ps.agregados(d, recorte="brasil", territorio="brasil")["total_agregados"] == 2


def test_agregados_pedido_invalido_e_400():
    d = _doc()
    for kw in ({"recorte": "pais"}, {"forma": "x"}, {"faixa": "x"}, {"recorte": "uf", "territorio": "SPX"}, {"recorte": "regiao", "territorio": "Sul"}, {"territorio": "SP"}):
        with pytest.raises(EmpresasErro) as e:
            ps.agregados(d, **kw)
        assert e.value.status == 400, kw


def test_observacoes_pagina_na_ordem_do_arquivo_e_conta_o_total_do_filtro():
    d = _doc()
    r = ps.observacoes(d, 2, 1)
    assert [o["id"] for o in r["observacoes"]] == ["1", "2"] and r["total"] == 6 and r["limit"] == 2 and r["offset"] == 1 and r["ordem"] == "data decrescente"
    sp = ps.observacoes(d, 10, 0, uf="sp")
    assert [o["id"] for o in sp["observacoes"]] == ["1", "3", "5"] and sp["total"] == 3 and sp["filtros"] == {"uf": "SP"}
    assert ps.observacoes(d, 10, 0, ano=2025)["total"] == 3 and ps.observacoes(d, 10, 9)["observacoes"] == []
    assert ps.observacoes(d, 10, 0, regiao="sudeste")["filtros"] == {"regiao": "Sudeste"}


def test_observacoes_sem_texto_livre_e_sem_ordenar_por_preco():
    d = _doc()
    r = ps.observacoes(d, 10, 0, sem_texto_livre=True)
    assert all("objeto" not in o and "trecho_capacidade" not in o and "empresa" in o for o in r["observacoes"])
    assert all("objeto" in o for o in ps.observacoes(d, 10, 0)["observacoes"]) and "objeto" in d["observacoes"][0]      # o documento lido não é alterado
    assert [o["id"] for o in r["observacoes"]] == [str(i) for i in range(6)]           # preço decrescente no sintético, e a ordem segue o arquivo, não o preço


def test_observacoes_valida_regiao_e_forma_sem_as_listas_do_documento():
    d = {k: v for k, v in _doc().items() if k not in ("regioes", "formas", "faixas_capacidade")}       # o arquivo de observações não as traz
    assert ps.observacoes(d, 5, 0, regiao="centro-oeste", forma="compra_firme", faixa="qualquer")["filtros"] == {"regiao": "Centro-Oeste", "forma": "compra_firme", "faixa": "qualquer"}
    for kw in ({"regiao": "x"}, {"forma": "x"}):
        with pytest.raises(EmpresasErro):
            ps.observacoes(d, 5, 0, **kw)


def test_sigla():
    assert ps.sigla(None) is None and ps.sigla("  ") is None and ps.sigla("rj") == "RJ"
    with pytest.raises(EmpresasErro):
        ps.sigla("1A")


def _pncp():
    return {**_doc(), "nome": "pncp", "cobertura": {"itens_lidos": 3}, "observacoes_por_plataforma": {"via_compras_gov": 1}, "resultados_adicionais_nao_usados": 2}


def test_agregados_do_pncp_trazem_a_cobertura_no_lugar_da_coleta():
    d = _pncp()
    a, p = ps.agregados(d), ps.agregados(d, pncp=True)
    assert "coleta" in a and "cobertura" not in a and "observacoes_por_plataforma" not in a                          # o do Compras.gov.br não muda
    assert "coleta" not in p and p["cobertura"] == {"itens_lidos": 3} and p["observacoes_por_plataforma"] == {"via_compras_gov": 1} and p["nome"] == "pncp"
    assert p["agregados"] == a["agregados"] and p["filtros"] == a["filtros"] and p["total_agregados"] == a["total_agregados"]


def test_observacoes_do_pncp_so_acrescentam_o_nome_do_arquivo():
    d = _pncp()
    a, p = ps.observacoes(d, 3, 1), ps.observacoes(d, 3, 1, pncp=True)
    assert {k: v for k, v in p.items() if k != "nome"} == a and p["nome"] == "pncp" and "nome" not in a
