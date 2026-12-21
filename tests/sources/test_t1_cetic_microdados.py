# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""T1 — Cetic.br (microdados da TIC Domicílios → estimativas por UF): base sintética no layout original, sem rede."""
import gzip
import io
import math
import os
import re
import zipfile

import httpx
import pytest
import respx

from core import cetic, cetic_microdados as md
from core.common import read_json_gz
from sources.cetic_tic_domicilios_microdados import collect as fonte

CSV = "tic_domicilios_2025_domicilios_base_de_microdados_v1.0.csv"


def _base(fx) -> bytes:
    return gzip.decompress(fx("cetic", "tic_domicilios_microdados_sintetico.csv.gz").read_bytes())


def test_estimativa_bate_com_o_calculo_direto_nas_200_replicas(fx):
    grupos, lidas = md.estimar(_base(fx))
    assert lidas == 26 * 36 + 12 and set(grupos) >= {"BR", "SP", "Sudeste"} and sum(g["tipo"] == "uf" for g in grupos.values()) == 27
    import csv
    leitor = csv.DictReader(gzip.decompress(fx("cetic", "tic_domicilios_microdados_sintetico.csv.gz").read_bytes()).decode("latin-1").splitlines(), delimiter=";")
    sp = [r for r in leitor if r["COD_UF"] == "35"]
    num = lambda x: float(x.replace(",", "."))
    w = sum(num(r["PESO"]) for r in sp)
    p = 100 * sum(num(r["PESO"]) for r in sp if r["A4"] == "1") / w
    reps = [100 * sum(num(r[f"REP{i}"]) for r in sp if r["A4"] == "1") / sum(num(r[f"REP{i}"]) for r in sp) for i in range(1, 201)]
    se = math.sqrt(sum((x - p) ** 2 for x in reps) / 200)
    e = grupos["SP"]["indicadores"]["internet"]
    assert e["proporcao"] == pytest.approx(p, abs=0.001) and e["erro_padrao"] == pytest.approx(se, abs=0.001) and e["margem"] == pytest.approx(1.96 * se, abs=0.002)
    assert grupos["SP"]["n"] == 36 and grupos["SP"]["domicilios"] == round(w) and e["total"] == round(sum(num(r["PESO"]) for r in sp if r["A4"] == "1"))


def test_uf_com_amostra_pequena_e_suprimida_sem_inventar_numero(fx):
    grupos, _ = md.estimar(_base(fx))
    ap = grupos["AP"]
    assert ap["n"] == 12 and all(set(v) == {"suprimido"} for v in ap["indicadores"].values())
    assert "menos de 30" in ap["indicadores"]["internet"]["suprimido"]
    assert "proporcao" in grupos["BR"]["indicadores"]["internet"]                        # o Brasil usa todos os domicílios, inclusive os do AP


def test_layout_diferente_falha_alto():
    with pytest.raises(RuntimeError, match="colunas ausentes"):
        md.estimar('"COD_UF";"PESO"\n"11";"1,0"\n'.encode("latin-1"))


def test_validacao_contra_a_tabela_oficial_usa_o_mesmo_recorte(fx):
    grupos, _ = md.estimar(_base(fx))
    t, linhas = cetic.normalizar(fx("cetic", "tic_domicilios_2025_domicilios_tabelas_xlsx_v1.0.zip").read_bytes(), 10)
    v = md.validar(grupos, {"linhas": linhas})
    assert v["comparados"] == 12 and v["tabelas"] == ["A1", "A4"]                      # Brasil + 5 regiões, em dois indicadores
    assert md.validar(grupos, None) is None


@respx.mock
def test_run_grava_bruto_comprimido_e_so_agregados_no_normalizado(fx, tmp_path):
    corpo = _base(fx)
    html = '<a href="https://cetic.br/media/microdados/1018/' + CSV + '">CSV</a>'
    respx.get("https://cetic.br/pt/pesquisa/domicilios/microdados/").mock(return_value=httpx.Response(200, text=html))
    respx.get("https://cetic.br/media/microdados/1018/" + CSV).mock(return_value=httpx.Response(200, content=corpo))

    class Log:
        def info(self, *a, **k): pass

    monkey = pytest.MonkeyPatch()
    monkey.setattr(fonte, "MINIMO_LINHAS", 500)
    try:
        r = fonte.run("2026-11-01", tmp_path, Log(), dormir=lambda s: None)
    finally:
        monkey.undo()
    assert r["edicao"] == 2025 and r["domicilios"] == 26 * 36 + 12 and r["grupos"] == 33 and r["reaproveitado_de"] is None
    assert gzip.decompress((tmp_path / "raw" / "2026-11-01" / "summary" / (CSV + ".gz")).read_bytes()) == corpo
    doc = read_json_gz(tmp_path / "normalized" / "2026-11-01" / "summary" / "cetic_tic_domicilios_uf.json.gz")
    assert doc["natureza"] == "estimativa_arandurape" and doc["metodo"]["replicas"] == 200 and doc["edicao"] == 2025
    assert "QUEST" not in str(doc) and "ID_DOMICILIO" not in str(doc) and "REP1" not in str(doc)       # só agregados


# ── ZIP da edição (desde 2026-12-08): índice por Range, CSV só quando muda ─────────────────────────────────────────────────────────
ZIP_URL = "https://cetic.br/media/microdados/1132/tic_domicilios_2025_microdados.zip"
PAGINA = "https://cetic.br/pt/pesquisa/domicilios/microdados/"
MEMBRO = "1. Base de microdados/Domicílios/" + CSV


class _Log:
    def info(self, *a, **k): pass


def _zip(csv: bytes) -> bytes:
    """ZIP no arranjo do real: pastas numeradas, a base de indivíduos ao lado e um membro grande que não deve ser baixado."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("1. Base de microdados/Domicílios/", b"")
        z.writestr(MEMBRO, csv)
        z.writestr("1. Base de microdados/Indivíduos/tic_domicilios_2025_individuos_base_de_microdados_v1.1.csv", b"x;y\n1;2\n")
        z.writestr("1. Base de microdados/Domicílios/tic_domicilios_2025_domicilios_base_de_microdados_v1.0.RData", os.urandom(1_000_000),
                   compress_type=zipfile.ZIP_STORED)
    return buf.getvalue()


def _servir(conteudo: bytes, com_range: bool = True) -> list:
    """Rota do ZIP que responde a `Range` como um servidor HTTP (206 + Content-Range) ou o ignora (200). Devolve as faixas pedidas."""
    faixas = []

    def responder(req):
        h = req.headers.get("range", "")
        faixas.append(h)
        if not com_range or not h:
            return httpx.Response(200, content=conteudo)
        a, b = re.fullmatch(r"bytes=(\d*)-(\d*)", h).groups()
        ini, fim = (len(conteudo) - int(b), len(conteudo) - 1) if a == "" else (int(a), min(int(b), len(conteudo) - 1))
        ini = max(ini, 0)
        return httpx.Response(206, content=conteudo[ini:fim + 1], headers={"Content-Range": f"bytes {ini}-{fim}/{len(conteudo)}"})

    respx.get(PAGINA).mock(return_value=httpx.Response(200, text=
        f'<a href="https://cetic.br/media/microdados/980/{CSV}">antigo</a><a href="{ZIP_URL}">zip</a>'
        '<a href="https://cetic.br/media/microdados/7/tic_domicilios_2024_microdados.zip">2024</a>'))
    respx.get(ZIP_URL).mock(side_effect=responder)
    return faixas


def _run(tmp_path, data, **kw):
    monkey = pytest.MonkeyPatch()
    monkey.setattr(fonte, "MINIMO_LINHAS", 500)
    try:
        return fonte.run(data, tmp_path, _Log(), dormir=lambda s: None, **kw)
    finally:
        monkey.undo()


@respx.mock
def test_zip_baixa_so_o_csv_e_depois_so_o_indice_enquanto_nao_muda(fx, tmp_path):
    csv = _base(fx)
    z = _zip(csv)
    faixas = _servir(z)
    r1 = _run(tmp_path, "2026-12-08")
    assert r1["reaproveitado_de"] is None and len(faixas) == 2 and r1["bytes_transferidos"] < len(z) // 2   # índice + membro, sem o RData de 1 MB
    assert gzip.decompress((tmp_path / "raw" / "2026-12-08" / "summary" / (CSV + ".gz")).read_bytes()) == csv
    d1 = read_json_gz(tmp_path / "normalized" / "2026-12-08" / "summary" / "cetic_tic_domicilios_uf.json.gz")
    assert d1["membro_zip"] == MEMBRO and d1["url"] == ZIP_URL and d1["arquivo"] == CSV and d1["edicao"] == 2025

    faixas.clear()
    r2 = _run(tmp_path, "2026-12-15")
    assert r2["reaproveitado_de"] == "2026-12-08" and faixas == ["bytes=-65536"] and r2["bytes_transferidos"] < 70_000
    assert not (tmp_path / "raw" / "2026-12-15").exists()                                        # nada baixado, nada gravado no bruto
    d2 = read_json_gz(tmp_path / "normalized" / "2026-12-15" / "summary" / "cetic_tic_domicilios_uf.json.gz")
    assert d2["grupos"] == d1["grupos"] and d2["sha256"] == d1["sha256"] and d2["snapshot_date"] == "2026-12-15"

    faixas.clear()
    assert _run(tmp_path, "2026-12-16", force=True)["reaproveitado_de"] is None and len(faixas) == 2


@respx.mock
def test_zip_com_csv_revisado_baixa_de_novo(fx, tmp_path):
    csv = _base(fx)
    _servir(_zip(csv))
    _run(tmp_path, "2026-12-08")
    revisado = csv.replace(b"\n", b"\r\n", 1)                                                 # mesmo nome de arquivo, conteúdo diferente
    respx.clear()
    faixas = _servir(_zip(revisado))
    r = _run(tmp_path, "2026-12-15")
    assert r["reaproveitado_de"] is None and len(faixas) == 2
    assert gzip.decompress((tmp_path / "raw" / "2026-12-15" / "summary" / (CSV + ".gz")).read_bytes()) == revisado


@respx.mock
def test_servidor_sem_range_entrega_o_zip_inteiro_e_a_coleta_segue(fx, tmp_path):
    csv = _base(fx)
    z = _zip(csv)
    faixas = _servir(z, com_range=False)
    r = _run(tmp_path, "2026-12-08")
    assert len(faixas) == 1 and r["bytes_transferidos"] >= len(z) and r["domicilios"] == 26 * 36 + 12


@respx.mock
def test_zip_sem_a_base_de_domicilios_falha_alto(tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("1. Base de microdados/Indivíduos/tic_domicilios_2025_individuos_base_de_microdados_v1.1.csv", b"x")
    _servir(buf.getvalue())
    with pytest.raises(RuntimeError, match="esperado um CSV da base de domicílios de 2025"):
        _run(tmp_path, "2026-12-08")
