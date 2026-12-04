# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
"""T0 — o leitor da base de IP do Store abre a base do próprio snapshot (`published/<data>/interno/geoip/`), uma por data.

O log "mmdb loaded" não pode passar `path=` a um logger da stdlib (levanta TypeError): o `except`
o trataria como falha de carga e o leitor ficaria None, zerando as camadas de prefixos de PTT do mapa. Aqui `open_database` é falso e o logging é o real.
"""
import json
import logging

from api import store as store_mod


class _FakeMaxmind:
    def __init__(self):
        self.opened: list[str] = []

    def open_database(self, path):
        self.opened.append(path)
        return object()


def _base(tmp_path, data, arquivo):
    geo = tmp_path / "published" / data / "interno" / "geoip"
    geo.mkdir(parents=True)
    (geo / arquivo).write_bytes(b"")
    (geo / "base.json").write_text(json.dumps({"arquivo": arquivo}))
    return geo / arquivo


def test_mmdb_reader_abre_a_base_de_cada_snapshot(tmp_path, monkeypatch, caplog):
    velha = _base(tmp_path, "2026-10-11", "GeoLite2-City-2026-10.mmdb")
    nova = _base(tmp_path, "2026-11-29", "dbip-city-lite-2026-11.mmdb")
    (tmp_path / "raw" / "dbip").mkdir(parents=True)
    (tmp_path / "raw" / "dbip" / "dbip-city-lite-2026-12.mmdb").write_bytes(b"")     # a mais recente fora do snapshot não vale
    fake = _FakeMaxmind()
    monkeypatch.setattr(store_mod, "_maxminddb", fake)

    with caplog.at_level(logging.INFO, logger="arandurape"):
        s = store_mod.Store(tmp_path)
        assert s._mmdb_reader("2026-10-11") is not None
        assert s._mmdb_reader("2026-11-29") is not None
        assert s._mmdb_reader("2026-10-11") is not None                               # guardado: não reabre
        assert s._mmdb_reader("2026-09-01") is None                                   # snapshot sem base

    assert fake.opened == [str(velha), str(nova)]
    assert not [r for r in caplog.records if "load failed" in r.getMessage()]
