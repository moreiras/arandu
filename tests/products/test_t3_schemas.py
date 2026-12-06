# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T3 — contrato dos artefatos publicados (esquemas JSON em tests/contracts/schemas/).

Valida o publicado do dataset sintético (sempre) e, quando existir, uma amostra do snapshot real
(`ARANDU_REAL_PUBLISHED`, padrão o mais recente em `data/published/`; pulado se ausente — o CI não tem `data/`).
Campo novo é permitido; remoção de campo exigido ou mudança de tipo falha.
"""
import copy
import gzip
import json
import os
import random
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from tests.synth.world import T0, T1

SCHEMAS = Path(__file__).resolve().parents[1] / "contracts" / "schemas"
ROOT = Path(__file__).resolve().parents[2]


def schema(name):
    return json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))


def validator(name):
    s = schema(name)
    Draft202012Validator.check_schema(s)
    return Draft202012Validator(s)


def load(p: Path):
    if p.name.endswith(".gz"):
        return json.load(gzip.open(p, "rt", encoding="utf-8"))
    return json.loads(p.read_text(encoding="utf-8"))


def errors(v, doc, label):
    out = [f"{label}: {'/'.join(map(str, e.absolute_path)) or '/'} — {e.message[:140]}" for e in v.iter_errors(doc)]
    return out[:5]


def check_published(pub: Path, sample_asns: int | None = None) -> list[str]:
    errs: list[str] = []
    asn_files = sorted(p for p in (pub / "asns").glob("*.json") if p.stem.isdigit())
    if sample_asns and len(asn_files) > sample_asns:
        asn_files = random.Random(7).sample(asn_files, sample_asns)
    va = validator("asn_doc")
    for p in asn_files:
        errs += errors(va, load(p), f"asns/{p.name}")
    vi = validator("asn_index_entry")
    index = load(pub / "asns" / "index.json")
    for row in (index if not sample_asns else index[:2000]):
        errs += errors(vi, row, f"asns/index.json asn={row.get('asn')}")
        if len(errs) > 20:
            break
    vx = validator("ixp_doc")
    for p in sorted((pub / "ixps").glob("*.json")):
        if p.stem not in ("index", "_aggregate"):
            errs += errors(vx, load(p), f"ixps/{p.name}")
    for name, rel in (("scm", "scm.json.gz"), ("sici", "sici.json.gz"), ("manifest", "manifest.json")):
        errs += errors(validator(name), load(pub / rel), rel)
    area = pub / "territorio" / "area_influencia_ptt.json.gz"
    if area.exists():                                # snapshots anteriores ao produto não o têm (a API responde 204 com `opcional`)
        errs += errors(validator("area_influencia_ptt"), load(area), "territorio/area_influencia_ptt.json.gz")
    infl = pub / "territorio" / "influencia_ptt.json.gz"
    if infl.exists():                                # snapshots anteriores ao produto não o têm
        errs += errors(validator("influencia_ptt"), load(infl), "territorio/influencia_ptt.json.gz")
    for nome in ("adesao_ptt", "adesao_ptt_grupos"):
        arq = pub / "territorio" / f"{nome}.json.gz"
        if arq.exists():                             # snapshots anteriores ao produto não o têm
            errs += errors(validator(nome), load(arq), f"territorio/{nome}.json.gz")
    for nome, rel in (("contratos_servicos", "contratos/servicos.json.gz"), ("contratos_servicos_ufs", "contratos/ufs.json.gz"),
                      ("precos_servicos", "contratos/precos.json.gz"), ("precos_servicos_observacoes", "contratos/precos_observacoes.json.gz"),
                      ("pncp_servicos", "contratos/pncp_servicos.json.gz"), ("pncp_ufs", "contratos/pncp_ufs.json.gz"), ("pncp_precos", "contratos/pncp_precos.json.gz"),
                      ("pncp_precos_observacoes", "contratos/pncp_precos_observacoes.json.gz"),
                      ("licitacoes_abertas", "licitacoes/abertas.json.gz")):
        if (pub / rel).exists():                     # snapshots anteriores ao produto não o têm
            errs += errors(validator(nome), load(pub / rel), rel)
    pp = sorted((pub / "prefixos_ptt" / "asns").glob("*.json.gz"))       # snapshots anteriores ao produto não o têm (a API responde 204 com `opcional`)
    if sample_asns and len(pp) > sample_asns:
        pp = random.Random(7).sample(pp, sample_asns)
    vp = validator("prefixos_ptt_asn") if pp else None
    for p in pp:
        errs += errors(vp, load(p), f"prefixos_ptt/asns/{p.name}")
    return errs + check_interno(pub)


#: published/<data>/interno/ (snapshot autocontido): arquivo → esquema; snapshot anterior sem a pasta não é checado aqui (o retropreenchimento a grava)
INTERNO = (("interno_membros", "ptt/membros.json.gz"), ("interno_geo_orgs", "orgs/geo_orgs.json.gz"),
           ("interno_pessoa_natural", "privacidade/pessoa_natural.json.gz"), ("interno_contatos_peeringdb", "contatos/peeringdb.json.gz"),
           ("interno_contatos_rdap", "contatos/rdap.json.gz"), ("interno_contatos_cadastro", "contatos/cadastro_cnpj.json.gz"),
           ("interno_geoip", "geoip/base.json"), ("interno_autocontido", "autocontido.json"))


def check_interno(pub: Path) -> list[str]:
    raiz = pub / "interno"
    if not raiz.is_dir():
        return []
    errs: list[str] = []
    for nome, rel in INTERNO:
        if (raiz / rel).exists():
            errs += errors(validator(nome), load(raiz / rel), f"interno/{rel}")
    vr = validator("interno_rotas")
    for p in sorted(raiz.glob("ptt/*/rotas-v*.json.gz"))[:6]:
        errs += errors(vr, load(p), p.relative_to(pub).as_posix())
    ev = raiz / "ipv4" / "eventos_br.jsonl.gz"
    if ev.exists():
        ve = validator("interno_ipv4_evento")
        for ln in gzip.open(ev, "rt", encoding="utf-8").read().splitlines()[:200]:
            errs += errors(ve, json.loads(ln), "interno/ipv4/eventos_br.jsonl.gz")
    return errs


def test_interno_sintetico_tem_os_arquivos_que_a_api_le(pipeline):
    base, _ = pipeline
    raiz = base / "published" / T1 / "interno"
    for _, rel in INTERNO:
        if rel != "geoip/base.json":                 # o dataset sintético não tem base de IP (lacuna registrada)
            assert (raiz / rel).is_file(), rel
    assert sorted(p.name for p in (raiz / "ptt").iterdir() if p.is_dir()) == ["za", "zb", "zc"]


@pytest.mark.parametrize("data", [T0, T1])
def test_publicado_sintetico_cumpre_os_esquemas(pipeline, data):
    base, _ = pipeline
    assert check_published(base / "published" / data) == []


def test_publicado_real_cumpre_os_esquemas():
    env = os.environ.get("ARANDU_REAL_PUBLISHED")
    if env:
        pub = Path(env)
    else:                                           # o snapshot real mais recente que existir em data/published
        datas = sorted(p for p in (ROOT / "data" / "published").glob("20??-??-??") if (p / "manifest.json").exists()) \
            if (ROOT / "data" / "published").exists() else []
        pub = datas[-1] if datas else ROOT / "data" / "published" / "ausente"
    if not (pub / "manifest.json").exists():
        pytest.skip("snapshot real ausente (data/published/…); T3 sobre dado real roda só localmente")
    assert check_published(pub, sample_asns=1500) == []


def _amostra(pub: Path, name: str):
    if name == "asn_doc":
        return load(sorted(p for p in (pub / "asns").glob("*.json") if p.stem.isdigit())[0])
    if name == "asn_index_entry":
        return load(pub / "asns" / "index.json")[0]
    if name == "ixp_doc":
        return load(sorted(p for p in (pub / "ixps").glob("*.json") if p.stem not in ("index", "_aggregate"))[0])
    return load(pub / {"scm": "scm.json.gz", "sici": "sici.json.gz", "manifest": "manifest.json", "area_influencia_ptt": "territorio/area_influencia_ptt.json.gz",
                     "influencia_ptt": "territorio/influencia_ptt.json.gz", "adesao_ptt": "territorio/adesao_ptt.json.gz",
                     "adesao_ptt_grupos": "territorio/adesao_ptt_grupos.json.gz", "contratos_servicos": "contratos/servicos.json.gz",
                     "contratos_servicos_ufs": "contratos/ufs.json.gz", "precos_servicos": "contratos/precos.json.gz",
                     "precos_servicos_observacoes": "contratos/precos_observacoes.json.gz", "licitacoes_abertas": "licitacoes/abertas.json.gz",
                     "pncp_servicos": "contratos/pncp_servicos.json.gz", "pncp_ufs": "contratos/pncp_ufs.json.gz", "pncp_precos": "contratos/pncp_precos.json.gz",
                     "pncp_precos_observacoes": "contratos/pncp_precos_observacoes.json.gz"}[name])


@pytest.mark.parametrize("name,campo", [
    ("asn_doc", "ixp_presence"), ("asn_doc", "global_prefixes_v4"), ("asn_index_entry", "has_rpki"),
    ("ixp_doc", "snapshot_date"), ("scm", "scms"), ("sici", "cnpjs"), ("manifest", "ixps_collected"),
    ("area_influencia_ptt", "ptts"), ("area_influencia_ptt", "municipios"),
    ("influencia_ptt", "ptts"), ("influencia_ptt", "municipios"), ("influencia_ptt", "totais"),
    ("adesao_ptt", "ptts"), ("adesao_ptt", "totais"), ("adesao_ptt_grupos", "ptts"),
    ("contratos_servicos", "nacional"), ("contratos_servicos", "linhas"), ("contratos_servicos_ufs", "ufs"),
    ("precos_servicos", "funil"), ("precos_servicos", "agregados"), ("precos_servicos_observacoes", "observacoes"),
    ("pncp_servicos", "cobertura"), ("pncp_servicos", "linhas"), ("pncp_ufs", "ufs"), ("pncp_precos", "agregados"), ("pncp_precos_observacoes", "observacoes"),
    ("licitacoes_abertas", "licitacoes"), ("licitacoes_abertas", "resumo"), ("licitacoes_abertas", "cobertura"),
])
def test_esquema_barra_remocao_de_campo_exigido(pipeline, name, campo):
    base, _ = pipeline
    doc = _amostra(base / "published" / T1, name)
    v = validator(name)
    assert not list(v.iter_errors(doc)), "amostra sintética deveria cumprir o esquema"
    assert campo in doc and campo in schema(name)["required"]
    sem = {k: x for k, x in doc.items() if k != campo}
    assert any("required property" in e.message for e in v.iter_errors(sem))


def test_esquema_da_area_de_influencia_barra_faixa_invalida_e_natureza_trocada(pipeline):
    base, _ = pipeline
    doc = _amostra(base / "published" / T1, "area_influencia_ptt")
    ruim = copy.deepcopy(doc)
    alcance = next(p["visoes"]["alcance_todos"] for p in ruim["ptts"].values() if p["visoes"]["alcance_todos"])
    next(iter(alcance["municipios_faixa"].values()))[1] = 4                       # faixa fora de 1 a 3
    assert errors(validator("area_influencia_ptt"), ruim, "a")
    ruim2 = copy.deepcopy(doc)
    ruim2["natureza"] = "medido"
    assert errors(validator("area_influencia_ptt"), ruim2, "a")


def test_esquema_barra_mudanca_de_tipo(pipeline):
    base, _ = pipeline
    doc = load(base / "published" / T1 / "manifest.json")
    ruim = copy.deepcopy(doc)
    ruim["total_asns_br"] = "muitos"
    assert errors(validator("manifest"), doc, "m") == []
    assert errors(validator("manifest"), ruim, "m")
