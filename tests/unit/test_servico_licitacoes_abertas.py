# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — leitura das licitações com propostas em aberto (`api.services.licitacoes_abertas` e `api.repos.licitacoes`): filtros, validação, resumo do recorte, página e releitura do cache."""
import os

import pytest

from api.repos.licitacoes import LicitacoesRepo
from api.services import licitacoes_abertas as la
from api.services.empresas import EmpresasErro
from core import licitacoes_abertas as core_la


def _x(i, uf, classe, conect, esfera="municipal", mod=6, srp=False, valor=None):
    return {"numero_controle": f"n{i}", "uf": uf, "regiao": {"SP": "Sudeste", "RS": "Sul"}[uf], "ibge": "3550308" if uf == "SP" else "4314902", "classe": classe, "conectividade": conect,
            "esfera": esfera, "modalidade_id": mod, "modalidade": "Pregão", "srp": srp, "valor_estimado": valor, "marcadores": [], "objeto": "x", "encerramento_propostas": f"2026-12-1{i}T10:00:00-03:00"}


def _doc():
    ls = [_x(1, "SP", "internet_dedicada", True, valor=10.0), _x(2, "RS", "telefonia_fixa", False, "federal", 8, None), _x(3, "SP", "banda_larga", True, "estadual", 6, True, 5.0)]
    return {"estado": "atual", "coletado_em": "2026-12-06T10:00:00Z", "referencia": "2026-12-06T10:00:00Z", "licitacoes": ls, "suspensas": [_x(9, "SP", "tv", False)],
            "resumo": {"total": {"licitacoes": 3}, "fora_da_lista": {"suspensas": 1}}, "classificacao": {"avaliacao": {"n": 1}}, "fonte": {"nome": "PNCP"}, "ordem": "encerramento"}


def test_filtros_validos_e_invalidos():
    assert la.filtros() == {} and la.filtros(uf=" sp ", regiao="sudeste", ibge=3550308, grupo="Conectividade", esfera="Federal", modalidade=6, srp=False) == {
        "uf": "SP", "regiao": "Sudeste", "ibge": "3550308", "grupo": "conectividade", "esfera": "federal", "modalidade": 6, "srp": False}
    for ruim in ({"uf": "S"}, {"regiao": "x"}, {"ibge": "123"}, {"grupo": "x"}, {"esfera": "x"}):
        with pytest.raises(EmpresasErro) as e:
            la.filtros(**ruim)
        assert e.value.status == 400


def test_selecao_pela_ordem_do_arquivo_e_srp_nulo_nao_casa_com_falso():
    d = _doc()
    d["licitacoes"][1]["srp"] = None
    assert [x["numero_controle"] for x in la.selecionar(d["licitacoes"], la.filtros(uf="SP"))] == ["n1", "n3"]
    assert [x["numero_controle"] for x in la.selecionar(d["licitacoes"], la.filtros(grupo="conectividade"))] == ["n1", "n3"]
    assert [x["numero_controle"] for x in la.selecionar(d["licitacoes"], la.filtros(srp=False))] == ["n1"]
    assert [x["numero_controle"] for x in la.selecionar(d["licitacoes"], la.filtros(uf="SP", esfera="estadual"))] == ["n3"]


def test_resumo_sem_filtro_e_o_publicado_e_com_filtro_e_recalculado():
    d = _doc()
    assert la.resumo(d, {}) is d["resumo"]
    r = la.resumo(d, la.filtros(uf="SP"))
    assert r["total"]["licitacoes"] == 2 and r["total"]["valor_estimado_informado"] == 15.0 and r["total"]["sem_valor_estimado"] == 0 and r["fora_da_lista"] is None
    assert r["por_grupo"]["conectividade"]["licitacoes"] == 2 and [u["uf"] for u in r["por_uf"]] == ["SP"]
    assert r["total"] == core_la.resumo_das_linhas(la.selecionar(d["licitacoes"], {"uf": "SP"}))["total"]            # a mesma função do documento


def test_pagina_total_do_filtro_e_suspensas():
    d = _doc()
    p = la.lista(d, la.filtros(uf="SP"), 1, 1)
    assert p["total"] == 2 and [x["numero_controle"] for x in p["licitacoes"]] == ["n3"] and p["lista"] == "com_propostas_ate_a_data" and p["coletado_em"] == d["coletado_em"]
    s = la.lista(d, {}, 10, 0, suspensas=True)
    assert s["lista"] == "suspensas" and [x["numero_controle"] for x in s["licitacoes"]] == ["n9"]
    assert "licitacoes" not in la.resumo_doc(d, {}) and la.resumo_doc(d, {})["resumo"] is d["resumo"]


def test_repo_relê_so_quando_o_arquivo_muda_e_guarda_o_ultimo_bom(tmp_path):
    repo = LicitacoesRepo(lambda d: tmp_path / "published" / d, tmp_path)
    assert repo.atual_doc() is None
    cam = core_la.caminho_atual(tmp_path)
    core_la.gravar_atomico(cam, {"estado": "atual", "n": 1})
    a = repo.atual_doc()
    assert a["n"] == 1 and repo.atual_doc() is a
    core_la.gravar_atomico(cam, {"estado": "atual", "n": 22})                       # tamanho diferente: assinatura nova
    assert repo.atual_doc()["n"] == 22
    cam.write_bytes(b"nao e gzip")
    os.utime(cam, ns=(1, 1))
    assert repo.atual_doc()["n"] == 22                                              # leitura falha: fica o último documento bom
