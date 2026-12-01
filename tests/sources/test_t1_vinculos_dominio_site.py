# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — produtor `dominio_site` do vínculo: titular do domínio (RDAP), CNPJ no site e redirecionamento, e privacidade da saída (dados sintéticos)."""
import json

import pytest

from core.common import read_json_gz, write_json_gz
from core.dominios import dominio_registravel as registravel
from core.vinculos import ler_produtores
from sources.vinculos_dominio_site import enrich

DATA = "2026-12-01"
A, B, C, D = "10000001", "10000002", "10000003", "10000004"      # raízes que usam os domínios nos contatos
X, Y, Z = "20000001", "20000002", "20000003"                      # raízes de terceiros (titular, CNPJ no site)


def _w(tmp_path, nome, doc, data=DATA):
    write_json_gz(tmp_path / "normalized" / data / "summary" / nome, doc)


def _cnpj(raiz):
    return raiz + "000100"


def _lido(**kw):
    return {"em": DATA, "tentou_em": DATA, **kw}


def _site(cnpjs, final=None, dominio=None, status="ok"):
    return _lido(status=status, host_final=final, dominio_final=registravel(final), cnpjs=[_cnpj(r) for r in cnpjs])


def _dados(tmp_path, *, outorgas=None, asns=None, rdap=None, sites=None, nomes=None):
    """outorgas: {raiz: [email]}; asns: {asn: (raiz titular, [email])}; rdap: {dominio: raiz do titular}; sites: {dominio: registro}."""
    nomes = nomes or {}
    _w(tmp_path, "anatel_scm.json.gz", {"by_cnpj": {_cnpj(r): [{"email": e, "razao_social": nomes.get(r, "")} for e in es]
                                                    for r, es in (outorgas or {}).items()}})
    _w(tmp_path, "registro_br.json.gz", {"asns": [{"asn": int(a), "name": "x", "cnpj": _cnpj(r)} for a, (r, _) in (asns or {}).items()]})
    _w(tmp_path, "rdap_contatos.json.gz", {"contatos": {a: _lido(status="completo", contatos=[{"papel": "administrative", "email": e, "handle": "H"} for e in es])
                                                        for a, (_, es) in (asns or {}).items()}})
    _w(tmp_path, "rdap_dominios.json.gz", {"dominios": {d: _lido(status="ok", documento=_cnpj(r)) for d, r in (rdap or {}).items()}})
    _w(tmp_path, "sites_cnpj.json.gz", {"dominios": sites or {}})


def _arestas(tmp_path, log):
    enrich.run(DATA, tmp_path, log)
    return {(x["a"], x["b"], x["tipo"]): x for x in read_json_gz(tmp_path / "normalized" / DATA / "summary" / "vinculos_dominio_site.json.gz")["arestas"]}


def test_titular_dominio_forte_com_evidencia_do_rdap(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, rdap={"dominioa.com.br": X}, nomes={A: "Dominioa Telecom Ltda"})
    ar = _arestas(tmp_path, log)
    assert list(ar) == [(A, X, "dominio")]
    assert ar[(A, X, "dominio")]["grau"] == "forte"
    assert ar[(A, X, "dominio")]["evidencias"] == [{"tipo": "titular_dominio", "fonte": "rdap_dominios", "data": DATA}]


def test_titular_de_dominio_sem_o_nome_de_nenhuma_das_empresas_e_so_provavel(tmp_path, log):
    """Contador, hospedagem ou web designer registram o domínio do cliente no próprio CNPJ: o nome do domínio não é o de nenhum dos dois."""
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, rdap={"dominioa.com.br": X}, nomes={A: "Outra Coisa Telecom"})
    assert _arestas(tmp_path, log)[(A, X, "dominio")]["grau"] == "provavel"


def test_titular_igual_a_quem_usa_nao_gera_aresta(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, rdap={"dominioa.com.br": A})
    assert _arestas(tmp_path, log) == {}


def test_dominio_gratuito_e_dominio_de_terceiro_nao_geram_aresta(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["x@gmail.com"], B: ["x@escritorio.com.br"], C: ["x@escritorio.com.br"], D: ["x@escritorio.com.br"],
                               Y: ["x@escritorio.com.br"]},
           rdap={"gmail.com": X, "escritorio.com.br": Z})
    assert _arestas(tmp_path, log) == {}                                      # gratuito fora; 4 raízes no mesmo domínio: de terceiro


def test_dominio_do_asn_pertence_a_raiz_do_titular_do_asn(tmp_path, log):
    _dados(tmp_path, asns={"64496": (C, ["noc@dominioc.com.br"])}, rdap={"dominioc.com.br": X})
    assert list(_arestas(tmp_path, log)) == [(C, X, "dominio")]


def test_site_forte_quando_a_pagina_publica_tambem_o_cnpj_de_a(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, sites={"dominioa.com.br": _site([A, X], "dominioa.com.br")})
    ar = _arestas(tmp_path, log)
    assert list(ar) == [(A, X, "site")] and ar[(A, X, "site")]["grau"] == "forte"
    assert ar[(A, X, "site")]["evidencias"] == [{"tipo": "site_publica_cnpj", "fonte": "sites_cnpj", "data": DATA}]


def test_site_forte_quando_b_e_o_unico_cnpj_de_outra_raiz(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, sites={"dominioa.com.br": _site([X], "dominioa.com.br")})
    assert _arestas(tmp_path, log)[(A, X, "site")]["grau"] == "forte"


def test_site_provavel_com_tres_ou_mais_raizes_na_pagina(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, sites={"dominioa.com.br": _site([A, X, Y], "dominioa.com.br")})
    ar = _arestas(tmp_path, log)
    assert set(ar) == {(A, X, "site"), (A, Y, "site")} and {v["grau"] for v in ar.values()} == {"provavel"}


def test_site_provavel_com_duas_outras_raizes_sem_a_de_a(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, sites={"dominioa.com.br": _site([X, Y], "dominioa.com.br")})
    assert {v["grau"] for v in _arestas(tmp_path, log).values()} == {"provavel"}


def test_site_so_conta_com_leitura_ok_e_cnpj_da_mesma_raiz_nao_liga(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"], B: ["noc@dominiob.com.br"]},
           sites={"dominioa.com.br": _site([A], "dominioa.com.br"),                                 # só o próprio CNPJ (inclusive outra filial)
                  "dominiob.com.br": _lido(status="robots_proibe", host_final="dominiob.com.br", dominio_final="dominiob.com.br", cnpjs=[_cnpj(X)])})
    assert _arestas(tmp_path, log) == {}


def test_redirecionamento_do_dominio_do_asn_para_dominio_de_outra_raiz(tmp_path, log):
    _dados(tmp_path, outorgas={D: ["noc@dominiod.com.br"]}, asns={"64496": (C, ["noc@dominioc.com.br"])},
           sites={"dominioc.com.br": _site([], "www.dominiod.com.br")})
    ar = _arestas(tmp_path, log)
    assert list(ar) == [(C, D, "dominio")]
    assert ar[(C, D, "dominio")]["grau"] == "provavel"
    assert ar[(C, D, "dominio")]["evidencias"] == [{"tipo": "redirecionamento_dominio", "fonte": "sites_cnpj", "data": DATA}]


def test_redirecionamento_pelo_titular_rdap_do_dominio_de_destino(tmp_path, log):
    _dados(tmp_path, asns={"64496": (C, ["noc@dominioc.com.br"])}, rdap={"destino.com.br": X}, sites={"dominioc.com.br": _site([], "destino.com.br")})
    assert list(_arestas(tmp_path, log)) == [(C, X, "dominio")]


def test_redirecionamento_para_o_mesmo_dominio_ou_dominio_desconhecido_nao_liga(tmp_path, log):
    _dados(tmp_path, asns={"64496": (C, ["noc@dominioc.com.br"]), "64497": (B, ["noc@dominiob.com.br"])},
           sites={"dominioc.com.br": _site([], "www.dominioc.com.br"),         # http para https / www: mesmo domínio registrável
                  "dominiob.com.br": _site([], "rede-social.example")})        # destino que nenhuma raiz usa
    assert _arestas(tmp_path, log) == {}


def test_redirecionamento_so_vale_para_dominio_de_contato_de_asn(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"], D: ["noc@dominiod.com.br"]}, sites={"dominioa.com.br": _site([], "dominiod.com.br")})
    assert _arestas(tmp_path, log) == {}


def test_regras_somam_evidencias_e_ficam_com_o_maior_grau(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, rdap={"dominioa.com.br": X}, sites={"dominioa.com.br": _site([X], "dominioa.com.br")})
    ar = _arestas(tmp_path, log)
    assert set(ar) == {(A, X, "dominio"), (A, X, "site")}                      # tipos distintos: arestas distintas


def test_saida_sem_dominio_url_email_nem_cnpj_e_so_chaves_do_contrato(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"], D: ["noc@dominiod.com.br"]}, asns={"64496": (C, ["noc@dominioc.com.br"])},
           rdap={"dominioa.com.br": X}, sites={"dominioa.com.br": _site([A, Y], "dominioa.com.br"), "dominioc.com.br": _site([], "dominiod.com.br")})
    enrich.run(DATA, tmp_path, log)
    doc = read_json_gz(tmp_path / "normalized" / DATA / "summary" / "vinculos_dominio_site.json.gz")
    texto = json.dumps(doc)
    for proibido in ("dominioa", "dominioc", "dominiod", ".com.br", "@", "http", "000100", "noc"):
        assert proibido not in texto, proibido
    assert doc["produtor"] == "dominio_site" and doc["arestas"]
    for x in doc["arestas"]:
        assert set(x) <= {"a", "b", "tipo", "grau", "evidencias", "detalhe"} and not x.get("detalhe")
        for e in x["evidencias"]:
            assert set(e) == {"tipo", "fonte", "data"}
    assert doc["fontes"] == {"rdap_dominios": DATA, "sites_cnpj": DATA}


def test_o_combinador_le_o_produtor(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]}, rdap={"dominioa.com.br": X})
    enrich.run(DATA, tmp_path, log)
    arestas, cab = ler_produtores(tmp_path, DATA)
    assert len(arestas) == 1 and cab["dominio_site"]["arestas"] == 1


def test_sem_dados_dos_coletores_grava_produtor_vazio(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]})
    assert _arestas(tmp_path, log) == {}
    doc = read_json_gz(tmp_path / "normalized" / DATA / "summary" / "vinculos_dominio_site.json.gz")
    assert doc["arestas"] == [] and doc["fontes"]["rdap_dominios"] == "ausente"


def test_usa_a_rodada_mais_recente_dos_coletores_em_rodizio(tmp_path, log):
    _dados(tmp_path, outorgas={A: ["noc@dominioa.com.br"]})
    (tmp_path / "normalized" / DATA / "summary" / "rdap_dominios.json.gz").unlink()
    _w(tmp_path, "rdap_dominios.json.gz", {"dominios": {"dominioa.com.br": _lido(status="ok", documento=_cnpj(X), em="2026-11-20")}}, data="2026-11-25")
    ar = _arestas(tmp_path, log)
    assert ar[(A, X, "dominio")]["evidencias"][0]["data"] == "2026-11-20"
