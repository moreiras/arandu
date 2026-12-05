# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — grupos com sessão própria nos PTTs, por distância: invariantes dos artefatos publicados sobre o dataset sintético (as situações fecham com os grupos de
cada faixa, as sessões fecham com os route servers, perfil e percentis, lista ordenada, privacidade do arquivo de contagens)."""
import gzip
import json
import re
import shutil

import pytest

from core.common import configure_logging
from tests.products.conftest import patch_area_influencia
from tests.synth.world import T1

ARQUIVO = "territorio/adesao_ptt.json.gz"
ARQUIVO_GRUPOS = "territorio/adesao_ptt_grupos.json.gz"
SITUACOES = ("com_sessao", "por_terceiros", "sessao_em_outro_ptt", "em_nenhum_ptt")


def _ler(pub, rel=ARQUIVO):
    return json.loads(gzip.open(pub / rel, "rt", encoding="utf-8").read())


@pytest.fixture(scope="module")
def pub(pipeline):
    return pipeline[0] / "published" / T1


@pytest.fixture(scope="module")
def doc(pub):
    return _ler(pub)


@pytest.fixture(scope="module")
def grupos(pub):
    return _ler(pub, ARQUIVO_GRUPOS)


def _diretos(pub, code):
    d = json.loads((pub / "ixps" / f"{code}.json").read_text(encoding="utf-8"))
    return {int(a) for fam in ("v6", "v4") for a in (d.get(fam) or {}).get("asn_direct") or []}


def _faixas_fecham(faixas, sem_asn_total=None):
    for f in faixas:
        assert sum(f[s] for s in SITUACOES) == f["grupos"], f
    assert [f["de_km"] for f in faixas][0] == 0 and faixas[-1]["ate_km"] is None
    assert all(a["ate_km"] == b["de_km"] for a, b in zip(faixas, faixas[1:]))              # faixas contíguas
    if sem_asn_total is not None:
        assert sum(f["sem_asn"] for f in faixas) == sem_asn_total


def test_situacoes_de_cada_faixa_somam_os_grupos_e_as_faixas_somam_o_total(doc):
    t = doc["totais"]
    assert t["grupos"] > 0 and t["grupos_sem_asn"] > 0                                      # o mundo sintético tem provedor sem ASN
    for code, p in doc["ptts"].items():
        _faixas_fecham(p["faixas"], t["grupos_sem_asn"])
        assert sum(f["grupos"] for f in p["faixas"]) == t["grupos"], code
        assert sum(f["com_sessao"] for f in p["faixas"]) == p["sessoes"]["grupos"]
        _faixas_fecham(p["fortes"]["faixas"])
        assert sum(f["com_sessao"] for f in p["fortes"]["faixas"]) == p["fortes"]["grupos"]


def test_acessos_fecham_com_o_sici(doc, pub):
    sici = _ler(pub, "sici_municipios.json.gz")["municipios"]
    total = sum(op["acessos"] for m in sici.values() for op in m["operadores"] if op.get("cnpj") and op["acessos"] > 0)
    t = doc["totais"]
    assert t["acessos"] + t["acessos_sem_asn"] + t["acessos_sem_centroide"] == total


def test_sessoes_fecham_com_os_route_servers(doc, pub):
    for code, p in doc["ptts"].items():
        s = p["sessoes"]
        assert s["asns"] == len(_diretos(pub, code)) > 0
        assert s["asns"] == s["asns_de_grupos_com_acessos"] + s["asns_sem_acessos_declarados"]
        assert s["grupos"] <= s["asns_de_grupos_com_acessos"]                              # cada grupo com sessão tem ao menos um ASN ali
        assert s["grupos"] <= doc["totais"]["grupos_com_sessao_em_algum_ptt"] <= doc["totais"]["grupos"]
        assert p["fortes"]["grupos"] <= doc["totais"]["fortes"]["grupos"]
    assert doc["insumos"]["ptts_com_sessoes"] >= len(doc["ptts"])


def test_perfil_nao_decresce_e_percentis_ordenados(doc):
    for code, p in doc["ptts"].items():
        for medida in ("mais_proximo", "mediana"):
            fr = [x for x in p["perfil"][medida] if x is not None]
            assert len(p["perfil"][medida]) == len(p["perfil"]["km"]) == len(doc["parametros"]["perfil_km"])
            assert all(a <= b + 1e-9 for a, b in zip(fr, fr[1:])) and all(0 <= x <= 1 for x in fr), (code, medida)
            if p["sessoes"]["grupos"]:
                assert fr[-1] <= 1 and len(fr) == len(p["perfil"]["km"])
            else:
                assert not fr                                                              # sem grupo com sessão não há curva
            d = p["distancia"][medida]
            valores = [d["p50_km"], d["p80_km"], d["p90_km"]]
            assert all(v is None for v in valores) if not p["sessoes"]["grupos"] else valores == sorted(valores) and valores[0] >= 0
        assert p["distancia"]["mais_proximo"]["p50_km"] is None or p["distancia"]["mais_proximo"]["p50_km"] <= p["distancia"]["mediana"]["p50_km"]   # por grupo, o município mais próximo nunca está além da mediana


def test_lista_ordenada_sem_grupo_com_sessao(doc, grupos, pub):
    assert doc["parametros"]["lista_max"] == grupos["lista_max"] and grupos["situacoes"] == list(SITUACOES[1:])
    assert set(grupos["ptts"]) == set(doc["ptts"])
    for code, lista in grupos["ptts"].items():
        faixas = doc["ptts"][code]["faixas"]
        assert lista["total"] == sum(f["por_terceiros"] + f["sessao_em_outro_ptt"] + f["em_nenhum_ptt"] for f in faixas)
        assert len(lista["grupos"]) == min(lista["total"], grupos["lista_max"])
        chaves = [(g["km_mais_proximo"], -g["acessos"]) for g in lista["grupos"]]
        assert chaves == sorted(chaves), code
        diretos = _diretos(pub, code)
        for g in lista["grupos"]:
            assert g["situacao"] in SITUACOES[1:] and not (set(g["asns"]) & diretos), (code, g)      # quem tem sessão no PTT não aparece na lista
            assert re.fullmatch(r"\d{14}", g["cnpj"]) and g["acessos"] > 0 and g["empresas"] >= 1 and g["km_mediana"] >= 0
            assert len(g["asns"]) <= 20 and g["asns"], g


def test_contagens_nao_trazem_cnpj_grupo_nem_nome_de_operadora(doc, pub):
    texto = json.dumps(doc, ensure_ascii=False)
    sici = _ler(pub, "sici_municipios.json.gz")["municipios"]
    assert not re.search(r"(?<!\d)\d{14}(?!\d)", texto) and "grp_" not in texto
    assert not any(op["cnpj"] in texto or op["cnpj"][:8] in texto or (op.get("empresa") and op["empresa"] in texto) for m in sici.values() for op in m["operadores"])
    assert '"cnpj"' not in texto and '"empresa"' not in texto and '"grupo_id"' not in texto


def test_natureza_parametros_e_rotulos(doc, grupos):
    assert doc["natureza"] == grupos["natureza"] == "inferido" and doc["parametros"]["vinculo"] == "grupo"
    assert doc["situacoes"] == list(SITUACOES) + ["sem_asn"] and doc["insumos"]["grupos_societarios"] is True
    assert all(isinstance(x, str) and x for x in doc["limites"]) and set(doc["metodo"]) >= {"unidade", "sessao", "distancia", "situacoes", "faixas"}


def test_retropreencher_so_acha_datas_sem_o_arquivo(pipeline, tmp_path):
    from products.adesao_ptt import build as adesao

    base = pipeline[0]
    assert adesao.datas_para_retropreencher(base) == []
    copia = tmp_path / "data"
    shutil.copytree(base / "published" / T1, copia / "published" / T1)
    assert adesao.datas_para_retropreencher(copia) == []
    (copia / "published" / T1 / ARQUIVO).unlink()
    assert adesao.datas_para_retropreencher(copia) == [T1]
    with pytest.MonkeyPatch.context() as mp:
        patch_area_influencia(mp)
        assert adesao.publicar_adesao(copia, T1, configure_logging())["ptts"] == len(_ler(base / "published" / T1)["ptts"])
    assert _ler(copia / "published" / T1)["totais"] == _ler(base / "published" / T1)["totais"]
