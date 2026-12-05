# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""`scripts/recalcular_checksums_publicados.py`: a lista do manifesto passa a descrever o disco, sem tocar em nenhum arquivo publicado."""
import importlib.util
import json
from pathlib import Path

import pytest

from core.integridade import calcular_checksums

_SPEC = importlib.util.spec_from_file_location(
    "recalc", Path(__file__).resolve().parents[2] / "scripts" / "recalcular_checksums_publicados.py")
recalc = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(recalc)


def _snapshot(base: Path) -> Path:
    pub = base / "published" / "2026-09-06"
    (pub / "asns").mkdir(parents=True)
    (pub / "maps").mkdir()
    (pub / "asns/1.json").write_text('{"asn": 1}')
    (pub / "asns/2.json").write_text('{"asn": 2}')
    (pub / "maps/ixps.geojson").write_text("{}")
    man = {"snapshot_date": "2026-09-06", "checksums": calcular_checksums(pub), "correcoes": [{"descricao": "anterior"}]}
    (pub / "manifest.json").write_text(json.dumps(man))
    # depois do manifesto: um documento reescrito (enriquecimento), um que sumiu, um acrescentado (interno/) e uma camada regravada
    (pub / "asns/1.json").write_text('{"asn": 1, "nome": "enriquecido"}')
    (pub / "asns/2.json").unlink()
    (pub / "interno").mkdir()
    (pub / "interno/x.json").write_text("[]")
    (pub / "maps/ixps.geojson").write_text('{"type": "FeatureCollection"}')
    return pub


def _conteudo(pub: Path) -> dict:
    return {str(p.relative_to(pub)): p.read_bytes() for p in pub.rglob("*") if p.is_file() and p.name != "manifest.json"}


def test_simula_sem_gravar(tmp_path, capsys):
    pub = _snapshot(tmp_path)
    antes = (pub / "manifest.json").read_bytes()
    assert recalc.main([str(tmp_path)]) == 0
    r = json.loads(capsys.readouterr().out.splitlines()[0])
    assert (r["atualizados"], r["acrescentados"], r["removidos"], r["gravado"]) == (2, 1, 1, False)
    assert r["camadas"] == ["maps/ixps.geojson"]
    assert (pub / "manifest.json").read_bytes() == antes


def test_aplica_guarda_original_e_e_idempotente(tmp_path, capsys):
    pub = _snapshot(tmp_path)
    original = (pub / "manifest.json").read_bytes()
    conteudo = _conteudo(pub)
    copias = tmp_path / "copias"
    assert recalc.main([str(tmp_path), "--copias", str(copias), "--aplicar"]) == 0
    man = json.loads((pub / "manifest.json").read_text())
    assert man["checksums"] == calcular_checksums(pub)
    assert man["correcoes"][0] == {"descricao": "anterior"}
    c = man["correcoes"][-1]
    assert (c["atualizados"], c["acrescentados"], c["removidos"], c["arquivos"]) == (2, 1, 1, 4)
    assert (copias / "2026-09-06/manifest.json").read_bytes() == original
    assert _conteudo(pub) == conteudo                    # nenhum arquivo publicado muda
    assert "reinicie a API" in capsys.readouterr().out
    depois = (pub / "manifest.json").read_bytes()
    assert recalc.main([str(tmp_path), "--copias", str(copias), "--aplicar"]) == 0
    assert (pub / "manifest.json").read_bytes() == depois  # segunda rodada não grava
    assert (copias / "2026-09-06/manifest.json").read_bytes() == original


def test_copias_fora_de_published(tmp_path):
    _snapshot(tmp_path)
    with pytest.raises(SystemExit):
        recalc.main([str(tmp_path), "--copias", str(tmp_path / "published" / "x"), "--aplicar"])
