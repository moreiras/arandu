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


def test_administrador_diretor_e_presidente_sem_participacao_nao_ligam(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Dona A", "***000001**", "22")],
               "B": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Dono B", "***000002**", "22")],
               "C": [s("2", "Presidente Comum", "***222222**", "16"), s("2", "Dono C", "***000003**", "22")],
               "D": [s("2", "Presidente Comum", "***222222**", "16"), s("2", "Dono D", "***000004**", "22")],
               "E": [s("2", "Admin Comum", "***333333**", "05"), s("2", "Dono E", "***000005**", "49")],
               "F": [s("2", "Admin Comum", "***333333**", "05"), s("2", "Dono F", "***000006**", "49")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert r["grupos"] == [] and r["total_cnpjs_em_grupo"] == 0
    assert all(not e["mesmo_grupo"] and not e["relacionadas_parcial"] for e in r["by_cnpj"].values())
    assert r["efeito_da_regra"]["pares_ligados_so_por_cargo_sem_participacao"] == 3
    assert r["efeito_da_regra"]["grupos_pela_regra_anterior"] == 3 and r["efeito_da_regra"]["grupos"] == 0


def test_socio_com_participacao_liga_e_a_aresta_guarda_a_classe_sem_nome(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Maria Comum", "***111111**", "22"), s("2", "Diretor Comum", "***222222**", "10")],
               "B": [s("2", "Maria Comum", "***111111**", "49"), s("2", "Diretor Comum", "***222222**", "10"), s("2", "Outro", "***999999**", "22")]}
    cn, r = _roda(base, log, date_str, monkeypatch, quadros)
    rel = r["by_cnpj"][cn["A"]]["relacionadas_parcial"]
    assert [x["cnpj"] for x in rel] == [cn["B"]] and rel[0]["socios_em_comum"] == 1                       # só Maria conta; o diretor em comum não
    assert rel[0]["classes_qualificacao"] == ["socio", "socio_administrador"] and rel[0]["qualificacoes_em_comum"] == ["22", "49"]
    assert rel[0]["nomes_em_comum"] == []
    assert "Maria" not in str(r["by_cnpj"]) and "Diretor Comum" not in str(r["by_cnpj"])                    # nome de pessoa física não é gravado


def test_participacao_so_de_um_lado_nao_liga(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Pessoa X", "***111111**", "22")], "B": [s("2", "Pessoa X", "***111111**", "10")]}
    _, r = _roda(base, log, date_str, monkeypatch, quadros)
    assert r["grupos"] == []                                                                               # dono em A e diretor em B: gestão em B não é quadro comum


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


def test_sa_ligada_so_por_diretores_nao_liga_e_sai_nao_inferivel(base, log, date_str, monkeypatch):
    quadros = {"A": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Conselheiro Comum", "***222222**", "08")],
               "B": [s("2", "Diretor Comum", "***111111**", "10"), s("2", "Conselheiro Comum", "***222222**", "08")],
               "C": [s("2", "Pessoa Y", "***333333**", "22")], "D": [s("2", "Pessoa Y", "***333333**", "22")]}        # mesmo sócio com participação, mas C e D são S.A.
    cn, r = _roda_com_natureza(base, log, date_str, monkeypatch, quadros, {"A": "2054", "B": "2046", "C": "2054", "D": "2054", "E": "2062", "F": "2062"})
    assert r["grupos"] == [] and r["total_cnpjs_em_grupo"] == 0
    for k in "ABCD":
        e = r["by_cnpj"][cn[k]]
        assert e["grupo_inferivel"] is False and e["motivo"] == "sa_quadro_sem_acionistas" and e["grupo_id"] is None and not e["mesmo_grupo"] and not e["relacionadas_parcial"]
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
