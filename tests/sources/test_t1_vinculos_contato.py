# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — produtor de vínculos por contato (`sources.vinculos_contato.enrich`), sem rede, sobre amostra sintética."""
import json

import pytest
import structlog

from core import vinculos
from core.common import normalized_path, read_json_gz, write_json_gz
from core import contatos
from sources.vinculos_contato import enrich

DATA = "2026-12-01"
ARQUIVOS = {"anatel_scm": "anatel_scm.json.gz", "receita_cnpj": "receita_cnpj.json.gz", "registro_br": "registro_br.json.gz",
            "rdap_contatos": "rdap_contatos.json.gz", "peeringdb_contacts": "peeringdb_contacts.json.gz",
            "peeringdb_networks": "peeringdb_networks.json.gz", "sici_acessos": "sici_acessos.json.gz"}
LOG = structlog.get_logger()


@pytest.fixture()
def base_com_entradas(base, fx):
    for nome, arq in ARQUIVOS.items():
        write_json_gz(normalized_path(base, DATA, "summary", arq), json.loads(fx("vinculos_contato", nome + ".json").read_text(encoding="utf-8")))
    return base


@pytest.fixture()
def saida(base_com_entradas):
    enrich.run(DATA, base_com_entradas, LOG)
    doc = read_json_gz(normalized_path(base_com_entradas, DATA, "summary", "vinculos_contato.json.gz"))
    por_par: dict[tuple[str, str], dict] = {}
    for x in doc["arestas"]:
        por_par.setdefault((x["a"], x["b"]), {})[x["tipo"]] = x
    return doc, por_par


def _tipos(x):
    return {e["tipo"] for e in x["evidencias"]}


def test_email_corporativo_raro_em_comum_gera_aresta(saida):
    _, p = saida
    x = p[("10000001", "10000002")]["contato"]
    assert x["grau"] == "provavel" and "nome" in x["detalhe"]["reforcos"]
    assert {"email_comum", "dominio_comum"} == _tipos(x)


def test_consultoria_com_dominio_em_muitas_raizes_nao_gera_aresta(saida):
    _, p = saida
    assert not [k for k in p if k[0].startswith("2000000")]


def test_email_raro_com_dominio_frequente_nao_gera_aresta(saida):
    _, p = saida
    assert not [k for k in p if k[0].startswith("3000000")]


def test_email_gratuito_igual_e_so_reforco(saida):
    _, p = saida
    x = p[("40000001", "40000002")]["contato"]
    assert x["grau"] == "indicio" and x["detalhe"]["reforcos"] == ["nome", "email_gratuito"]
    assert "dominio" not in p[("40000001", "40000002")] and "dominio_comum" not in _tipos(x)


def test_dominio_que_nao_bate_com_o_nome_nao_conta(saida):
    doc, p = saida
    assert ("50000001", "50000002") not in p
    assert doc["metricas"]["descartes"]["dominio_sem_relacao_com_o_nome"] >= 1


def test_dois_tipos_com_fonte_operacional_dao_forte(saida):
    _, p = saida
    x = p[("60000001", "60000002")]["contato"]
    assert x["grau"] == "forte" and x["detalhe"]["operacional"] and x["detalhe"]["tipos_de_contato"] == 2


def test_dois_tipos_cadastrais_de_receita_e_anatel_dao_forte(saida):
    _, p = saida
    assert p[("61000001", "61000002")]["contato"]["grau"] == "forte"


def test_dois_tipos_so_da_anatel_nao_dao_forte(saida):
    _, p = saida
    assert p[("62000001", "62000002")]["contato"]["grau"] == "provavel"


def test_termo_de_escritorio_no_maximo_indicio(saida):
    doc, p = saida
    x = p[("70000001", "70000002")]["contato"]
    assert x["grau"] == "indicio" and x["detalhe"]["termo_de_escritorio"]
    assert doc["metricas"]["descartes"]["termo_de_escritorio_rebaixa_a_indicio"] >= 1


def test_frequencia_na_receita_acima_do_limite_nao_gera_aresta(saida):
    doc, p = saida
    assert ("80000001", "80000002") not in p
    assert doc["metricas"]["descartes"]["frequencia_na_receita"] >= 1


def test_dominio_rdap_do_asn_e_provavel_e_nunca_forte_sozinho(saida):
    _, p = saida
    x = p[("90000001", "90000002")]["dominio"]
    assert x["grau"] == "provavel" and _tipos(x) == {"dominio_rdap_asn"}
    assert "contato" not in p[("90000001", "90000002")]


def test_dominio_do_site_peeringdb_do_asn(saida):
    _, p = saida
    x = p[("91000001", "91000002")]["dominio"]
    assert x["grau"] == "provavel" and _tipos(x) == {"dominio_peeringdb_asn"}


def test_dominio_do_asn_com_outro_contato_e_forte(saida):
    _, p = saida
    assert p[("92000001", "92000002")]["dominio"]["grau"] == "forte"


def test_municipio_e_reforco(saida):
    _, p = saida
    assert p[("10100001", "10100002")]["contato"]["grau"] == "provavel"
    assert p[("10100001", "10100002")]["contato"]["detalhe"]["reforcos"] == ["municipio"]


def test_endereco_com_tipo_de_logradouro_e_complemento_diferentes(saida):
    _, p = saida
    x = p[("11000001", "11000002")]["contato"]
    assert x["grau"] == "provavel" and _tipos(x) == {"endereco_comum"}


def test_contato_sem_reforco_e_indicio(saida):
    _, p = saida
    assert p[("12000001", "12000002")]["contato"]["grau"] == "indicio"


def test_metricas_no_cabecalho_e_contrato(saida):
    doc, _ = saida
    assert doc["produtor"] == "contato" and doc["versao_contrato"] == 1
    m = doc["metricas"]
    assert m["arestas"]["contato"]["forte"] == 2 and m["arestas"]["dominio"]["forte"] == 2
    assert m["descartes"]["frequencia_no_universo"] >= 1 and m["descartes"]["dominio_gratuito_nunca_conta"] >= 1
    assert m["frequencia_receita_disponivel"] is True
    vinculos.validar(doc["arestas"])


def test_privacidade_das_arestas_e_do_arquivo_interno(base_com_entradas, saida):
    doc, _ = saida
    texto = json.dumps(doc, ensure_ascii=False)
    interno = json.dumps(read_json_gz(normalized_path(base_com_entradas, DATA, "summary", "contatos_frequentes.json.gz")), ensure_ascii=False)
    plantados = ["33334444", "44445555", "55556666", "77778888", "88889999", "66667777", "ACACIAS", "Acácias", "01001", "joao", "noc",
                 "contabil", "financeiro"]
    for t in (texto, interno):
        assert "@" not in t
        for p in plantados:
            assert p not in t, p
    for x in doc["arestas"]:
        for e in x["evidencias"]:
            assert set(e) <= {"tipo", "fonte", "data", "frequencia"}


def test_arquivo_interno_traz_dominios_frequentes_sem_valor_de_contato(base_com_entradas, saida):
    d = read_json_gz(normalized_path(base_com_entradas, DATA, "summary", "contatos_frequentes.json.gz"))
    doms = {x["dominio"]: x for x in d["dominios"]}
    assert doms["meiraconsult.com.br"]["raizes"] == 5 and doms["orgx.com.br"]["raizes"] == 4
    assert set(d["contatos_acima_do_limite_por_numero_de_raizes"]) == {"email", "telefone", "endereco"}


class _Log:
    def __init__(self):
        self.avisos = []

    def info(self, *a, **k):
        pass

    def warning(self, msg, **k):
        self.avisos.append(msg)


def test_sem_nenhuma_entrada_grava_lista_vazia_e_avisa(base):
    log = _Log()
    enrich.run(DATA, base, log)
    doc = read_json_gz(normalized_path(base, DATA, "summary", "vinculos_contato.json.gz"))
    assert doc["arestas"] == [] and doc["fontes"] == {}
    assert any("nenhuma entrada" in a for a in log.avisos)


def test_receita_antiga_sem_campos_de_contato_nao_quebra(base, fx):
    write_json_gz(normalized_path(base, DATA, "summary", "receita_cnpj.json.gz"),
                  {"empresa": {"11111111": {"razao": "X LTDA"}}, "estabelecimentos": {"11111111": [{"c": "11111111000100", "m": 1}]}})
    enrich.run(DATA, base, LOG)
    doc = read_json_gz(normalized_path(base, DATA, "summary", "vinculos_contato.json.gz"))
    assert doc["arestas"] == [] and doc["metricas"]["frequencia_receita_disponivel"] is False


def test_normalizacao():
    assert enrich.emails("A@X.com.br; b@y.com, A@x.com.br  c@z.org") == ["a@x.com.br", "b@y.com", "c@z.org"]
    assert contatos.telefone("+55 (11) 98888-7777") == "1188887777" and contatos.telefone("3333-4444") is None
    assert contatos.chave_endereco("01001-000", "Av. Paulista", "1000 conj 2") == contatos.chave_endereco("01001000", "PAULISTA", "1000")
    assert enrich.dominio_do_site("https://www.exemplo.com.br/x") == "exemplo.com.br"
    cfg = enrich._config()
    assert enrich.nucleo_dominio("jetztelecom.com.br", cfg["termos_genericos_dominio"], 3) == "JETZ"
    assert enrich.nucleo_dominio("netcom.com.br", cfg["termos_genericos_dominio"], 3) is None


def test_distancia_entre_municipios():
    c = enrich.ler_centroides()
    assert enrich.km(c["3550308"], c["3548708"]) < 50 < enrich.km(c["3550308"], c["3509502"])


def _rodar(base, docs):
    for arq, doc in docs.items():
        write_json_gz(normalized_path(base, DATA, "summary", arq), doc)
    enrich.run(DATA, base, LOG)
    return {(x["a"], x["b"]): x for x in read_json_gz(normalized_path(base, DATA, "summary", "vinculos_contato.json.gz"))["arestas"]}


def test_filial_da_receita_nao_gera_sinal(base):
    """Agência bancária dentro de um tribunal divide o endereço do prédio: só a matriz conta."""
    en = {"tl": "RUA", "lg": "DAS PALMEIRAS", "nu": "100", "cep": "01000000"}
    rec = {"empresa": {"31000001": {"razao": "BANCO ALFA SA"}, "31000002": {"razao": "TRIBUNAL BETA"}},
           "estabelecimentos": {"31000001": [{"c": "31000001000100", "m": 1}, {"c": "31000001012300", "m": 2, "en": en, "t": ["1130001000"]}],
                                "31000002": [{"c": "31000002000100", "m": 1, "en": en, "t": ["1130001000"]}]},
           "contatos_frequencia": {"telefone": {"1130001000": 2}, "endereco": {"01000000|DAS PALMEIRAS|100": 2}}}
    assert _rodar(base, {"receita_cnpj.json.gz": rec}) == {}


def test_municipio_nao_reforca_sinal_de_endereco(base):
    """Endereço igual já implica o mesmo município: sem outro reforço, o par fica em indício."""
    rec = lambda nome: [{"razao_social": nome, "logradouro": "Rua das Acácias", "numero": "50", "cep": "02000-000", "codigo_ibge": "3550308"}]
    scm = {"by_cnpj": {"32000001000100": rec("ALFA COMERCIO LTDA"), "32000002000100": rec("GAMA SERVICOS LTDA")}}
    x = _rodar(base, {"anatel_scm.json.gz": scm})[("32000001", "32000002")]
    assert x["grau"] == "indicio" and "municipio" not in x["detalhe"].get("reforcos", [])


@pytest.mark.parametrize("nome_b, grau", [("OUTRA REDE LTDA", "indicio"), ("KYRONEX REDES LTDA", "provavel")])
def test_dominio_do_asn_sozinho_so_e_provavel_com_a_marca_das_duas(base, nome_b, grau):
    """Consultoria de ASN registra a rede do cliente com o próprio domínio: o domínio com o nome de um lado só não basta."""
    docs = {"anatel_scm.json.gz": {"by_cnpj": {"33000001000100": [{"razao_social": "KYRONEX TELECOM LTDA", "email": "adm@kyronex.com.br"}],
                                               "33000002000100": [{"razao_social": nome_b}]}},
            "registro_br.json.gz": {"asns": [{"asn": 64512, "name": nome_b, "cnpj": "33000002000100"}]},
            "rdap_contatos.json.gz": {"contatos": {"64512": {"status": "completo", "contatos": [{"papel": "technical", "email": "noc@kyronex.com.br"}]}}}}
    x = _rodar(base, docs)[("33000001", "33000002")]
    assert x["tipo"] == "dominio" and x["grau"] == grau


def test_dominio_da_marca_em_tres_raizes_da_mesma_marca_continua_valendo(base):
    """Caso Redfox: o e-mail da marca está nas duas empresas do grupo e na dona do ASN; consultoria não teria o nome delas no domínio."""
    scm = {"by_cnpj": {f"3400000{i}000100": [{"razao_social": f"QUORVAX {n} LTDA", "email": "adm@quorvax.com.br", "telefone": "(48) 3333-1000"}]
                       for i, n in ((1, "INTERNET"), (2, "SERVICOS"), (3, "TELECOMUNICACOES"))}}
    ar = _rodar(base, {"anatel_scm.json.gz": scm})
    assert ("34000001", "34000003") in ar and ar[("34000001", "34000003")]["grau"] in ("provavel", "forte")


def test_dominio_frequente_sem_a_marca_de_todas_continua_descartado(base):
    scm = {"by_cnpj": {f"3500000{i}000100": [{"razao_social": n, "email": "adm@quorvax.com.br"}]
                       for i, n in ((1, "QUORVAX INTERNET LTDA"), (2, "QUORVAX SERVICOS LTDA"), (3, "OUTRA EMPRESA LTDA"), (4, "MAIS UMA LTDA"))}}
    assert _rodar(base, {"anatel_scm.json.gz": scm}) == {}


def test_contato_da_receita_em_arquivo_a_parte_da_o_mesmo_resultado(base, tmp_path):
    """Esquema 3 da Receita: o contato vem em `receita_cnpj_contatos.json.gz`; o resultado é o mesmo do esquema 2 (contato dentro do cadastro)."""
    em, t = "contato@jetztelecom.com.br", ["1130001000"]
    empresa = {"32000001": {"razao": "JETZ TELECOM LTDA"}, "32000002": {"razao": "JETZ FIBRA LTDA"}}
    freq = {"email": {em: 2}, "dominio": {"jetztelecom.com.br": 2}, "telefone": {"1130001000": 2}}
    junto = {"empresa": empresa, "contatos_frequencia": freq,
             "estabelecimentos": {r: [{"c": r + "000100", "m": 1, "em": em, "t": t}] for r in empresa}}
    antes = _rodar(base, {"receita_cnpj.json.gz": junto})
    assert antes
    outra = tmp_path / "outra"
    separado = {"empresa": empresa, "arquivo_contatos": "receita_cnpj_contatos.json.gz",
                "estabelecimentos": {r: [{"c": r + "000100", "m": 1}] for r in empresa}}
    cont = {"contatos_frequencia": freq, "contatos": {r: [{"c": r + "000100", "m": 1, "em": em, "t": t}] for r in empresa}}
    assert _rodar(outra, {"receita_cnpj.json.gz": separado, "receita_cnpj_contatos.json.gz": cont}) == antes
