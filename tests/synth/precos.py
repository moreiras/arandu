# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Preços homologados do Compras.gov.br (fonte `siasg_precos`) no dataset sintético.

Doze links dedicados de 200 Mbps em compra firme de 2026 (seis de órgãos de SP e seis do RJ, das operadoras 10 e 11 e de um fornecedor fora do universo publicado, que sai sem nome):
o único recorte com n mínimo. Mais um registro de preço de banda larga, um link de satélite, uma compra de 2025 com quantidade 1 e prazo no texto, e um registro para cada motivo de descarte
(código sem preço por Mbps, instalação, sem capacidade, duas capacidades, prazo desconhecido, quantidade ambígua, preço simbólico e fora da faixa). Órgãos, unidades, valores e textos são
inventados."""
from __future__ import annotations

from core.siasg import cnpj_matriz
from tests.synth import market
from tests.synth.world import MUNICIPIOS, World

FORA_DO_UNIVERSO = cnpj_matriz("12312312")


def _it(n: int, codigo: int, detalhe: str, unidade: str, q: float, p: float, cnpj: str, mun: tuple, data: str, forma: str = "SISPP", esfera: str = "F", objeto: str = "Contratação de acesso à Internet (sintético)",
        descricao: str = "ACESSO A INTERNET VIA CABO") -> dict:
    uasg = f"98{n:04d}"
    compra = f"{uasg}05{n:05d}{data[:4]}"
    return {"id": str(700000 + n), "compra": compra, "item": 1, "forma": forma, "modalidade": 5, "criterio": "0", "codigo": codigo, "descricao": descricao, "unidade": unidade,
            "sigla_unidade": None, "quantidade": q, "preco_unitario": p, "desconto": 0.0, "cnpj": cnpj, "uasg": uasg, "uasg_nome": f"UNIDADE SINTETICA {n}", "orgao": "99001",
            "orgao_nome": "ORGAO SINTETICO", "ibge": mun[0], "municipio": mun[1].upper(), "uf": mun[2], "poder": "E", "esfera": esfera, "data_compra": data, "data_resultado": data,
            "objeto": objeto, "detalhe": detalhe, "atualizado": f"{data}T12:00:00", "lido_em": None}


def siasg_precos(world: World, d: str) -> dict:
    ops = market.operators(world)
    a, b = (o["cnpj"][:8] + "0001" + o["cnpj"][-2:] for o in (ops[9], ops[10]))
    sp, rj, rs = MUNICIPIOS[0], MUNICIPIOS[1], MUNICIPIOS[4]
    itens = []
    for k in range(12):
        mun = sp if k < 6 else rj
        forn = (a, b, FORA_DO_UNIVERSO)[k % 3]
        itens.append(_it(k + 1, 26484, f"Acesso a Internet Via Cabo Link dedicado de 200 Mbps para a unidade {k + 1}", "FIXO MENSAL", 12.0, 800.0 + 100 * k, forn, mun,
                         f"2026-0{1 + k % 9}-1{k % 9}"))
    itens += [
        _it(20, 26484, "Internet banda larga de 300 Mbps", "FIXO MENSAL", 24.0, 150.0, a, rs, "2026-05-05", forma="SISRP", esfera="M"),
        _it(21, 26557, "Kit de Internet via satélite de 100 Mbps", "MEGA BITS/SEGUNDO", 12.0, 600.0, b, rs, "2026-04-04", descricao="ACESSO A INTERNET VIA SATELITE"),
        _it(22, 26484, "Link dedicado de 100 Mbps pelo prazo de 12 meses", "MEGA BITS/SEGUNDO", 1.0, 24000.0, a, sp, "2025-11-20"),
        _it(30, 26387, "Pacote de voz e dados com 10 GB", "UNIDADE", 12.0, 50.0, a, sp, "2026-03-03", descricao="PACOTE DE SERVICOS SMP (VOZ, DADOS, SMS, ETC)"),
        _it(31, 26484, "Serviço de instalação do link de 100 Mbps", "UNIDADE", 1.0, 900.0, a, sp, "2026-03-03"),
        _it(32, 26484, "Acesso a Internet Via Cabo", "FIXO MENSAL", 12.0, 500.0, a, sp, "2026-03-03"),
        _it(33, 26484, "Links de 100 Mbps e de 1 Gbps", "FIXO MENSAL", 12.0, 500.0, a, sp, "2026-03-03"),
        _it(34, 26484, "Link dedicado de 100 Mbps", "MEGA BITS/SEGUNDO", 1.0, 9000.0, a, sp, "2026-03-03"),
        _it(35, 26484, "Link dedicado de 500 Mbps com firewall", "MEGA BITS/SEGUNDO", 600.0, 2100.0, a, sp, "2026-03-03"),
        _it(36, 26484, "Link dedicado de 100 Mbps", "FIXO MENSAL", 12.0, 0.0, a, sp, "2026-03-03"),
        _it(37, 26484, "Link dedicado de 1 Gbps", "FIXO MENSAL", 12.0, 10.0, a, sp, "2026-03-03"),
    ]
    for it in itens:
        it["lido_em"] = d
    pncp = {itens[0]["compra"]: {"numero": "11000000000191-1-000201/2026", "em": d}, itens[1]["compra"]: {"numero": None, "em": d}}
    return {"snapshot_date": d, "fetched_at": f"{d}T00:00:00+00:00", "fonte": "https://dadosabertos.compras.gov.br", "api": "sintético",
            "licenca": "dados abertos (Lei 12.527/2011, LAI; PNCP, Lei 14.133/2021, art. 174); sem licença nominal publicada", "inicio": "2021-01-01", "janela_dias": 120,
            "releitura_completa_dias": 30, "codigos": {"26484": {"nome": "ACESSO A INTERNET VIA CABO", "grupo": "link_cabo", "preco_mbps": True, "classe": "internet_nao_especificada"},
                                                       "26557": {"nome": "ACESSO A INTERNET VIA SATELITE", "grupo": "link_satelite", "preco_mbps": True, "classe_fixa": "satelite"},
                                                       "26387": {"nome": "PACOTE DE SERVICOS SMP (VOZ, DADOS, SMS, ETC)", "grupo": "movel", "preco_mbps": False}},
            "por_codigo": {"26484": {"lida_em": d, "completa_em": d, "desde": "2021-01-01", "total_ultima_consulta": len(itens) - 2}},
            "itens": {it["id"]: it for it in itens}, "pncp": pncp, "ultima_execucao": {"codigos_lidos": 3, "itens": len(itens), "requisicoes_gastas": 5, "parada": None, "bloqueio": False}}
