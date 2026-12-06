# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — licitações de telecom com propostas em aberto (PNCP) sobre o dataset sintético: só divulgadas com encerramento depois da coleta, uma classe de cada, ordem
declarada, suspensas à parte, o que ficou fora contado, valor zero como ausente, link inválido descartado, campos fora da lista branca ausentes, resumo que fecha com a
lista, cobertura por fatia com idade, documento reprodutível e o estado atual em `cache/` no mesmo formato."""
import gzip
import json
import shutil

import pytest

from core import contratos_classes, licitacoes_abertas, pncp
from core.common import configure_logging
from tests.synth.world import T1

ARQUIVO = "licitacoes/abertas.json.gz"


def _ler(p):
    return json.loads(gzip.open(p, "rt", encoding="utf-8").read())


@pytest.fixture(scope="module")
def base(pipeline):
    return pipeline[0]


@pytest.fixture(scope="module")
def doc(base):
    return _ler(base / "published" / T1 / ARQUIVO)


def test_lista_so_divulgadas_com_encerramento_depois_da_coleta_e_uma_de_cada_classe(doc):
    ref = pncp.instante(doc["coletado_em"].replace("Z", "+00:00"))
    assert doc["referencia"] == doc["coletado_em"]
    linhas = doc["licitacoes"]
    assert linhas and all(x["situacao"] == pncp.SITUACOES[pncp.DIVULGADA] for x in linhas)
    assert all(pncp.instante(x["encerramento_propostas"]) > ref for x in linhas)
    telecom = [c for c in contratos_classes.rotulos_classes() if contratos_classes.eh_telecom(c)]
    assert sorted(x["classe"] for x in linhas) == sorted(telecom)                  # o sintético planta uma contratação divulgada e em aberto de cada classe de telecom
    assert all(x["conectividade"] == contratos_classes.eh_conectividade(x["classes"]) for x in linhas)


def test_ordem_declarada_encerramento_e_numero_de_controle(doc):
    chaves = [(x["encerramento_propostas"], x["numero_controle"]) for x in doc["licitacoes"]]
    assert chaves == sorted(chaves) and "encerramento" in doc["ordem"]
    assert doc["resumo"]["encerramento"] == {"primeiro": chaves[0][0], "ultimo": chaves[-1][0]}


def test_suspensas_a_parte_e_o_que_ficou_fora_contado(doc):
    assert [x["situacao"] for x in doc["suspensas"]] == ["Suspensa"]
    assert doc["resumo"]["fora_da_lista"] == {"suspensas": 1, "revogadas": 1, "anuladas": 1, "encerramento_passado": 1, "sem_data_de_encerramento": 1, "ausentes_da_consulta": 1}
    objetos = " ".join(x["objeto"] for x in doc["licitacoes"] + doc["suspensas"])
    for fora in ("revogado", "anulada", "já encerradas", "sem disputa", "biblioteca"):
        assert fora not in objetos


def test_valor_zero_e_ausente_e_link_invalido_some(doc):
    por_classe = {x["classe"]: x for x in doc["licitacoes"]}
    assert por_classe["banda_larga"]["valor_estimado"] is None and por_classe["telefonia_movel"]["valor_estimado"] is None
    assert por_classe["internet_nao_especificada"]["link_origem"] is None                # "javascript:" não passa
    assert por_classe["transporte_l2"]["link_origem"] is None                            # URL com usuário e senha não passa
    assert por_classe["internet_dedicada"]["link_origem"].startswith("https://")
    assert all(x["valor_estimado"] is None or x["valor_estimado"] > 0 for x in doc["licitacoes"])


def test_resumo_fecha_com_a_lista(doc):
    r, linhas = doc["resumo"], doc["licitacoes"]
    n = len(linhas)
    assert r["total"]["licitacoes"] == r["por_grupo"]["telecom"]["licitacoes"] == n
    assert r["total"]["com_valor_estimado"] + r["total"]["sem_valor_estimado"] == n
    assert r["total"]["valor_estimado_informado"] == pytest.approx(sum(x["valor_estimado"] or 0 for x in linhas))
    assert r["por_grupo"]["conectividade"]["licitacoes"] == r["total"]["conectividade"] == sum(1 for x in linhas if x["conectividade"])
    for chave in ("por_classe", "por_uf", "por_regiao", "por_esfera", "por_modalidade"):
        assert sum(x["licitacoes"] for x in r[chave]) == n, chave
        assert sum(x["valor_estimado_informado"] for x in r[chave]) == pytest.approx(r["total"]["valor_estimado_informado"]), chave
    assert [x["uf"] for x in r["por_uf"]] == sorted(x["uf"] for x in r["por_uf"])
    assert {x["regiao"] for x in r["por_uf"]} == {x["regiao"] for x in r["por_regiao"]} <= set(doc["regioes"])
    assert r["marcadores"]["bgp_as"]["licitacoes"] == 2 and r["marcadores"]["anti_ddos"]["licitacoes"] == 2
    assert {x["esfera"] for x in r["por_esfera"]} >= {"federal", "estadual", "municipal", "nao_se_aplica"}


def test_lista_branca_sem_texto_livre_nem_plataforma(base, doc):
    texto = json.dumps(doc, ensure_ascii=False)
    for proibido in ("TEXTO LIVRE SINTETICO", "PLATAFORMA SINTETICA", "PROC-SINTETICO", "informacaoComplementar", "usuarioNome", '"processo"'):
        assert proibido not in texto
    norm = json.dumps(_ler(base / "normalized" / T1 / "summary" / "pncp_contratacoes.json.gz"), ensure_ascii=False)
    for proibido in ("TEXTO LIVRE SINTETICO", "PLATAFORMA SINTETICA", "PROC-SINTETICO"):
        assert proibido not in norm
    assert all(len(x["objeto"]) <= 301 for x in doc["licitacoes"])


def test_cobertura_por_fatia_com_idade_e_o_que_foi_lido(doc):
    c = doc["cobertura"]
    assert (c["fatias_proposta"], c["fatias_proposta_lidas"], c["fatias_proposta_sem_leitura"]) == (31, 8, 23)
    idade = {f["fatia"]: f["idade_horas"] for f in c["fatias"]}
    assert idade["proposta:6:SP"] == 2.0 and idade["proposta:6:MG"] == 100.0 and idade["proposta:6:AC"] is None and idade["proposta:12:BR"] is None
    assert c["leitura_mais_antiga"] < c["leitura_mais_recente"]
    lidas = c["contratacoes_em_aberto_lidas"]
    assert lidas["contratacoes"] == lidas["telecom"] + lidas["fora_telecom"] + lidas["nao_classificada"] > 0 and lidas["fora_telecom"] >= 1 and lidas["nao_classificada"] >= 1
    assert c["publicacao"]["6"]["dias_completos"] == 2 and c["publicacao"]["6"]["dias_pendentes"] == 1
    assert c["rodada"]["parada"] and c["horizonte_dias"] == 90


def test_metadados_e_texto_sem_estado_presente(doc):
    assert doc["natureza"].startswith("declarado pela fonte") and doc["classificacao"]["natureza"] == "inferido"
    assert "Lei 14.133" in doc["fonte"]["licenca"] and doc["fonte"]["consultado_em"] == doc["coletado_em"]
    assert any("Valor estimado ausente" in x for x in doc["limites"]) and any("não filtra por texto" in x for x in doc["limites"])
    assert any("município" in x.lower() for x in doc["limites"]) and any("só tem o que foi publicado" in x for x in doc["limites"])
    texto = (doc["aviso"] + " ".join(doc["limites"])).lower()
    assert " está aberta" not in texto and " estão abertas" not in texto and "oportunidade" not in texto


def test_documento_reprodutivel_e_sem_regravar_sem_force(base, tmp_path):
    from products.licitacoes_abertas import build

    log = configure_logging()
    assert build.publicar_licitacoes_abertas(base, T1, log) == {"ja_publicado": True}
    copia = tmp_path / "data"
    shutil.copytree(base / "normalized" / T1 / "summary", copia / "normalized" / T1 / "summary")
    assert build.publicar_licitacoes_abertas(copia, T1, log)["licitacoes"] == 12
    a, b = _ler(copia / "published" / T1 / ARQUIVO), _ler(base / "published" / T1 / ARQUIVO)
    for d in (a, b):
        d.pop("generated_at")
    assert a == b


def test_estado_atual_em_cache_no_mesmo_formato(base, tmp_path):
    from products.licitacoes_abertas import build

    copia = tmp_path / "data"
    shutil.copytree(base / "normalized" / T1 / "summary", copia / "normalized" / T1 / "summary")
    assert build.regravar_atual(copia, configure_logging())["coletado_em"].startswith(T1)
    atual = _ler(licitacoes_abertas.caminho_atual(copia))
    assert licitacoes_abertas.caminho_atual(copia) == copia / "cache" / "licitacoes" / "abertas_atual.json.gz"
    pub = _ler(base / "published" / T1 / ARQUIVO)
    assert atual["estado"] == "atual" and "snapshot_date" not in atual
    assert atual["licitacoes"] == pub["licitacoes"] and atual["resumo"] == pub["resumo"]
    assert not list((copia / "cache" / "licitacoes").glob("*.tmp"))


def test_sem_normalizado_nao_gera_nada(tmp_path):
    from products.licitacoes_abertas import build

    assert build.publicar_licitacoes_abertas(tmp_path, T1, configure_logging()) == {}
    assert not (tmp_path / "published").exists()
    assert build.regravar_atual(tmp_path, configure_logging()) == {}


def test_itens_lidos_contados_e_soma_dos_estimados_quando_a_contratacao_nao_informa(doc):
    """Só a licitação de banda larga em aberto tem itens lidos no sintético: três, um sigiloso; sem valor estimado da contratação, a soma dos itens que informam."""
    com = [x for x in doc["licitacoes"] if x["itens_total"] is not None]
    assert len(com) == 1 and com[0]["classe"] == "banda_larga" and com[0]["valor_estimado"] is None
    assert (com[0]["itens_total"], com[0]["itens_sigilosos"], com[0]["valor_estimado_itens"]) == (3, 1, 3006.0)        # 12 × 120 + 12 × 130,50; o sigiloso não entra
    assert all(x["itens_sigilosos"] is None and x["valor_estimado_itens"] is None for x in doc["licitacoes"] if x["itens_total"] is None)
    assert not any("itens" in x for x in doc["licitacoes"] + doc["suspensas"])                 # a lista de itens não é publicada aqui
    assert "itens" in doc["metodo"]
