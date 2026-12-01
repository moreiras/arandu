# SPDX-License-Identifier: AGPL-3.0-or-later
"""T1 — cadastro de telecom da Receita Federal (WebDAV do Nextcloud + ZIPs em fluxo)."""
import pytest
import respx

from core import receita_cnpj as rc_core
from core.count_min import CountMin
from sources.receita_cnpj import collect as rc
from sources.receita_socios import collect as rs
from tests.sources.conftest import make_zip, read_gz, write_gz
from tests.sources.test_t1_receita_socios import multistatus

PASTA = f"{rs.WEBDAV_ROOT}2026-10/"


@pytest.fixture(autouse=True)
def sem_pausa(monkeypatch):
    monkeypatch.setattr(rc, "PAUSA_S", 0)
    monkeypatch.setattr(rc, "_novo_sketch", lambda: CountMin(16, 3))                      # o sketch de produção (768 MiB) não cabe em teste


@pytest.fixture()
def universo(base, date_str):
    """O CNPJ 11111111 está nas outorgas (SCM): entra com todos os estabelecimentos, mesmo os de outro CNAE."""
    write_gz(base / "normalized" / date_str / "summary" / "anatel_scm.json.gz", {"by_cnpj": {"11111111000191": []}})


def rodar(date_str, base, log, **kw):
    """Roda a coleta e devolve o cadastro com o arquivo de contato junto (`contatos`, `contatos_frequencia`, `contagem`)."""
    resumo = rc.run(date_str, base, log, **kw)
    s = base / "normalized" / date_str / "summary"
    doc, cont = read_gz(s / "receita_cnpj.json.gz"), read_gz(s / rc.ARQ_CONTATOS)
    assert resumo["dump_reference"] == doc["dump_reference"] == cont["dump_reference"] and resumo["esquema"] == doc["esquema"] == cont["esquema"] == rc.ESQUEMA
    for chave in ("contatos", "contatos_frequencia", "contagem"):
        assert chave not in doc
        doc[chave] = cont[chave]
    return doc


def zip_de(fx, nome_zip, arquivo):
    return make_zip(nome_zip, fx("receita_cnpj", arquivo).read_bytes())


def montar(respx_mock, fx, partes=1):
    respx_mock.route(method="PROPFIND", url=rs.WEBDAV_ROOT).respond(207, text=multistatus(rs.WEBDAV_ROOT, [("2026-09", True), ("2026-10", True)]))
    arquivos = [f"Estabelecimentos{i}.zip" for i in range(partes)] + ["Empresas0.zip", "Simples.zip", "Municipios.zip", "Naturezas.zip", "Cnaes.zip", "Socios0.zip"]
    respx_mock.route(method="PROPFIND", url=PASTA).respond(207, text=multistatus(PASTA, [(a, False) for a in arquivos]))
    corpo = {"Estabelecimentos": zip_de(fx, "K.ESTABELE", "Estabelecimentos0.sample.csv"), "Empresas0.zip": zip_de(fx, "K.EMPRECSV", "Empresas0.sample.csv"),
             "Simples.zip": zip_de(fx, "K.SIMPLES.CSV", "Simples.sample.csv"), "Municipios.zip": zip_de(fx, "K.MUNICCSV", "Municipios.sample.csv"),
             "Naturezas.zip": zip_de(fx, "K.NATJUCSV", "Naturezas.sample.csv"), "Cnaes.zip": zip_de(fx, "K.CNAECSV", "Cnaes.sample.csv")}
    respx_mock.get(url__regex=rf"{PASTA}Estabelecimentos\d\.zip").respond(200, content=corpo["Estabelecimentos"])
    for nome in ("Empresas0.zip", "Simples.zip", "Municipios.zip", "Naturezas.zip", "Cnaes.zip"):
        respx_mock.get(url=PASTA + nome).respond(200, content=corpo[nome])


@respx.mock
def test_recorta_o_universo_e_o_cnae_61_e_descarta_o_resto(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    assert r["dump_reference"] == "2026-10" and r["linhas_lidas"] == 7
    assert sorted(r["estabelecimentos"]) == ["11111111", "22222222", "33333333", "55555555"]          # 44444444 (CEP/DDD 61) e 66666666 ficam de fora
    assert [e["c"] for e in r["estabelecimentos"]["11111111"]] == ["11111111000191", "11111111000272"]  # matriz e filial, mesmo a filial de CNAE 4321500
    assert r["estabelecimentos_guardados"] == 5


@respx.mock
def test_cnae_61_so_no_secundario_entra(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    est = r["estabelecimentos"]["33333333"][0]
    assert est["p"] == "4711301" and est["x"] == ["4321500", "6110803"] and est["s"] == "08" and est["m"] == 1


@respx.mock
def test_guarda_contato_e_endereco_normalizados(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    c = r["contatos"]
    e1 = c["11111111"][0]
    assert e1["c"] == "11111111000191" and e1["m"] == 1
    assert e1["em"] == "contato@fibraum.exemplo" and e1["t"] == ["1130001000"]
    assert e1["en"] == {"tl": "RUA", "lg": "RUA DAS FLORES", "nu": "100", "co": "SALA 2", "ba": "CENTRO", "cep": "01000000"}
    assert all("em" not in x for x in c["11111111"] if x["c"] == "11111111000272")      # filial sem e-mail: a chave não existe
    e2 = c["22222222"][0]
    assert e2["em"] == "contato@fibraum.exemplo" and e2["t"] == ["1130001000", "21988887777"]  # minúsculas; dois pares DDD/telefone
    ei = c["55555555"][0]                                                                   # pessoa natural também (decisão M4)
    assert ei["em"] == "fulano.pessoal@mail.exemplo" and ei["t"] == ["48991234567"] and ei["en"]["lg"] == "AVENIDA DAS ÁRVORES" and ei["en"]["cep"] == "88015100"
    assert set(ei) <= {"c", "m", *rc_core.CAMPOS_DE_CONTATO}
    # o cadastro, que os outros módulos leem, fica só com os campos publicáveis
    assert all(set(e) <= rc_core.CAMPOS_PUBLICAVEIS for ests in r["estabelecimentos"].values() for e in ests)


@respx.mock
def test_frequencia_conta_empresas_em_toda_a_receita_e_nunca_subestima(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    f = r["contatos_frequencia"]
    # o mesmo e-mail em 2 empresas (11111111 e 22222222); a filial de 11111111 não soma de novo o telefone (mesma empresa)
    assert f["email"]["contato@fibraum.exemplo"] >= 2 and f["dominio"]["fibraum.exemplo"] >= 2
    assert f["telefone"]["1130001000"] >= 4 and f["telefone"]["4891234567"] >= 1             # 11111111, 22222222, 33333333 e 66666666
    assert f["endereco"]["01000000|DAS FLORES|100"] >= 4 and f["endereco"]["88015100|DAS ARVORES|77"] >= 1
    assert r["contagem"]["teto"] == 255
    for tipo, valores in f.items():                                                          # só valores dos estabelecimentos guardados
        assert all(n >= 1 for n in valores.values())
    assert "6130001000" not in f["telefone"]                                                 # 44444444 não foi guardada


@respx.mock
def test_universo_inclui_titular_de_asn_e_holding(base, log, fx, date_str):
    s = base / "normalized" / date_str / "summary"
    write_gz(s / "anatel_scm.json.gz", {"by_cnpj": {"11111111000191": []}})
    write_gz(s / "sici_acessos.json.gz", {"cnpjs": {"22222222000102": {}}})
    write_gz(s / "registro_br.json.gz", {"asns": [{"asn": 64500, "cnpj": "66.666.666/0001-26"}]})      # outro ramo: só entra pelo ASN
    write_gz(s / "receita_socios.json.gz", {"holdings": ["44444444"], "by_cnpj_basico": {}})            # outro ramo: só entra como holding
    montar(respx, fx)
    r = rodar(date_str, base, log)
    assert {"66666666", "44444444"} <= set(r["estabelecimentos"])
    assert r["universo_por_origem"] == {"outorga": 1, "sici": 1, "titular_asn": 1, "holding": 1}
    assert r["universo_cnpjs_basicos"] == 4 and r["empresa"]["66666666"]["nat"]


@respx.mock
def test_sem_receita_socios_so_avisa(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    assert r["universo_por_origem"]["holding"] == 0 and r["universo_por_origem"]["outorga"] == 1


def test_campos_por_split_igual_ao_csv_e_cai_no_csv_quando_nao_bate(fx):
    import csv
    for linha in fx("receita_cnpj", "Estabelecimentos0.sample.csv").read_bytes().decode("latin-1").splitlines(keepends=True):
        assert rc._campos(linha) == next(csv.reader([linha], delimiter=";"))
    assert rc._campos('"a";"b"\n') is None and rc._campos("sem;aspas\n") is None


def _zip_sintetico(linhas):
    return make_zip("K.ESTABELE", "\n".join(linhas).encode("latin-1"))


def _linha(basico, ordem="0001", cnae="4711301", email="", ddd="11", tel="", lg="RUA X", cep="01000000", nu="1"):
    c = [basico, ordem, "00", "1", "", "02", "20200101", "01", "", "", "20200101", cnae, "", "RUA", lg, nu, "", "BAIRRO", cep, "SP", "7107", ddd, tel, "", "", "", "", email, "", ""]
    return ";".join(f'"{x}"' for x in c)


def test_contato_frequente_em_muitas_empresas_e_unico_em_uma(base, log, tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "_novo_sketch", lambda: CountMin(14, 3))
    linhas = [_linha(f"{i:08d}", email="escritorio@contab.exemplo", tel="30001111") for i in range(300)]    # 300 empresas, mesmo e-mail e telefone
    linhas += [_linha("99999999", cnae="6110803", email="unico@raro.exemplo", tel="30002222", lg="RUA RARA", cep="02000000")]
    z = tmp_path / "e.zip"
    z.write_bytes(_zip_sintetico(linhas))
    achados = rc._Recorte()
    sk = rc._novo_sketch()
    assert rc._estabelecimentos(z, {"00000001"}, achados, sk) == (301, 2)
    f = rc._frequencias(achados, sk)
    assert f["email"]["escritorio@contab.exemplo"] >= 255 and f["dominio"]["contab.exemplo"] >= 255      # satura no teto
    assert f["email"]["unico@raro.exemplo"] <= 3 and f["telefone"]["1130002222"] <= 3 and f["endereco"]["02000000|RARA|1"] <= 3


def test_filiais_seguidas_da_mesma_empresa_contam_uma_vez(base, log, tmp_path, monkeypatch):
    monkeypatch.setattr(rc, "_novo_sketch", lambda: CountMin(16, 3))
    linhas = [_linha("11111111", ordem=f"{i:04d}", email="x@y.exemplo", tel="30003333") for i in range(1, 6)] + [_linha("22222222", cnae="6110803", email="x@y.exemplo", tel="30003333")]
    z = tmp_path / "e.zip"
    z.write_bytes(_zip_sintetico(linhas))
    achados = rc._Recorte()
    sk = rc._novo_sketch()
    rc._estabelecimentos(z, {"11111111"}, achados, sk)
    assert rc._frequencias(achados, sk)["email"]["x@y.exemplo"] == 2                                  # 2 empresas, não 6 linhas


@respx.mock
def test_mes_coletado_no_esquema_antigo_e_refeito(base, log, fx, universo, date_str):
    montar(respx, fx)
    rc.run(date_str, base, log)
    dst = base / "normalized" / date_str / "summary" / "receita_cnpj.json.gz"
    doc = read_gz(dst)
    doc.pop("esquema")
    write_gz(dst, doc)
    antes = len([c for c in respx.calls if c.request.method == "GET"])
    rc.run(date_str, base, log)
    assert len([c for c in respx.calls if c.request.method == "GET"]) > antes


@respx.mock
def test_sem_o_arquivo_de_contato_o_mes_e_refeito(base, log, fx, universo, date_str):
    montar(respx, fx)
    rc.run(date_str, base, log)
    (base / "normalized" / date_str / "summary" / rc.ARQ_CONTATOS).unlink()
    antes = len([c for c in respx.calls if c.request.method == "GET"])
    rodar(date_str, base, log)
    assert len([c for c in respx.calls if c.request.method == "GET"]) > antes


@respx.mock
def test_empresario_individual_fica_sem_razao_social_e_sem_nome_fantasia(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    assert "razao" not in r["empresa"]["55555555"] and r["empresa"]["55555555"]["nat"] == "2135"
    assert "n" not in r["estabelecimentos"]["55555555"][0]
    assert "FULANO" not in str(r) and "JOSE DA SILVA" not in str(r)
    assert r["empresa"]["11111111"]["razao"] == "FIBRA UM TELECOM LTDA" and r["estabelecimentos"]["11111111"][0]["n"] == "FIBRA UM"


@respx.mock
def test_empresas_simples_e_tabelas_so_dos_cnpjs_guardados(base, log, fx, universo, date_str):
    montar(respx, fx)
    r = rodar(date_str, base, log)
    assert sorted(r["empresa"]) == ["11111111", "22222222", "33333333", "55555555"] and "66666666" not in r["simples"]
    assert r["empresa"]["22222222"] == {"nat": "2062", "capital": 50000.0, "porte": "03", "razao": "NET DOIS SERVICOS DE INTERNET LTDA"}
    assert r["simples"]["22222222"]["simples"] is True and r["simples"]["22222222"]["simples_in"] == "2019-01-01" and r["simples"]["22222222"]["simples_out"] is None
    assert r["simples"]["55555555"]["mei"] is True and r["simples"]["11111111"]["simples"] is False
    assert r["municipios_rfb"]["7107"] == "SÃO PAULO"                                        # latin-1 decodificado
    assert r["cnaes"]["6110803"].startswith("Serviços de comunicação")


@respx.mock
def test_varias_partes_somam_e_uma_requisicao_por_vez_com_credencial(base, log, fx, universo, date_str):
    montar(respx, fx, partes=2)
    r = rodar(date_str, base, log)
    assert r["linhas_lidas"] == 14 and r["estabelecimentos_guardados"] == 10                 # a mesma parte servida 2×: as linhas dobram
    assert all(c.request.headers.get("Authorization", "").startswith("Basic ") for c in respx.calls)
    assert all(c.request.headers.get("User-Agent", "").startswith("arandurape/") for c in respx.calls)


@respx.mock
def test_grava_o_normalizado_e_nao_repete_o_mes_sem_force(base, log, fx, universo, date_str):
    montar(respx, fx)
    rc.run(date_str, base, log)
    norm = read_gz(base / "normalized" / date_str / "summary" / "receita_cnpj.json.gz")
    assert norm["dump_reference"] and "decisao" not in norm
    antes = len([c for c in respx.calls if c.request.method == "GET"])
    rc.run(date_str, base, log)                                                              # mesmo mês: só o PROPFIND da raiz, nenhum download
    assert len([c for c in respx.calls if c.request.method == "GET"]) == antes
    rc.run(date_str, base, log, force=True)
    assert len([c for c in respx.calls if c.request.method == "GET"]) > antes


@respx.mock
def test_apaga_os_temporarios_depois_de_cada_parte(base, log, fx, universo, date_str):
    montar(respx, fx)
    rc.run(date_str, base, log)
    assert list((base / "raw" / "_receita_tmp").glob("*.zip")) == []


@respx.mock
def test_sem_estabelecimentos_levanta(base, log, fx, universo, date_str):
    respx.route(method="PROPFIND", url=rs.WEBDAV_ROOT).respond(207, text=multistatus(rs.WEBDAV_ROOT, [("2026-10", True)]))
    respx.route(method="PROPFIND", url=PASTA).respond(207, text=multistatus(PASTA, [("Socios0.zip", False)]))
    with pytest.raises(RuntimeError, match="Estabelecimentos ou Empresas ausentes"):
        rc.run(date_str, base, log)
