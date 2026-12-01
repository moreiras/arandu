# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contrato do vínculo entre empresas (`core.vinculos`): validação da aresta, produtores e combinador."""
import pytest

from core import vinculos as v

EV = [{"tipo": "socio_em_comum", "fonte": "receita_socios", "data": "2026-11"}]


def r(n: int) -> str:
    return f"{n:08d}"


def test_aresta_ordena_e_valida():
    x = v.aresta(r(2), r(1), "societaria", "forte", EV, socios_em_comum=1)
    assert (x["a"], x["b"]) == (r(1), r(2))
    assert x["detalhe"] == {"socios_em_comum": 1}


@pytest.mark.parametrize("args", [
    (r(1), r(1), "societaria", "forte", EV),
    ("123", r(1), "societaria", "forte", EV),
    (r(1), r(2), "amizade", "forte", EV),
    (r(1), r(2), "contato", "certo", EV),
    (r(1), r(2), "contato", "forte", []),
    (r(1), r(2), "contato", "forte", [{"tipo": "email_comum", "fonte": "anatel_scm", "valor": "x@y.com"}]),
])
def test_aresta_invalida_falha_alto(args):
    with pytest.raises(ValueError):
        v.aresta(*args)


def test_fortes_unem_e_grupo_id_e_a_menor_raiz():
    res = v.combinar([r(9)], [v.aresta(r(3), r(2), "societaria", "forte", EV), v.aresta(r(3), r(5), "gestao", "forte", EV)],
                     limite_fusao_provavel=5)
    assert set(res["grupo_de"]) == {r(2), r(3), r(5)}
    g = res["grupos"]["grp_00000002"]
    assert {m: x["grau"] for m, x in g["membros"].items()} == {r(2): "forte", r(3): "forte", r(5): "forte"}
    assert g["membros"][r(3)]["tipos"] == ["societaria", "gestao"]
    assert r(9) not in res["grupo_de"]


def test_provavel_entra_rotulado_e_indicio_fica_fora():
    arestas = [v.aresta(r(1), r(2), "societaria", "forte", EV),
               v.aresta(r(2), r(3), "contato", "provavel", [{"tipo": "email_comum", "fonte": "anatel_scm", "frequencia": 2}]),
               v.aresta(r(3), r(4), "contato", "indicio", [{"tipo": "telefone_comum", "fonte": "anatel_scm"}])]
    res = v.combinar([], arestas, limite_fusao_provavel=5)
    g = res["grupos"]["grp_00000001"]
    assert g["membros"][r(3)] == {"grau": "provavel", "tipos": ["contato"]}
    assert g["ancora"] == [r(1), r(2)]
    assert r(4) not in res["grupo_de"]
    assert len(res["indicios"]) == 1
    assert v.contagem_por_grau(g["membros"]) == {"forte": 2, "provavel": 1}


def test_membro_de_outro_nucleo_forte_ligado_por_provavel_e_provavel():
    arestas = [v.aresta(r(1), r(2), "societaria", "forte", EV), v.aresta(r(2), r(3), "societaria", "forte", EV),
               v.aresta(r(7), r(8), "societaria", "forte", EV),
               v.aresta(r(3), r(7), "dominio", "provavel", [{"tipo": "dominio_rdap_asn", "fonte": "rdap_contatos"}])]
    g = v.combinar([], arestas, limite_fusao_provavel=5)["grupos"]["grp_00000001"]
    assert {m: x["grau"] for m, x in g["membros"].items()} == {r(1): "forte", r(2): "forte", r(3): "forte", r(7): "provavel", r(8): "provavel"}
    assert g["membros"][r(8)]["tipos"] == ["societaria"]


def test_guarda_de_fusao_bloqueia_provavel_entre_dois_grupos_grandes():
    a = [v.aresta(r(i), r(i + 1), "societaria", "forte", EV) for i in range(1, 3)]          # 3 raízes
    b = [v.aresta(r(i), r(i + 1), "societaria", "forte", EV) for i in range(10, 12)]        # 3 raízes
    ponte = v.aresta(r(3), r(10), "contato", "provavel", [{"tipo": "email_comum", "fonte": "anatel_scm"}])
    res = v.combinar([], a + b + [ponte], limite_fusao_provavel=3)
    assert res["fusoes_bloqueadas"] == [ponte]
    assert res["grupo_de"][r(1)] != res["grupo_de"][r(10)]
    res2 = v.combinar([], a + b + [ponte], limite_fusao_provavel=4)
    assert res2["fusoes_bloqueadas"] == [] and res2["grupo_de"][r(1)] == res2["grupo_de"][r(10)]


def test_combinacao_nao_depende_da_ordem_de_entrada():
    arestas = [v.aresta(r(1), r(2), "societaria", "forte", EV), v.aresta(r(2), r(3), "contato", "provavel", [{"tipo": "x", "fonte": "y"}]),
               v.aresta(r(5), r(6), "gestao", "forte", EV), v.aresta(r(3), r(5), "site", "provavel", [{"tipo": "x", "fonte": "y"}])]
    um = v.combinar([], arestas, limite_fusao_provavel=2)
    outro = v.combinar([], list(reversed(arestas)), limite_fusao_provavel=2)
    assert um["grupo_de"] == outro["grupo_de"] and um["fusoes_bloqueadas"] == outro["fusoes_bloqueadas"]


def test_produtor_grava_e_le(tmp_path):
    x = v.aresta(r(1), r(2), "contato", "provavel", [{"tipo": "email_comum", "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2}])
    v.gravar_produtor(tmp_path, "2026-11-29", "contato", [x], fontes={"anatel_scm": "2026-11-29"}, metricas={"pares": 1})
    arestas, cab = v.ler_produtores(tmp_path, "2026-11-29")
    assert arestas == [x]
    assert cab["contato"]["arestas"] == 1 and cab["contato"]["fontes"] == {"anatel_scm": "2026-11-29"}


def test_config_tem_os_parametros_do_plano():
    c = v.carregar_config()
    assert c["grupo"]["limite_fusao_provavel"] >= 2
    assert c["contato"]["max_raizes_contato"] >= 1 and "gmail.com" in c["contato"]["dominios_gratuitos"]


def test_holding_nao_da_nome_ao_grupo():
    arestas = [v.aresta(r(1), r(5), "societaria", "forte", EV), v.aresta(r(1), r(7), "societaria", "forte", EV)]
    res = v.combinar([], arestas, limite_fusao_provavel=5, fora_do_id={r(1)})
    assert set(res["grupos"]) == {"grp_00000005"}
