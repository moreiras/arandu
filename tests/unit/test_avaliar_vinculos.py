# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T0 — scripts/avaliar_vinculos.py: métricas de cobertura, referência, integridade, estabilidade e amostra, num mini-dataset (formato antigo e novo)."""
import csv
import json

import pytest
import yaml

from core import marcas, vinculos
from core.common import normalized_path, write_json_gz
from scripts import avaliar_vinculos as av

A, B, C, D, E, H, I = "11111111", "22222222", "33333333", "44444444", "55555555", "88888888", "99999999"
DATA = "2026-11-29"
ANT = "2026-11-22"


@pytest.fixture(autouse=True)
def _curada_vazia(monkeypatch):
    monkeypatch.setattr(marcas, "carregar_curada", lambda *a, **k: {"marcas": {}, "redes_de_terceiro": []})


def _cnpj(r, ordem="0001"):
    return f"{r}{ordem}01"


def _sici(base, date, itens):
    write_json_gz(normalized_path(base, date, "summary", "sici_acessos.json.gz"),
                  {"cnpjs": {_cnpj(r): {"acessos": ac, "empresa": nome} for r, (ac, nome) in itens.items()}})


def _registro(base, date, asns):
    write_json_gz(normalized_path(base, date, "summary", "registro_br.json.gz"),
                  {"asns": [{"asn": asn, "cnpj": _cnpj(r), "name": f"REDE {r}"} for asn, r in asns]})


SICI = {A: (6000, "ALFA TELECOM LTDA"), B: (300, "BETA NET LTDA"), C: (5200, "GAMA FIBRA LTDA"), D: (10, "DELTA LTDA"), E: (2000, "EPSILON LTDA"),
        H: (100, "HOTEL LTDA"), I: (900, "IOTA LTDA")}
REGISTRO = [(100, B), (200, E), (300, H)]


def _item(outro, tipo="societaria", grau=None, **extra):
    d = {"cnpj": _cnpj(outro), "tipo_relacao": "quadro_identico", **extra}
    if grau:
        d.update(grau=grau, tipo_ligacao=tipo, evidencias=[{"tipo": "socio_em_comum", "fonte": "receita_socios", "data": "2026-11-16"}])
    return d


def _grupos_antigo(base, date):
    write_json_gz(normalized_path(base, date, "summary", "grupos_societarios.json.gz"), {
        "grupos": [{"grupo_id": f"grp_{A}", "cnpj_basicos": [A, B], "tamanho": 2}],
        "by_cnpj": {_cnpj(A): {"mesmo_grupo": [_item(B)], "relacionadas_parcial": []},
                    _cnpj(B): {"mesmo_grupo": [_item(A)], "relacionadas_parcial": []}}})


def _grupos_novo(base, date, bloqueadas=()):
    def m(r, grau, **x):
        return {"cnpj_basico": r, "grau": grau, "tipos": ["societaria"], "sem_outorga": False, **x}
    write_json_gz(normalized_path(base, date, "summary", "grupos_societarios.json.gz"), {
        "grupos": [{"grupo_id": f"grp_{A}", "cnpj_basicos": [A, B, C], "membros": [m(A, "forte"), m(B, "forte"), m(C, "provavel")]},
                   {"grupo_id": f"grp_{H}", "cnpj_basicos": [H, I], "membros": [m(H, "forte"), m(I, "provavel")]}],
        "by_cnpj": {_cnpj(A): {"mesmo_grupo": [_item(B, grau="forte")], "relacionadas_parcial": [_item(C, "contato", "provavel")]},
                    _cnpj(H): {"mesmo_grupo": [], "relacionadas_parcial": [_item(I, "contato", "provavel")]}},
        "fusoes_bloqueadas": [{"a": D, "b": E}] if bloqueadas else [], "indicios": {"total": 7}})


def _produtor(base, date, arestas, nome="contato"):
    vinculos.gravar_produtor(base, date, nome, arestas, fontes={"anatel_scm": date})


def _ev(tipo="email_comum", fonte="anatel_scm"):
    return [{"tipo": tipo, "fonte": fonte, "data": "2026-11-29"}]


@pytest.fixture
def base_antiga(tmp_path):
    _sici(tmp_path, DATA, SICI)
    _registro(tmp_path, DATA, REGISTRO)
    _grupos_antigo(tmp_path, DATA)
    return tmp_path


@pytest.fixture
def base_nova(tmp_path):
    _sici(tmp_path, DATA, SICI)
    _registro(tmp_path, DATA, REGISTRO)
    _grupos_novo(tmp_path, DATA, bloqueadas=True)
    _produtor(tmp_path, DATA, [vinculos.aresta(A, C, "contato", "provavel", _ev()), vinculos.aresta(D, E, "dominio", "forte", _ev("dominio_comum", "rdap_contatos"))])
    return tmp_path


def _ref(tmp_path, itens):
    p = tmp_path / "ref.yaml"
    p.write_text(yaml.safe_dump({"itens": [{"fonte": "x", "revisor": "pendente", **i} for i in itens]}), encoding="utf-8")
    return p


def test_cobertura_formato_antigo_membros_contam_como_fortes(base_antiga):
    rel, _ = av.avaliar(base_antiga, DATA, referencia_arq=None)
    c = rel["cobertura"]
    assert rel["formato_grupos"] == "antigo"
    assert c["raizes_com_acessos"] == 7 and c["acessos"] == sum(a for a, _ in SICI.values())
    t = c["faixas"]["todas"]
    assert t["atual"]["raizes"] == 3 and t["atual"]["acessos"] == 300 + 2000 + 100          # B, E e H têm ASN no Registro.br
    assert t["grupo_forte"] == {"raizes": 1, "acessos": 6000}                                # A herda o ASN de B
    assert t["grupo_provavel"]["raizes"] == 0
    assert t["sem_asn"] == {"raizes": 3, "acessos": 5200 + 10 + 900}                         # C, D, I
    assert c["faixas"]["ge_1000"]["raizes"] == 3 and c["faixas"]["ge_5000"]["raizes"] == 2   # A, C, E | A, C
    assert c["faixas"]["ge_5000"]["sem_asn"]["acessos"] == 5200
    assert c["cnpjs_ge_5000_sem_asn"] == {"vinculo_atual": 2, "apos_grupo_forte": 1, "apos_grupo": 1}


def test_cobertura_formato_novo_separa_forte_e_provavel(base_nova):
    rel, _ = av.avaliar(base_nova, DATA, referencia_arq=None)
    c = rel["cobertura"]
    assert rel["formato_grupos"] == "contrato"
    t = c["faixas"]["todas"]
    assert t["grupo_forte"] == {"raizes": 1, "acessos": 6000}
    assert t["grupo_provavel"] == {"raizes": 2, "acessos": 5200 + 900}                       # C (ASN de B) e I (ASN de H)
    assert t["sem_asn"] == {"raizes": 1, "acessos": 10}
    assert c["cnpjs_ge_5000_sem_asn"] == {"vinculo_atual": 2, "apos_grupo_forte": 1, "apos_grupo": 0}


def test_vinculo_atual_conta_marca_e_rede_de_terceiro(base_antiga, monkeypatch):
    monkeypatch.setattr(marcas, "carregar_curada", lambda *a, **k: {
        "marcas": {"X": {"raizes": [D, E]}}, "redes_de_terceiro": [{"raizes": [C], "raizes_rede": [B]}]})
    c = av.avaliar(base_antiga, DATA, referencia_arq=None)[0]["cobertura"]["faixas"]["todas"]
    assert c["sem_asn"]["raizes"] == 1 and c["atual"]["raizes"] == 5   # A vai pelo grupo, só I fica sem, D pela marca, C pela rede


def test_referencia_revocacao_e_falso_positivo(base_nova, tmp_path):
    ref = _ref(tmp_path, [
        {"grupo": "alfa", "grupo_raiz": A, "asn_raiz": B, "asn": 100, "rotulo": "vinculado"},                    # forte
        {"grupo": "gama", "grupo_cnpj": _cnpj(C), "asn_cnpj": _cnpj(B), "asn": 100, "rotulo": "vinculado"},     # provável (C é provável)
        {"grupo": "delta", "grupo_raiz": D, "asn_raiz": E, "asn": 200, "rotulo": "vinculado"},                  # fora do grupo
        {"grupo": "curado", "grupo_raiz": A, "asn_raiz": C, "rotulo": "vinculado", "fonte": av.FONTE_CURADA},
        {"grupo": "rel", "grupo_raiz": H, "asn_raiz": I, "asn": 300, "rotulo": "provavel_relatorio"},
        {"grupo": "neg", "grupo_raiz": A, "asn_raiz": B, "asn": 100, "rotulo": "nao_vinculado"},                 # falso positivo forte
        {"grupo": "neg2", "grupo_raiz": A, "asn_raiz": C, "asn": 100, "rotulo": "nao_vinculado"},               # só provável: não reprova
        {"grupo": "inc", "grupo_raiz": D, "asn_raiz": A, "rotulo": "incerto"}])
    r = av.avaliar(base_nova, DATA, referencia_arq=ref)[0]["referencia"]
    assert r["por_rotulo"] == {"vinculado": 4, "provavel_relatorio": 1, "incerto": 1, "nao_vinculado": 2}
    assert r["vinculado"]["recuperados"] == 3 and r["vinculado"]["recuperados_forte"] == 1
    assert r["vinculado_externo"]["total"] == 3 and r["vinculado_externo"]["revocacao"] == round(2 / 3, 4)
    assert r["vinculado_externo"]["perdidos"] == [{"grupo": "delta", "asn": 200}]
    assert r["controle_curado"]["total"] == 1 and r["controle_curado"]["revocacao"] == 1.0
    assert r["provavel_relatorio"]["revocacao"] == 1.0 and r["provavel_relatorio"]["revocacao_forte"] == 0.0
    assert r["nao_vinculado"]["falsos_positivos_fortes"] == [{"grupo": "neg", "asn": 100}]
    assert r["nao_vinculado"]["no_mesmo_grupo_provavel"] == [{"grupo": "neg2", "asn": 100}]


def test_referencia_malformada_falha_alto(tmp_path):
    with pytest.raises(ValueError, match="inválido"):
        av.carregar_referencia(_ref(tmp_path, [{"grupo": "x", "grupo_raiz": "123", "asn_raiz": B, "rotulo": "vinculado"}]))
    with pytest.raises(ValueError, match="inválido"):
        av.carregar_referencia(_ref(tmp_path, [{"grupo": "x", "grupo_raiz": A, "asn_raiz": B, "rotulo": "talvez"}]))


def test_referencia_real_carrega_e_tem_controle_curado():
    itens = av.carregar_referencia(av.REFERENCIA)
    assert {i["rotulo"] for i in itens} <= set(av.ROTULOS)
    assert all(i["revisor"] == "pendente" for i in itens)
    curados = [i for i in itens if i["fonte"] == av.FONTE_CURADA]
    cur = yaml.safe_load(marcas.CAMINHO_CURADA.read_text(encoding="utf-8"))
    assert {tuple(i["grupo_raiz"] + "/" + i["asn_raiz"] for _ in [0]) for i in curados} == {
        (v["raizes"][0] + "/" + v["raizes"][1],) for g in cur["grupos_curados"] for v in g["vinculos"]}
    assert sum(1 for i in itens if i["rotulo"] == "nao_vinculado") >= 5


def test_integridade(base_nova):
    i = av.avaliar(base_nova, DATA, referencia_arq=None)[0]["integridade"]
    assert i["grupos"] == 2 and i["raizes_em_grupo"] == 5
    assert i["maior_grupo"] == {"grupo_id": f"grp_{A}", "tamanho": 3, "forte": 2, "provavel": 1}
    assert i["distribuicao_tamanhos"]["2"] == 1 and i["distribuicao_tamanhos"]["3"] == 1
    assert i["grupos_com_membros_provaveis"] == 2
    por = {g["grupo_id"]: g for g in i["por_grupo_com_provavel"]}
    assert por[f"grp_{A}"]["parcela_acessos_provavel"] == round(5200 / 11500, 4) and por[f"grp_{A}"]["parcela_asns_provavel"] == 0.0
    assert por[f"grp_{H}"]["parcela_acessos_provavel"] == 0.9 and por[f"grp_{H}"]["parcela_asns_provavel"] == 0.0
    assert [g["grupo_id"] for g in i["grupos_acima_de_50_pct_provavel"]] == [f"grp_{H}"]
    assert i["fusoes_bloqueadas"] == {"total": 1, "pares": [[D, E]]} and i["indicios"] == 7


def test_estabilidade_jaccard_das_arestas_fortes(base_nova):
    _sici(base_nova, ANT, SICI)
    _grupos_antigo(base_nova, ANT)                               # só A-B forte
    rel, _ = av.avaliar(base_nova, DATA, referencia_arq=None, anterior=ANT)
    e = rel["estabilidade"]
    # data nova: A-B (documento) e D-E (produtor); a provável A-C e H-I não entram
    assert (e["arestas_fortes_anterior"], e["arestas_fortes"], e["comuns"], e["entraram"], e["sairam"]) == (1, 2, 1, 1, 0)
    assert e["jaccard"] == 0.5
    assert av.avaliar(base_nova, DATA, referencia_arq=None)[0].get("estabilidade") is None


def test_produtores_por_tipo_e_grau(base_nova):
    _produtor(base_nova, DATA, [vinculos.aresta(A, H, "site", "indicio", _ev("site_publica_cnpj", "x"))], nome="dominio_site")
    p = av.avaliar(base_nova, DATA, referencia_arq=None)[0]["produtores"]
    assert p["contato"] == {"arestas": 2, "por_tipo_e_grau": {"contato": {"provavel": 1}, "dominio": {"forte": 1}}}
    assert p["dominio_site"] == {"arestas": 1, "por_tipo_e_grau": {"site": {"indicio": 1}}}


def test_amostra_deterministica_por_estrato_e_sem_dado_pessoal(base_nova):
    extra = [vinculos.aresta(x, y, "contato", "provavel", _ev()) for x, y in ((A, D), (A, E), (B, D), (B, E))]
    _produtor(base_nova, DATA, extra, nome="outro")
    # A é empresário individual (natureza 2135) e o SICI traz o nome civil; E tem o nome em texto
    write_json_gz(normalized_path(base_nova, DATA, "summary", "receita_cnpj.json.gz"), {"empresa": {A: {"nat": "2135"}, B: {"nat": "2062"}}, "simples": {}})
    _sici(base_nova, DATA, {**SICI, A: (6000, "JOAO DA SILVA 12345678901"), E: (2000, "Empresário (Individual) MARIA SOUZA")})
    r1, l1 = av.avaliar(base_nova, DATA, referencia_arq=None, amostra=2, semente=7)
    _, l2 = av.avaliar(base_nova, DATA, referencia_arq=None, amostra=2, semente=7)
    assert l1 == l2
    por = {}
    for x in l1:
        por.setdefault((x["estrato_tipo"], x["grau"]), []).append(x)
    assert len(por[("contato", "provavel")]) == 2 and len(por[("dominio", "forte")]) == 1
    assert ("societaria", "forte") in por or ("quadro_identico", "forte") in por                # arestas do documento também entram
    p = base_nova / "s.csv"
    av.gravar_csv(p, l1)
    texto = p.read_text(encoding="utf-8")
    assert "JOAO" not in texto and "12345678901" not in texto and "MARIA" not in texto and "@" not in texto
    assert av.EI_ROTULO in texto
    linhas = list(csv.DictReader(p.open(encoding="utf-8")))
    assert set(linhas[0]) == set(av.COLUNAS_CSV)
    assert all(set(e.split(":")[0] for e in x["evidencias"].split("; ")) <= {"email_comum", "dominio_comum", "socio_em_comum"} for x in linhas)
    assert r1["integridade"]["grupos"] == 2


def test_sem_receita_cnpj_nenhum_nome_sai(base_nova):
    _, linhas = av.avaliar(base_nova, DATA, referencia_arq=None, amostra=1, semente=1)
    assert linhas and all("omitido" in x["empresa_a"] and "omitido" in x["empresa_b"] for x in linhas)
    assert not any("LTDA" in x["empresa_a"] + x["empresa_b"] for x in linhas)


def test_precisao_anotada_e_reprovacao(tmp_path):
    p = tmp_path / "rev.csv"
    p.write_text("grau,revisao\nforte,correto\nforte,correto\nforte,incorreto\nprovavel,correto\nprovavel,\nprovavel,incerto\n", encoding="utf-8")
    y = tmp_path / "rev.yaml"
    y.write_text(yaml.safe_dump([{"grau": "provavel", "revisao": "incorreto"}]), encoding="utf-8")
    pa = av.precisao_anotada([p, y])
    assert pa["forte"] == {"revisados": 3, "corretos": 2, "precisao": round(2 / 3, 4)}
    assert pa["provavel"] == {"revisados": 2, "corretos": 1, "precisao": 0.5}
    assert len(av.reprovacoes({"precisao_anotada": pa})) == 2
    assert av.reprovacoes({"precisao_anotada": {"forte": {"revisados": 20, "corretos": 20, "precisao": 1.0}}}) == []


def test_cli_grava_saida_padrao_e_codigo_de_saida(base_nova, tmp_path, capsys):
    ref = _ref(tmp_path, [{"grupo": "neg", "grupo_raiz": A, "asn_raiz": B, "asn": 100, "rotulo": "nao_vinculado"}])
    args = ["--date", DATA, "--base", str(base_nova), "--referencia", str(ref), "--amostra", "1", "--semente", "3"]
    assert av.main(args) == 0                                           # sem --falhar-abaixo só informa
    saida = base_nova / "ops" / "vinculos" / f"{DATA}.json"
    rel = json.loads(saida.read_text(encoding="utf-8"))
    assert rel["referencia"]["nao_vinculado"]["falsos_positivos_fortes"] and (base_nova / "ops" / "vinculos" / f"{DATA}.amostra.csv").exists()
    assert av.main(args + ["--falhar-abaixo"]) == 1
    assert "falso(s) positivo(s)" in capsys.readouterr().err
    ok = _ref(tmp_path, [{"grupo": "alfa", "grupo_raiz": A, "asn_raiz": B, "asn": 100, "rotulo": "vinculado"}])
    assert av.main(["--date", DATA, "--base", str(base_nova), "--referencia", str(ok), "--falhar-abaixo", "--saida", str(tmp_path / "o.json")]) == 0


def test_grupos_publicados_quando_sem_normalizado(tmp_path):
    _sici(tmp_path, DATA, SICI)
    _registro(tmp_path, DATA, REGISTRO)
    write_json_gz(tmp_path / "published" / DATA / "grupos_societarios.json.gz", {"grupos": [{"grupo_id": f"grp_{A}", "cnpj_basicos": [A, B]}], "by_cnpj": {}})
    rel, _ = av.avaliar(tmp_path, DATA, referencia_arq=None)
    assert rel["integridade"]["grupos"] == 1 and rel["cobertura"]["faixas"]["todas"]["grupo_forte"]["raizes"] == 1
