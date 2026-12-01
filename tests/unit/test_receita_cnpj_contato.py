# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Contato e endereço de Estabelecimentos (decisão M4): extração, chaves normalizadas e lista branca."""
from core import receita_cnpj as rc


def _row(**kw):
    r = [""] * rc.E_COLUNAS
    r[rc.E_BASICO], r[rc.E_ORDEM], r[rc.E_DV], r[rc.E_MATRIZ] = "12345678", "0001", "95", "1"
    r[rc.E_SITUACAO], r[rc.E_CNAE] = "02", "6110803"
    for k, v in kw.items():
        r[getattr(rc, k)] = v
    return r


def test_layout_confere_com_a_receita():
    assert (rc.E_TIPO_LOG, rc.E_LOGRADOURO, rc.E_NUMERO, rc.E_COMPLEMENTO, rc.E_BAIRRO, rc.E_CEP, rc.E_UF, rc.E_MUNICIPIO) == (13, 14, 15, 16, 17, 18, 19, 20)
    assert (rc.E_DDD1, rc.E_TEL1, rc.E_DDD2, rc.E_TEL2, rc.E_EMAIL) == (21, 22, 23, 24, 27)


def test_telefones_so_digitos_dois_pares_sem_fax_e_sem_duplicata():
    r = _row(E_DDD1="(11)", E_TEL1="3000-1000", E_DDD2="11", E_TEL2="30001000")
    r[25], r[26] = "11", "30009999"                                          # fax: fora
    assert rc.telefones(r) == ["1130001000"]
    assert rc.telefones(_row(E_DDD1="11", E_TEL1="123")) == []               # número curto demais é lixo
    assert rc.telefones(_row(E_DDD1="", E_TEL1="30001000")) == []


def test_estabelecimento_sem_contato_nao_ganha_chaves():
    est = rc.estabelecimento(_row())
    assert set(est) <= rc.CAMPOS_PUBLICAVEIS


def test_chave_de_endereco_normaliza_acento_caixa_e_espaco():
    assert rc.chave_endereco("01.000-000", " rua  das Flores ", "100") == "01000000|DAS FLORES|100"
    assert rc.chave_endereco("01000000", "Avenida das Árvores", "S/N") is None      # sem número não identifica o imóvel
    assert rc.chave_endereco("", "RUA X", "1") is None and rc.chave_endereco("01000000", "", "1") is None


def test_dominio_do_email():
    assert rc.dominio_do_email("Fulano@Exemplo.COM.br") == "exemplo.com.br"
    assert rc.dominio_do_email("sem-arroba") is None and rc.dominio_do_email("x@") is None


def test_lista_branca_remove_contato():
    est = rc.estabelecimento(_row(E_EMAIL="A@B.EXEMPLO", E_DDD1="11", E_TEL1="30001000", E_LOGRADOURO="RUA X", E_CEP="01000000"))
    assert {"em", "t", "en"} <= set(est)
    assert set(rc.publicavel(est)) == set(est) - {"em", "t", "en"}


def test_telefone_ignora_o_nono_digito_e_descarta_ddd_inexistente():
    from core import contatos
    assert contatos.telefone("(11) 98888-7777") == contatos.telefone("11 8888-7777") == "1188887777"   # celular antes e depois do nono dígito
    assert contatos.telefone("+55 11 98888-7777") == contatos.telefone("011 98888-7777") == "1188887777"
    assert contatos.telefone("1130001000") == "1130001000"
    assert contatos.telefone("0800 123 4567") is None and contatos.telefone("0300 123 4567") is None     # sem DDD: não é número local
    assert contatos.telefone("3000-1000") is None and contatos.telefone("11 0000-0000") is None
