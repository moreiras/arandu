# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — contratos de telecom por classe de serviço, UF, região e esfera: invariantes dos artefatos publicados sobre o dataset sintético (os recortes fecham entre si e com o produto
`contratos`, a contratação com itens de duas empresas conta uma vez, os cruzamentos fecham com os route servers e o SICI, ordem alfabética, sem valor por fornecedor)."""
import gzip
import json
import re
import shutil

import pytest

from core.common import configure_logging
from tests.synth.world import T1

ARQUIVO = "contratos/servicos.json.gz"
ARQUIVO_UFS = "contratos/ufs.json.gz"


def _ler(pub, rel=ARQUIVO):
    return json.loads(gzip.open(pub / rel, "rt", encoding="utf-8").read())


@pytest.fixture(scope="module")
def pub(pipeline):
    return pipeline[0] / "published" / T1


@pytest.fixture(scope="module")
def doc(pub):
    return _ler(pub)


@pytest.fixture(scope="module")
def ufs(pub):
    return _ler(pub, ARQUIVO_UFS)


def test_recortes_fecham_entre_si_e_com_a_cobertura(doc):
    n, c = doc["nacional"], doc["cobertura"]
    assert n["telecom"]["contratacoes"] + n["fora_telecom"]["contratacoes"] + n["nao_classificada"]["contratacoes"] == c["contratacoes"] > 0
    assert n["conectividade"]["contratacoes"] <= n["telecom"]["contratacoes"] and n["conectividade"]["valor"] <= n["telecom"]["valor"]
    assert sum(x["contratacoes"] for x in doc["por_classe"]) == c["contratacoes"]
    assert sum(x["contratacoes"] for x in doc["linhas"]) == c["contratacoes_com_uf"] == c["contratacoes"] - c["contratacoes_sem_uf"]
    assert sum(x["valor"] for x in doc["linhas"]) == pytest.approx(sum(x["valor"] for x in doc["por_classe"]))
    assert c["contratacoes_nao_classificadas"] == n["nao_classificada"]["contratacoes"] == 1                     # a contratação sem detalhe do sintético
    for r in n.values():
        assert r["grupos_fortes"] >= r["grupos"] and r["grupos"] <= r["fornecedores"] and r["valor_mediano_por_contratacao"] is not None


def test_contratacao_com_itens_de_duas_empresas_conta_uma_vez_e_o_produto_contratos_conta_por_raiz(doc, pub):
    resumo = _ler(pub, "contratos/resumo.json.gz")
    assert resumo["telecom"]["contratacoes"] == doc["nacional"]["telecom"]["contratacoes"] + 1          # a compra de link dedicado tem itens das operadoras 10 e 11
    assert resumo["telecom"]["itens"] == doc["nacional"]["telecom"]["itens"]
    assert resumo["telecom"]["valor"] == pytest.approx(doc["nacional"]["telecom"]["valor"])
    assert resumo["conectividade"]["contratacoes"] == doc["nacional"]["conectividade"]["contratacoes"] + 1


def test_territorio_fecha_com_o_nacional_e_a_regiao_soma_as_ufs(doc):
    por_uf, por_regiao, tel = doc["por_uf"], doc["por_regiao"], doc["nacional"]["telecom"]["contratacoes"]
    assert [x["uf"] for x in por_uf] == sorted(x["uf"] for x in por_uf)
    assert sum(x["contratacoes_telecom"] for x in por_uf) == sum(x["contratacoes_telecom"] for x in por_regiao) == tel
    assert sum(x["contratacoes_conectividade"] for x in por_uf) == doc["nacional"]["conectividade"]["contratacoes"]
    assert {x["regiao"] for x in por_uf} == {x["regiao"] for x in por_regiao} and set(doc["regioes"]) >= {x["regiao"] for x in por_regiao}
    assert sum(x["valor_conectividade"] for x in por_uf) == pytest.approx(doc["nacional"]["conectividade"]["valor"])
    for x in por_uf:
        assert (x["maior_contratacao_parcela_do_valor"] is None) == (x["valor_conectividade"] == 0) and 0 <= (x["maior_contratacao_parcela_do_valor"] or 0) <= 1
        assert x["grupos_conectividade_fortes"] >= x["grupos_conectividade"] and x["grupos_conectividade"] <= x["fornecedores_conectividade"]
    assert doc["marcadores"]["bgp_as"]["contratacoes"] == doc["marcadores"]["anti_ddos"]["contratacoes"] == 1


def test_linhas_ordenadas_por_uf_esfera_e_classe(doc):
    ordem = ["federal", "estadual", "municipal", "distrital"]
    chaves = [(x["uf"], ordem.index(x["esfera"]) if x["esfera"] in ordem else len(ordem), x["classe"]) for x in doc["linhas"]]
    assert chaves == sorted(chaves) and len(set(chaves)) == len(chaves)
    assert {x["regiao"] for x in doc["linhas"] if x["uf"] == "SP"} == {"Sudeste"}


def test_ufs_resumo_fecha_com_o_servicos(doc, ufs):
    uf = {x["uf"]: x for x in doc["por_uf"]}
    assert set(ufs["ufs"]) == set(uf)
    for k, v in ufs["ufs"].items():
        r = v["resumo"]
        assert r["contratacoes_telecom"] == uf[k]["contratacoes_telecom"] and r["contratacoes_conectividade"] == uf[k]["contratacoes_conectividade"]
        assert r["grupos_conectividade_fortes"] == uf[k]["grupos_conectividade_fortes"] and v["regiao"] == uf[k]["regiao"]
        assert sum(e["contratacoes_telecom"] for e in r["por_esfera"]) == r["contratacoes_telecom"] == sum(c["contratacoes"] for c in r["por_classe"])


def test_fornecedores_da_uf_ordem_alfabetica_sem_valor_e_fecham_com_contratos(ufs, pub):
    assert ufs["ordem"] == "alfabética pelo nome da empresa"
    ops = _ler(pub, "contratos/operadoras.json.gz")["operadoras"]
    soma: dict = {}
    for k, v in ufs["ufs"].items():
        nomes = [f["empresa"] for f in v["fornecedores"]]
        assert nomes == sorted(nomes, key=lambda n: (n is None, (n or "").casefold())), k
        for f in v["fornecedores"]:
            assert not {"valor", "valor_homologado", "valor_telecom"} & set(f) and f["contratacoes_telecom"] >= f["contratacoes_conectividade"] >= 0
            assert re.fullmatch(r"\d{14}", f["cnpj"]) and f["cnpj"][:8] == f["raiz"] and f["esferas"] and f["classes"] and f["orgaos"] >= 1
            soma[f["raiz"]] = soma.get(f["raiz"], 0) + f["contratacoes_telecom"]
    assert soma and all(ops[r]["telecom"]["contratacoes"] >= n for r, n in soma.items())


def test_ptts_asns_e_acessos_fecham_com_os_insumos(ufs, pub):
    sici = _ler(pub, "sici_municipios.json.gz")["municipios"]
    ixps = {e["code"]: json.loads((pub / "ixps" / f"{e['code']}.json").read_text(encoding="utf-8")) for e in json.loads((pub / "ixps" / "index.json").read_text(encoding="utf-8"))}
    diretos = {c: {int(a) for fam in ("v6", "v4") for a in (d.get(fam) or {}).get("asn_direct") or []} for c, d in ixps.items()}
    vistos = 0
    for uf, v in ufs["ufs"].items():
        for f in v["fornecedores"]:
            assert f["ptts"] == sorted(c for c, d in diretos.items() if set(f["asns"]) & d), (uf, f["raiz"])
            esperado = sum(op["acessos"] for m in sici.values() if m.get("uf") == uf for op in m["operadores"] if op.get("cnpj", "")[:8] == f["raiz"] and op["acessos"] > 0)
            assert f["acessos_uf"] == (esperado or None), (uf, f["raiz"])
            vistos += 1 if f["ptts"] and f["acessos_uf"] else 0
    assert vistos, "nenhum fornecedor com PTT e acessos: o cruzamento não está sendo testado"


def test_grupos_da_uf(ufs):
    achou = False
    for uf, v in ufs["ufs"].items():
        ids = [g["grupo_id"] for g in v["grupos"]]
        assert ids == sorted(ids) and len(set(ids)) == len(ids)
        for g in v["grupos"]:
            membros = [f for f in v["fornecedores"] if f["grupo_id"] == g["grupo_id"]]
            assert g["empresas"] == len(membros) >= 1 and g["fortes"]["empresas"] <= g["empresas"] and g["fortes"]["contratacoes_telecom"] <= g["contratacoes_telecom"]
            assert g["contratacoes_telecom"] <= sum(f["contratacoes_telecom"] for f in membros) and g["contratacoes_telecom"] >= max(f["contratacoes_telecom"] for f in membros)
            assert g["vinculo_provavel"] == any(f["vinculo_provavel"] for f in membros) and len(g["asns"]) <= g["asns_total"] and "valor" not in g
            achou = achou or g["empresas"] > 1
    assert achou, "nenhum grupo com duas empresas fornecedoras na mesma UF: o sintético não exercita o grupo"


def test_contagens_nao_trazem_cnpj_nem_nome_de_empresa(doc, pub):
    texto = json.dumps(doc, ensure_ascii=False)
    sici = _ler(pub, "sici_municipios.json.gz")["municipios"]
    assert not re.search(r"(?<!\d)\d{14}(?!\d)", texto) and "grp_" not in texto and '"cnpj"' not in texto and '"empresa"' not in texto and '"grupo_id"' not in texto
    assert not any(op.get("empresa") and op["empresa"] in texto for m in sici.values() for op in m["operadores"])


def test_natureza_limites_e_cobertura(doc, ufs):
    for d in (doc, ufs):
        assert d["natureza"] == "inferido" and d["metodo_versao"] == 1 and d["classificacao"]["avaliacao"] and d["insumos"]["grupos_societarios"] is True
        assert "Compras.gov.br" in d["limites"][0] and any("matriz" in x for x in d["limites"]) and any("sobre-representada" in x for x in d["limites"])
        assert any("órgão comprador" in x for x in d["limites"]) and any("não participação de mercado" in x or "não é participação de mercado" in x or "não mede" in x for x in d["limites"])
        assert any("Ausência não é zero" in x for x in d["limites"]) and any("regra automática" in x for x in d["limites"])
    assert doc["cobertura"] == ufs["cobertura"] and doc["cobertura"]["raizes_com_leitura"] >= doc["cobertura"]["raizes_com_contratacao"]


def test_retropreencher_so_acha_datas_sem_o_arquivo(pipeline, tmp_path):
    from products.contratos_servicos import build as cs

    base = pipeline[0]
    assert cs.datas_para_retropreencher(base) == []
    copia = tmp_path / "data"
    shutil.copytree(base / "published" / T1, copia / "published" / T1)
    shutil.copytree(base / "normalized" / T1 / "summary", copia / "normalized" / T1 / "summary")
    assert cs.datas_para_retropreencher(copia) == []
    (copia / "published" / T1 / ARQUIVO).unlink()
    assert cs.datas_para_retropreencher(copia) == [T1]
    assert cs.publicar_contratos_servicos(copia, T1, configure_logging())["ufs"] == len(_ler(base / "published" / T1, ARQUIVO_UFS)["ufs"])
    a, b = _ler(copia / "published" / T1), _ler(base / "published" / T1)
    for d in (a, b):
        d.pop("generated_at")
    assert a == b and cs.datas_para_retropreencher(copia) == []


def test_sem_normalizado_nao_gera_nada(tmp_path):
    from products.contratos_servicos import build as cs

    assert cs.publicar_contratos_servicos(tmp_path, T1, configure_logging()) == {}
    assert not (tmp_path / "published").exists()
