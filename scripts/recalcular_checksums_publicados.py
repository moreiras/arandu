# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Recalcula os checksums do `manifest.json` dos snapshots **já publicados** a partir do disco, com o mesmo cálculo do fechamento do
pipeline (`core.integridade.calcular_checksums`).

Por que existe: nos pipelines 1.0.0 a 1.1.5.7 uma etapa de enriquecimento reescrevia milhares de `asns/<n>.json` horas depois do cálculo
dos checksums (corrigido no 1.2.7, que recalcula no fim); arquivos regravados depois da publicação (correções pontuais) e os de
`interno/` (retropreenchimento do snapshot autocontido, aditivo) também ficaram fora ou divergentes. O conteúdo publicado não muda: só a
lista de checksums passa a descrever o que está no disco. Decisão do mantenedor de 2026-10-29 (reescrever os checksums antigos na virada
para a produção), executada em 2026-12-05.

Para cada data: compara a lista do manifesto com o disco; se diferir, guarda o manifesto original em `--copias/<data>/manifest.json`,
grava a lista nova de forma atômica e acrescenta uma entrada em `correcoes` com as contagens (atualizados, acrescentados, removidos).
Data que já confere não é tocada (idempotente). Mudança de hash em `maps/*.geojson` é relatada à parte: a API endereça as camadas por
esse hash e o guarda em memória, então reinicie a API depois. Sem `--aplicar`, só relata.

    python3 scripts/recalcular_checksums_publicados.py DATA_DIR [--data AAAA-MM-DD ...] --copias DIR [--aplicar]
Saída: 0 = ok; 1 = erro; 2 = uso.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.integridade import calcular_checksums  # noqa: E402

DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _camada(rel: str) -> bool:
    return rel.startswith("maps/") and rel.endswith(".geojson") and rel.count("/") == 1


def comparar(antigos: dict[str, str], novos: dict[str, str]) -> dict[str, list[str]]:
    return {
        "atualizados": sorted(k for k in antigos.keys() & novos.keys() if antigos[k] != novos[k]),
        "acrescentados": sorted(novos.keys() - antigos.keys()),
        "removidos": sorted(antigos.keys() - novos.keys()),
    }


def recalcular(pub: Path, copias: Path | None, aplicar: bool) -> dict:
    """Devolve {data, atualizados, acrescentados, removidos, camadas, gravado} (listas viram contagens, menos `camadas`)."""
    caminho = pub / "manifest.json"
    bruto = caminho.read_bytes()
    man = json.loads(bruto)
    antigos = man.get("checksums") or {}
    novos = calcular_checksums(pub)
    dif = comparar(antigos, novos)
    res = {"data": pub.name, **{k: len(v) for k, v in dif.items()},
           "camadas": sorted(k for v in dif.values() for k in v if _camada(k)), "gravado": False}
    if not any(dif.values()) or not aplicar:
        return res
    if copias is None:
        raise SystemExit("--copias é obrigatório com --aplicar")
    destino = copias / pub.name
    destino.mkdir(parents=True, exist_ok=True)
    if not (destino / "manifest.json").exists():           # numa segunda rodada, o original continua sendo o de antes da primeira
        (destino / "manifest.json").write_bytes(bruto)
    man["checksums"] = novos
    man.setdefault("correcoes", []).append({
        "aplicado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "arquivos": sum(len(v) for v in dif.values()),
        **{k: len(v) for k, v in dif.items()},
        "descricao": ("Checksums recalculados a partir do disco, como o fechamento do pipeline faz desde a versão 1.2.7: arquivos "
                      "regravados depois do cálculo (enriquecimento dos documentos de ASN nos pipelines 1.0.0 a 1.1.5.7, correções "
                      "pontuais) e os acrescentados depois (interno/) passam a constar com o checksum atual. Nenhum arquivo publicado "
                      "foi alterado."),
    })
    tmp = caminho.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(man, ensure_ascii=False, indent=2), encoding="utf-8")
    os.chmod(tmp, caminho.stat().st_mode & 0o777)
    tmp.replace(caminho)
    try:                        # o detalhe de /snapshots/{date} carrega os metadados do manifesto, como no pipeline
        from api import snapshot_detail

        snapshot_detail.refresh_manifest_meta(pub.parent.parent, pub.name)
    except Exception:  # noqa: BLE001
        pass
    res["gravado"] = True
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("data_dir", type=Path)
    ap.add_argument("--data", action="append", default=[], help="data a tratar (repetível); padrão: todas")
    ap.add_argument("--copias", type=Path, help="onde guardar os manifestos originais (fora de published/)")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args(argv)
    base = a.data_dir / "published"
    datas = a.data or sorted(p.name for p in base.iterdir() if DATA.match(p.name) and (p / "manifest.json").is_file())
    if a.aplicar and a.copias is None:
        ap.error("--copias é obrigatório com --aplicar")
    if a.copias is not None and base.resolve() in (a.copias.resolve(), *a.copias.resolve().parents):
        ap.error("--copias não pode ficar dentro de published/")
    camadas = []
    for d in datas:
        r = recalcular(base / d, a.copias, a.aplicar)
        camadas += [f"{d}/{c}" for c in r["camadas"]]
        print(json.dumps(r, ensure_ascii=False), flush=True)
    if camadas:
        print(f"camadas com hash novo ({len(camadas)}): reinicie a API para ela endereçar pelo hash certo", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
