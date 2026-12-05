# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — influência estimada dos PTTs: invariantes do artefato publicado sobre o dataset sintético (contas fecham com o SICI, parcelas,
percentis, curva de alcance, somas só com vínculo forte, privacidade).

O mundo sintético não tem CDN da lista curada nos PTTs: o artefato do pipeline só reparte a parcela que não é de CDN. Para exercitar o
caminho das CDNs sem mexer no mundo (e nos ouros de API e MCP), uma cópia do publicado ganha um `cdns.json` com duas CDNs fictícias e o
produto é recalculado sobre ela."""
import gzip
import json
import re
import shutil

import pytest

from core.common import configure_logging
from tests.products.conftest import patch_area_influencia
from tests.synth.world import T1

ARQUIVO = "territorio/influencia_ptt.json.gz"
FORA = ("sem_asn", "sem_espaco_anunciado", "prefixo_fora_dos_ptts", "conteudo_sem_ptt_viavel")
CDNS_FICTICIAS = [{"name": "CDN Fictícia A", "asns": [4200000104], "ixbr": ["za", "zb"]},     # 4200000104 é membro do za e do zb
                  {"name": "CDN Fictícia B", "asns": [262704], "ixbr": ["zb", "zc"]}]         # alvo de "no export" do 64504 no zb


def _ler(pub):
    return json.loads(gzip.open(pub / ARQUIVO, "rt", encoding="utf-8").read())


def _sici(base):
    return json.loads(gzip.open(base / "published" / T1 / "sici_municipios.json.gz", "rt", encoding="utf-8").read())["municipios"]


@pytest.fixture(scope="module")
def com_cdns(pipeline, tmp_path_factory):
    """O publicado de T1 copiado, com duas CDNs fictícias em `cdns.json`, e o produto recalculado sobre a cópia."""
    base, _ = pipeline
    copia = tmp_path_factory.mktemp("influencia") / "data"
    shutil.copytree(base / "published" / T1, copia / "published" / T1)
    (copia / "published" / T1 / "cdns.json").write_text(json.dumps({"snapshot_date": T1, "cdns": CDNS_FICTICIAS}), encoding="utf-8")
    from products.influencia_ptt import build as influencia

    with pytest.MonkeyPatch.context() as mp:
        patch_area_influencia(mp)
        influencia.publicar_influencia(copia, T1, configure_logging())
    return _ler(copia / "published" / T1)


@pytest.fixture(scope="module", params=["pipeline", "com_cdns"])
def doc(request, pipeline):
    return _ler(pipeline[0] / "published" / T1) if request.param == "pipeline" else request.getfixturevalue("com_cdns")


def test_contas_fecham_com_o_sici(doc, pipeline):
    sici = _sici(pipeline[0])
    t = doc["totais"]
    assert t["acessos"] == sum(op["acessos"] for m in sici.values() for op in m["operadores"] if op.get("cnpj"))
    assert abs(t["atribuidos"] + sum(t[k] for k in FORA) + t["sem_centroide"] - t["acessos"]) <= 5         # arredondamento de cada parcela
    assert abs(sum(p["acessos_atribuidos"] for p in doc["ptts"].values()) - t["atribuidos"]) <= len(doc["ptts"])
    assert 0 < t["atribuidos"] < t["acessos"]
    for ibge, m in doc["municipios"].items():
        assert m["atribuidos"] + sum(m["fora"]) <= m["acessos"] + 2
        assert all(-1 <= x for x in m["fora"]) and len(m["fora"]) == len(doc["campos_fora"])
        assert all(0 <= parcela <= 1 for _, parcela in m["ptts"]) and sum(parcela for _, parcela in m["ptts"]) <= 1 + 1e-3
        assert m["n_efetivo"] is None or 1 <= m["n_efetivo"] <= len(doc["ptts"])
        assert ibge in doc["municipios_nomes"]


def test_percentis_origem_e_curva_de_alcance(doc):
    for code, p in doc["ptts"].items():
        if not p["acessos_atribuidos"]:
            continue
        assert 0 <= p["p50_km"] <= p["p80_km"] <= p["p90_km"]
        assert abs(p["origem"]["sessao_propria"] + p["origem"]["terceiros"] - 1) <= 1e-3
        fr = [f for _, f in p["perfil_km"]]
        assert [d for d, _ in p["perfil_km"]] == sorted(d for d, _ in p["perfil_km"])
        assert all(a <= b + 1e-9 for a, b in zip(fr, fr[1:])) and fr[-1] <= 1
        assert 1 <= p["municipios_80"] <= p["municipios"]
        assert all(0 <= x[1] <= 1 for x in p["municipios_parcela"].values())


def test_somas_fortes_nunca_tem_mais_vinculo_do_que_o_grupo(doc):
    t, f = doc["totais"], doc["totais"]["somas_fortes"]
    assert f["sem_asn"] >= t["sem_asn"]                     # o nível forte está contido no do grupo: menos ASNs, nunca mais
    assert abs(f["atribuidos"] + sum(f[k] for k in FORA) + t["sem_centroide"] - t["acessos"]) <= 5
    assert all(p["acessos_atribuidos_fortes"] >= 0 for p in doc["ptts"].values())


def test_insumos_e_calibracao(doc):
    i = doc["insumos"]
    assert i["grupos_societarios"] and i["rs_policy"] and i["asns_com_prefixos"] > 0 and i["trafego"] >= 1
    c = doc["calibracao"]
    assert c["ptts_usados"] == i["trafego"] and c["kappa_bps_por_acesso"] > 0
    assert doc["natureza"] == "inferido" and doc["parametros"]["vinculo"] == "grupo" and doc["campos_fora"] == list(FORA)


def test_cdns_da_lista_entram_na_reparticao(pipeline, com_cdns):
    sem = _ler(pipeline[0] / "published" / T1)
    assert sem["insumos"]["cdns"] == 0 and com_cdns["insumos"]["cdns"] == 2
    assert com_cdns["totais"]["atribuidos"] > sem["totais"]["atribuidos"]                       # o conteúdo das CDNs passa a ter PTT viável
    assert com_cdns["totais"]["conteudo_sem_ptt_viavel"] < sem["totais"]["conteudo_sem_ptt_viavel"]
    assert {c: p["cdns"] for c, p in com_cdns["ptts"].items()} == {"za": 1, "zb": 2, "zc": 1}


def test_artefato_nao_traz_cnpj_grupo_nem_nome_de_operadora(doc, pipeline):
    texto = json.dumps(doc, ensure_ascii=False)
    sici = _sici(pipeline[0])
    assert not re.search(r"(?<!\d)\d{14}(?!\d)", texto) and "grp_" not in texto
    assert not any(op["cnpj"] in texto or op["cnpj"][:8] in texto or (op.get("empresa") and op["empresa"] in texto) for m in sici.values() for op in m["operadores"])
    assert '"cnpj"' not in texto and '"empresa"' not in texto and '"grupo_id"' not in texto
