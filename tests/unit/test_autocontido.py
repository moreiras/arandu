# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Snapshot autocontido (`core/autocontido.py`, `publish/autocontido.py`): formato das rotas enxutas, escolha da base de IP, índice de pessoa
natural sem nome civil e retropreenchimento aditivo."""
import gzip
import json
import shutil
from pathlib import Path

from core import autocontido as A
from core import pessoa_natural
from core.common import configure_logging
from publish import autocontido as P

ROOT = Path(__file__).resolve().parents[2]
D = "2026-11-29"


def test_rotas_enxutas_voltam_iguais_na_ordem_original():
    rotas = [{"prefix": "198.18.0.0/24", "aspath": [64496, 64497], "nexthop": "x", "status": "*>"},
             {"prefix": "198.18.1.0/24", "aspath": [64496, 64496, 64498]},
             {"prefix": "198.18.0.0/24", "aspath": [64496, 64497]},          # repetida: a multiplicidade conta em `ixp_origin_paths`
             {"prefix": "198.18.9.0/24", "aspath": []},                        # sem AS_PATH: entra no prefix-set do PTT
             {"prefix": "", "aspath": [1]}]
    doc = A.compactar_rotas(rotas)
    assert len(doc["caminhos"]) == 3
    volta = A.expandir_rotas(json.loads(json.dumps(doc)))["routes"]
    assert volta == [{"prefix": r["prefix"], "aspath": r["aspath"]} for r in rotas if r["prefix"]]
    assert A.expandir_rotas({"routes": []}) is None                          # formato antigo não é aceito como enxuto


def _mmdb(base: Path, pasta: str, nome: str) -> Path:
    p = base / "raw" / pasta / nome
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(nome.encode())
    return p


def _geo(base: Path, fonte: str) -> None:
    p = base / "normalized" / D / "summary" / "geo_prefixes.json.gz"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(gzip.compress(json.dumps({"geo_source": fonte}).encode()))


def test_mmdb_exato_do_mes_citado(tmp_path):
    _mmdb(tmp_path, "dbip", "dbip-city-lite-2026-12.mmdb")
    alvo = _mmdb(tmp_path, "dbip", "dbip-city-lite-2026-11.mmdb")
    _geo(tmp_path, "dbip-lite-2026-11")
    arq, meta = P.escolher_mmdb(tmp_path, D)
    assert arq == alvo and meta["aproximacao"] is False and meta["fornecedor"] == "dbip-lite"


def test_mmdb_ausente_usa_o_mais_recente_do_mesmo_fornecedor_ate_o_mes(tmp_path):
    """Decisão do mantenedor (2026-12-03): GeoLite2 de 2026-11 não existe mais; as datas que o citam recebem o de 2026-10, rotulado."""
    _mmdb(tmp_path, "geolite2", "GeoLite2-City-2026-09.mmdb")
    alvo = _mmdb(tmp_path, "geolite2", "GeoLite2-City-2026-10.mmdb")
    _mmdb(tmp_path, "dbip", "dbip-city-lite-2026-11.mmdb")                  # outro fornecedor, mesmo mês: não serve
    _geo(tmp_path, "geolite2-2026-11")
    arq, meta = P.escolher_mmdb(tmp_path, D)
    assert arq == alvo and meta == {"citada": "geolite2-2026-11", "fornecedor": "geolite2", "mes": "2026-10", "aproximacao": True}


def test_mmdb_sem_nenhuma_base(tmp_path):
    _geo(tmp_path, "dbip-lite-2026-11")
    assert P.escolher_mmdb(tmp_path, D)[0] is None


def test_indice_de_pessoa_natural_gravado_sem_nome_civil_responde_igual():
    idx = pessoa_natural.Indice()
    idx.adicionar("12345678", asn=64500, cnpj="12345678000190", fantasia="Rede Exemplo", nomes=["JOSE DA SILVA EXEMPLO 12345678901"])
    gravado = idx.para_dict()
    texto = json.dumps(gravado, ensure_ascii=False)
    assert "SILVA" not in texto.upper() and "jose" not in texto.lower()
    lido = pessoa_natural.Indice.de_dict(json.loads(texto))
    for nome in ("JOSE DA SILVA EXEMPLO 12345678901", "José da Silva Exemplo, BR", "Outra Pessoa Qualquer"):
        assert lido.raiz_do_nome(nome) == idx.raiz_do_nome(nome)
    assert lido.e_titular(asn=64500) == idx.e_titular(asn=64500)
    assert lido.nome_publico("12345678") == idx.nome_publico("12345678") == "Rede Exemplo"
    assert pessoa_natural.Indice.de_dict(lido.para_dict()).para_dict() == gravado          # ida e volta estável


def test_retropreenchimento_e_aditivo_e_nao_toca_no_manifesto(tmp_path):
    pub = tmp_path / "published" / D
    pub.mkdir(parents=True)
    (pub / "manifest.json").write_text('{"snapshot_date": "%s"}' % D)
    antes = (pub / "manifest.json").read_bytes()
    norm = tmp_path / "normalized" / D
    (norm / "sp").mkdir(parents=True)
    (norm / "sp" / "routes-v4.json.gz").write_bytes(gzip.compress(json.dumps({"routes": [{"prefix": "198.18.0.0/24", "aspath": [1, 2]}]}).encode()))
    (norm / "sp" / "prefix-set-v4.json.gz").write_bytes(gzip.compress(b'["198.18.0.0/24"]'))
    (norm / "summary").mkdir()
    shutil.copyfile(ROOT / "tests" / "fixtures" / "raw" / "dbip" / "dbip-city-lite-2026-09.sample.mmdb",
                    _mmdb(tmp_path, "dbip", "dbip-city-lite-2026-11.mmdb"))
    _geo(tmp_path, "dbip-lite-2026-11")
    (pub / "interno" / "ptt" / "sp").mkdir(parents=True)
    (pub / "interno" / "ptt" / "sp" / "prefix-set-v4.json.gz").write_bytes(b"ja-estava")
    log = configure_logging()
    doc = P.gravar(tmp_path, D, log, retro=True)
    assert (pub / "manifest.json").read_bytes() == antes
    assert (pub / "interno" / "ptt" / "sp" / "prefix-set-v4.json.gz").read_bytes() == b"ja-estava"       # nada existente é reescrito
    assert doc["modo"] == "retropreenchimento" and "ptt/sp/prefix-set-v4.json.gz" in doc["mantidos"]
    assert A.expandir_rotas(A.ler(pub / "interno" / "ptt" / "sp" / "rotas-v4.json.gz"))["routes"] == [{"prefix": "198.18.0.0/24", "aspath": [1, 2]}]
    assert A.mmdb(tmp_path, D).read_bytes() == (tmp_path / "raw" / "dbip" / "dbip-city-lite-2026-11.mmdb").read_bytes()
    meta = A.ler(pub / "interno" / "geoip" / "base.json")
    assert meta["sha256"] == doc["arquivos"]["geoip/dbip-city-lite-2026-11.mmdb"]["sha256"]
    assert {x["item"] for x in doc["lacunas"]} >= {"ptt/membros", A.GEO_ORGS}
    assert P.sem_interno(tmp_path) == []
    assert P.gravar(tmp_path, D, log, retro=True) == A.sidecar(tmp_path, D)                # já feito: não refaz


def test_membros_vem_do_armazem_quando_o_bruto_saiu(tmp_path):
    pub = tmp_path / "published" / D
    pub.mkdir(parents=True)
    (pub / "manifest.json").write_text(json.dumps({"sources": [{"id": "ixbr_api", "as_of": "2026-11-21"}]}))
    for versao, asns in (("2026-11-21", [64496, 64497]), ("2026-11-28", [1])):
        p = tmp_path / "sources" / "ixbr_api" / versao / "data" / "raw" / "sp" / "ixbr_members.json"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"members": [{"asn": a} for a in asns]}))
    g = P.Gravador(tmp_path, D, configure_logging(), retro=True, force=False)
    P._membros(g)
    assert A.ler(pub / "interno" / A.MEMBROS)["membros"] == {"sp": [64496, 64497]}       # a versão citada, não a mais nova
    assert g.arquivos[A.MEMBROS]["origem"].startswith("sources/ixbr_api/2026-11-21/")


def test_doctor_aponta_data_publicada_sem_interno(tmp_path):
    from arandu import ops
    from core.catalog.loader import load_catalog

    (tmp_path / "published" / D).mkdir(parents=True)
    (tmp_path / "published" / D / "manifest.json").write_text("{}")
    r = {x["nome"]: x for x in ops.diagnostico(load_catalog(ROOT / "catalog"), tmp_path, ROOT, D)}
    assert r["autocontido"]["estado"] == "erro" and D in r["autocontido"]["detalhe"]
    (tmp_path / "published" / D / "interno").mkdir()
    (tmp_path / "published" / D / "interno" / "autocontido.json").write_text('{"versao": 1}')
    r = {x["nome"]: x for x in ops.diagnostico(load_catalog(ROOT / "catalog"), tmp_path, ROOT, D)}
    assert r["autocontido"]["estado"] == "ok"
