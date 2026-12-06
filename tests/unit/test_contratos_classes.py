# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Classificação por regras do objeto das contratações: regras, exclusões, truncamento e piso de acurácia nos dois gabaritos (contratos do Compras.gov.br e editais do PNCP)."""
import json
import sys
from pathlib import Path

import pytest

from core import contratos_classes as cc

RAIZ = Path(__file__).resolve().parent.parent.parent
GABARITO = RAIZ / "tests" / "fixtures" / "classificacao_contratos" / "desenvolvimento.json"
EDITAIS = RAIZ / "tests" / "fixtures" / "classificacao_editais"

CASOS = [
    ("Contratação de link dedicado de internet de 1 Gbps, full duplex", "internet_dedicada"),
    ("Serviço de internet banda larga de 300 Mbps", "banda_larga"),
    ("Contratação de serviço de acesso à Internet", "internet_nao_especificada"),
    ("Link de internet dedicado de 200Mbps (banda larga)", "internet_nao_especificada"),
    ("Link dedicado de internet para a sede e serviço de internet banda larga para a filial", "internet_dedicada"),
    ("Enlace ponto a ponto entre as unidades, MPLS", "transporte_l2"),
    ("Serviço de trânsito IP com sistema autônomo próprio e BGP", "transito_ip"),
    ("Internet via satélite com antena", "satelite"),
    ("Serviço Telefônico Fixo Comutado (STFC)", "telefonia_fixa"),
    ("Contratação de telefonia", "telefonia_fixa"),
    ("PABX em nuvem com ramais IP", "telefonia_fixa"),
    ("Serviço móvel pessoal com chips e dados móveis", "telefonia_movel"),
    ("Serviços de computação em nuvem pública", "nuvem_datacenter"),
    ("Mitigação de ataques DDoS para a rede do órgão", "seguranca_ddos"),
    ("Serviço de TV por assinatura", "tv"),
    ("Manutenção preventiva e corretiva da central telefônica", "outros_telecom"),
    ("Lançamento de fibra óptica entre prédios", "outros_telecom"),
    ("Aquisição de material de expediente", "fora_telecom"),
    ("Emissão de certificado digital e-CPF A3 em nuvem", "fora_telecom"),
    ("Serviço de correio e entrega de encomendas", "fora_telecom"),
    ("Rastreamento e telemetria veicular via satélite e rede móvel 4G", "fora_telecom"),
    ("Contratação de serviço de internet via fibra óptica não dedicada", "banda_larga"),
    ("Locação, instalação e manutenção de central telefônica PABX IP", "telefonia_fixa"),
    ("Manutenção preventiva e corretiva, com fornecimento de peças, da solução de telefonia VoIP composta por centrais telefônicas e ramais", "outros_telecom"),
    ("Recomposição do cabeamento telefônico e dos ramais do campus", "outros_telecom"),
    ("Locação de sistema de radiocomunicação digital com repetidoras", "outros_telecom"),
    ("Infraestrutura como serviço (IaaS) com servidores dedicados e conectividade IP dedicada", "nuvem_datacenter"),
    ("Locação de data center em container operado pelo fornecedor", "nuvem_datacenter"),
    ("Serviço de telefonia por tronco SIP e PABX virtual", "telefonia_fixa"),
]

# Editais de todo tipo (PNCP): termos ambíguos fora de um serviço de telecomunicações não contam.
FORA_EM_EDITAIS = [
    "Licenças do Adobe Creative Cloud na modalidade SaaS",
    "Software de gestão com plataforma em nuvem acessado via internet",
    "Acesso a banco de imagens por plataforma eletrônica na Internet",
    "Aquisição de notebooks com Wi-Fi 6 e tela Full HD",
    "Televisor Smart TV 55 polegadas com Wi-Fi",
    "Aquisição de navegadores portáteis com posicionamento global por satélite GPS",
    "Aquisição de rádios comunicadores portáteis",
    "Aquisição de pontos de acesso wifi e switches gerenciáveis",
    "Aquisição de Data Center e infraestrutura de TI",
    "Licenças Windows Server Datacenter",
    "Manutenção do sistema de climatização do Data Center",
    "Fornecimento de 40 aparelhos telefônicos IP",
    "Vale-alimentação por meio de cartão eletrônico com chip de segurança",
    "Gerenciamento de combustível com cartão magnético ou com chip",
    "Execução de galerias celulares para controle de cheias",
    "Aquisição de torres de carregamento de celulares",
    "Contagem de tráfego com dados anonimizados de telefonia móvel",
    "Serviços de telemarketing com atendimento telefônico",
    "E-mail marketing com envio massivo de mensagens e IP dedicado",
    "Pintura das escolas da rede municipal de ensino",
    "Manutenção de redes de águas pluviais",
    "Manutenção preventiva da rede elétrica e do cabeamento estruturado",
    "Cabeamento estruturado para o centro de dados",
    "Manutenção da rede local (LAN), Wi-Fi e switches do município",
    "Pavimentação de ruas no bairro Entroncamento",
    "Locação de climatizadores com cabeamento elétrico",
]


@pytest.mark.parametrize("objeto,classe", CASOS)
def test_regras(objeto, classe):
    assert cc.classificar(objeto)["classe"] == classe


@pytest.mark.parametrize("objeto", [
    "Hospedagem no Hotel de Trânsito do batalhão",
    "Sistema de gestão de multas e infrações de trânsito",
    "Contratação de link para o site do edital",
    "Segurança do trânsito urbano",
])
def test_exclusoes_nao_viram_telecom(objeto):
    r = cc.classificar(objeto)
    assert r["classe"] == "fora_telecom"


@pytest.mark.parametrize("objeto", FORA_EM_EDITAIS)
def test_termo_ambiguo_fora_de_servico_de_telecom(objeto):
    assert cc.classificar(objeto)["classe"] == "fora_telecom"


def test_transito_de_veiculos_e_link_solto():
    assert cc.classificar("Sistema de multas e trânsito do município")["classe"] == "fora_telecom"
    assert cc.classificar("Disponibilizar link para o edital no site")["classe"] == "fora_telecom"


def test_marcadores_sao_independentes_da_classe():
    r = cc.classificar("Link de acesso à Internet dedicado com serviço anti-DDoS e roteamento BGP com sistema autônomo do órgão")
    assert r["classe"] == "internet_dedicada" and r["marcadores"] == ["anti_ddos", "bgp_as"]
    assert "seguranca_ddos" not in r["classes"]
    assert cc.classificar("Proteção anti-DDoS de borda")["classe"] == "seguranca_ddos"
    assert cc.classificar("Trânsito IP")["marcadores"] == ["bgp_as"]


def test_pacote_conta_na_principal_e_as_outras_ficam_em_classes():
    r = cc.classificar("PABX virtual por VOIP, 0800, links dedicados de 100 Mbps e banda larga de 700 Mbps")
    assert r["classe"] == "telefonia_fixa" and {"internet_dedicada", "banda_larga"} <= set(r["classes"])
    assert cc.eh_conectividade(r) and cc.eh_telecom(r["classe"])


def test_objeto_truncado_em_300_com_reticencias():
    objeto = "Contratação de empresa para prestação de serviço de link de internet dedicado " + "x" * 400
    cortado = objeto[:300] + "…"
    assert cc.classificar(cortado)["classe"] == "internet_dedicada"
    assert cc.classificar("Contratação de serviço de telefonia fix…")["classe"] == "telefonia_fixa"
    assert cc.classificar("Aquisição de material de expediente para o almox…")["classe"] == "fora_telecom"


def test_sem_objeto():
    for v in (None, "", "   "):
        assert cc.classificar(v) == {"classe": "nao_classificada", "classes": ["nao_classificada"], "marcadores": []}
    assert not cc.eh_telecom("nao_classificada") and not cc.eh_telecom("fora_telecom") and cc.eh_telecom("tv")


def test_acento_e_caixa_nao_importam():
    assert cc.classificar("SERVIÇO TELEFÔNICO FIXO COMUTADO")["classe"] == cc.classificar("servico telefonico fixo comutado")["classe"] == "telefonia_fixa"


def test_conectividade_e_rotulos():
    assert cc.eh_conectividade(["tv", "satelite"]) and not cc.eh_conectividade(["tv", "telefonia_fixa"]) and not cc.eh_conectividade([])
    rot = cc.rotulos_classes()
    assert set(rot) >= {"internet_dedicada", "fora_telecom", "nao_classificada"} and cc.rotulo("tv") == "TV por assinatura"
    assert set(cc.rotulos_marcadores()) == {"bgp_as", "anti_ddos"}
    assert set(cc.grupo_conectividade()) <= set(rot) and cc.metodo_versao() == 2
    assert cc.metadados()["natureza"] == "inferido" and cc.metadados()["avaliacao"]["n"] == 149 and cc.metadados()["universo"] == "contratos"
    assert cc.metadados("editais")["avaliacao"]["n"] == 203 and cc.metadados("editais")["universo"] == "editais"
    with pytest.raises(ValueError):
        cc.metadados("outro")


def _av(nome):
    sys.path.insert(0, str(RAIZ / "scripts"))
    return __import__(nome)


def test_piso_de_acuracia_no_gabarito_de_desenvolvimento():
    r = _av("avaliar_classes_contratos").avaliar(json.loads(GABARITO.read_text(encoding="utf-8")))
    assert r["acuracia"] >= 0.98 and r["acuracia_aleatorio"] >= 0.98 and r["acuracia_4_niveis"] >= 0.98
    assert r["telecom"]["precisao"] >= 0.98 and r["telecom"]["revocacao"] >= 0.98
    assert r["conectividade"]["precisao"] >= 0.98 and r["conectividade"]["revocacao"] >= 0.98


def test_piso_de_acuracia_na_metade_de_teste_e_medicao_registrada():
    """A metade de teste não orienta as regras: o piso só acusa regressão, e a medição publicada (`avaliacao.contratos`) tem de ser a que o script devolve."""
    r = _av("avaliar_classes_contratos").avaliar(json.loads((GABARITO.parent / "teste.json").read_text(encoding="utf-8")))
    assert r["acuracia"] >= 0.86 and r["acuracia_4_niveis"] >= 0.90
    assert min(r["telecom"]["precisao"], r["telecom"]["revocacao"]) >= 0.95 and min(r["conectividade"]["precisao"], r["conectividade"]["revocacao"]) >= 0.92
    pub = cc.avaliacao("contratos")
    assert (pub["n"], pub["n_aleatorio"], pub["acuracia_classe"], pub["acuracia_classe_aleatorio"], pub["acuracia_4_niveis"], pub["acuracia_4_niveis_aleatorio"]) == \
        (r["n"], r["n_aleatorio"], r["acuracia"], r["acuracia_aleatorio"], r["acuracia_4_niveis"], r["acuracia_4_niveis_aleatorio"])
    assert pub["telecom"] == {k: r["telecom"][k] for k in ("precisao", "revocacao")} and pub["conectividade"] == {k: r["conectividade"][k] for k in ("precisao", "revocacao")}
    assert pub["por_classe"] == {c: {"precisao": x["precisao"], "revocacao": x["revocacao"], "n": x["vp"] + x["fn"]} for c, x in r["por_classe"].items()}
    assert "sem revisão humana" in pub["rotulagem"]


def test_piso_no_gabarito_de_editais_de_desenvolvimento():
    r = _av("avaliar_classes_editais").avaliar(json.loads((EDITAIS / "desenvolvimento.json").read_text(encoding="utf-8")))
    assert min(r["telecom"]["precisao"], r["telecom"]["revocacao"]) >= 0.95 and min(r["conectividade"]["precisao"], r["conectividade"]["revocacao"]) >= 0.9
    assert r["acuracia_classe_telecom"] >= 0.95
    assert r["estratos"]["vizinho"]["falsos_positivos"] == 0 and r["estratos"]["aleatorio"]["falsos_positivos"] == 0


def test_piso_no_gabarito_de_editais_de_teste_e_medicao_registrada():
    """Metade de teste dos editais: piso abaixo do medido e a medição publicada (`avaliacao.editais`) igual à do script, inclusive a estimativa ponderada."""
    r = _av("avaliar_classes_editais").avaliar(json.loads((EDITAIS / "teste.json").read_text(encoding="utf-8")))
    assert r["telecom"]["precisao"] >= 0.75 and r["telecom"]["revocacao"] >= 0.92 and min(r["conectividade"]["precisao"], r["conectividade"]["revocacao"]) >= 0.88
    assert r["acuracia_classe_telecom"] >= 0.85
    pub = cc.avaliacao("editais")
    assert (pub["n"], pub["n_telecom"], pub["acuracia_classe_telecom"]) == (r["n"], r["n_telecom"], r["acuracia_classe_telecom"])
    for k in ("telecom", "conectividade"):
        assert pub[k] == {x: r[k][x] for x in ("precisao", "revocacao")}
        assert pub["ponderada"][k] == {x: r["ponderada"][k][x] for x in ("precisao", "taxa_falso_negativo")}
    assert pub["estratos"] == {h: {"populacao": r["ponderada"]["telecom"]["por_estrato"][h]["populacao"], **x} for h, x in r["estratos"].items()}
    assert "sem revisão humana" in pub["rotulagem"]
