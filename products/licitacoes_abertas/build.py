# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações de telecomunicações com recebimento de propostas em aberto (PNCP): a cópia imutável do snapshot, "o que estava em aberto em D".

Entrada: `normalized/{date}/summary/pncp_contratacoes.json.gz` (no pipeline, a última versão que a trilha contínua registrou no armazém). Saída:
`published/{date}/licitacoes/abertas.json.gz`, escrita de forma atômica, montada por `core.licitacoes_abertas.documento` com o instante de referência da coleta
(não o da montagem): o mesmo normalizado dá o mesmo documento. O estado atual, sem data, é gravado pelo coletor ao fim de cada rodada em
`cache/licitacoes/abertas_atual.json.gz`; `--atual` o regrava à mão a partir do normalizado mais recente.

Uso:
    python -m products.licitacoes_abertas.build --date 2026-12-06 [--force]
    python -m products.licitacoes_abertas.build --atual
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from core import licitacoes_abertas
from core.common import configure_logging, data_dir, normalized_path, published_path, today_str
from core.jsonio import carregar_json_gz

NORMALIZADO = "pncp_contratacoes.json.gz"


def publicar_licitacoes_abertas(base: Path, date_str: str, log, force: bool = False) -> dict:
    """Grava `licitacoes/abertas.json.gz` da data. Sem o normalizado, não gera nada (a etapa é opcional); já publicado e sem `force`, não regrava."""
    destino = published_path(base, date_str) / licitacoes_abertas.ARQUIVO
    if destino.exists() and not force:
        log.info("licitacoes_abertas já publicado; nada a fazer (use --force)", date=date_str)
        return {"ja_publicado": True}
    norm = carregar_json_gz(normalized_path(base, date_str, "summary") / NORMALIZADO)
    if not norm:
        log.info("pncp_contratacoes.json.gz ausente: licitacoes_abertas não gerado", date=date_str)
        return {}
    doc = licitacoes_abertas.documento(norm, snapshot_date=date_str)
    licitacoes_abertas.gravar_atomico(destino, doc)
    log.info("licitacoes_abertas written", date=date_str, licitacoes=len(doc["licitacoes"]), suspensas=len(doc["suspensas"]), coletado_em=doc["coletado_em"])
    return {"licitacoes": len(doc["licitacoes"]), "suspensas": len(doc["suspensas"])}


def regravar_atual(base: Path, log) -> dict:
    """Estado atual a partir do normalizado mais recente (pelo `fetched_at`), como o coletor faz no fim da rodada."""
    raiz = base / "normalized"
    datas = sorted((p.name for p in raiz.iterdir() if p.is_dir() and (p / "summary" / NORMALIZADO).is_file()), reverse=True)[:3] if raiz.is_dir() else []
    docs = [d for d in (carregar_json_gz(raiz / x / "summary" / NORMALIZADO) for x in datas) if d]
    if not docs:
        log.info("nenhum normalizado de pncp_contratacoes: estado atual não gravado")
        return {}
    norm = max(docs, key=lambda d: d.get("fetched_at") or "")
    destino = licitacoes_abertas.gravar_atual(base, norm)
    log.info("licitacoes_abertas: estado atual gravado", arquivo=str(destino), coletado_em=norm.get("fetched_at"))
    return {"coletado_em": norm.get("fetched_at")}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Licitações de telecom com recebimento de propostas em aberto (PNCP)")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="regrava o arquivo da data mesmo se já existir")
    p.add_argument("--atual", action="store_true", help="regrava só o estado atual em cache/ a partir do normalizado mais recente")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    try:
        if a.atual:
            regravar_atual(base, log)
        else:
            publicar_licitacoes_abertas(base, a.date or today_str(), log, force=a.force)
    except Exception:
        log.exception("falha nas licitações com propostas em aberto")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
