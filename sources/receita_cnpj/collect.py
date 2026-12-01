# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
Cadastro das empresas de telecom (dados abertos do CNPJ da Receita Federal).

Mesma pasta mensal do `receita_socios` (compartilhamento Nextcloud em arquivos.receitafederal.gov.br), com `Estabelecimentos*`, `Empresas*`, `Simples` e as
tabelas de apoio (`Municipios`, `Naturezas`, `Cnaes`). A coleta é autorizada pelo mantenedor, apesar do `robots.txt` do host (`Disallow: /`), com as
condições da decisão: `User-Agent` identificado, UMA requisição por vez, pausa entre downloads e só os arquivos do mês corrente.

São ~7,5 GB por mês (Estabelecimentos 5,8 GB em 10 partes, Empresas 1,4 GB, Simples 0,3 GB). Nada vai inteiro para `raw/`: cada parte é baixada para um arquivo temporário
em `data/raw/_receita_tmp/`, lida em fluxo (sem carregar o CSV na memória) e apagada. Só fica o recorte:

  * Estabelecimentos: os de CNPJs das outorgas (SCM, SMP, STFC, SeAC), do SICI, dos titulares de ASN do Registro.br e das holdings sócias (lidas do
    `receita_socios` da mesma data), e todo o que tem CNAE 61 principal ou secundário (`core.receita_cnpj`);
  * Empresas e Simples: os CNPJs básicos desses estabelecimentos.

Contato e endereço (decisão M4 do mantenedor, 2026-12-01): cada estabelecimento guardado com contato leva `em`, `t` e `en` (ver `core.receita_cnpj`),
inclusive de pessoa natural, num arquivo à parte (`receita_cnpj_contatos.json.gz`, com `c` e `m` para casar com o estabelecimento), que só o
`vinculos_contato` lê. Ficam SÓ no normalizado: nunca em `published/`, API nem MCP (a regra de "dado pessoal em bruto não é gravado" tem aqui a exceção
registrada no catálogo). Empresário individual (natureza 213-5) segue sem razão social e sem nome fantasia.

`contatos_frequencia`: quantas empresas, em TODA a Receita (qualquer setor), usam cada e-mail, domínio de e-mail, telefone e endereço
(`CEP|LOGRADOURO|NUMERO`) que aparece nos estabelecimentos guardados. Para isso TODAS as linhas de Estabelecimentos são interpretadas, e as chaves vão a um
count-min sketch (`core.count_min`; largura e profundidade em `config/vinculos.yaml`, seção `receita`), que só superestima: um contato parece mais
frequente do que é e liga menos (erro na direção segura). A contagem é por estabelecimento, descontando as repetições consecutivas da mesma empresa (as linhas
de um CNPJ básico vêm juntas); filiais separadas por outra empresa, ou em outra parte, ainda superestimam, também na direção segura.
Custo medido em 2026-12-01 num arquivo sintético de 1 milhão de linhas (`scripts/medir_contagem_receita.py`, Mac, um núcleo): só filtrar o recorte, ~0,8 milhão de linhas/s;
com a contagem (interpretar a linha por `split`, montar as chaves e atualizar o sketch), ~0,1 milhão de linhas/s, ou seja, ~10 minutos de CPU a cada 60 milhões de
linhas (o dump real tem da ordem disso), sem contar o download (que domina). Memória: o sketch (3 × 2^28 bytes = 768 MiB) mais o recorte guardado, que fica
em texto JSON por registro (`_Recorte`) e é gravado em fluxo (`_gravar`), sem montar o documento inteiro.

Limite assumido: a seleção do recorte é UMA passada pelos Estabelecimentos. Uma filial de CNAE diferente de 61 de uma empresa que só se revela telecom por outro
estabelecimento, e que não está no universo, não entra.

Entrada:  normalized/{date}/summary/anatel_{scm,smp,stfc,seac}.json.gz, sici_acessos.json.gz, registro_br.json.gz e receita_socios.json.gz (`holdings`). Fonte ausente gera
          aviso; sem nenhuma, só vale o CNAE 61. A etapa roda depois de `registro_br` e `receita_socios` (entradas no catálogo).
Saída:    normalized/{date}/summary/receita_cnpj.json.gz (cadastro) e receita_cnpj_contatos.json.gz (contato, endereço e `contatos_frequencia`; interno)

Uso:
    python -m sources.receita_cnpj.collect --date 2026-11-07 [--force]
"""
from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from typing import Optional

import httpx

from core import contatos, receita_cnpj as rc
from core.common import configure_logging, data_dir, normalized_path, now_iso, read_json_gz, today_str
from core.count_min import CountMin
from core.universo_telecom import origens_do_alvo
from core.vinculos import carregar_config
from sources.receita_socios.collect import WEBDAV_ROOT, _discover_latest_month, _propfind_children, _webdav_auth_header
from core.site import USER_AGENT

PAUSA_S = float(os.environ.get("RECEITA_PAUSA_S", "2"))          # entre downloads: uma requisição por vez e respiro para o servidor
ESQUEMA = 3                                                      # 3: contato e endereço em ARQ_CONTATOS; 2: dentro deste arquivo; 1: sem contato. Esquema antigo é refeito
ARQ_CONTATOS = "receita_cnpj_contatos.json.gz"


def _js(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


class _Recorte:
    """O recorte guardado como texto JSON por registro, não como dict: ~0,3 KiB por estabelecimento em vez de ~1,9 KiB. Medido em 2026-12-01 com o
    dump de 2026-11: 728 mil estabelecimentos ocupavam 1,4 GiB em dicts, que somados ao sketch (768 MiB) e às empresas levavam a coleta ao teto de
    3 GiB do worker. O contato fica separado do resto desde a leitura, porque vai para outro arquivo."""

    def __init__(self) -> None:
        self.estab: dict[str, list[str]] = {}
        self.contatos: dict[str, list[str]] = {}
        self.cnaes: set[str] = set()

    def guardar(self, row: list[str]) -> None:
        e = rc.estabelecimento(row)
        cont = {k: e.pop(k) for k in rc.CAMPOS_DE_CONTATO if k in e}
        basico = row[rc.E_BASICO].strip()
        self.estab.setdefault(basico, []).append(_js(e))
        self.cnaes.update([e["p"], *e["x"]])
        if cont:
            self.contatos.setdefault(basico, []).append(_js({"c": e["c"], "m": e["m"], **cont}))

    def sem_nome_fantasia(self, basicos: set[str]) -> None:
        for b in basicos & set(self.estab):
            self.estab[b] = [_js({k: v for k, v in json.loads(x).items() if k != "n"}) for x in self.estab[b]]


def _gravar(dst: Path, cabecalho: dict, brutos: dict[str, dict]) -> None:
    """Grava `cabecalho` com as chaves de `brutos`, cujos valores já são texto JSON (um texto, ou uma lista de textos que vira um array), sem montar o
    documento inteiro na memória. Escrita atômica: arquivo temporário e `os.replace`."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        inicio = json.dumps(cabecalho, ensure_ascii=False)
        f.write(inicio[:-1])
        sep = ", " if cabecalho else ""
        for chave, valores in brutos.items():
            f.write(sep + json.dumps(chave) + ": {")
            sep = ", "
            for i, (k, v) in enumerate(valores.items()):
                f.write(("," if i else "") + json.dumps(k) + ":" + (v if isinstance(v, str) else "[" + ",".join(v) + "]"))
            f.write("}")
        f.write("}")
    os.replace(tmp, dst)


def _universo(base: Path, date_str: str, log) -> tuple[set[str], dict[str, int]]:
    """CNPJs básicos (8 dígitos) do universo e o tamanho de cada origem: outorgas, SICI, titulares de ASN e holdings sócias."""
    origens = origens_do_alvo(base, date_str, log)
    p = normalized_path(base, date_str, "summary", "receita_socios.json.gz")
    if p.exists():
        origens["holding"] = {h for h in ((read_json_gz(p) or {}).get("holdings") or []) if isinstance(h, str) and len(h) == 8}
    else:
        log.warning("receita_socios ausente: holdings sócias fora do universo", data=date_str)
        origens["holding"] = set()
    return set().union(*origens.values()), {k: len(v) for k, v in origens.items()}


def _novo_sketch() -> CountMin:
    cfg = (carregar_config().get("receita") or {})
    return CountMin(int(cfg.get("sketch_largura_log2", 28)), int(cfg.get("sketch_profundidade", 3)))


def _arquivos(client: httpx.Client, mes: str, log) -> dict[str, list[str]]:
    """Arquivos do mês por prefixo (a quantidade de partes varia de um mês para outro: nunca fixa)."""
    nomes = [c["name"] for c in _propfind_children(client, f"{WEBDAV_ROOT}{mes}/") if not c["is_dir"] and c["name"].lower().endswith(".zip")]
    por = {p: sorted(n for n in nomes if n.lower().startswith(p.lower())) for p in ("Estabelecimentos", "Empresas", "Simples", "Municipios", "Naturezas", "Cnaes")}
    log.info("arquivos do mês", mes=mes, **{k: len(v) for k, v in por.items()})
    return por


def _baixar(client: httpx.Client, url: str, tmpdir: Path, log) -> Path:
    tmpdir.mkdir(parents=True, exist_ok=True)
    fd, caminho = tempfile.mkstemp(suffix=".zip", dir=str(tmpdir))
    total = 0
    with os.fdopen(fd, "wb") as f, client.stream("GET", url, headers=_webdav_auth_header(), timeout=900) as r:
        r.raise_for_status()
        for chunk in r.iter_bytes(chunk_size=1024 * 1024):
            f.write(chunk)
            total += len(chunk)
    log.info("parte baixada", url=url, mb=round(total / 1_048_576, 1))
    return Path(caminho)


def _linhas(zip_path: Path):
    """Linhas (listas de campos) de todos os CSV do ZIP, em fluxo. Latin-1, `;`, aspas."""
    with zipfile.ZipFile(zip_path) as zf:
        for membro in zf.namelist():
            with zf.open(membro) as bruto, io.TextIOWrapper(bruto, encoding="latin-1", newline="") as texto:
                yield from csv.reader(texto, delimiter=";")


def _tabela(client: httpx.Client, mes: str, nome: str, tmpdir: Path, log) -> dict[str, str]:
    """Tabela de apoio (código;descrição), pequena."""
    caminho = _baixar(client, f"{WEBDAV_ROOT}{mes}/{nome}", tmpdir, log)
    try:
        return {r[0].strip(): r[1].strip() for r in _linhas(caminho) if len(r) >= 2}
    finally:
        caminho.unlink(missing_ok=True)


def _campos(linha: str) -> Optional[list[str]]:
    """Campos de uma linha de Estabelecimentos por `split` (bem mais rápido que o `csv`): todos vêm entre aspas, separados por `";"`.
    Devolve None se o formato não bate (então o chamador usa o `csv`)."""
    linha = linha.rstrip("\r\n")
    if len(linha) < 2 or linha[0] != '"' or linha[-1] != '"':
        return None
    row = linha[1:-1].split('";"')
    return row if len(row) == rc.E_COLUNAS else None


def _estabelecimentos(caminho: Path, universo: set[str], achados: _Recorte, sketch: Optional[CountMin] = None) -> tuple[int, int]:
    """Lê uma parte, conta os contatos de TODAS as linhas no `sketch` e guarda o recorte. Devolve (linhas lidas, linhas guardadas).

    Guarda se o CNPJ básico está no universo ou se há CNAE 61 (principal ou secundário). Cada chave de contato é contada uma vez por empresa
    enquanto as linhas do mesmo CNPJ básico vêm seguidas."""
    lidas = guardadas = 0
    ultimo = None
    vistos: set[str] = set()
    with zipfile.ZipFile(caminho) as zf:
        for membro in zf.namelist():
            with zf.open(membro) as bruto, io.TextIOWrapper(bruto, encoding="latin-1", newline="") as texto:
                for linha in texto:
                    lidas += 1
                    row = _campos(linha)
                    if row is None:
                        row = next(csv.reader([linha], delimiter=";"), [])
                        if len(row) < rc.E_COLUNAS:
                            continue
                    basico = row[rc.E_BASICO]
                    if sketch is not None:
                        if basico != ultimo:
                            vistos.clear()
                            ultimo = basico
                        for tipo, valor in rc.chaves_de_contato(row):
                            k = tipo + "|" + valor
                            if k not in vistos:
                                vistos.add(k)
                                sketch.adicionar(k)
                    if basico not in universo and not rc.eh_telecom(row[rc.E_CNAE], rc.cnaes_secundarios(row[rc.E_CNAE_SEC])):
                        continue
                    achados.guardar(row)
                    guardadas += 1
    return lidas, guardadas


def _frequencias(achados: _Recorte, sketch: CountMin) -> dict[str, dict[str, int]]:
    """`contatos_frequencia`: estimativa (nunca menor que a real, até 255) de empresas por valor, só para os valores dos estabelecimentos guardados."""
    out: dict[str, dict[str, int]] = {"email": {}, "dominio": {}, "telefone": {}, "endereco": {}}
    for ests in achados.contatos.values():
        for e in map(json.loads, ests):
            valores: list[tuple[str, str]] = []
            if e.get("em"):
                valores.append(("email", e["em"]))
                d = rc.dominio_do_email(e["em"])
                if d:
                    valores.append(("dominio", d))
            valores.extend(("telefone", c) for c in (contatos.telefone(t) for t in e.get("t", [])) if c)
            en = e.get("en") or {}
            ch = rc.chave_endereco(en.get("cep", ""), en.get("lg", ""), en.get("nu", ""))
            if ch:
                valores.append(("endereco", ch))
            for tipo, v in valores:
                if v not in out[tipo]:
                    out[tipo][v] = sketch.estimar(tipo + "|" + v)
    return out


def _recorte(client: httpx.Client, mes: str, nomes: list[str], basicos: set[str], tmpdir: Path, log, montar) -> dict[str, str]:
    """Empresas ou Simples: só os CNPJs básicos dos estabelecimentos guardados (cada registro já como texto JSON, ver `_Recorte`)."""
    out: dict[str, str] = {}
    for i, nome in enumerate(nomes):
        if i:
            time.sleep(PAUSA_S)
        caminho = _baixar(client, f"{WEBDAV_ROOT}{mes}/{nome}", tmpdir, log)
        try:
            for r in _linhas(caminho):
                if len(r) >= 7 and r[0].strip() in basicos:
                    out[r[0].strip()] = _js(montar(r))
        finally:
            caminho.unlink(missing_ok=True)
        log.info("parte lida", parte=nome, guardados=len(out))
    return out


def _resumo(doc: dict) -> dict:
    return {k: doc.get(k) for k in ("esquema", "dump_reference", "linhas_lidas", "estabelecimentos_guardados", "empresas")}


def run(date_str: str, base: Path, log, force: bool = False) -> dict:
    """Grava `receita_cnpj.json.gz` e `receita_cnpj_contatos.json.gz` e devolve um resumo (não o documento, que pesa GiB na memória)."""
    dst = normalized_path(base, date_str, "summary", "receita_cnpj.json.gz")
    dst_contatos = normalized_path(base, date_str, "summary", ARQ_CONTATOS)
    universo, origens = _universo(base, date_str, log)
    tmpdir = base / "raw" / "_receita_tmp"
    with httpx.Client(follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        mes = _discover_latest_month(client, log)
        if dst.exists() and dst_contatos.exists() and not force:
            anterior = read_json_gz(dst) or {}
            if anterior.get("dump_reference") == mes and anterior.get("esquema") == ESQUEMA:
                log.info("mês já coletado; use --force para repetir", mes=mes)
                return _resumo(anterior)
        arqs = _arquivos(client, mes, log)
        if not arqs["Estabelecimentos"] or not arqs["Empresas"]:
            raise RuntimeError(f"Estabelecimentos ou Empresas ausentes em {WEBDAV_ROOT}{mes}/: a estrutura do compartilhamento pode ter mudado")
        municipios = _tabela(client, mes, arqs["Municipios"][0], tmpdir, log) if arqs["Municipios"] else {}
        cnaes_arq = _tabela(client, mes, arqs["Cnaes"][0], tmpdir, log) if arqs["Cnaes"] else {}
        naturezas = _tabela(client, mes, arqs["Naturezas"][0], tmpdir, log) if arqs["Naturezas"] else {}
        achados = _Recorte()
        sketch = _novo_sketch()
        lidas = guardadas = 0
        try:
            for nome in arqs["Estabelecimentos"]:
                time.sleep(PAUSA_S)
                caminho = _baixar(client, f"{WEBDAV_ROOT}{mes}/{nome}", tmpdir, log)
                try:
                    a, b = _estabelecimentos(caminho, universo, achados, sketch)
                finally:
                    caminho.unlink(missing_ok=True)
                lidas, guardadas = lidas + a, guardadas + b
                log.info("estabelecimentos lidos", parte=nome, linhas=a, guardadas=b, empresas=len(achados.estab))
            # o sketch sai da memória antes de Empresas e Simples: só as frequências dos contatos guardados ficam
            frequencia = _frequencias(achados, sketch)
            contagem = {"metodo": "count-min sketch, só superestima; por empresa onde as linhas do CNPJ vêm seguidas", "largura": sketch.largura,
                        "profundidade": sketch.profundidade, "teto": 255}
            del sketch
            basicos = set(achados.estab)
            time.sleep(PAUSA_S)
            empresas = _recorte(client, mes, arqs["Empresas"], basicos, tmpdir, log, rc.empresa)
            time.sleep(PAUSA_S)
            simples = _recorte(client, mes, arqs["Simples"], basicos, tmpdir, log, rc.simples)
        finally:
            for f in tmpdir.glob("*.zip"):
                f.unlink(missing_ok=True)
    # empresário individual: o nome fantasia também é o da pessoa
    achados.sem_nome_fantasia({b for b, e in empresas.items() if json.loads(e).get("nat") == rc.NATUREZA_EI})
    comum = {"snapshot_date": date_str, "generated_at": now_iso(), "fonte": "Receita Federal — dados abertos do CNPJ", "dump_reference": mes, "fonte_url": WEBDAV_ROOT}
    # Contato e endereço (M4) num arquivo só deles: só `vinculos_contato` o lê, e os demais leitores do cadastro não carregam ~1 GiB que não usam.
    _gravar(dst_contatos, {"esquema": ESQUEMA, **comum, "uso": "interno: só o casamento de vínculos (sources/vinculos_contato); nunca published/, API nem MCP",
                           "contatos_frequencia": frequencia, "contagem": contagem}, {"contatos": achados.contatos})
    del frequencia
    cabecalho = {
        "esquema": ESQUEMA, **comum,
        "universo_cnpjs_basicos": len(universo), "universo_por_origem": origens, "linhas_lidas": lidas, "estabelecimentos_guardados": guardadas, "empresas": len(achados.estab),
        "municipios_rfb": municipios, "naturezas": naturezas,
        "cnaes": {c: cnaes_arq[c] for c in sorted(achados.cnaes) if c in cnaes_arq}, "arquivo_contatos": ARQ_CONTATOS,
    }
    _gravar(dst, cabecalho, {"empresa": empresas, "simples": simples, "estabelecimentos": achados.estab})
    log.info("receita_cnpj gravado", caminho=str(dst), contatos=str(dst_contatos), empresas=len(achados.estab), estabelecimentos=guardadas, linhas=lidas)
    return _resumo(cabecalho)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Cadastro de telecom (CNPJ, Receita Federal)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="coleta de novo mesmo que o mês já tenha sido coletado")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        run(a.date, data_dir(), log, force=a.force)
    except httpx.HTTPStatusError as exc:
        log.error("http error", status=exc.response.status_code, url=str(exc.request.url))
        return 1
    except Exception:
        log.exception("unexpected error")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
