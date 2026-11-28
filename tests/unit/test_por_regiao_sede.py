# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Retrato por região: sede fora do Brasil separada de "sem região", e contagem das UFs que não vêm do cadastro do CNPJ."""
from api.routes.brasil import por_regiao


class _Loja:
    def __init__(self, geo, asns):
        self._geo, self._asns = geo, asns

    def _load_geo_orgs(self, _d):
        return self._geo

    def asn_index(self, _d):
        return self._asns


def _asn(n, users, **kw):
    return {"asn": n, "is_br": True, "apnic_users": users, **kw}


def test_sede_exterior_e_sem_regiao_sao_linhas_separadas_e_fecham_o_total():
    geo = {
        1: {"uf": "SP", "uf_fonte": "brasilapi"},
        2: {"uf": "RS", "uf_fonte": "sici"},
        3: {"uf": "MG", "uf_fonte": "dbip_prefixos"},
        4: {"uf": None, "uf_fonte": None, "sede_exterior": True},
        5: {"uf": None, "uf_fonte": None},
    }
    asns = [_asn(1, 100), _asn(2, 10), _asn(3, 5), _asn(4, 0), _asn(5, 7), {"asn": 9, "is_br": False, "apnic_users": 999}]
    r = por_regiao(_Loja(geo, asns), "2026-11-22")
    assert r["sede_exterior"]["asns"] == 1 and r["sem_regiao"]["asns"] == 1 and r["sem_regiao"]["usuarios"] == 7
    assert r["uf_inferida"] == {"sici": 1, "dbip_prefixos": 1}
    assert sum(x["asns"] for x in r["regioes"]) + r["sede_exterior"]["asns"] + r["sem_regiao"]["asns"] == r["total"]["asns"] == 5
    assert {x["regiao"]: x["asns"] for x in r["regioes"]}["S"] == 1
    assert "SICI" in r["fonte"] and "DB-IP" in r["fonte"]
