# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Extração por regras do preço por Mbps por mês (`core.precos_servicos`): capacidade, papel da quantidade, descartes, faixa e pisos sobre o gabarito."""
import json
import sys
from pathlib import Path

import pytest

from core import precos_servicos as ps

RAIZ = Path(__file__).resolve().parent.parent.parent
GABARITO = RAIZ / "tests" / "fixtures" / "precos_servicos"


def _it(detalhe, q, p, unidade="MEGA BITS/SEGUNDO", objeto="Contratação de acesso à Internet", codigo=26484, descricao="ACESSO A INTERNET VIA CABO"):
    return {"codigo": codigo, "descricao": descricao, "detalhe": detalhe, "objeto": objeto, "unidade": unidade, "quantidade": q, "preco_unitario": p}


@pytest.mark.parametrize("texto,esperado", [
    ("link de 100 Mbps", [100.0]),
    ("link de 1 gbps full duplex", [1000.0]),
    ("velocidade de 1,5 Gbps", [1500.0]),
    ("100 (cem) megabits por segundo", [100.0]),
    ("capacidade de 1.000 Mbps", [1000.0]),
    ("download de 500 Mbps e upload de 50 Mbps", [500.0]),
    ("500/50 mbps", [500.0]),
    ("download e upload de, no minimo, 100 mbps e 50 mbps, respectivamente", [100.0]),
    ("velocidade simetrica de download e upload de 500mbps", [500.0]),
    ("link 200 MbpsMPLS", [200.0]),
    ("fibra 700MB com 2 ips", [700.0]),
    ("plano de dados individual - 50GB", []),
    ("franquia de 100 mb", []),
    ("roteador wi-fi 6 com velocidade de transmissao minima 750mbps", []),
    ("link de 500 mbps, sendo que para o item de satelite a velocidade devera ser de 70 mbps", [500.0]),
])
def test_capacidade(texto, esperado):
    caps = ps.capacidades(ps.contratos_classes.normalizar(texto))
    assert sorted({c["mbps"] for c in caps if not c["upload"]}) == esperado


def test_quantidade_em_meses_e_capacidade_do_item():
    e = ps.extrair(_it("Link dedicado de 200 Mbps", 12, 1000.0))
    assert e["utilizavel"] and e["regra"] == "quantidade_em_meses" and e["meses"] == 12 and e["mensalidade"] == 1000.0 and e["preco_mbps_mes"] == 5.0
    assert e["fonte_capacidade"] == "item" and "200 Mbps" in e["trecho"] and len(e["trecho"]) <= 160 and e["classe"] == "internet_dedicada"


def test_trecho_sai_do_texto_original_e_o_mapa_fecha_com_a_normalizacao():
    longo = "Serviço   de acesso à Internet " + "x" * 300 + " com velocidade de 1,5 Gbps (um vírgula cinco gigabits) " + "y" * 300
    e = ps.extrair(_it(longo, 12, 3000.0))
    assert "1,5 Gbps" in e["trecho"] and len(e["trecho"]) <= 160 and e["capacidade_mbps"] == 1500.0
    for t in (longo, "  ÁÉÍ  ç…–—\tfim ", None, ""):
        n, m = ps.normalizar_com_mapa(t)
        assert n == ps.contratos_classes.normalizar(t) and len(m) == len(n)


def test_capacidade_do_objeto_so_quando_e_uma_so():
    assert ps.extrair(_it("Acesso a Internet Via Cabo", 12, 300.0, objeto="Internet banda larga de 300 Mbps"))["fonte_capacidade"] == "objeto"
    e = ps.extrair(_it("Acesso a Internet Via Cabo", 12, 300.0, objeto="Links de 100 Mbps e de 1 Gbps"))
    assert not e["utilizavel"] and e["descartado_por"] == "varias_capacidades" and e["capacidades"] == [100.0, 1000.0]
    assert ps.extrair(_it("Links de 100 Mbps e de 300 Mbps", 12, 300.0))["descartado_por"] == "varias_capacidades"


def test_quantidade_um_so_com_prazo_no_texto():
    assert ps.extrair(_it("Link de 100 Mbps", 1, 12000.0))["descartado_por"] == "prazo_desconhecido"
    e = ps.extrair(_it("Link de 100 Mbps pelo prazo de 12 meses", 1, 12000.0))
    assert e["utilizavel"] and e["papel_quantidade"] == "total" and e["mensalidade"] == 1000.0 and e["preco_mbps_mes"] == 10.0
    assert ps.extrair(_it("Link de 100 Mbps, 12 meses", 1, 900.0, unidade="FIXO MENSAL"))["descartado_por"] == "quantidade_ambigua"


def test_quantidade_igual_a_capacidade_exige_periodo():
    assert ps.extrair(_it("Link de 400 Mbps", 400, 2.9))["descartado_por"] == "prazo_desconhecido"
    e = ps.extrair(_it("Link de 400 Mbps. O valor total corresponde a 1 linha por 12 meses", 400, 3.0))
    assert e["utilizavel"] and e["papel_quantidade"] == "mbps" and e["mensalidade"] == 100.0


def test_mbps_vezes_meses_e_pontos_vezes_meses():
    e = ps.extrair(_it("Link de 100 Mbps por 12 meses", 1200, 2.0))
    assert e["regra"] == "quantidade_mbps_vezes_meses" and e["preco_mbps_mes"] == 2.0
    e = ps.extrair(_it("Ponto de 50 Mbps (valor mensal)", 120, 100.0, unidade="UNIDADE"))
    assert e["regra"] == "quantidade_pontos_vezes_meses" and e["mensalidade"] == 100.0
    assert ps.extrair(_it("Link de 500 Mbps com firewall", 600, 2100.0))["descartado_por"] == "quantidade_ambigua"
    assert ps.extrair(_it("Link de 200 Mbps para as 12 (doze) unidades", 12, 999.0))["descartado_por"] == "quantidade_ambigua"


def test_descartes_e_funil():
    assert ps.extrair(_it("Serviço de instalação do link de 100 Mbps", 1, 500.0))["descartado_por"] == "nao_e_link"
    assert ps.extrair(_it("Link de 100 Mbps", 12, 0.0))["descartado_por"] == "preco_simbolico"
    assert ps.extrair(_it("Acesso a Internet Via Cabo", 12, 100.0))["descartado_por"] == "sem_capacidade"
    e = ps.extrair(_it("Chip com 10 GB", 12, 50.0, codigo=26379, descricao="CHIP AVULSO"))
    assert e["descartado_por"] == "codigo_sem_preco_por_mbps" and e["etapa"] == "lidos"
    fora = ps.extrair(_it("Link dedicado de 1 Gbps", 12, 10.0))                              # R$ 0,01 por Mbps: abaixo da faixa
    assert fora["descartado_por"] == "fora_da_faixa" and fora["preco_mbps_mes"] == 0.01 and fora["etapa"] == "papel_decidido" and not fora["utilizavel"]
    for motivo, etapa in ps.MOTIVOS.items():
        assert etapa in ps.ETAPAS[1:], motivo


def test_classe_pelo_texto_e_pelo_codigo():
    assert ps.extrair(_it("Enlace ponto a ponto metro ethernet de 100 Mbps", 12, 700.0, codigo=26506, descricao="SERVICO DE LINK VIA CABO"))["classe"] == "transporte_l2"
    assert ps.extrair(_it("Kit de 80 Mbps", 12, 600.0, codigo=26557, descricao="ACESSO A INTERNET VIA SATELITE"))["classe"] == "satelite"
    assert ps.extrair(_it("Link de 100 Mbps via fibra ou satélite", 12, 600.0))["classe"] != "satelite"
    assert ps.faixa_capacidade(10) == "ate_10" and ps.faixa_capacidade(10.5) == "de_10_a_50" and ps.faixa_capacidade(5000) == "acima_de_1000" and ps.faixa_capacidade(None) is None


def _avaliador():
    sys.path.insert(0, str(RAIZ / "scripts"))
    import avaliar_precos_servicos as av
    return av


def test_piso_no_gabarito_de_desenvolvimento():
    r = _avaliador().avaliar(json.loads((GABARITO / "desenvolvimento.json").read_text(encoding="utf-8")))
    assert r["n"] == 115 and r["geral"]["precisao_preco"] >= 0.97 and r["geral"]["falso_utilizavel_fracao"] <= 0.03 and r["geral"]["cobertura"] >= 0.9


def test_piso_na_metade_de_teste_e_medicao_registrada():
    """A metade de teste não orienta as regras: o piso só acusa regressão, e a medição publicada (`avaliacao`) tem de ser a que o script devolve."""
    r = _avaliador().avaliar(json.loads((GABARITO / "teste.json").read_text(encoding="utf-8")))
    g, a = r["geral"], r["aleatorio"]
    assert g["precisao_preco"] >= 0.88 and g["falso_utilizavel_fracao"] <= 0.12 and g["cobertura"] >= 0.92 and a["precisao_preco"] >= 0.85
    pub = ps.metadados()["avaliacao"]
    assert (pub["n"], pub["n_aleatorio"]) == (r["n"], r["n_aleatorio"])
    for nome in ("geral", "aleatorio"):
        x = r[nome]
        assert pub[nome] == {"utilizaveis": x["utilizaveis_extrator"], "precisao_preco": x["precisao_preco"], "falso_utilizavel": x["falso_utilizavel_fracao"],
                             "cobertura": x["cobertura"]}
    assert pub["capacidade_certa"] == r["capacidade_certa"] and pub["classe_concorda"] == r["classe_concorda"]
    assert ps.metodo_versao() == 1 and ps.metadados()["natureza"] == "inferido"
