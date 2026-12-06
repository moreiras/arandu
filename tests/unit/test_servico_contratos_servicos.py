# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — leitura das contratações por classe de serviço (`api.services.contratos_servicos`) e a soma por classe (`api.services.contratos`)."""
import pytest

from api.services import contratos as ctr
from api.services import contratos_servicos as cs
from api.services.empresas import EmpresasErro


def _doc():
    return {"snapshot_date": "2026-12-01", "natureza": "inferido", "fonte": {"nome": "F"}, "aviso": "a", "limites": ["l"], "cobertura": {"contratacoes": 3}, "classificacao": {
        "avaliacao": {"medida_em": "2026-12-05", "n": 10, "amostra": "x", "acuracia_classe": 0.8, "acuracia_4_niveis": 0.9, "telecom": {"precisao": 1}, "conectividade": {"precisao": 1}, "leitura": "longa"}},
        "ordem": "alfabética", "criterio_fornecedor": "c", "nacional": {"telecom": {}}, "por_classe": [], "marcadores": {}, "por_regiao": [], "por_uf": [], "linhas": [{"classe": "tv"}],
        "ufs": {"SP": {"regiao": "Sudeste", "resumo": {"x": 1}, "fornecedores": [{"raiz": str(i)} for i in range(5)], "grupos": [{"grupo_id": "g"}]}}}


def test_nacional_sem_linhas_por_padrao():
    d = _doc()
    assert "linhas" not in cs.nacional(d) and cs.nacional(d, True)["linhas"] == d["linhas"] and cs.nacional(d)["nacional"] == d["nacional"]


def test_uf_pagina_na_ordem_publicada_e_conta_o_total():
    d = _doc()
    r = cs.uf(d, "SP", 2, 1)
    assert [f["raiz"] for f in r["fornecedores"]] == ["1", "2"] and r["total_fornecedores"] == 5 and r["limit"] == 2 and r["offset"] == 1 and r["grupos"] == [{"grupo_id": "g"}]
    assert cs.uf(d, "SP", 100, 9)["fornecedores"] == []


def test_sigla_valida_e_uf_sem_contratacao():
    assert cs.sigla(" sp ") == "SP"
    for ruim in ("", "S", "SPX", "1A", None):
        with pytest.raises(EmpresasErro) as e:
            cs.sigla(ruim)
        assert e.value.status == 400
    with pytest.raises(EmpresasErro) as e:
        cs.uf(_doc(), "ZZ", 10, 0)
    assert e.value.status == 404


def test_medida_resumida_do_classificador():
    m = cs.medida_do_classificador(_doc()["classificacao"])
    assert m == {"medida_em": "2026-12-05", "n": 10, "amostra": "x", "acuracia_classe": 0.8, "acuracia_4_niveis": 0.9, "telecom": {"precisao": 1}, "conectividade": {"precisao": 1}}
    assert cs.medida_do_classificador(None) is None and cs.medida_do_classificador({}) is None


def test_soma_por_classe_junta_as_classes_e_ignora_quem_nao_tem_o_campo():
    a = {"por_classe": [{"classe": "tv", "contratacoes": 1, "itens": 2, "valor": 10.5}], "telecom": {"contratacoes": 1, "itens": 2, "valor": 10.5}, "fora_telecom": {"contratacoes": 0, "itens": 0, "valor": 0.0}}
    b = {"por_classe": [{"classe": "tv", "contratacoes": 2, "itens": 2, "valor": 4.25}, {"classe": "satelite", "contratacoes": 1, "itens": 1, "valor": 1.0}], "telecom": {"contratacoes": 3, "itens": 3, "valor": 5.25}}
    velha = {"itens": 1}
    s = ctr.soma_por_classe([a, b, velha])
    assert s["por_classe"] == [{"classe": "satelite", "contratacoes": 1, "itens": 1, "valor": 1.0}, {"classe": "tv", "contratacoes": 3, "itens": 4, "valor": 14.75}]
    assert s["telecom"] == {"contratacoes": 4, "itens": 5, "valor": 15.75} and s["fora_telecom"]["contratacoes"] == 0 and s["conectividade"] is None
    assert set(ctr.soma_por_classe([velha]).values()) == {None} and set(ctr.soma_por_classe([]).values()) == {None}


def test_resumo_traz_a_classe_e_snapshot_antigo_sai_nulo():
    doc = {"por_ano": [], "por_uf": [{"uf": "SP", "itens": 1, "contratacoes": 1, "valor": 2.0}], "por_esfera": [], "valor_homologado": 2.0}
    assert ctr.resumo(doc)["telecom"] is None and ctr.resumo(doc)["classificacao"] is None
    assert ctr.resumo(doc, "sp") == {**{k: None for k in ctr._META}, "uf": "SP", "itens": 1, "contratacoes": 1, "valor": 2.0}
    novo = {**doc, "telecom": {"contratacoes": 1}, "por_uf": [{"uf": "SP", "itens": 1, "contratacoes": 1, "valor": 2.0, "contratacoes_telecom": 1, "valor_telecom": 2.0}]}
    assert ctr.resumo(novo)["telecom"] == {"contratacoes": 1} and ctr.resumo(novo, "SP")["valor_telecom"] == 2.0


def _pncp():
    d = _doc()
    d["por_esfera"], d["por_modalidade"], d["por_ano"], d["grupos_classe"] = [{"esfera": "federal"}], [{"modalidade": "Dispensa"}], [{"ano": 2026}], ["telecom"]
    return d


def test_nacional_do_pncp_traz_os_recortes_dele_e_nao_os_marcadores():
    d, p = _doc(), _pncp()
    assert "por_esfera" not in cs.nacional(d) and "marcadores" in cs.nacional(d) and "grupos_classe" not in cs.nacional(d)      # o do Compras.gov.br não muda
    r = cs.nacional(p, pncp=True)
    assert "marcadores" not in r and r["por_esfera"] == [{"esfera": "federal"}] and r["por_modalidade"] and r["por_ano"] and r["grupos_classe"] == ["telecom"] and "linhas" not in r
    assert cs.nacional(p, True, pncp=True)["linhas"] == p["linhas"]


def test_uf_sem_contratacao_no_pncp_diz_que_o_historico_esta_em_construcao():
    with pytest.raises(EmpresasErro) as e:
        cs.uf(_doc(), "ZZ", 10, 0, pncp=True)
    assert e.value.status == 404 and "PNCP" in e.value.mensagem and "em construção" in e.value.mensagem
    assert cs.uf(_doc(), "SP", 2, 0, pncp=True) == cs.uf(_doc(), "SP", 2, 0)


def test_medida_do_classificador_so_traz_a_acuracia_de_telecom_quando_a_medicao_tem():
    base = {"avaliacao": {"n": 1, "telecom": {}, "conectividade": {}}}
    assert "acuracia_classe_telecom" not in cs.medida_do_classificador(base)
    assert cs.medida_do_classificador({"avaliacao": {**base["avaliacao"], "acuracia_classe_telecom": 0.9}})["acuracia_classe_telecom"] == 0.9

