# SPDX-License-Identifier: AGPL-3.0-or-later
"""T1 — cruzamento societário (grupos): propriedade direta, sócio em comum, quadro idêntico e holdings externas."""
import httpx
import pytest
import respx

from sources.socios_grupos import enrich as sg
from tests.sources.conftest import read_gz, write_gz


def s(ident, nome, doc, qual="49"):
    return {"identificador_socio": ident, "nome_socio": nome, "cnpj_cpf_socio": doc, "qualificacao_socio": qual,
            "data_entrada_sociedade": "20200101", "representante_legal": "", "nome_representante": "", "faixa_etaria": "3"}


BASICOS = {"A": "10000001", "B": "10000002", "C": "10000003", "D": "10000004", "E": "10000005", "F": "10000006"}


@pytest.fixture()
def cenario(base, date_str, monkeypatch):
    monkeypatch.setattr(sg, "BRASILAPI_DELAY", 0)
    cnpj = lambda k: BASICOS[k] + "0001" + sg._cnpj_check_digits(BASICOS[k] + "0001")
    write_gz(base / "normalized" / date_str / "summary" / "anatel_scm.json.gz", {"by_cnpj": {
        cnpj(k): [{"logradouro": f"Rua {k}", "municipio": "Cidade", "uf": "SP"}] for k in "ABCDEF"}})
    holding = "99887766"                                   # PJ externa à base
    write_gz(base / "normalized" / date_str / "summary" / "receita_socios.json.gz", {
        "dump_reference": "2026-09", "generated_at": "2026-09-28T00:00:00",
        "by_cnpj_basico": {
            # A e B: mesma holding externa e o mesmo PF → quadro idêntico
            BASICOS["A"]: [s("1", "HOLDING EXTERNA SA", holding), s("2", "Maria da Silva", "***111222**")],
            BASICOS["B"]: [s("1", "HOLDING EXTERNA SA", holding), s("2", "MARIA DA SILVA", "***111222**")],
            # C controla D com exclusividade (D tem C como única sócia)
            BASICOS["C"]: [s("2", "Pedro Souza", "***333444**")],
            BASICOS["D"]: [s("1", "C OPERADORA", BASICOS["C"])],
            # E tem C entre vários sócios → controle parcial; F compartilha só um PF com E
            BASICOS["E"]: [s("1", "C OPERADORA", BASICOS["C"]), s("2", "Joana Lima", "***555666**")],
            BASICOS["F"]: [s("2", "Joana Lima", "***555666**"), s("2", "Outro Sócio", "***777888**")],
        }})
    return {k: cnpj(k) for k in "ABCDEF"}, holding


def brasilapi_holding(respx_mock, holding):
    matriz = sg._matriz_cnpj(holding)
    return respx_mock.get(f"https://brasilapi.com.br/api/cnpj/v1/{matriz}").respond(200, json={
        "razao_social": "HOLDING EXTERNA PARTICIPACOES S.A.", "nome_fantasia": "", "descricao_situacao_cadastral": "ATIVA",
        "natureza_juridica": "Sociedade Anônima Fechada", "porte": "DEMAIS", "capital_social": 1000000,
        "municipio": "SAO PAULO", "uf": "SP", "cep": "01000000", "logradouro": "RUA X", "numero": "1"})


@respx.mock
def test_agrupa_e_classifica_relacoes(base, log, cenario, date_str):
    cn, holding = cenario
    brasilapi_holding(respx, holding)
    r = sg.run(date_str, base, log)
    grupos = {tuple(g["cnpj_basicos"]): g for g in r["grupos"]}
    ab = grupos[tuple(sorted([BASICOS["A"], BASICOS["B"]]))]
    assert ab["tamanho"] == 2 and ab["classificacao"] == "total"                  # quadro idêntico
    cdef = [g for g in r["grupos"] if BASICOS["C"] in g["cnpj_basicos"]][0]
    assert set(cdef["cnpj_basicos"]) == {BASICOS[k] for k in "CDEF"}
    assert cdef["classificacao"] == "misto"                                         # controle exclusivo + parcial
    assert r["total_grupos"] == 2 and r["total_cnpjs_em_grupo"] == 6


@respx.mock
def test_relacao_total_e_parcial_por_empresa(base, log, cenario, date_str):
    cn, holding = cenario
    brasilapi_holding(respx, holding)
    by = sg.run(date_str, base, log)["by_cnpj"]
    d = by[cn["D"]]
    assert [m["tipo_relacao"] for m in d["mesmo_grupo"]] == ["controle_exclusivo_recebido"] and d["mesmo_grupo"][0]["cnpj"] == cn["C"]
    e = by[cn["E"]]
    tipos = {(x["cnpj"], x["tipo_relacao"]) for x in e["relacionadas_parcial"]}
    assert (cn["C"], "controle_parcial_recebido") in tipos and (cn["F"], "socios_em_comum") in tipos
    f = [x for x in e["relacionadas_parcial"] if x["cnpj"] == cn["F"]][0]
    assert f["socios_em_comum"] == 1 and f["nomes_em_comum"] == []                # Joana Lima é pessoa física: conta, mas o nome não é gravado
    socios = [s for r in by.values() for s in r["socios"]]
    assert all("nome" not in s and "documento" not in s for s in socios if s["tipo"] != "juridica")
    assert any(s.get("nome") for s in socios if s["tipo"] == "juridica")          # sócio PJ (holding) continua com nome
    assert by[cn["A"]]["mesmo_grupo"][0]["tipo_relacao"] == "quadro_identico"


@respx.mock
def test_sem_transitividade_nas_arestas_diretas(base, log, cenario, date_str):
    cn, holding = cenario
    brasilapi_holding(respx, holding)
    by = sg.run(date_str, base, log)["by_cnpj"]
    # D e F estão no mesmo grupo (via C/E), mas NÃO têm relação direta entre si
    diretos_d = {x["cnpj"] for x in by[cn["D"]]["mesmo_grupo"] + by[cn["D"]]["relacionadas_parcial"]}
    assert cn["F"] not in diretos_d and by[cn["D"]]["grupo_id"] == by[cn["F"]]["grupo_id"]


@respx.mock
def test_holding_externa_resolvida_pela_matriz_e_cacheada(base, log, cenario, date_str):
    cn, holding = cenario
    route = brasilapi_holding(respx, holding)
    by = sg.run(date_str, base, log)["by_cnpj"]
    h = by[cn["A"]]["holdings_externas"][0]
    assert h["cnpj_basico"] == holding and h["razao_social"].startswith("HOLDING EXTERNA") and h["uf"] == "SP"
    assert route.call_count == 1                                                    # A e B compartilham a mesma holding
    sg.run(date_str, base, log)
    assert route.call_count == 1                                                    # 2ª execução vem do cache
    assert holding in read_gz(base / "normalized" / "holdings_cache" / "cartoes.json.gz")


@respx.mock
def test_falha_da_brasilapi_deixa_holding_vazia_sem_derrubar(base, log, cenario, date_str):
    cn, holding = cenario
    respx.get(url__regex=r"https://brasilapi\.com\.br/api/cnpj/v1/\d+").respond(500)
    h = sg.run(date_str, base, log)["by_cnpj"][cn["A"]]["holdings_externas"][0]
    assert h["razao_social"] == "" and h["cnpj_basico"] == "99887766"


@respx.mock
def test_retenta_uma_vez_em_429(base, log, cenario, date_str, monkeypatch):
    cn, holding = cenario
    monkeypatch.setattr(sg.time, "sleep", lambda s: None)
    route = respx.get(f"https://brasilapi.com.br/api/cnpj/v1/{sg._matriz_cnpj(holding)}")
    route.side_effect = [httpx.Response(429), httpx.Response(200, json={"razao_social": "OK SA"})]
    assert sg.run(date_str, base, log)["by_cnpj"][cn["A"]]["holdings_externas"][0]["razao_social"] == "OK SA"


def test_sem_receita_socios_levanta(base, log, date_str):
    with pytest.raises(FileNotFoundError, match="receita_socios"):
        sg.run(date_str, base, log)


@pytest.mark.parametrize("base12, dv", [("112223330001", "81"), ("000000000001", "91"), ("114447770001", "61")])
def test_digitos_verificadores_do_cnpj(base12, dv):
    assert sg._cnpj_check_digits(base12) == dv


def test_matriz_cnpj_completa_14_digitos():
    m = sg._matriz_cnpj("11222333")
    assert m == "11222333000181" and len(m) == 14


@pytest.mark.parametrize("nome, esperado", [("  José  Açaí  Ltda ", "JOSE ACAI LTDA"), ("MARIA", "MARIA"), ("", ""), (None, "")])
def test_normalize_name(nome, esperado):
    assert sg._normalize_name(nome) == esperado


def test_chaves_de_identidade_ignoram_estrangeiro_e_documento_vazio():
    keys = sg._socio_identity_keys([
        s("1", "PJ", "12345678"), s("2", "Fulano", "***1**"), s("3", "Foreign", ""), s("2", "", "***2**"), s("2", "Sem Doc", ""),
    ])
    assert keys == {"cnpj:12345678", "pf:FULANO|***1**"}


def test_union_find():
    u = sg._UnionFind(["a", "b", "c", "d"])
    u.union("a", "b")
    u.union("c", "b")
    assert u.find("a") == u.find("c") and u.find("a") != u.find("d")


# --- D5 / PT-10: só sócio com participação liga empresas ---

def _roda(base, log, date_str, monkeypatch, quadros):
    """Roda o cruzamento com `quadros` {letra: [registros]} sobre empresas A..F (sem holding externa)."""
    monkeypatch.setattr(sg, "BRASILAPI_DELAY", 0)
    cnpj = lambda k: BASICOS[k] + "0001" + sg._cnpj_check_digits(BASICOS[k] + "0001")
    write_gz(base / "normalized" / date_str / "summary" / "anatel_scm.json.gz", {"by_cnpj": {cnpj(k): [{"logradouro": f"Rua {k}", "municipio": "Cidade", "uf": "SP"}] for k in "ABCDEF"}})
    write_gz(base / "normalized" / date_str / "summary" / "receita_socios.json.gz", {
        "dump_reference": "2026-09", "generated_at": "2026-09-28T00:00:00", "by_cnpj_basico": {BASICOS[k]: v for k, v in quadros.items()}})
    return {k: cnpj(k) for k in "ABCDEF"}, sg.run(date_str, base, log)


def test_administrador_diretor_e_presidente_sem_participacao_ligam_por_gestao_nao_por_participacao(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Dona A", "***000001**", "22")],
               "B": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Dono B", "***000002**", "22")],
               "C": [s("2", "Presidente Comum", "***222222**", "16"), s("2", "Dono C", "***000003**", "22")],
               "D": [s("2", "Presidente Comum", "***222222**", "16"), s("2", "Dono D", "***000004**", "22")],
               "E": [s("2", "Admin Comum", "***333333**", "05"), s("2", "Dono E", "***000005**", "49")],
               "F": [s("2", "Admin Comum", "***333333**", "05"), s("2", "Dono F", "***000006**", "49")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert sorted(g["cnpj_basicos"] for g in r["grupos"]) == sorted([sorted(BASICOS[k] for k in par) for par in ("AB", "CD", "EF")])
    assert all(g["tem_participacao"] is False and g["classificacao"] == "parcial" for g in r["grupos"])         # sem aresta de participação: nada de total/misto
    for e in r["by_cnpj"].values():
        assert not e["mesmo_grupo"] and [x["tipo_ligacao"] for x in e["relacionadas_parcial"]] == ["gestao"] and e["relacionadas_parcial"][0]["grau"] == "forte"
        assert e["grau_no_grupo"] in ("forte", "provavel") and e["tipos_ligacao"] == ["gestao"] and e["sem_outorga"] is False
    ef = r["efeito_da_regra"]
    assert ef["pares_ligados_so_por_cargo_sem_participacao"] == 3 and ef["grupos_pela_regra_anterior"] == 3     # a regra D5 anterior (todo registro liga)
    assert ef["regra_anterior_participacao_so_outorgas"]["grupos"] == 0 and ef["regra_anterior_participacao_so_outorgas"]["grupos_novos"] == 3
    assert ef["arestas_no_grupo"] == {"gestao": {"forte": 3}}


def test_socio_com_participacao_liga_e_a_aresta_guarda_a_classe_sem_nome(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Maria Comum", "***111111**", "22"), s("2", "Diretor Comum", "***222222**", "10")],
               "B": [s("2", "Maria Comum", "***111111**", "49"), s("2", "Diretor Comum", "***222222**", "10"), s("2", "Outro", "***999999**", "22")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    rel = [x for x in r["by_cnpj"][cn["A"]]["relacionadas_parcial"] if x["tipo_ligacao"] == "societaria"]
    assert [x["cnpj"] for x in rel] == [cn["B"]] and rel[0]["socios_em_comum"] == 1                       # só Maria conta como participação; o diretor em comum liga por gestão
    assert rel[0]["classes_qualificacao"] == ["socio", "socio_administrador"] and rel[0]["qualificacoes_em_comum"] == ["22", "49"]
    assert rel[0]["nomes_em_comum"] == [] and rel[0]["grau"] == "forte" and rel[0]["evidencias"][0]["tipo"] == "socio_em_comum"
    gestao = [x for x in r["by_cnpj"][cn["A"]]["relacionadas_parcial"] if x["tipo_ligacao"] == "gestao"]
    assert len(gestao) == 1 and gestao[0]["evidencias"][0]["tipo"] == "administrador_em_comum" and gestao[0]["qualificacoes"] == ["10"]
    assert "Maria" not in str(r["by_cnpj"]) and "Diretor Comum" not in str(r["by_cnpj"])                    # nome de pessoa física não é gravado


def test_participacao_so_de_um_lado_liga_por_gestao_e_nao_por_participacao(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Pessoa X", "***111111**", "22")], "B": [s("2", "Pessoa X", "***111111**", "10")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    (g,) = r["grupos"]                                                                                      # dono em A e diretor em B: gestão
    assert g["tem_participacao"] is False and [x["tipo_ligacao"] for x in r["by_cnpj"][cn["A"]]["relacionadas_parcial"]] == ["gestao"]
    assert r["by_cnpj"][cn["A"]]["relacionadas_parcial"][0]["qualificacoes"] == ["10", "22"]


def test_qualificacao_ausente_ou_fora_da_tabela_nao_liga(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Pessoa X", "***111111**", "")], "B": [s("2", "Pessoa X", "***111111**", "")],
               "C": [s("2", "Pessoa Y", "***222222**", "99")], "D": [s("2", "Pessoa Y", "***222222**", "99")]}
    _, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert r["grupos"] == []


def test_controle_por_pj_administradora_nao_liga_mas_pj_socia_sim(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Dono", "***111111**", "22")],
               "B": [s("1", "A", BASICOS["A"], "10")],                                                       # PJ com cargo de diretor, sem participação
               "C": [s("1", "A", BASICOS["A"], "22")]}                                                       # PJ sócia
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [sorted([BASICOS["A"], BASICOS["C"]])]
    assert r["by_cnpj"][cn["C"]]["mesmo_grupo"][0]["classes_qualificacao"] == ["socio"]


def test_regra_publicada_traz_a_tabela_adotada(base, log, date_str, monkeypatch):
    _, r = _roda(base, log, date_str, monkeypatch, {"A": [s("2", "P", "***1**", "22")]})
    cl = r["regra_qualificacao"]["classes"]
    assert cl["administracao"]["liga"] is False and {"05", "10", "16"} <= set(cl["administracao"]["codigos"])
    assert cl["socio_administrador"]["liga"] is True and "49" in cl["socio_administrador"]["codigos"]
    assert r["regra_qualificacao"]["fonte"]


# --- GRUPO-E14: grupo_id estável ---

def test_grupo_id_e_o_menor_cnpj_basico_e_nao_depende_da_composicao_do_resto(base, log, date_str, monkeypatch):
    comum = lambda q="22": s("2", "Maria Comum", "***111111**", q)
    _, r1 = _roda(base, log, date_str, monkeypatch, {"B": [comum()], "C": [comum()], "D": [comum()]})
    g1 = r1["grupos"][0]["grupo_id"]
    assert g1 == f"grp_{BASICOS['B']}" and r1["equivalencia_grupo_id"][f"grp_{BASICOS['D']}"] == g1
    # snapshot seguinte: o mesmo conjunto mais E, ligado por outro sócio (a raiz da union-find mudaria)
    _, r2 = _roda(base, log, "2026-10-04", monkeypatch, {"D": [comum(), s("2", "Joao", "***333333**", "22")], "E": [s("2", "Joao", "***333333**", "22")],
                                                       "C": [comum()], "B": [comum()]})
    assert [g["grupo_id"] for g in r2["grupos"]] == [g1] and r2["grupos"][0]["tamanho"] == 4
    _, r3 = _roda(base, log, "2026-10-05", monkeypatch, {"C": [comum()], "D": [comum()], "A": [s("2", "Ana", "***444444**", "22")],
                                                       "B": [s("2", "Ana", "***444444**", "22")], "E": [s("2", "Ana", "***444444**", "22")]})
    assert sorted(g["grupo_id"] for g in r3["grupos"]) == sorted([f"grp_{BASICOS['A']}", f"grp_{BASICOS['C']}"])


# --- P8: S.A. não infere grupo pelo quadro societário ---

def _roda_com_natureza(base, log, date_str, monkeypatch, quadros, naturezas):
    write_gz(base / "normalized" / date_str / "summary" / "receita_cnpj.json.gz", {"empresa": {BASICOS[k]: {"nat": n} for k, n in naturezas.items()}})
    return _roda(base, log, date_str, monkeypatch, quadros)


def test_conselheiro_de_administracao_em_comum_nao_liga(base, log, date_str, monkeypatch):
    """Conselheiro independente participa de vários conselhos sem controle comum (08 e 71 fora da gestão)."""
    quadros = {"A": [s("2", "Conselheira", "***111111**", "08")], "B": [s("2", "Conselheira", "***111111**", "08")],
               "C": [s("2", "Conselheiro Ext", "***222222**", "71")], "D": [s("2", "Conselheiro Ext", "***222222**", "49")]}
    _cn, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2054", "B": "2054", "C": "2062", "D": "2062", "E": "2062", "F": "2062"})
    assert r["grupos"] == []


def test_sa_ligada_por_diretores_liga_por_gestao_e_continua_nao_inferivel_por_participacao(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Conselheiro Comum", "***222222**", "08")],
               "B": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Conselheiro Comum", "***222222**", "08")],
               "C": [s("2", "Pessoa Y", "***333333**", "22")], "D": [s("2", "Pessoa Y", "***333333**", "22")]}        # mesmo sócio com participação, mas C e D são S.A.
    cn, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2054", "B": "2046", "C": "2054", "D": "2054", "E": "2062", "F": "2062"})
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [sorted([BASICOS["A"], BASICOS["B"]])]                   # A e B: gestão em S.A. liga (M3); C e D: quadro de S.A. não liga por participação
    for k in "AB":
        e = r["by_cnpj"][cn[k]]
        assert e["grupo_inferivel"] is False and e["motivo"] == "sa_quadro_sem_acionistas" and e["grupo_id"] == f"grp_{BASICOS['A']}"
        assert [x["tipo_ligacao"] for x in e["relacionadas_parcial"]] == ["gestao"] and e["relacionadas_parcial"][0]["qualificacoes"] == ["10"]
    for k in "CD":
        e = r["by_cnpj"][cn[k]]
        assert e["grupo_inferivel"] is False and e["grupo_id"] is None and not e["mesmo_grupo"] and not e["relacionadas_parcial"]
    for k in "EF":
        assert "grupo_inferivel" not in r["by_cnpj"][cn[k]]
    assert r["efeito_da_regra"]["sociedades_anonimas_sem_inferencia"] == 4 and r["efeito_da_regra"]["natureza_juridica_disponivel"] is True
    assert "Diretor Comum" not in str(r["by_cnpj"])


def test_sa_socia_com_participacao_de_uma_ltda_continua_ligada(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor", "***111111**", "10")],                                                    # S.A.: só gestão
               "B": [s("1", "A S.A.", BASICOS["A"], "22"), s("2", "Dona B", "***444444**", "49")],            # Ltda com a S.A. como sócia
               "C": [s("1", "A S.A.", BASICOS["A"], "22"), s("2", "Dona C", "***555555**", "49")]}            # outra Ltda com a mesma S.A. sócia
    cn, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2054", "B": "2062", "C": "2062"})
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [sorted(BASICOS[k] for k in "ABC")]
    a = r["by_cnpj"][cn["A"]]
    assert a["grupo_inferivel"] is False and a["grupo_id"] and {x["cnpj"] for x in a["relacionadas_parcial"]} == {cn["B"], cn["C"]}
    assert "grupo_inferivel" not in r["by_cnpj"][cn["B"]]
    assert r["efeito_da_regra"]["sociedades_anonimas_sem_inferencia"] == 1


def test_quadro_da_sa_com_pj_socia_nao_gera_aresta(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Dono", "***111111**", "22")], "B": [s("1", "A", BASICOS["A"], "22")]}                # B (S.A.) teria controladora A: o quadro de S.A. não conta
    _, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2062", "B": "2054"})
    assert r["grupos"] == []


def test_lista_de_naturezas_de_sa_publicada_com_a_pendencia_da_comandita(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor", "***111111**", "10")], "B": [s("2", "Diretor", "***111111**", "10")]}
    _, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2097", "B": "2097"})
    regra = r["regra_sociedade_anonima"]
    assert sorted(regra["naturezas"]) == ["2046", "2054"] and "2097" in regra["pendentes"] and regra["motivo"] == "sa_quadro_sem_acionistas"
    assert r["efeito_da_regra"]["sociedades_anonimas_sem_inferencia"] == 0                                         # comandita por ações não entra


def test_sem_receita_cnpj_nao_identifica_sa_e_avisa_no_efeito(base, log, date_str, monkeypatch):
    _, r = _roda(base, log, date_str, monkeypatch, {"A": [s("2", "Diretor", "***111111**", "10")]})
    assert r["efeito_da_regra"]["natureza_juridica_disponivel"] is False and r["efeito_da_regra"]["sociedades_anonimas_sem_inferencia"] == 0


# --- Grupos curados (decisão do mantenedor em 2026-11-30): vínculo entre S.A. que o quadro da Receita não mostra ---

def _curada(*vinculos, nome="Grupo Curado"):
    return {"grupos_curados": [{"nome": nome, "data": "2026-11-30", "vinculos": [{"raizes": tuple(v), "base": f"base {v[0]}-{v[1]}", "fonte": "https://exemplo.invalid/fato"} for v in vinculos]}]}


def test_vinculo_curado_une_sa_e_traz_a_controlada_pelo_quadro_sem_mudar_a_classificacao(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor", "***111111**", "10")],                                                    # S.A. (como a Claro NXT)
               "B": [s("2", "Diretor", "***222222**", "10")],                                                    # S.A. (como a Desktop)
               "C": [s("1", "B S.A.", BASICOS["B"], "22"), s("2", "Dona C", "***333333**", "49")]}             # Ltda controlada em parte por B
    write_gz(base / "normalized" / date_str / "summary" / "receita_cnpj.json.gz", {"empresa": {BASICOS["A"]: {"nat": "2054"}, BASICOS["B"]: {"nat": "2054"}, BASICOS["C"]: {"nat": "2062"}}})
    monkeypatch.setattr(sg, "BRASILAPI_DELAY", 0)
    cn, sem = _roda(base, log, date_str, monkeypatch, quadros)
    assert [g["cnpj_basicos"] for g in sem["grupos"]] == [sorted([BASICOS["B"], BASICOS["C"]])]              # sem curadoria: A fica de fora
    r = sg.run(date_str, base, log, curada=_curada((BASICOS["A"], BASICOS["B"])))
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == sorted(BASICOS[k] for k in "ABC") and g["grupo_id"] == f"grp_{BASICOS['A']}"
    assert g["classificacao"] == "parcial"                                                                        # só a aresta B→C, da Receita, classifica
    assert g["curado"]["nome"] == "Grupo Curado" and [v["raizes"] for v in g["curado"]["vinculos"]] == [[BASICOS["A"], BASICOS["B"]]]
    rel = {x["cnpj"]: x for x in r["by_cnpj"][cn["A"]]["relacionadas_parcial"]}
    assert rel[cn["B"]]["tipo_relacao"] == "vinculo_curado" and rel[cn["B"]]["base"].startswith("base") and rel[cn["B"]]["fonte"].startswith("https://")
    assert r["by_cnpj"][cn["A"]]["grupo_inferivel"] is False                                                     # a S.A. continua marcada (o quadro não traz acionistas)
    assert r["grupos_curados"]["aplicados"][0]["grupo"] == "Grupo Curado" and r["grupos_curados"]["fora_da_base"] == []


def test_vinculo_curado_com_raiz_fora_da_base_e_ignorado_e_registrado(base, log, date_str, monkeypatch):
    _roda(base, log, date_str, monkeypatch, {"A": [s("2", "P", "***1**", "22")]})
    r = sg.run(date_str, base, log, curada=_curada((BASICOS["A"], "99999999")))
    assert r["grupos"] == [] and r["grupos_curados"]["aplicados"] == []
    assert r["grupos_curados"]["fora_da_base"][0]["raizes"] == [BASICOS["A"], "99999999"]


# --- Vínculos entre empresas (plano-melhoria-vinculos.md, F1 e F2): universo ampliado, holding, gestão, titular, grau e guardas ---

def _cn(raiz):
    return raiz + "0001" + sg._cnpj_check_digits(raiz + "0001")


def _mundo(base, log, date_str, monkeypatch, quadros, *, outorgas, registro=None, natureza=None, config=None, produtores=None, situacao=None, curada=None, sici=None):
    """Roda o agrupamento com raízes arbitrárias: `outorgas` {raiz: razão social}, `quadros` {raiz: [registros]} (inclui holdings), `registro` {raiz: cnpj de 14 dígitos}
    dos titulares de ASN, `natureza` {raiz: nat}, `config` sobreposta ao config/vinculos.yaml, `produtores` {nome: [arestas]}, `situacao` {raiz: código da
    situação cadastral da matriz; a data da situação é 2025-01-02), `curada` (a tabela de grupos curados; padrão: vazia) e `sici` {raiz: [[mês,
    acessos]]} (série do SICI)."""
    from core import vinculos as v

    monkeypatch.setattr(sg, "BRASILAPI_DELAY", 0)
    monkeypatch.setattr(sg, "_fetch_cartao_cnpj", lambda cnpj, client: {"razao_social": ""})
    cfg = v.carregar_config()
    monkeypatch.setattr(sg, "carregar_config", lambda: {**cfg, **{k: {**cfg.get(k, {}), **x} for k, x in (config or {}).items()}})
    summary = base / "normalized" / date_str / "summary"
    write_gz(summary / "anatel_scm.json.gz", {"by_cnpj": {_cn(r): [{"logradouro": f"Rua {r}", "municipio": "Cidade", "uf": "SP", "razao_social": razao}] for r, razao in outorgas.items()}})
    write_gz(summary / "receita_socios.json.gz", {"dump_reference": "2026-11", "generated_at": "2026-11-16T00:00:00", "by_cnpj_basico": quadros})
    if registro is not None:
        write_gz(summary / "registro_br.json.gz", {"asns": [{"asn": 64500 + i, "name": "X", "cnpj": c} for i, c in enumerate(registro.values())]})
    if natureza is not None or situacao is not None:
        write_gz(summary / "receita_cnpj.json.gz", {"empresa": {r: {"nat": n} for r, n in (natureza or {}).items()},
                                                   "estabelecimentos": {r: [{"c": _cn(r), "m": 1, "s": sit, "ds": "2025-01-02"}] for r, sit in (situacao or {}).items()}})
    if sici is not None:
        write_gz(summary / "sici_acessos.json.gz", {"serie_por_cnpj": {_cn(r): serie for r, serie in sici.items()}})
    for nome, arestas in (produtores or {}).items():
        v.gravar_produtor(base, date_str, nome, arestas, fontes={"teste": "x"})
    return sg.run(date_str, base, log, curada=curada or {"grupos_curados": []})


A_, B_, H_, T_ = "10000001", "10000002", "20000001", "30000001"


def test_holding_fora_do_universo_liga_pelo_quadro_dela_e_fica_rotulada(base, log, date_str, monkeypatch):
    # Lexcom: A tem como sócia a holding H; os sócios PF de H são sócios-administradores de B
    quadros = {A_: [s("1", "HOLDING H", H_, "22"), s("2", "Admin A", "***999999**", "05")],
               H_: [s("2", "Pessoa X", "***111111**", "22"), s("2", "Pessoa Y", "***222222**", "22")],
               B_: [s("2", "Pessoa X", "***111111**", "49"), s("2", "Pessoa Y", "***222222**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A LTDA", B_: "B LTDA"})
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, B_, H_] and g["graus"] == {"forte": 3, "provavel": 0} and g["tamanho"] == 3
    h = {m["cnpj_basico"]: m for m in g["membros"]}[H_]
    assert h["sem_outorga"] is True and h["papel"] == "holding" and h["grau"] == "forte"
    assert _cn(A_) in g["cnpjs"] and sg._matriz_cnpj(H_) in g["cnpjs"]                                           # a matriz da holding entra, com 14 dígitos
    eh = r["by_cnpj"][sg._matriz_cnpj(H_)]
    assert eh["sem_outorga"] is True and eh["papel"] == "holding" and eh["grupo_id"] == g["grupo_id"] and eh["grau_no_grupo"] == "forte"
    assert r["by_cnpj"][_cn(A_)]["sem_outorga"] is False and "papel" not in r["by_cnpj"][_cn(A_)]
    por_cnpj = {x["cnpj"]: x for x in r["by_cnpj"][_cn(B_)]["mesmo_grupo"] + r["by_cnpj"][_cn(B_)]["relacionadas_parcial"]}
    rel = por_cnpj[sg._matriz_cnpj(H_)]                                                                            # B e a holding têm o mesmo quadro de pessoas: relação total
    assert rel["tipo_relacao"] == "quadro_identico"
    assert rel["tipo_ligacao"] == "societaria" and rel["grau"] == "forte" and {e["tipo"] for e in rel["evidencias"]} == {"socio_em_comum", "holding_profundidade_1"}
    assert r["efeito_da_regra"]["arestas_holding_profundidade_1"] == 2
    ant = r["efeito_da_regra"]["regra_anterior_participacao_so_outorgas"]
    assert ant["grupos"] == 0 and ant["grupos_novos"] == 1 and ant["membros_sem_outorga"] == 1
    assert "Pessoa X" not in str(r["by_cnpj"]) and "***111111**" not in str(r)


def test_arquivo_antigo_sem_o_quadro_da_holding_nao_liga(base, log, date_str, monkeypatch):
    quadros = {A_: [s("1", "HOLDING H", H_, "22")], B_: [s("2", "Pessoa X", "***111111**", "49")]}                 # só as outorgas têm quadro (receita_socios antigo)
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A LTDA", B_: "B LTDA"})
    assert r["grupos"] == [] and sg._matriz_cnpj(H_) not in r["by_cnpj"]


def test_holding_de_uma_so_empresa_nao_forma_grupo_nem_membro(base, log, date_str, monkeypatch):
    quadros = {A_: [s("1", "HOLDING H", H_, "22")], H_: [s("2", "Pessoa X", "***111111**", "22")], B_: [s("2", "Outra", "***222222**", "22")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A LTDA", B_: "B LTDA"})
    assert r["grupos"] == [] and r["efeito_da_regra"]["guarda_de_grau"]["holdings_de_uma_so_raiz_fora_do_grupo"] == 1
    assert [h["cnpj_basico"] for h in r["by_cnpj"][_cn(A_)]["holdings_externas"]] == [H_]                        # o cadastro dela continua na empresa controlada


def test_titular_de_asn_sem_outorga_entra_como_membro_com_o_cnpj_do_registro(base, log, date_str, monkeypatch):
    cnpj_t = T_ + "0007" + sg._cnpj_check_digits(T_ + "0007")                                                      # filial: o Registro.br pode trazer qualquer estabelecimento
    quadros = {A_: [s("2", "Dona Comum", "***111111**", "22")], T_: [s("2", "Dona Comum", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A LTDA"}, registro={T_: cnpj_t})
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, T_] and cnpj_t in g["cnpjs"]
    t = {m["cnpj_basico"]: m for m in g["membros"]}[T_]
    assert t["sem_outorga"] is True and t["papel"] == "titular_asn"
    assert r["by_cnpj"][cnpj_t]["grupo_id"] == g["grupo_id"] and r["by_cnpj"][cnpj_t]["papel"] == "titular_asn" and sg._matriz_cnpj(T_) not in r["by_cnpj"]


def test_gestao_05_de_um_lado_e_49_do_outro_liga(base, log, date_str, monkeypatch):
    # Acessanet: a mesma pessoa é administradora (05) numa empresa e sócia-administradora (49) na outra
    quadros = {A_: [s("2", "Pessoa Comum", "***111111**", "05"), s("2", "Dono A", "***222222**", "22")],
               B_: [s("2", "Pessoa Comum", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A LTDA", B_: "B LTDA"})
    (g,) = r["grupos"]
    rel = r["by_cnpj"][_cn(A_)]["relacionadas_parcial"]
    assert [(x["cnpj"], x["tipo_ligacao"], x["grau"]) for x in rel] == [(_cn(B_), "gestao", "forte")]
    assert rel[0]["evidencias"][0]["tipo"] == "administrador_em_comum" and rel[0]["qualificacoes"] == ["05", "49"] and rel[0]["pessoas_em_comum"] == 1
    assert g["graus"] == {"forte": 2, "provavel": 0} and g["tem_participacao"] is False


def test_gestao_no_quadro_de_sa_liga_e_a_sa_continua_sem_acionistas_no_quadro(base, log, date_str, monkeypatch):
    quadros = {A_: [s("2", "Diretor Comum", "***111111**", "10")], B_: [s("2", "Diretor Comum", "***111111**", "22")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A S.A.", B_: "B LTDA"}, natureza={A_: "2054", B_: "2062"})
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, B_] and r["by_cnpj"][_cn(A_)]["grupo_inferivel"] is False and "grupo_inferivel" not in r["by_cnpj"][_cn(B_)]


def test_quadro_de_empresa_baixada_nao_liga_por_gestao(base, log, date_str, monkeypatch):
    # Eletronet x Vero: um diretor da America Net (baixada, quadro congelado na incorporação pela Vero) foi presidir a Eletronet. As três só se ligavam
    # pelo quadro da baixada, que deixa de ligar por gestão
    C_ = "10000003"
    quadros = {A_: [s("2", "Executivo", "***111111**", "16")],                                    # Eletronet (ativa)
               B_: [s("2", "Executivo", "***111111**", "10"), s("2", "Outro Diretor", "***222222**", "10")],   # America Net (baixada)
               C_: [s("2", "Outro Diretor", "***222222**", "16")]}                                # Vero (ativa)
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", B_: "B", C_: "C"}, situacao={A_: "02", B_: "08", C_: "02"})
    assert r["grupos"] == []
    assert r["efeito_da_regra"]["gestao_de_empresa_extinta"] == {"raizes_extintas_com_quadro": 1, "arestas_nao_criadas": 2}
    r = _mundo(base, log, "2026-12-02", monkeypatch, quadros, outorgas={A_: "A", B_: "B", C_: "C"}, situacao={A_: "02", B_: "04", C_: "02"})
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [[A_, B_, C_]]                          # inapta não é extinta: continua ligando


def test_extinta_sem_atividade_nao_sustenta_grupo_de_uma_ativa(base, log, date_str, monkeypatch):
    X_ = "10000003"
    quadros = {A_: [s("2", "Socia", "***111111**", "49")], X_: [s("2", "Socia", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", X_: "X"}, situacao={A_: "02", X_: "08"})
    assert r["grupos"] == [] and r["by_cnpj"][_cn(X_)]["situacao_cadastral"] == "baixada" and r["by_cnpj"][_cn(X_)]["grupo_id"] is None
    assert r["efeito_da_regra"]["empresa_extinta_no_grupo"] | {"regra": None} == {"regra": None, "no_universo": 1, "com_atividade": 0, "em_grupo": 0,
                                                                                    "retiradas_sem_atividade": 1}
    # SICI declarado depois da baixa (2025-01): é sinal de atividade, e a extinta fica, marcada
    r = _mundo(base, log, "2026-12-02", monkeypatch, quadros, outorgas={A_: "A", X_: "X"}, situacao={A_: "02", X_: "08"},
               sici={X_: [["2024-12", 10], ["2025-03", 7]]})
    (g,) = r["grupos"]
    (mx,) = [m for m in g["membros"] if m["cnpj_basico"] == X_]
    assert mx["situacao_cadastral"] == "baixada" and mx["data_situacao"] == "2025-01-02" and mx["atividade_apos_baixa"] == ["sici_apos_baixa"]
    assert "situacao_cadastral" not in [m for m in g["membros"] if m["cnpj_basico"] == A_][0]
    # SICI só até o mês da baixa não conta
    r = _mundo(base, log, "2026-12-03", monkeypatch, quadros, outorgas={A_: "A", X_: "X"}, situacao={A_: "02", X_: "08"}, sici={X_: [["2025-01", 10]]})
    assert r["grupos"] == []


def test_extinta_com_asn_ou_com_duas_ativas_fica_no_grupo(base, log, date_str, monkeypatch):
    X_ = "10000003"
    quadros = {A_: [s("2", "Socia", "***111111**", "49")], X_: [s("2", "Socia", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", X_: "X"}, situacao={A_: "02", X_: "01"}, registro={X_: _cn(X_)})
    (g,) = r["grupos"]
    assert [(m["cnpj_basico"], m.get("situacao_cadastral"), m.get("atividade_apos_baixa")) for m in g["membros"]] == [(A_, None, None), (X_, "nula", ["asn"])]
    quadros[B_] = [s("2", "Socia", "***111111**", "49")]
    r = _mundo(base, log, "2026-12-02", monkeypatch, quadros, outorgas={A_: "A", B_: "B", X_: "X"}, situacao={A_: "02", B_: "02", X_: "08"})
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, B_, X_] and r["efeito_da_regra"]["empresa_extinta_no_grupo"]["em_grupo"] == 1


def test_vinculo_curado_une_sa_sem_acionistas_no_quadro(base, log, date_str, monkeypatch):
    quadros = {A_: [s("2", "Diretor A", "***111111**", "10")], B_: [s("2", "Diretor B", "***222222**", "16")]}
    curada = {"grupos_curados": [{"nome": "Axia", "data": "2026-12-06", "vinculos": [{"raizes": [A_, B_], "base": "compra de 100%", "fonte": "https://exemplo"}]}]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A S.A.", B_: "B S.A."}, natureza={A_: "2046", B_: "2054"}, curada=curada)
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, B_] and [x["tipo_ligacao"] for x in r["by_cnpj"][_cn(B_)]["relacionadas_parcial"]] == ["curada"]


def test_procurador_e_demais_representantes_nao_ligam(base, log, date_str, monkeypatch):
    quadros = {A_: [s("2", "Advogado Comum", "***111111**", "17"), s("2", "Dono A", "***222222**", "22")],
               B_: [s("2", "Advogado Comum", "***111111**", "22")],
               "10000003": [s("2", "Inventariante Comum", "***333333**", "12")], "10000004": [s("2", "Inventariante Comum", "***333333**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", B_: "B", "10000003": "C", "10000004": "D"})
    assert r["grupos"] == []


def test_guarda_de_grau_pessoa_em_muitas_empresas_nao_liga_mas_a_participacao_direta_continua(base, log, date_str, monkeypatch):
    r1, r2, r3, r4, r5 = raizes = [f"1000000{i}" for i in range(1, 6)]
    quadros = {r1: [s("2", "Fundo", "***111111**", "22")], r2: [s("2", "Fundo", "***111111**", "22")], r3: [s("2", "Fundo", "***111111**", "22")],
               r4: [s("2", "Admin Fundo", "***222222**", "10")], r5: [s("2", "Admin Fundo", "***222222**", "49"), s("1", "R1", r1, "22")]}
    outorgas = {x: x for x in raizes}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas=outorgas, config={"societario": {"grau_max_profundidade_1": 2}})
    # r1, r2 e r3 têm o mesmo sócio (3 > 2): não ligam por sócio em comum; r5 é controlada por r1 (participação direta continua); r4 e r5 ligam por gestão
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [[r1, r4, r5]]
    assert r["efeito_da_regra"]["guarda_de_grau"]["chaves_cortadas"] == {"socio_em_comum": 1, "gestao": 0, "titular": 0}
    r = _mundo(base, log, "2026-12-02", monkeypatch, quadros, outorgas=outorgas)                                     # padrão (25): o sócio em comum liga as três
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [raizes] and r["efeito_da_regra"]["guarda_de_grau"]["chaves_cortadas"]["socio_em_comum"] == 0


def test_guarda_de_grau_vale_tambem_para_a_gestao(base, log, date_str, monkeypatch):
    r1, r2, r3 = raizes = [f"1000000{i}" for i in range(1, 4)]
    quadros = {r1: [s("2", "Pessoa Comum", "***111111**", "10")], r2: [s("2", "Pessoa Comum", "***111111**", "10")], r3: [s("2", "Pessoa Comum", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={x: x for x in raizes}, config={"societario": {"grau_max_profundidade_1": 2}})
    assert r["grupos"] == [] and r["efeito_da_regra"]["guarda_de_grau"]["chaves_cortadas"]["gestao"] == 1


def _mei(raiz_mei, razao_mei, nome_socio, doc_socio):
    return dict(quadros={A_: [s("2", nome_socio, doc_socio, "49")]}, outorgas={A_: "A LTDA", raiz_mei: razao_mei}, natureza={raiz_mei: "2135", A_: "2062"})


def test_mei_pelo_cpf_na_razao_social_liga_com_grau_forte(base, log, date_str, monkeypatch):
    m = "40000001"
    r = _mundo(base, log, date_str, monkeypatch, **_mei(m, "ANA RITA SILVA 12345678909", "Ana Rita Silva", "***456789**"))
    (g,) = r["grupos"]
    rel = r["by_cnpj"][_cn(m)]["relacionadas_parcial"]
    assert [(x["cnpj"], x["tipo_ligacao"], x["grau"]) for x in rel] == [(_cn(A_), "titular", "forte")] and rel[0]["evidencias"][0]["tipo"] == "titular_mei_cpf"
    assert rel[0]["evidencias"][0]["fonte"] == "anatel_scm" and g["graus"]["forte"] == 2
    saida = str(r)
    assert "ANA RITA" not in saida.upper() and "12345678909" not in saida and "456789" not in saida              # nem nome nem CPF na saída


def test_mei_com_razao_abreviada_e_cpf_liga_e_cpf_com_outros_digitos_ou_outra_pessoa_nao(base, log, date_str, monkeypatch):
    m = "40000001"
    r = _mundo(base, log, date_str, monkeypatch, **_mei(m, "A R SILVA 12345678909", "Ana Rita Silva", "***456789**"))      # Fibercom: a razão social abrevia o nome
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [[A_, m]]
    r = _mundo(base, log, "2026-12-02", monkeypatch, **_mei(m, "ANA RITA SILVA 12345678909", "Ana Rita Silva", "***000000**"))
    assert r["grupos"] == []
    r = _mundo(base, log, "2026-12-03", monkeypatch, **_mei(m, "ANA RITA SILVA 12345678909", "Carla Souza Lima", "***456789**"))      # mesmos dígitos, outra pessoa
    assert r["grupos"] == []


def test_mei_sem_cpf_na_razao_so_por_nome_e_provavel(base, log, date_str, monkeypatch):
    m = "40000001"
    r = _mundo(base, log, date_str, monkeypatch, **_mei(m, "JOSE CARLOS PEREIRA", "Jose Carlos Pereira", "***456789**"))
    (g,) = r["grupos"]
    rel = r["by_cnpj"][_cn(m)]["relacionadas_parcial"]
    assert [(x["tipo_ligacao"], x["grau"]) for x in rel] == [("titular", "provavel")] and rel[0]["evidencias"][0]["tipo"] == "titular_mei_nome"
    assert g["graus"] == {"forte": 1, "provavel": 1} and {x["cnpj_basico"]: x["grau"] for x in g["membros"]} == {A_: "forte", m: "provavel"}


def test_so_empresario_individual_pela_natureza_conta_como_mei(base, log, date_str, monkeypatch):
    m = "40000001"
    kw = _mei(m, "ANA RITA SILVA 12345678909", "Ana Rita Silva", "***456789**")
    kw["natureza"] = {m: "2062", A_: "2062"}
    assert _mundo(base, log, date_str, monkeypatch, **kw)["grupos"] == []


def _prod(a, b, grau, tipo="contato", tipo_ev="email_comum"):
    from core.vinculos import aresta

    return aresta(a, b, tipo, grau, [{"tipo": tipo_ev, "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2}])


def test_produtor_externo_provavel_entra_no_grupo_rotulado_e_indicio_fica_fora(base, log, date_str, monkeypatch):
    c3 = "10000003"
    quadros = {A_: [s("2", "Dona A", "***111111**", "22")], B_: [s("2", "Dono B", "***222222**", "22")], c3: [s("2", "Dono C", "***333333**", "22")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", B_: "B", c3: "C"}, produtores={"contato": [_prod(A_, B_, "provavel"), _prod(A_, c3, "indicio")]})
    (g,) = r["grupos"]
    assert g["cnpj_basicos"] == [A_, B_] and g["graus"] == {"forte": 1, "provavel": 1} and r["indicios"] == 1
    assert {m["cnpj_basico"]: (m["grau"], m["tipos"]) for m in g["membros"]} == {A_: ("forte", []), B_: ("provavel", ["contato"])}
    rel = r["by_cnpj"][_cn(A_)]["relacionadas_parcial"]
    assert [(x["cnpj"], x["tipo_ligacao"], x["grau"]) for x in rel] == [(_cn(B_), "contato", "provavel")] and rel[0]["evidencias"][0]["tipo"] == "email_comum"
    assert r["by_cnpj"][_cn(B_)]["grau_no_grupo"] == "provavel" and r["by_cnpj"][_cn(c3)]["grupo_id"] is None
    assert r["produtores"]["contato"]["arestas"] == 2 and r["regra_agrupamento"]["parametros"]["limite_fusao_provavel"] == 5


def test_aresta_de_produtor_com_empresa_fora_do_universo_nao_entra_no_grupo(base, log, date_str, monkeypatch):
    """Os produtores enxergam todo o recorte da Receita (CNAE 61); empresa sem outorga, sem ASN e sem quadro lido não vira membro."""
    fora = "77777777"
    quadros = {A_: [s("2", "Dona A", "***111111**", "22")], B_: [s("2", "Dono B", "***222222**", "22")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", B_: "B"},
               produtores={"contato": [_prod(A_, fora, "forte"), _prod(B_, fora, "provavel")]})
    assert r["grupos"] == [] and r["efeito_da_regra"]["arestas_de_produtor_fora_do_universo"] == 2


def test_guarda_de_fusao_bloqueia_aresta_provavel_entre_dois_grupos_grandes(base, log, date_str, monkeypatch):
    c = lambda i: f"1000000{i}"
    quadros = {c(1): [s("2", "P1", "***111111**", "22")], c(2): [s("2", "P1", "***111111**", "22")], c(3): [s("2", "P2", "***222222**", "22")], c(4): [s("2", "P2", "***222222**", "22")]}
    outorgas = {c(i): str(i) for i in range(1, 5)}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas=outorgas, config={"grupo": {"limite_fusao_provavel": 2}}, produtores={"contato": [_prod(c(2), c(3), "provavel")]})
    assert [g["cnpj_basicos"] for g in r["grupos"]] == [[c(1), c(2)], [c(3), c(4)]]
    assert r["fusoes_bloqueadas"] == [{"a": c(2), "b": c(3), "tipo": "contato", "grau": "provavel"}] and r["efeito_da_regra"]["fusoes_bloqueadas"] == 1
    r = _mundo(base, log, "2026-12-02", monkeypatch, quadros, outorgas=outorgas, produtores={"contato": [_prod(c(2), c(3), "provavel")]})   # limite 5: funde
    assert len(r["grupos"]) == 1 and r["grupos"][0]["tamanho"] == 4 and r["fusoes_bloqueadas"] == []


def test_fusao_registra_o_id_antigo_na_equivalencia_e_o_grupo_fundido_no_efeito(base, log, date_str, monkeypatch):
    c = lambda i: f"1000000{i}"
    quadros = {c(2): [s("2", "P1", "***111111**", "22")], c(3): [s("2", "P1", "***111111**", "22"), s("2", "Pessoa Comum", "***333333**", "10")],
               c(4): [s("2", "P2", "***222222**", "22"), s("2", "Pessoa Comum", "***333333**", "49")], c(5): [s("2", "P2", "***222222**", "22")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={c(i): str(i) for i in range(2, 6)})
    (g,) = r["grupos"]
    assert g["grupo_id"] == f"grp_{c(2)}" and r["equivalencia_grupo_id"][f"grp_{c(4)}"] == g["grupo_id"]
    ef = r["efeito_da_regra"]["regra_anterior_participacao_so_outorgas"]
    assert ef["grupos"] == 2 and ef["grupos_fundidos"] == 1 and ef["grupos_novos"] == 0 and ef["cnpjs_basicos_que_entraram_em_grupo"] == 0     # a gestão fundiu os dois grupos de participação


def test_regra_publicada_descreve_participacao_e_gestao():
    regra = sg.regra_publicada()
    cl = regra["classes"]
    assert cl["administracao"]["liga"] is False and cl["administracao"]["liga_por"] == ["gestao"]
    assert cl["socio_administrador"]["liga_por"] == ["participacao"] and cl["representacao"]["liga_por"] == [] and cl["representacao"]["gestao_do_outro_lado"] is False
    assert set(regra["modos"]) == {"participacao", "gestao"}


def test_razao_social_da_receita_vai_na_empresa_e_empresario_individual_fica_sem(base, log, date_str, monkeypatch):
    """Quem não tem nome em outorga nem no SICI (holding, titular de ASN) aparecia com o CNPJ no lugar do nome: o grupo leva a razão social da
    Receita. Empresário individual (213-5) não leva, mesmo que o arquivo a traga: a razão social é o nome da pessoa."""
    write_gz(base / "normalized" / date_str / "summary" / "receita_cnpj.json.gz", {"empresa": {
        BASICOS["A"]: {"nat": "2062", "razao": "FIBRA EXEMPLO LTDA"}, BASICOS["B"]: {"nat": "2135", "razao": "FULANA DE TAL"}}})
    quadros = {"A": [s("2", "Dona", "***000001**", "49")], "B": [s("2", "Dona", "***000001**", "49")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert r["by_cnpj"][cn["A"]]["razao_social"] == "FIBRA EXEMPLO LTDA"
    assert "razao_social" not in r["by_cnpj"][cn["B"]]
    assert "razao_social" not in r["by_cnpj"][cn["C"]]


def test_filial_titular_de_asn_entra_no_grupo_com_a_matriz_da_outorga(base, log, date_str, monkeypatch):
    # Eletronet: a outorga está na matriz (0001) e o ASN na filial (0003); as duas são a mesma raiz e aparecem no grupo
    filial = A_ + "0003" + sg._cnpj_check_digits(A_ + "0003")
    quadros = {A_: [s("2", "Socia", "***111111**", "49")], B_: [s("2", "Socia", "***111111**", "49")]}
    r = _mundo(base, log, date_str, monkeypatch, quadros, outorgas={A_: "A", B_: "B"}, registro={A_: filial})
    (g,) = r["grupos"]
    assert set(g["cnpjs"]) == {_cn(A_), filial, _cn(B_)} and r["by_cnpj"][filial]["grupo_id"] == g["grupo_id"]
