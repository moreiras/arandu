# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
`receita_socios` — Sócios de empresas (dados abertos de CNPJ da Receita Federal), cruzados
com os CNPJs já cadastrados na base (outorgas SCM/SMP/STFC/SeAC da Anatel).

Fonte: compartilhamento público Nextcloud da Receita Federal/SERPRO, cujo link
fica em `collection.receita_federal.compartilhamento_url` de config/settings.yaml
(chegado a partir do link oficial em
https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros/cnpj).
O domínio antigo dadosabertos.rfb.gov.br/CNPJ/ ficou fora do ar (confirmado em
2026-09 a partir de três redes distintas) — se este link também parar de
funcionar, re-verificar a página oficial acima e trocar o link na configuração.

Estrutura: uma pasta por mês de referência (ex.: "2026-09/"), acessada via
WebDAV público do Nextcloud (autenticação HTTP Basic com o token do
compartilhamento como usuário e senha vazia). O mês mais recente é descoberto
dinamicamente (PROPFIND na raiz, maior nome "AAAA-MM"); dentro dele, os
arquivos de sócios (ex.: Socios0.zip..Socios9.zip — a quantidade de partes
varia por mês) também são listados dinamicamente, nunca supostos fixos.

Layout do CSV de sócios (";"-delimitado, latin-1, SEM cabeçalho — confirmado
em https://www.gov.br/receitafederal/dados/cnpj-metadados.pdf):
  0  cnpj_basico                    8 primeiros dígitos do CNPJ
  1  identificador_socio            1=Pessoa Jurídica, 2=Pessoa Física, 3=Estrangeiro
  2  nome_socio                     nome (PF) ou razão social (PJ)
  3  cnpj_cpf_socio                 CPF (3 primeiros + 2 DV ocultos pela RFB) ou CNPJ completo
  4  qualificacao_socio             código
  5  data_entrada_sociedade
  6  pais                           código do país (só sócio estrangeiro)
  7  representante_legal            CPF do representante legal
  8  nome_representante
  9  qualificacao_representante
  10 faixa_etaria                   código (1=0-12 anos ... 9=80+, 0=não se aplica)

Diferente dos demais coletores, este módulo NÃO baixa nem guarda o dump
inteiro em raw/: são vários GB de âmbito nacional, e o objetivo aqui é só
cruzar os sócios das empresas já presentes na base (SCM/SMP/STFC/SeAC deste
mesmo snapshot) — o resto é descartado em streaming, arquivo .zip por vez,
sem carregar o CSV inteiro em memória.

Entrada: o conjunto-alvo (CNPJs básicos) é a união de três origens (`core.universo_telecom.origens_do_alvo`), decisão M5 do mantenedor (2026-12-01):
         - `outorga`: chaves `by_cnpj` de normalized/{date}/summary/anatel_{scm,smp,stfc,seac}.json.gz;
         - `sici`: chaves de `cnpjs` de sici_acessos.json.gz;
         - `titular_asn`: `asns[].cnpj` de registro_br.json.gz;
         e, em profundidade 1, as `holding`: sócios PJ (identificador 1) do quadro das três origens cujo básico não está no alvo. As partes do dump
         ficam num diretório temporário durante a execução (baixadas uma vez, uma requisição por vez) para a SEGUNDA passada só das holdings novas;
         o diretório é apagado no fim, também se a coleta falhar. Não recursa além disso (sócias das holdings não entram). Fonte ausente gera aviso e
         não derruba a coleta; sem nenhum CNPJ nas três origens, a execução falha (não há o que cruzar).
Saída:   normalized/{date}/summary/receita_socios.json.gz, com `alvo_por_origem` (outorga, sici, titular_asn, holding: tamanho de cada origem,
         que podem se sobrepor), `holdings_segunda_passada` (candidatas e com quadro encontrado) e `holdings` (os CNPJs básicos da segunda passada).
         `by_cnpj_basico` traz também o quadro das holdings.

Uso:
    python -m sources.receita_socios.collect --date 2026-09-27
"""

from __future__ import annotations

import argparse
import base64
import csv
import io
import re
import shutil
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from core.common import (
    configure_logging,
    data_dir,
    load_settings,
    normalized_path,
    now_iso,
    today_str,
    write_json_gz,
)
from core.site import USER_AGENT
from core.universo_telecom import origens_do_alvo



def _compartilhamento() -> tuple[str, str]:
    """Base do Nextcloud e token do compartilhamento, a partir do link público configurado.

    Guardamos o link como a Receita o publica (`https://host/index.php/s/<token>`), não o token solto: o link muda de tempos em
    tempos e trocá-lo não pode exigir mexer no código."""
    url = (load_settings().get("collection", {}).get("receita_federal", {}) or {}).get("compartilhamento_url", "")
    partes = urlsplit(url)
    segmentos = [s for s in partes.path.split("/") if s]
    if partes.scheme != "https" or not partes.netloc or len(segmentos) < 2 or segmentos[-2] != "s":
        raise RuntimeError("collection.receita_federal.compartilhamento_url ausente ou fora do formato https://host/…/s/<token> "
                           "em config/settings.yaml")
    return f"{partes.scheme}://{partes.netloc}", segmentos[-1]


NEXTCLOUD_BASE, SHARE_TOKEN = _compartilhamento()
WEBDAV_ROOT = f"{NEXTCLOUD_BASE}/public.php/webdav/"

_DAV_NS = {"d": "DAV:"}
_PROPFIND_BODY = (
    '<?xml version="1.0"?>'
    '<d:propfind xmlns:d="DAV:"><d:prop><d:displayname/><d:resourcetype/></d:prop></d:propfind>'
)

def _webdav_auth_header() -> dict[str, str]:
    token_b64 = base64.b64encode(f"{SHARE_TOKEN}:".encode()).decode()
    return {"Authorization": f"Basic {token_b64}"}


def _propfind_children(client: httpx.Client, url: str) -> list[dict]:
    """Lista o conteúdo (depth=1) de uma pasta WebDAV do Nextcloud.

    Retorna [{"name", "is_dir"}, ...], sem incluir a própria pasta consultada.
    """
    resp = client.request(
        "PROPFIND", url,
        headers={**_webdav_auth_header(), "Depth": "1", "Content-Type": "application/xml"},
        content=_PROPFIND_BODY, timeout=30,
    )
    resp.raise_for_status()
    root = ET.fromstring(resp.text)

    children: list[dict] = []
    for i, response in enumerate(root.findall("d:response", _DAV_NS)):
        if i == 0:
            continue  # primeira entrada é a própria pasta consultada
        name = ""
        is_dir = False
        for propstat in response.findall("d:propstat", _DAV_NS):
            status = propstat.findtext("d:status", default="", namespaces=_DAV_NS)
            if "200" not in status:
                continue
            prop = propstat.find("d:prop", _DAV_NS)
            if prop is None:
                continue
            name = prop.findtext("d:displayname", default="", namespaces=_DAV_NS) or name
            if prop.find("d:resourcetype/d:collection", _DAV_NS) is not None:
                is_dir = True
        children.append({"name": name, "is_dir": is_dir})
    return children


def _discover_latest_month(client: httpx.Client, log) -> str:
    """Retorna a pasta de mês (AAAA-MM) mais recente disponível na raiz do dump."""
    children = _propfind_children(client, WEBDAV_ROOT)
    months = sorted(c["name"] for c in children
                     if c["is_dir"] and re.fullmatch(r"\d{4}-\d{2}", c["name"]))
    if not months:
        raise RuntimeError(f"Nenhuma pasta de mês (AAAA-MM) encontrada em {WEBDAV_ROOT}")
    latest = months[-1]
    log.info("mês mais recente do dump identificado", mes=latest, total_meses=len(months))
    return latest


def _list_socios_files(client: httpx.Client, month: str, log) -> list[str]:
    """Lista os arquivos de sócios (.zip) dentro da pasta do mês."""
    month_url = WEBDAV_ROOT + month + "/"
    children = _propfind_children(client, month_url)
    files = sorted(c["name"] for c in children
                    if not c["is_dir"] and "ocios" in c["name"].lower()
                    and c["name"].lower().endswith(".zip"))
    log.info("arquivos de sócios listados", mes=month, total=len(files))
    return files


def _download_to_tempfile(client: httpx.Client, url: str, log, tmpdir: Path | None = None) -> Path:
    tmp = tempfile.NamedTemporaryFile(suffix=".zip", delete=False, dir=str(tmpdir) if tmpdir else None)
    tmp_path = Path(tmp.name)
    try:
        with client.stream("GET", url, headers=_webdav_auth_header(), timeout=600) as resp:
            resp.raise_for_status()
            total = 0
            with tmp as f:
                for chunk in resp.iter_bytes(chunk_size=1024 * 1024):
                    f.write(chunk)
                    total += len(chunk)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise
    log.info("parte baixada", url=url, size_mb=round(total / 1_048_576, 1))
    return tmp_path


def _basico_do_socio_pj(cnpj_cpf: str) -> str | None:
    """CNPJ básico (8 dígitos) de um sócio pessoa jurídica. O campo traz os 8 dígitos; se vier o CNPJ completo (14), vale o prefixo."""
    d = "".join(c for c in (cnpj_cpf or "") if c.isdigit())
    return d[:8] if len(d) in (8, 14) else None


def _process_part(zip_path: Path, target_basicos: set[str],
                   by_cnpj_basico: dict[str, list[dict]], log, holdings: set[str] | None = None) -> int:
    """Extrai em streaming as linhas cujo cnpj_basico está no conjunto-alvo.

    Se `holdings` vier, acumula nele o CNPJ básico dos sócios PJ (identificador 1) das linhas casadas.
    Retorna o número de linhas casadas nesta parte.
    """
    matched = 0
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.namelist():
            if not member.lower().endswith((".csv", ".txt", "")):
                continue
            with zf.open(member) as raw, \
                 io.TextIOWrapper(raw, encoding="latin-1", newline="") as text:
                reader = csv.reader(text, delimiter=";")
                for row in reader:
                    if len(row) < 11:
                        continue
                    cnpj_basico = row[0].strip()
                    if cnpj_basico not in target_basicos:
                        continue
                    by_cnpj_basico.setdefault(cnpj_basico, []).append({
                        "identificador_socio": row[1].strip(),
                        "nome_socio": row[2].strip(),
                        "cnpj_cpf_socio": row[3].strip(),
                        "qualificacao_socio": row[4].strip(),
                        "data_entrada_sociedade": row[5].strip(),
                        "representante_legal": row[7].strip(),
                        "nome_representante": row[8].strip(),
                        "faixa_etaria": row[10].strip(),
                    })
                    matched += 1
                    if holdings is not None and row[1].strip() == "1":
                        b = _basico_do_socio_pj(row[3])
                        if b and b != cnpj_basico:
                            holdings.add(b)
    return matched


def run(date_str: str, base: Path, log) -> dict:
    """Duas passadas sobre as MESMAS partes (baixadas uma vez, apagadas no fim, também se falhar):

    1. alvo = outorgas ∪ SICI ∪ titulares de ASN (Registro.br); guarda o quadro e anota os sócios PJ cujo básico está fora do alvo;
    2. holdings = esses sócios PJ; guarda o quadro delas. Profundidade 1: as sócias das holdings não entram."""
    origens = origens_do_alvo(base, date_str, log)
    for nome, conj in origens.items():
        if not conj:
            log.warning("origem do alvo sem CNPJs", origem=nome, data=date_str)
    target_basicos: set[str] = set().union(*origens.values())
    if not target_basicos:
        raise RuntimeError(
            "Nenhum CNPJ base encontrado (SCM/SMP/STFC/SeAC, SICI ou titulares de ASN do Registro.br). "
            "Rode anatel_scm, anatel_smp, anatel_stfc, anatel_seac, anatel_sici e registro_br para esta data antes de receita_socios."
        )
    log.info("CNPJs-alvo carregados", total_cnpj_basicos=len(target_basicos), **{f"origem_{k}": len(v) for k, v in origens.items()})

    by_cnpj_basico: dict[str, list[dict]] = {}
    holdings_candidatas: set[str] = set()
    tmpdir_pai = base / "raw" / "_receita_tmp"
    tmpdir_pai.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix="socios_", dir=str(tmpdir_pai)))
    try:
        with httpx.Client(follow_redirects=True,
                           headers={"User-Agent": USER_AGENT}) as client:
            month = _discover_latest_month(client, log)
            file_names = _list_socios_files(client, month, log)
            if not file_names:
                raise RuntimeError(
                    f"Nenhum arquivo de sócios encontrado em {WEBDAV_ROOT}{month}/. "
                    "A estrutura do compartilhamento pode ter mudado — verifique manualmente."
                )
            partes: list[Path] = []
            for name in file_names:
                url = WEBDAV_ROOT + month + "/" + name
                log.info("processando parte", part=name)
                tmp_path = _download_to_tempfile(client, url, log, tmpdir)
                partes.append(tmp_path)
                matched = _process_part(tmp_path, target_basicos, by_cnpj_basico, log, holdings_candidatas)
                log.info("parte processada", part=name, linhas_casadas=matched)

        novas = holdings_candidatas - target_basicos
        com_quadro = 0
        if novas:
            log.info("segunda passada: holdings fora do alvo", holdings=len(novas))
            segunda: dict[str, list[dict]] = {}
            for caminho in partes:
                _process_part(caminho, novas, segunda, log)
            com_quadro = len(segunda)
            by_cnpj_basico.update(segunda)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)

    output = {
        "snapshot_date": date_str,
        "generated_at": now_iso(),
        "source_index": WEBDAV_ROOT,
        "dump_reference": month,
        "parts_processed": len(file_names),
        "target_cnpj_basicos": len(target_basicos),
        "alvo_por_origem": {"outorga": len(origens["outorga"]), "sici": len(origens["sici"]),
                            "titular_asn": len(origens["titular_asn"]), "holding": len(novas)},
        "holdings_segunda_passada": {"candidatas": len(novas), "com_quadro": com_quadro},
        "holdings": sorted(novas),
        "matched_cnpj_basicos": len(by_cnpj_basico),
        "by_cnpj_basico": by_cnpj_basico,
    }

    dst = normalized_path(base, date_str, "summary", "receita_socios.json.gz")
    write_json_gz(dst, output)
    log.info("receita_socios saved", path=str(dst),
             matched_cnpj_basicos=len(by_cnpj_basico), holdings=len(novas))
    return output


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="`receita_socios` — sócios (Receita Federal) das empresas já na base")
    parser.add_argument("--date", default=today_str())
    args = parser.parse_args(argv)

    log = configure_logging()
    base = data_dir()

    try:
        run(date_str=args.date, base=base, log=log)
    except httpx.HTTPStatusError as exc:
        log.error("http error", status=exc.response.status_code, url=str(exc.request.url))
        return 1
    except Exception:
        log.exception("unexpected error")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
