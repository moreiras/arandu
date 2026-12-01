# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contato e endereço da Receita (decisão M4) ficam só no normalizado: nada disso pode aparecer em `published/`.

Planta e-mail, telefone e endereço (inclusive de empresário individual, natureza 2135) em `receita_cnpj.json.gz`, gera o que se publica a partir dele
e reprova qualquer ocorrência. Também confere que nenhum módulo servido (API, MCP) nem o que publica lê os campos de contato."""
import gzip
import json
import re
from pathlib import Path

from core.common import normalized_path, published_path
from products.cadastro_empresas import build as cadastro

RAIZ = Path(__file__).resolve().parents[2]
DATA = "2026-11-07"

EMAIL_PJ, EMAIL_EI = "contato.plantado@pj-plantada.exemplo", "pessoa.fisica.plantada@mail-plantado.exemplo"
TEL_PJ, TEL_EI = "1133334444", "48988776655"
LOGRADOURO_PJ, LOGRADOURO_EI = "RUA PLANTADA DO CONTATO", "TRAVESSA PLANTADA DA PESSOA"
CEP_PJ, CEP_EI = "01234567", "88015999"
PLANTADOS = [EMAIL_PJ, EMAIL_EI, TEL_PJ, TEL_EI, LOGRADOURO_PJ, LOGRADOURO_EI, CEP_PJ, CEP_EI, "pj-plantada", "mail-plantado"]


def _est(c, m, uf, mu, em, tel, lg, cep, n=None):
    e = {"c": c, "m": m, "s": "02", "d": "2018-01-01", "ds": "2018-01-01", "u": uf, "mu": mu, "p": "6190699", "x": [],
         "em": em, "t": [tel], "en": {"tl": "RUA", "lg": lg, "nu": "321", "co": "COMPLEMENTO PLANTADO", "ba": "BAIRRO PLANTADO", "cep": cep}}
    if n:
        e["n"] = n
    return e


def _grava(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False)


def _gera_publicado(base: Path) -> Path:
    norm = normalized_path(base, DATA, "summary")
    rfb = {
        "esquema": 2, "dump_reference": "2026-10", "municipios_rfb": {"7107": "SÃO PAULO"}, "cnaes": {"6190699": "Outras atividades de telecomunicações"},
        "naturezas": {"2062": "Sociedade Empresária Limitada", "2135": "Empresário (Individual)"},
        "empresa": {"11111111": {"nat": "2062", "capital": 10.0, "porte": "03", "razao": "PJ PLANTADA LTDA"}, "22222222": {"nat": "2135", "capital": 1.0, "porte": "01"}},
        "simples": {"22222222": {"simples": True, "mei": True}},
        "estabelecimentos": {
            "11111111": [_est("11111111000191", 1, "SP", "7107", EMAIL_PJ, TEL_PJ, LOGRADOURO_PJ, CEP_PJ, n="FANTASIA PJ")],
            "22222222": [_est("22222222000102", 1, "SP", "7107", EMAIL_EI, TEL_EI, LOGRADOURO_EI, CEP_EI)],
        },
        "contatos_frequencia": {"email": {EMAIL_PJ: 1, EMAIL_EI: 1}, "dominio": {"pj-plantada.exemplo": 1}, "telefone": {TEL_PJ: 1, TEL_EI: 1},
                                "endereco": {f"{CEP_PJ}|{LOGRADOURO_PJ}|321": 1}},
    }
    _grava(norm / "receita_cnpj.json.gz", rfb)
    _grava(norm / "anatel_scm.json.gz", {"by_cnpj": {"11111111000191": [], "22222222000102": []}})
    pub = published_path(base, DATA)
    _grava(pub / "sici_municipios.json.gz", {"mes_referencia": "2026-09", "municipios": {
        "3550308": {"operadores": [{"cnpj": "11111111000191", "acessos": 10}, {"cnpj": "22222222000102", "acessos": 5}]}}})
    return pub


def _texto(arq: Path) -> str:
    if arq.suffix == ".gz":
        with gzip.open(arq, "rt", encoding="utf-8") as f:
            return f.read()
    return arq.read_text(encoding="utf-8", errors="ignore")


def test_o_que_foi_plantado_existe_no_normalizado(tmp_path):
    base = tmp_path / "data"
    _gera_publicado(base)
    texto = _texto(normalized_path(base, DATA, "summary", "receita_cnpj.json.gz"))
    assert all(p in texto for p in PLANTADOS[:8])                  # sem isto o teste abaixo passaria sem provar nada


def test_published_nao_tem_contato_nem_endereco_nem_de_pessoa_natural(tmp_path):
    base = tmp_path / "data"
    _gera_publicado(base)
    resumo = cadastro.publicar_cadastro_empresas(base, DATA, _Log())
    assert resumo["operadoras_com_cadastro"] == 2                      # as duas (inclusive o empresário individual) foram publicadas
    arquivos = [a for a in published_path(base, DATA).rglob("*") if a.is_file() and "empresas" in a.parts]
    assert arquivos
    for arq in arquivos:
        texto = _texto(arq)
        assert "@" not in texto, arq
        for plantado in PLANTADOS:
            assert plantado not in texto, (arq, plantado)
        assert not re.search(r"(?<!\d)\d{10,13}(?!\d)", texto), arq               # nenhum número de telefone (DDD+número, 10 a 13 dígitos); CNPJ tem 14 e a raiz, 8
        for chave in ("contatos_frequencia", '"em"', '"t":', '"en"', "COMPLEMENTO PLANTADO", "BAIRRO PLANTADO"):
            assert chave not in texto, (arq, chave)


def test_published_inteiro_nao_tem_o_que_foi_plantado(tmp_path):
    """Varre TODO o published/ da data, não só o que este produto gera."""
    base = tmp_path / "data"
    _gera_publicado(base)
    cadastro.publicar_cadastro_empresas(base, DATA, _Log())
    for arq in published_path(base, DATA).rglob("*"):
        if arq.is_file():
            texto = _texto(arq)
            assert not any(p in texto for p in PLANTADOS), arq


def test_modulos_servidos_nao_leem_os_campos_de_contato():
    """A API e o MCP só servem o publicado; nenhum deles (nem produto) lê `contatos_frequencia` ou os campos `em`/`t`/`en` da Receita."""
    for pasta in ("api", "mcp_server", "products", "publish"):
        for arq in (RAIZ / pasta).rglob("*.py"):
            texto = arq.read_text(encoding="utf-8")
            assert "contatos_frequencia" not in texto and "receita_cnpj_contatos" not in texto, arq     # nem o arquivo de contato (esquema 3)
    # quem lê o receita_cnpj para publicar usa a lista branca
    assert "rc.publicavel(" in (RAIZ / "products" / "cadastro_empresas" / "build.py").read_text(encoding="utf-8")


class _Log:
    def info(self, *a, **k): pass
    def warning(self, *a, **k): pass
