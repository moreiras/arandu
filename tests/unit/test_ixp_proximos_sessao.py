# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""ixp_nearby_breakdown: `cadastro` e `sessao_rs` são campos independentes e o `status` segue a precedência combinada."""
from api.services.consultas import ConsultasService
from api.services.ixp_potencial import IxpPotencialService

PIX = [(-23.5, -46.6)]
PERTO = {"lat": -23.5, "lon": -46.6}


class Loja:
    """Só o que ixp_nearby_breakdown pede ao Store."""
    asns_sessao_rs_ptt = ConsultasService.asns_sessao_rs_ptt

    def __init__(self):
        self.doc = {"v4": {"asn_direct": [10, 11]}, "v6": {"asn_direct": [11, 12]}}

    def _pix_points(self, d, code):
        return PIX

    def query_table(self, d, colecao):
        return [{**PERTO, "origin_asn": a, "prefix": f"2001:db8:{a:x}::/48"} for a in (10, 11, 12, 13, 14, 15)]

    def _load_origin_prefixes(self, d, code, afi):
        return {}

    def ixp_detail(self, d, code):
        return self.doc

    def asn_ix_presence(self, d):
        # 10 e 11 sessão e cadastro; 12 sessão FORA do cadastro; 13 só cadastro; 14 só origina; 15 nada
        return {"asns": {"10": {"m": ["sp"], "o": []}, "11": {"m": ["sp", "rj"], "o": ["sp"]}, "13": {"m": ["sp"], "o": []},
                         "14": {"m": [], "o": ["sp"]}, "12": {"m": [], "o": ["sp"]}}}

    def asn_map(self, d):
        return {}


def test_estados_cadastro_e_sessao_sao_independentes():
    r = IxpPotencialService(Loja()).ixp_nearby_breakdown("2026-11-01", "SP")
    por_asn = {x["asn"]: x for x in r["asns"]}
    esperado = {
        10: ("sessao_rs", True, True, "direct"),
        11: ("sessao_rs", True, True, "direct"),
        12: ("sessao_rs", False, True, "origin"),
        13: ("cadastro", True, False, "direct"),
        14: ("origin", False, False, "origin"),
        15: ("absent", False, False, "absent"),
    }
    for asn, (status, cadastro, sessao, legado) in esperado.items():
        x = por_asn[asn]
        assert (x["status"], x["cadastro"], x["sessao_rs"], x["status_legado"]) == (status, cadastro, sessao, legado), asn
    s = r["summary"]
    assert (s["sessao_rs"], s["cadastro"], s["origin"], s["absent"]) == (3, 1, 1, 1)
    assert s["direct"] == 3          # obsoleto: = cadastro (10, 11, 13)
    assert s["total_nearby_asns"] == 6 and s["with_gap"] == 6
