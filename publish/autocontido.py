# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Grava `published/<data>/interno/` (snapshot autocontido; formato e caminhos em `core/autocontido.py`).

Dois usos:

    python -m publish.autocontido --date AAAA-MM-DD                 # passo `interno` do pipeline, antes do manifesto
    python -m publish.autocontido --retropreencher --todas          # snapshots já publicados (aditivo)
    python -m publish.autocontido --retropreencher --date AAAA-MM-DD [--force]
    python -m publish.autocontido --migrar-historico                # move data/history/ para published/_historico/ (logo antes de reiniciar a API)
    python -m publish.autocontido --conferir                        # datas publicadas sem `interno/autocontido.json` (código 1 se houver)

No pipeline o passo roda antes do manifesto, então os arquivos entram nos checksums e na máscara de pessoa natural do fechamento, e o manifesto
ganha `autocontido`. No retropreenchimento o snapshot já está fechado: nada existente é reescrito (sem `--force`, o que já existe em
`interno/` fica), o `manifest.json` e os checksums não mudam, e o `interno/autocontido.json` (escrito por último) guarda o SHA-256 de cada arquivo
gravado, a origem e as lacunas. Lacuna é dado que não existe mais em lugar nenhum (o bruto já saiu e o armazém não tem a versão): a função que
dependia dele já não respondia antes.

Rode à mão pelo `scripts/arandu-exclusivo.sh`, no worker: o índice de pessoa natural lê o cadastro da Receita (dezenas de MB comprimidos).
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any, Callable, Optional

from core import autocontido as A
from core import pessoa_natural
from core.common import (codigo_valido, configure_logging, data_dir, migrar_historico, normalized_path, now_iso, published_path, raw_path,
                         today_str)
from core.cpf import mascarar_cpf_em

_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_GEO_SOURCE = re.compile(r"^(dbip-lite|geolite2)-(\d{4}-\d{2})$")
_MMDB = {"dbip-lite": ("dbip", "dbip-city-lite-{mes}.mmdb"), "geolite2": ("geolite2", "GeoLite2-City-{mes}.mmdb")}

#: campos do cadastro por ASN (`cnpj_geo`) que a API lê; o resto do registro (situação cadastral, CNAEs secundários, cache) não entra
CAMPOS_GEO_ORGS = ("cnpj", "name", "razao_social", "nome_fantasia", "uf", "uf_fonte", "sede_exterior", "municipio", "city", "codigo_municipio",
                   "codigo_municipio_ibge", "cnae_fiscal", "cnae_fiscal_descricao", "porte", "natureza_juridica", "codigo_natureza_juridica",
                   "descricao_tipo_de_logradouro", "logradouro", "numero", "complemento", "bairro", "cep", "lat", "lon", "geo_confidence", "geo_source")
CAMPOS_CONTATO_CADASTRO = ("email", "ddd_telefone_1", "ddd_telefone_2")


class Gravador:
    """Grava os arquivos de uma data e anota o que gravou, de onde e o que faltou."""

    def __init__(self, base: Path, date_str: str, log, *, retro: bool, force: bool):
        self.base, self.date, self.log, self.retro, self.force = base, date_str, log, retro, force
        self.arquivos: dict[str, dict] = {}
        self.lacunas: list[dict] = []
        self.mantidos: list[str] = []

    def _destino(self, rel: str) -> Optional[Path]:
        dst = A.caminho(self.base, self.date, rel)
        if self.retro and dst.exists() and not self.force:          # retropreenchimento nunca reescreve o publicado
            self.mantidos.append(rel)
            return None
        dst.parent.mkdir(parents=True, exist_ok=True)
        return dst

    def _anotar(self, rel: str, dst: Path, origem: str) -> None:
        h = hashlib.sha256()
        with open(dst, "rb") as f:
            for bloco in iter(lambda: f.read(1 << 20), b""):
                h.update(bloco)
        self.arquivos[rel] = {"sha256": h.hexdigest(), "bytes": dst.stat().st_size, "origem": origem}

    def bytes(self, rel: str, dados: bytes, origem: str) -> None:
        dst = self._destino(rel)
        if dst is None:
            return
        tmp = dst.with_name(dst.name + ".tmp")
        tmp.write_bytes(dados)
        os.replace(tmp, dst)
        self._anotar(rel, dst, origem)

    def json(self, rel: str, doc: Any, origem: str) -> None:
        texto = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        self.bytes(rel, gzip.compress(texto, compresslevel=6, mtime=0) if rel.endswith(".gz") else texto, origem)

    def copia(self, rel: str, src: Path, origem: Optional[str] = None) -> None:
        dst = self._destino(rel)
        if dst is None:
            return
        tmp = dst.with_name(dst.name + ".tmp")
        if src.name.endswith(".gz"):        # mesmo conteúdo, sem a hora do cabeçalho gzip: reexecutar grava os mesmos bytes (replay, checksums)
            tmp.write_bytes(gzip.compress(gzip.decompress(src.read_bytes()), compresslevel=6, mtime=0))
        else:
            shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
        self._anotar(rel, dst, origem or _rel_dados(self.base, src))

    def lacuna(self, item: str, motivo: str) -> None:
        self.lacunas.append({"item": item, "motivo": motivo})


def _rel_dados(base: Path, p: Path) -> str:
    try:
        return p.relative_to(base).as_posix()
    except ValueError:
        return p.as_posix()


def _ler(p: Path) -> Any:
    return A.ler(p) if p.is_file() else None


# ── partes ────────────────────────────────────────────────────────────────────────────────────

def _ptts(g: Gravador) -> None:
    """Rotas enxutas e índices do `bgp_ixp`, por PTT."""
    norm = normalized_path(g.base, g.date)
    achou = False
    for pasta in sorted(p for p in norm.iterdir() if p.is_dir() and p.name != "summary" and codigo_valido(p.name)) if norm.is_dir() else []:
        for afi in A.FAMILIAS:
            rotas = pasta / f"routes-{afi}.json.gz"
            if rotas.is_file():
                achou = True
                doc = _ler(rotas) or {}
                g.json(f"ptt/{pasta.name}/{A.ROTAS.format(afi=afi)}", A.compactar_rotas(doc.get("routes") or []), _rel_dados(g.base, rotas))
            for modelo in A.INDICES_PTT:
                nome = modelo.format(afi=afi)
                if (pasta / nome).is_file():
                    achou = True
                    g.copia(f"ptt/{pasta.name}/{nome}", pasta / nome)
    if not achou:
        g.lacuna("ptt", f"sem rotas nem índices dos PTTs em normalized/{g.date}/")


def _membros_do_armazem(base: Path, date_str: str) -> tuple[Optional[Path], Optional[str]]:
    """Pasta `raw/` da versão do `ixbr_api` que o snapshot usou: a citada em `sources[]` do manifesto ou, sem ela, a mais recente até a data."""
    raiz = base / "sources" / "ixbr_api"
    if not raiz.is_dir():
        return None, None
    manifesto = _ler(published_path(base, date_str, "manifest.json")) or {}
    citada = next((f.get("as_of") for f in manifesto.get("sources") or [] if isinstance(f, dict) and f.get("id") == "ixbr_api"), None)
    versoes = sorted(v.name for v in raiz.iterdir() if v.is_dir() and _DATA.match(v.name))
    escolha = citada if citada in versoes else next((v for v in reversed(versoes) if v <= date_str), None)
    if escolha is None:
        return None, None
    return raiz / escolha / "data" / "raw", escolha


def _membros(g: Gravador) -> None:
    raw = raw_path(g.base, g.date)
    arquivos = {p.parent.name: p for p in sorted(raw.glob("*/ixbr_members.json"))} if raw.is_dir() else {}
    origem = f"raw/{g.date}/<ptt>/ixbr_members.json"
    if not arquivos:
        pasta, versao = _membros_do_armazem(g.base, g.date)
        if pasta is not None and pasta.is_dir():
            arquivos = {p.parent.name: p for p in sorted(pasta.glob("*/ixbr_members.json"))}
            origem = f"sources/ixbr_api/{versao}/data/raw/<ptt>/ixbr_members.json"
    membros: dict[str, list[int]] = {}
    for ptt, arq in arquivos.items():
        if not codigo_valido(ptt):
            continue
        doc = _ler(arq) or {}
        membros[ptt] = sorted({int(m["asn"]) for m in doc.get("members") or [] if m.get("asn")})
    if not membros:
        g.lacuna("ptt/membros", "cadastro de membros do IX.br ausente: nem o bruto da data nem uma versão do armazém até a data")
        return
    g.json(A.MEMBROS, {"snapshot_date": g.date, "membros": membros}, origem)


def _tabela_global(g: Gravador) -> None:
    resumo = normalized_path(g.base, g.date, "summary")
    for rel in A.TABELA_GLOBAL:
        src = resumo / rel.split("/", 1)[1]
        if src.is_file():
            g.copia(rel, src)
        else:
            g.lacuna(rel, f"normalized/{g.date}/summary/{src.name} ausente")
    reg = _ler(resumo / "registro_br.json.gz")
    if isinstance(reg, dict):
        g.json(A.REGISTRO_BR, {"snapshot_date": g.date,
                               "asns": [{"asn": a.get("asn"), "prefixes_v4": a.get("prefixes_v4") or []} for a in reg.get("asns") or []]},
               f"normalized/{g.date}/summary/registro_br.json.gz")
    else:
        g.lacuna(A.REGISTRO_BR, f"normalized/{g.date}/summary/registro_br.json.gz ausente")


def _indice_pessoa_natural(g: Gravador) -> pessoa_natural.Indice:
    idx = pessoa_natural.indice_do_snapshot(g.base, g.date)
    g.json(A.PESSOA_NATURAL, {"snapshot_date": g.date, **idx.para_dict()}, f"normalized/{g.date}/summary/ (Receita, cadastro por ASN, outorgas, nomes)")
    return idx


def _orgs(g: Gravador, idx: pessoa_natural.Indice) -> None:
    """Cadastro por ASN já com a máscara de CPF e a regra de pessoa natural (a leitura não depende delas); os contatos vão à parte."""
    src = normalized_path(g.base, g.date, "summary", "geo_orgs.json.gz")
    doc = _ler(src)
    if not isinstance(doc, dict):
        g.lacuna(A.GEO_ORGS, f"normalized/{g.date}/summary/geo_orgs.json.gz ausente")
        return
    orgs, contatos = {}, {}
    for chave, org in (doc.get("orgs") or {}).items():
        if not isinstance(org, dict):
            continue
        orgs[chave] = {k: org[k] for k in CAMPOS_GEO_ORGS if k in org}
        c = {k: org[k] for k in CAMPOS_CONTATO_CADASTRO if org.get(k)}
        if c:
            contatos[chave] = c
    projetado = pessoa_natural.aplicar(mascarar_cpf_em({"snapshot_date": g.date, "orgs": orgs}), idx)
    origem = f"normalized/{g.date}/summary/geo_orgs.json.gz"
    g.json(A.GEO_ORGS, projetado, origem)
    g.json(A.CONTATOS_CADASTRO, {"snapshot_date": g.date, "dado_de_contato": True, "contatos": contatos}, origem)


def _contatos(g: Gravador) -> None:
    resumo = normalized_path(g.base, g.date, "summary")
    pdb = _ler(resumo / "peeringdb_contacts.json.gz")
    if isinstance(pdb, dict):
        # Só POC `Public` (AUP do PeeringDB): o login do site é uma classe só e não honra a visibilidade `Users`; o resto nem é gravado
        publicos = {}
        for asn, cs in (pdb.get("contacts") or {}).items():
            cs = [c for c in cs or [] if isinstance(c, dict) and c.get("visible") == "Public"]
            if cs:
                publicos[asn] = cs
        g.json(A.CONTATOS_PEERINGDB, {**{k: v for k, v in pdb.items() if k != "contacts"}, "dado_de_contato": True, "visibilidade": "Public",
                                       "contacts": publicos}, f"normalized/{g.date}/summary/peeringdb_contacts.json.gz")
    else:
        g.lacuna(A.CONTATOS_PEERINGDB, f"normalized/{g.date}/summary/peeringdb_contacts.json.gz ausente")
    # RDAP: coleta contínua em rodízio; vale a leitura mais recente até a data, como a API fazia
    raiz = g.base / "normalized"
    datas = sorted((p.name for p in raiz.iterdir() if p.is_dir() and _DATA.match(p.name) and p.name <= g.date), reverse=True) if raiz.is_dir() else []
    arq = next((raiz / d / "summary" / "rdap_contatos.json.gz" for d in datas if (raiz / d / "summary" / "rdap_contatos.json.gz").is_file()), None)
    if arq is not None:
        g.copia(A.CONTATOS_RDAP, arq)
    else:
        g.lacuna(A.CONTATOS_RDAP, f"nenhuma leitura de rdap_contatos até {g.date}")


def _ipv4_eventos(g: Gravador) -> None:
    """Eventos do `delegated` com o Brasil num dos lados, até a data do snapshot (a pasta `data/ipv4/eventos/` cresce todo dia)."""
    pasta = g.base / "ipv4" / "eventos"
    arqs = sorted(pasta.glob("*.jsonl.gz")) if pasta.is_dir() else []
    if not arqs:
        g.lacuna(A.IPV4_EVENTOS, "data/ipv4/eventos/ ausente")
        return
    linhas = []
    for a in arqs:
        for e in A.ler_jsonl(a):
            if str(e.get("data") or "") <= g.date and ((e.get("de") or {}).get("cc") == "BR" or (e.get("para") or {}).get("cc") == "BR"):
                linhas.append(e)
    linhas.sort(key=lambda e: (e.get("data") or "", str(e.get("id") or "")))
    texto = "".join(json.dumps(e, ensure_ascii=False, separators=(",", ":")) + "\n" for e in linhas).encode("utf-8")
    g.bytes(A.IPV4_EVENTOS, gzip.compress(texto, compresslevel=6, mtime=0), "data/ipv4/eventos/*.jsonl.gz")


def escolher_mmdb(base: Path, date_str: str) -> tuple[Optional[Path], dict]:
    """A base de IP que o snapshot usou (`geo_source` do `prefix_geo`). Sem o arquivo do mês citado, a mais recente do mesmo fornecedor até
    aquele mês, marcada como aproximação (decisão do mantenedor em 2026-12-03 para as datas com GeoLite2 de 2026-11, que não existe mais)."""
    geo = _ler(normalized_path(base, date_str, "summary", "geo_prefixes.json.gz")) or {}
    citada = str(geo.get("geo_source") or "")
    m = _GEO_SOURCE.match(citada)
    if m:
        ordem = [m.group(1)]
        mes = m.group(2)
    else:                                       # snapshot sem `prefix_geo`: a base mais recente até o mês da data, DB-IP antes do GeoLite2
        ordem, mes = ["dbip-lite", "geolite2"], date_str[:7]
    for fornecedor in ordem:
        pasta, modelo = _MMDB[fornecedor]
        exato = base / "raw" / pasta / modelo.format(mes=mes)
        if exato.is_file():
            return exato, {"citada": citada or None, "fornecedor": fornecedor, "mes": mes, "aproximacao": not m}
        cand = sorted(p for p in (base / "raw" / pasta).glob(modelo.format(mes="*")) if p.name <= modelo.format(mes=mes))
        if cand:
            usado = cand[-1].name[len(modelo.split("{")[0]):-len(".mmdb")]
            return cand[-1], {"citada": citada or None, "fornecedor": fornecedor, "mes": usado, "aproximacao": True}
    return None, {"citada": citada or None}


def _geoip(g: Gravador) -> None:
    arq, meta = escolher_mmdb(g.base, g.date)
    if arq is None:
        g.lacuna(A.GEOIP, f"nenhuma base de IP em raw/dbip nem raw/geolite2 para {meta.get('citada') or g.date}")
        return
    rel = f"{A.GEOIP}/{arq.name}"
    g.copia(rel, arq)
    info = g.arquivos.get(rel) or {}
    g.json(A.GEOIP_META, {"snapshot_date": g.date, "arquivo": arq.name, "sha256": info.get("sha256"), "bytes": info.get("bytes"), **meta},
           _rel_dados(g.base, arq))


def _fontes_legado(g: Gravador) -> None:
    src = g.base / "catalog" / "snapshots" / f"{g.date}.json"
    if src.is_file():
        g.copia(A.FONTES_LEGADO, src)


PARTES: tuple[tuple[str, Callable], ...] = (
    ("ptt", _ptts), ("membros", _membros), ("tabela_global", _tabela_global), ("contatos", _contatos), ("ipv4", _ipv4_eventos),
    ("geoip", _geoip), ("fontes_legado", _fontes_legado),
)


def gravar(base: Path, date_str: str, log, *, retro: bool = False, force: bool = False) -> dict:
    """Grava `interno/` da data e devolve o conteúdo do `interno/autocontido.json`."""
    pub = published_path(base, date_str)
    if retro and not (pub / "manifest.json").is_file():
        raise SystemExit(f"{date_str}: snapshot sem manifest.json; o retropreenchimento só completa snapshots publicados")
    if retro and A.sidecar(base, date_str) and not force:
        log.info("interno: já retropreenchido", date=date_str)
        return A.sidecar(base, date_str) or {}
    g = Gravador(base, date_str, log, retro=retro, force=force)
    idx = _indice_pessoa_natural(g)
    _orgs(g, idx)
    for _, parte in PARTES:
        parte(g)
    doc = {"versao": A.VERSAO, "snapshot_date": date_str, "generated_at": now_iso(),
           "modo": "retropreenchimento" if retro else "publicacao",
           "arquivos": dict(sorted(g.arquivos.items())), "lacunas": g.lacunas, "mantidos": sorted(g.mantidos)}
    dst = A.caminho(base, date_str, A.SIDECAR)
    tmp = dst.with_name(dst.name + ".tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, dst)
    log.info("interno gravado", date=date_str, arquivos=len(g.arquivos), lacunas=[x["item"] for x in g.lacunas], modo=doc["modo"])
    return doc


def datas_publicadas(base: Path) -> list[str]:
    pub = base / "published"
    return sorted(p.name for p in pub.iterdir() if p.is_dir() and _DATA.match(p.name) and (p / "manifest.json").is_file()) if pub.is_dir() else []


def sem_interno(base: Path) -> list[str]:
    """Datas publicadas sem `interno/autocontido.json` (a API não acha nelas o que lê em tempo de execução)."""
    return [d for d in datas_publicadas(base) if A.sidecar(base, d) is None]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Snapshot autocontido: grava published/<data>/interno/")
    p.add_argument("--date", action="append", help="data do snapshot (repetível)")
    p.add_argument("--retropreencher", action="store_true", help="completa snapshots já publicados (aditivo; não toca no manifesto)")
    p.add_argument("--todas", action="store_true", help="com --retropreencher: todas as datas publicadas")
    p.add_argument("--migrar-historico", action="store_true",
                   help="move data/history/ para published/_historico/; a API antiga lê a pasta antiga e a nova lê a nova: rode logo antes de reiniciar")
    p.add_argument("--force", action="store_true", help="com --retropreencher: regrava o que já existe em interno/")
    p.add_argument("--conferir", action="store_true", help="lista as datas publicadas sem interno/ (código 1 se houver)")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    if a.migrar_historico:
        log.info("histórico", movido=migrar_historico(base))
        return 0
    if a.conferir:
        faltam = sem_interno(base)
        print(json.dumps({"sem_interno": faltam}, ensure_ascii=False))
        return 1 if faltam else 0
    if a.retropreencher:
        if a.todas:
            datas = datas_publicadas(base)
        else:
            datas = a.date or []
        if not datas:
            p.error("--retropreencher pede --date ou --todas")
        rc = 0
        for d in datas:
            try:
                gravar(base, d, log, retro=True, force=a.force)
            except Exception:                   # uma data com problema não impede as demais; o código de saída avisa
                log.exception("retropreenchimento falhou", date=d)
                rc = 1
        return rc
    for d in a.date or [today_str()]:
        gravar(base, d, log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
