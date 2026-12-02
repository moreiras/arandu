# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Nome de empresa sem outorga nem SICI (holding, titular de ASN): a razão social da Receita que o grupo societário publica, antes do CNPJ."""
import gzip
import json

from api.store import Store

DATA = "2026-12-01"


def _store(tmp_path, by_cnpj):
    pub = tmp_path / "published" / DATA
    pub.mkdir(parents=True)
    with gzip.open(pub / "grupos_societarios.json.gz", "wt", encoding="utf-8") as f:
        json.dump({"snapshot_date": DATA, "grupos": [], "by_cnpj": by_cnpj}, f)
    return Store(tmp_path)


def test_sem_outorga_usa_a_razao_social_da_receita(tmp_path):
    s = _store(tmp_path, {"39303628000100": {"cnpj": "39303628000100", "razao_social": "HOLDING EXEMPLO PARTICIPACOES LTDA"}})
    assert s.nome_comercial_do_cnpj(DATA, "39303628000100") == "HOLDING EXEMPLO PARTICIPACOES LTDA"
    assert s._display_name_for_cnpj(DATA, "39303628000100") == "HOLDING EXEMPLO PARTICIPACOES LTDA"


def test_sem_nome_em_fonte_nenhuma_continua_none(tmp_path):
    s = _store(tmp_path, {"11222333000181": {"cnpj": "11222333000181"}})
    assert s.nome_comercial_do_cnpj(DATA, "11222333000181") is None
    assert s._display_name_for_cnpj(DATA, "11222333000181") == "11222333000181"
