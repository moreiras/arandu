# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T2 — prefixos de cada AS nos PTTs (`products.prefixos_ptt`): estados por prefixo sobre entradas montadas à mão e o publicado do sintético."""
import gzip
import json

import pytest

from products.prefixos_ptt.build import calcular
from tests.products import golden
from tests.synth.world import T1

AS = 64900
UNIVERSO = {"v6": {str(AS): ["2001:db8:a::/48", "2001:db8:b::/48", "2001:db8:c::/48"]},
            "v4": {str(AS): ["198.51.100.0/24", "198.51.101.0/24", "198.51.102.0/24", "198.51.103.0/24", "198.51.104.0/24"]}}
ROTAS = {
    "xa": {
        "v6": [("2001:db8:a::/48", [AS]), ("2001:db8:b::/48", [64901, AS])],
        "v4": [("198.51.100.0/24", [AS]), ("198.51.100.0/24", [64901, AS]), ("198.51.101.0/24", [AS]),
               ("198.51.102.0/23", [64902]), ("203.0.113.0/24", [AS])],
    },
    "xb": {"v6": None, "v4": [("198.51.100.0/24", [64901, AS])]},
}
RS = {"sessoes": [
    {"ixp": "xa", "afi": "v4", "asn": AS, "rs": "XA-rs1-v4", "estado": "up", "rotas": {"filtradas": 2}},
    {"ixp": "xa", "afi": "v4", "asn": AS, "rs": "XA-rs2-v4", "estado": "up", "rotas": {"filtradas": 2}},
    {"ixp": "xa", "afi": "v6", "asn": AS, "rs": "XA-rs1-v6", "estado": "up", "rotas": {"filtradas": 0}},
]}
POL = {"asns": {str(AS): {"ixps": {"xa": {
    "rejeicoes": {"rotas": 2, "motivos": [{"codigo": "26162:300:0", "rotulo": "RPKI inválido", "rotas": 2, "amostra": [{"p": "198.51.104.0/24", "o": AS}]}],
                  "sem_motivo": 0, "contagem": "exata", "coletado_ate": "2026-11-20"},
    "politica": {"perfil": "seletivo", "perfil_criterio": "ação em 20% das rotas", "rotas": 3, "coletado_ate": "2026-11-20",
                 "acoes": {"nao_exportar_para": {"fracao_max": 0.2, "alvos_total": 1, "alvos": [{"alvo": 64999, "rotulo": "Não exportar para AS64999", "fracao": 0.2}]}}},
}}}}}


@pytest.fixture(scope="module")
def linhas():
    return {x["ixp"]: x for x in calcular(ROTAS, UNIVERSO, RS, POL, {"xa": "PTT A", "xb": "PTT B"})[AS]}


def _estado(linha, p):
    return next(x for x in linha["prefixos"] if x["p"] == p)


def test_estados_por_prefixo(linhas):
    xa = linhas["xa"]
    assert _estado(xa, "2001:db8:a::/48")["e"] == "direto"
    assert _estado(xa, "2001:db8:b::/48") == {"p": "2001:db8:b::/48", "f": "v6", "e": "so_terceiros", "via": [64901]}
    assert _estado(xa, "2001:db8:c::/48")["e"] == "ausente"
    assert _estado(xa, "198.51.100.0/24")["e"] == "direto_e_terceiros"
    cob = _estado(xa, "198.51.103.0/24")
    assert (cob["e"], cob["agregado"], cob["agregado_origem"]) == ("coberto_por_agregado", "198.51.102.0/23", 64902)
    assert _estado(xa, "198.51.104.0/24")["rejeicao"] == ["26162:300:0"]
    assert _estado(xa, "203.0.113.0/24")["fora_universo"] is True


def test_contagens_e_ipv6_primeiro(linhas):
    xa = linhas["xa"]
    assert list(xa["familias"]) == ["v6", "v4"]
    assert [x["f"] for x in xa["prefixos"]][:3] == ["v6"] * 3
    v4 = xa["familias"]["v4"]
    assert (v4["universo"], v4["direto"], v4["direto_e_terceiros"], v4["coberto_por_agregado"], v4["rejeitado"], v4["ausente"], v4["fora_universo"]) == (5, 1, 1, 2, 1, 0, 1)
    assert v4["vizinhos_terceiros"] == [{"asn": 64901, "prefixos": 1}]


def test_sem_dado_nao_vira_ausente(linhas):
    xb = linhas["xb"]
    assert xb["familias"]["v6"]["status"] == "sem_dado" and xb["familias"]["v6"]["ausente"] == 0 and xb["familias"]["v6"]["sem_dado"] == 3
    assert {x["e"] for x in xb["prefixos"] if x["f"] == "v6"} == {"sem_dado"}
    assert xb["communities"] is None and xb["rejeicoes"] is None        # sem sessão no PTT


def test_rejeicoes_e_communities(linhas):
    xa = linhas["xa"]
    assert xa["rejeicoes"]["rotas"] == {"v6": 0, "v4": 2}               # o maior entre os route servers, não a soma
    assert xa["rejeicoes"]["motivos_status"] == "ok"
    assert xa["communities"]["perfil"] == "seletivo" and xa["communities"]["perfil_inferido"] is True


def test_publicado_sintetico(pipeline, request):
    base, _ = pipeline
    pub = base / "published" / T1 / "prefixos_ptt"
    meta = json.loads((pub / "meta.json").read_text(encoding="utf-8"))
    assert meta["ptts_com_leitura"]["zc"] == ["v4"]                     # coleta v6 do zc falhou no sintético
    doc = json.load(gzip.open(pub / "asns" / "64496.json.gz", "rt", encoding="utf-8"))
    assert all(x["e"] != "ausente" for linha in doc["ptts"] if linha["ixp"] == "zc" for x in linha["prefixos"] if x["f"] == "v6")
    golden.check(base, "T1", T1, "prefixos_ptt/asns/64496.json.gz", request.config.getoption("--update-golden"))
