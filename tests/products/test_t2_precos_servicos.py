# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — preço homologado de links em contratações públicas: invariantes dos artefatos publicados sobre o dataset sintético (o funil fecha, cada motivo de descarte é contado,
estatística só com n mínimo e sem média, ordem por data e não por preço, nome só do que o projeto já publicou, sem descrição detalhada)."""
import gzip
import json
import shutil

import pytest

from core.common import configure_logging
from tests.synth.precos import FORA_DO_UNIVERSO
from tests.synth.world import T1

ARQUIVO = "contratos/precos.json.gz"
ARQUIVO_OBS = "contratos/precos_observacoes.json.gz"


def _ler(pub, rel=ARQUIVO):
    return json.loads(gzip.open(pub / rel, "rt", encoding="utf-8").read())


@pytest.fixture(scope="module")
def pub(pipeline):
    return pipeline[0] / "published" / T1


@pytest.fixture(scope="module")
def doc(pub):
    return _ler(pub)


@pytest.fixture(scope="module")
def obs(pub):
    return _ler(pub, ARQUIVO_OBS)


def test_funil_fecha_e_cada_motivo_e_contado(doc):
    f = doc["funil"]
    assert f["lidos"] == 23 and f["lidos"] >= f["e_link"] >= f["com_capacidade"] >= f["papel_decidido"] >= f["dentro_da_faixa"] == f["utilizaveis"] == doc["observacoes"] == 15
    assert doc["descartes"] == {"codigo_sem_preco_por_mbps": 1, "nao_e_link": 1, "sem_capacidade": 1, "varias_capacidades": 1, "prazo_desconhecido": 1, "quantidade_ambigua": 1,
                                "preco_simbolico": 1, "fora_da_faixa": 1}
    assert f["lidos"] - f["utilizaveis"] == sum(doc["descartes"].values()) and doc["fora_da_faixa_por_classe"] == {"internet_dedicada": 1}
    assert sum(x["lidos"] for x in doc["funil_por_codigo"]) == f["lidos"] and {x["codigo_catser"] for x in doc["funil_por_codigo"]} == {26484, 26557, 26387}


def test_agregados_so_com_n_minimo_e_sem_media(doc):
    assert doc["n_minimo"] == 10 and doc["compras_minimo"] == 5 and doc["metodo"]["compras_minimo"] == 5 and '"media"' not in json.dumps(doc["agregados"]) and '"mean"' not in json.dumps(doc["agregados"])
    com = [a for a in doc["agregados"] if a["preco_mbps_mes"]]
    assert com and all(a["n"] >= doc["n_minimo"] and a["compras"] >= doc["compras_minimo"] and a["sem_estatistica_por"] is None for a in com)
    assert all(a["preco_mbps_mes"] is None and a["sem_estatistica_por"] == "n" for a in doc["agregados"] if a["n"] < doc["n_minimo"])
    br = next(a for a in com if a["recorte"] == "brasil")
    assert (br["ano"], br["forma"], br["classe"], br["faixa_capacidade"], br["n"]) == (2026, "compra_firme", "internet_dedicada", "de_100_a_300", 12)
    assert br["preco_mbps_mes"] == {"minimo": 4.0, "p25": 5.375, "mediana": 6.75, "p75": 8.125, "maximo": 9.5} and br["esferas"] == {"federal": 12}
    assert {(a["recorte"], a["territorio"]) for a in doc["agregados"] if a["classe"] == "internet_dedicada" and a["ano"] == 2026} >= {("uf", "SP"), ("uf", "RJ"), ("regiao", "Sudeste")}
    srp = [a for a in doc["agregados"] if a["forma"] == "registro_de_preco"]
    assert srp and all(a["classe"] == "banda_larga" for a in srp)                           # registro de preço separado da compra firme
    for recorte in ("regiao", "uf"):
        assert sum(a["n"] for a in doc["agregados"] if a["recorte"] == recorte) == sum(a["n"] for a in doc["agregados"] if a["recorte"] == "brasil")


def test_observacoes_ordem_por_data_e_sem_descricao_detalhada(obs, doc):
    linhas = obs["observacoes"]
    assert obs["ordem"] == "data da compra decrescente, depois o id do item" and len(linhas) == doc["observacoes"]
    chaves = [(o["data_compra"], o["id"]) for o in linhas]
    assert chaves == sorted(chaves, key=lambda c: (c[0], -int(c[1])), reverse=True)
    texto = json.dumps(obs, ensure_ascii=False)
    assert all(len(o["trecho_capacidade"] or "") <= 160 for o in linhas)
    assert '"detalhe"' not in texto and "descricaoDetalhadaItem" not in texto
    for o in linhas:
        assert o["preco_mbps_mes"] == pytest.approx(o["mensalidade"] / o["capacidade_mbps"], rel=1e-3) and o["modalidade"]["natureza"] == "inferida"
        assert len(o["id_compra"]) == 17 and len(o["cnpj"]) == 14 and o["forma"] in ("compra_firme", "registro_de_preco")
    sat = next(o for o in linhas if o["codigo_catser"] == 26557)
    assert sat["classe"] == "satelite" and sat["nome_catser"] == "ACESSO A INTERNET VIA SATELITE"
    assert sum(1 for o in linhas if o["numero_pncp"]) == doc["observacoes_com_numero_pncp"] == 1


def test_nome_so_do_publicado_e_fornecedor_fora_sai_sem_nome(obs, pub, doc):
    ops = _ler(pub, "contratos/operadoras.json.gz")["operadoras"]
    for o in obs["observacoes"]:
        if o["cnpj"] == FORA_DO_UNIVERSO:
            assert o["empresa"] is None
        else:
            assert o["empresa"] == ops[o["cnpj"][:8]]["nome"]
    assert doc["observacoes_com_nome"] == sum(1 for o in obs["observacoes"] if o["empresa"]) < doc["observacoes"]
    assert '"cnpj"' not in json.dumps(doc) and '"empresa"' not in json.dumps(doc)


def test_metadados_e_o_que_nao_da_para_afirmar(doc, obs):
    for d in (doc, obs):
        assert d["natureza"] == "inferido" and d["metodo_versao"] == 1 and d["nome"] == "preço homologado em contratações públicas realizadas no Compras.gov.br"
        assert d["metodo"]["avaliacao"]["n"] == 115 and "R$ por Mbps por mês" in d["unidade"]
        texto = " ".join(d["nao_afirma"])
        for termo in ("SLA", "ICMS", "lote", "Registro de preço", "órgão comprador", "Compras.gov.br"):
            assert termo in texto, termo
        for proibido in ("caro", "barato", "sobrepreço", "preço de mercado", "preço justo"):
            assert proibido not in json.dumps(d, ensure_ascii=False).lower(), proibido


def test_retropreencher_so_acha_datas_sem_o_arquivo(pipeline, tmp_path):
    from products.precos_servicos import build as ps

    base = pipeline[0]
    assert ps.datas_para_retropreencher(base) == []
    copia = tmp_path / "data"
    shutil.copytree(base / "published" / T1, copia / "published" / T1)
    shutil.copytree(base / "normalized" / T1 / "summary", copia / "normalized" / T1 / "summary")
    (copia / "published" / T1 / ARQUIVO).unlink()
    (copia / "published" / T1 / ARQUIVO_OBS).unlink()
    assert ps.datas_para_retropreencher(copia) == [T1]
    assert ps.publicar_precos_servicos(copia, T1, configure_logging())["observacoes"] == 15
    a, b = _ler(copia / "published" / T1), _ler(base / "published" / T1)
    for d in (a, b):
        d.pop("generated_at")
    assert a == b and ps.datas_para_retropreencher(copia) == []


def test_sem_normalizado_nao_gera_nada(tmp_path):
    from products.precos_servicos import build as ps

    assert ps.publicar_precos_servicos(tmp_path, T1, configure_logging()) == {}
    assert not (tmp_path / "published").exists()


def test_celula_de_uma_so_compra_fica_sem_estatistica_e_diz_o_motivo():
    """127 itens de um mesmo registro de preço não são 127 observações: n alcança o mínimo, as compras não."""
    from products.precos_servicos.build import _agregados

    def o(i, compra):
        return {"ano": 2026, "forma": "registro_de_preco", "uf": "SP", "regiao": "Sudeste", "classe": "banda_larga", "faixa_capacidade": "de_10_a_50", "esfera": "estadual",
                "id_compra": compra, "preco_mbps_mes": 5.0 + i}
    brasil = lambda obs, c: next(a for a in _agregados(obs, 10, c) if a["recorte"] == "brasil")
    uma = brasil([o(i, "C1") for i in range(12)], 5)
    assert uma["n"] == 12 and uma["compras"] == 1 and uma["preco_mbps_mes"] is None and uma["sem_estatistica_por"] == "compras"
    cinco = brasil([o(i, f"C{i % 5}") for i in range(12)], 5)
    assert cinco["compras"] == 5 and cinco["sem_estatistica_por"] is None and cinco["preco_mbps_mes"]["mediana"] == 10.5
    pouco = brasil([o(i, "C1") for i in range(3)], 5)
    assert pouco["sem_estatistica_por"] == "n"
