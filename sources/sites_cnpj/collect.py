# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""CNPJ publicado na página inicial dos sites das empresas (rodapé) e redirecionamento de domínio, em rodízio lento.

Para cada domínio corporativo (e-mails das outorgas, contatos RDAP de ASN e website do PeeringDB; `core.dominios.universo_dominios`) lê **só a
página inicial** (`/`): https e, se a conexão falhar, http. Regras de cortesia, todas verificadas nos testes:

- `robots.txt` de cada host é lido antes (e guardado na memória da rodada, por host); se proíbe `/` para o nosso agente, a página não é baixada
  (`robots_proibe`). `robots.txt` com 5xx, 401/403 ou sem resposta: não baixa (`robots_indisponivel`); 404/410: livre (RFC 9309);
- uma requisição por vez, no máximo uma a cada `SITES_INTERVALO_S` (1,5 s; mínimo 1 s) contando também as do `robots.txt`, `User-Agent`
  identificado, tempo curto por requisição e no máximo `SITES_MAX_BYTES` (1 MiB) lidos por página;
- redirecionamentos seguidos à mão (até 4), conferindo o `robots.txt` do host de cada salto; o host final é registrado;
- orçamento de domínios e de tempo por execução; 25 falhas de rede seguidas encerram a rodada (queda de rede, não de site).

Guarda só: domínio, data, host final e domínio final do redirecionamento, CNPJs de DV válido (regex `\\b\\d{2}\\.?\\d{3}\\.?\\d{3}/?\\d{4}-?\\d{2}\\b`;
sem pontuação só depois da palavra "CNPJ") e situação. Nenhum conteúdo da página, nenhum título, nenhuma URL completa. A fatia lida é a do início
do documento: rodapé além do limite de bytes não é visto (cobertura declarada em `status`).

Estado do rodízio: o `sites_cnpj.json.gz` da rodada anterior; os nunca lidos vêm primeiro, depois os de leitura mais antiga, e o lido há menos
de `SITES_MIN_IDADE_DIAS` (30) não volta.

Normalizado: data/normalized/{date}/summary/sites_cnpj.json.gz (interno: nunca em `published/`).

Uso:
    python -m sources.sites_cnpj.collect --date 2026-12-01 [--dominios 400] [--intervalo 1.5]
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from core import dominios as dom
from core import rodizio
from core.common import configure_logging, data_dir, normalized_path, now_iso, today_str, write_json_gz
from core.site import USER_AGENT
from core.vinculos import carregar_config

HEADERS = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1"}
AGENTE = USER_AGENT.split("/", 1)[0]
INTERVALO_S = 1.5
INTERVALO_MIN_S = 1.0
DOMINIOS_POR_EXECUCAO = 400
TEMPO_MAX_S = 3 * 3600
MIN_IDADE_DIAS = 30
MAX_BYTES = 1024 * 1024
MAX_BYTES_ROBOTS = 256 * 1024
MAX_SALTOS = 4
FALHAS_SEGUIDAS_MAX = 25
CHECKPOINT_A_CADA = 50
TIMEOUT = httpx.Timeout(10.0, connect=5.0)
ARQUIVO = "sites_cnpj.json.gz"


def _pedido(client: httpx.Client, url: str, lim: rodizio.Limitador, limite_bytes: int) -> tuple[int, Optional[str], str, bytes]:
    """Um GET, respeitando o intervalo mínimo: (status, Location, Content-Type, até `limite_bytes` do corpo). Levanta `httpx.HTTPError`."""
    lim.esperar()
    with client.stream("GET", url) as r:
        corpo = bytearray()
        if r.status_code == 200:
            for pedaco in r.iter_bytes():
                corpo += pedaco
                if len(corpo) >= limite_bytes:
                    del corpo[limite_bytes:]
                    break
        return r.status_code, r.headers.get("location"), r.headers.get("content-type") or "", bytes(corpo)


def _origem(url: str) -> str:
    p = urlsplit(url)
    return f"{p.scheme}://{p.netloc}"


class Robots:
    """`robots.txt` por origem (esquema + host), lido uma vez por rodada. `permite(url)`: True, False (proibido) ou None (indisponível: não baixar)."""

    def __init__(self, client: httpx.Client, lim: rodizio.Limitador):
        self.client, self.lim = client, lim
        self._cache: dict[str, tuple[Optional[RobotFileParser], Optional[str]]] = {}

    def permite(self, url: str) -> Optional[bool]:
        origem = _origem(url)
        if origem not in self._cache:
            self._cache[origem] = self._ler(origem)
        rp, indisponivel = self._cache[origem]
        if indisponivel:
            return None
        return True if rp is None else rp.can_fetch(AGENTE, url)

    def sem_rede(self, url: str) -> bool:
        """O `robots.txt` da origem não veio por falha de rede (o host não responde), e não por resposta do servidor."""
        return self._cache.get(_origem(url), (None, None))[1] == "rede"

    def _ler(self, origem: str) -> tuple[Optional[RobotFileParser], Optional[str]]:
        alvo = origem + "/robots.txt"
        for _ in range(MAX_SALTOS):
            try:
                status, loc, _tipo, corpo = _pedido(self.client, alvo, self.lim, MAX_BYTES_ROBOTS)
            except httpx.HTTPError:
                return None, "rede"
            if status in (301, 302, 303, 307, 308) and loc:
                alvo = urljoin(alvo, loc)
                continue
            if status == 200:
                rp = RobotFileParser()
                rp.parse(corpo.decode("utf-8", errors="ignore").splitlines())
                return rp, None
            if status in (404, 410):
                return None, None                            # sem robots.txt: livre
            return None, "resposta"                          # 5xx, 401, 403 e afins: não baixa
        return None, "resposta"


def _seguir(client: httpx.Client, host: str, esquema: str, robots: Robots, lim: rodizio.Limitador, max_bytes: int) -> Optional[dict]:
    """Segue a página inicial a partir de `esquema://host/`. None se a rede falhou (vale tentar o outro esquema)."""
    url = f"{esquema}://{host}/"
    for _ in range(MAX_SALTOS + 1):
        atual = (urlsplit(url).hostname or host).lower()
        ok = robots.permite(url)
        if ok is False:
            return {"status": "robots_proibe", "host_final": atual, "cnpjs": []}
        if ok is None:
            if robots.sem_rede(url):
                return None
            return {"status": "robots_indisponivel", "host_final": atual, "cnpjs": []}
        try:
            status, loc, tipo, corpo = _pedido(client, url, lim, max_bytes)
        except httpx.HTTPError:
            return None
        if status in (301, 302, 303, 307, 308) and loc:
            url = urljoin(url, loc)
            if urlsplit(url).scheme not in ("http", "https") or not urlsplit(url).hostname:
                return {"status": "http_erro", "http": status, "host_final": atual, "cnpjs": []}
            continue
        if status != 200:
            return {"status": "http_erro", "http": status, "host_final": atual, "cnpjs": []}
        if tipo and not (tipo.lower().startswith("text/") or "xml" in tipo.lower()):
            return {"status": "nao_texto", "host_final": atual, "cnpjs": []}
        return {"status": "ok", "host_final": atual, "cnpjs": dom.extrair_cnpjs(corpo.decode("utf-8", errors="ignore"))}
    return {"status": "redirecionamentos_demais", "host_final": None, "cnpjs": []}


def ler_pagina(client: httpx.Client, host: str, robots: Robots, lim: rodizio.Limitador, max_bytes: int = MAX_BYTES) -> dict:
    """Lê a página inicial de `host`: https e, se a conexão falhar (ou o `robots.txt` não puder ser lido), http. Devolve
    {"status", "host_final", "cnpjs"} (+ "http" em `http_erro`). Nada do conteúdo sai daqui."""
    ultimo: Optional[dict] = None
    for esquema in ("https", "http"):
        r = _seguir(client, host, esquema, robots, lim, max_bytes)
        if r is not None and r["status"] != "robots_indisponivel":
            return r
        ultimo = r or ultimo
    return ultimo or {"status": "sem_resposta", "host_final": None, "cnpjs": []}


def vez_do_rodizio(dominios: list[str], lidos: dict, limite: int, hoje: str, min_idade_dias: int = MIN_IDADE_DIAS) -> list[str]:
    """Nunca lidos primeiro; depois a leitura mais antiga; lido há menos de `min_idade_dias` não volta."""
    corte = (dt.date.fromisoformat(hoje) - dt.timedelta(days=min_idade_dias)).isoformat()
    elegiveis = [d for d in dominios if not ((lidos.get(d) or {}).get("em") or "") > corte]
    return rodizio.escolher_por_idade(elegiveis, lambda d: (lidos.get(d) or {}).get("tentou_em") or None, limite)


def _salva_atomico(destino: Path, doc: dict) -> None:
    tmp = destino.with_name(destino.name + ".tmp")
    write_json_gz(tmp, doc)
    os.replace(tmp, destino)


def _documento(date_str: str, universo: int, lidos: dict, execucao: dict) -> dict:
    lidos_ok = [v for v in lidos.values() if v.get("em")]
    datas = sorted(v["em"] for v in lidos_ok)
    por_status: dict[str, int] = {}
    for v in lidos_ok:
        por_status[v["status"]] = por_status.get(v["status"], 0) + 1
    return {
        "snapshot_date": date_str, "fetched_at": now_iso(),
        "aviso": "Dado interno do vínculo entre empresas: só em normalized/, nunca em published/, API ou MCP. Só CNPJ extraído; nada do conteúdo.",
        "cobertura": {"dominios_no_universo": universo, "lidos": len(lidos_ok), "por_status": dict(sorted(por_status.items())),
                      "com_cnpj": sum(1 for v in lidos_ok if v.get("cnpjs")),
                      "leitura_mais_antiga": datas[0] if datas else None, "leitura_mais_recente": datas[-1] if datas else None},
        "dominios": dict(sorted(lidos.items())), "ultima_execucao": execucao,
    }


def run(date_str: str, base: Path, log, dominios_por_execucao: Optional[int] = None, intervalo_s: Optional[float] = None,
        tempo_max_s: Optional[float] = None, client: Optional[httpx.Client] = None, relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep) -> dict:
    limite = dominios_por_execucao or int(os.environ.get("SITES_DOMINIOS_POR_EXECUCAO") or DOMINIOS_POR_EXECUCAO)
    # o piso de 1 s entre requisições é regra do projeto: nem o ambiente nem a linha de comando o baixam
    intervalo = max(INTERVALO_MIN_S, float(intervalo_s if intervalo_s is not None else (os.environ.get("SITES_INTERVALO_S") or INTERVALO_S)))
    tempo_max = float(tempo_max_s if tempo_max_s is not None else (os.environ.get("SITES_TEMPO_MAX_S") or TEMPO_MAX_S))
    min_idade = int(os.environ.get("SITES_MIN_IDADE_DIAS") or MIN_IDADE_DIAS)
    max_bytes = int(os.environ.get("SITES_MAX_BYTES") or MAX_BYTES)
    gratuitos = (carregar_config().get("contato") or {}).get("dominios_gratuitos") or []
    todos, sites_pdb = dom.universo_dominios(base, date_str, gratuitos)
    universo = sorted(todos)
    if not universo:
        raise RuntimeError("sites_cnpj: universo de domínios vazio (sem outorgas, rdap_contatos nem peeringdb_networks)")
    vivos = set(universo)
    antes = rodizio.anterior_normalizado(base, date_str, ARQUIVO, incluir_data=True)
    lidos: dict[str, dict] = {k: v for k, v in (antes.get("dominios") or {}).items() if k in vivos}
    destino = normalized_path(base, date_str, "summary")
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / ARQUIVO
    lim = rodizio.Limitador(intervalo, relogio=relogio, dormir=dormir)
    orc = rodizio.Orcamento(requisicoes=limite, tempo_max_s=tempo_max, falhas_seguidas_max=FALHAS_SEGUIDAS_MAX, relogio=relogio)
    motivo: Optional[str] = None
    proprio = client is None
    client = client or httpx.Client(timeout=TIMEOUT, headers=HEADERS, follow_redirects=False)
    robots = Robots(client, lim)
    cont = {"ok": 0, "com_cnpj": 0, "robots_proibe": 0, "sem_resposta": 0, "outros": 0}

    def grava(parcial: bool) -> None:
        _salva_atomico(arquivo, _documento(date_str, len(universo), lidos, {**cont, **orc.resumo(), "intervalo_s": lim.intervalo_s, "parou": motivo, "parcial": parcial}))

    try:
        for d in vez_do_rodizio(universo, lidos, limite, date_str, min_idade):
            motivo = orc.motivo_parada()
            if motivo:
                break
            orc.gastar()
            r = ler_pagina(client, sites_pdb.get(d) or d, robots, lim, max_bytes)
            if r["status"] == "sem_resposta":
                orc.falha()
                cont["sem_resposta"] += 1
            else:
                orc.sucesso()
                cont["ok" if r["status"] == "ok" else "robots_proibe" if r["status"] == "robots_proibe" else "outros"] += 1
            cont["com_cnpj"] += 1 if r["cnpjs"] else 0
            host_final = r["host_final"]
            lidos[d] = {"em": date_str, "tentou_em": date_str, "status": r["status"], "host_final": host_final,
                        "dominio_final": dom.dominio_registravel(host_final) if host_final else None, "cnpjs": r["cnpjs"],
                        **({"http": r["http"]} if "http" in r else {})}
            if orc.gastas % CHECKPOINT_A_CADA == 0:
                grava(True)
    finally:
        if proprio:
            client.close()
    grava(False)
    medicao = {**cont, **orc.resumo(), "limite": limite, "intervalo_s": lim.intervalo_s, "parou": motivo, "dominios_no_universo": len(universo),
               "lidos": sum(1 for v in lidos.values() if v.get("em"))}
    log.info("sites_cnpj written", **medicao)
    return medicao


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="CNPJ no rodapé dos sites das empresas e redirecionamento de domínio (rodízio lento, robots.txt respeitado)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; a coleta é sempre incremental")
    p.add_argument("--dominios", type=int, default=None, help="domínios nesta execução (padrão: SITES_DOMINIOS_POR_EXECUCAO ou %d)" % DOMINIOS_POR_EXECUCAO)
    p.add_argument("--intervalo", type=float, default=None, help="segundos entre requisições, mínimo 1 (padrão: SITES_INTERVALO_S ou %g)" % INTERVALO_S)
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        print(run(a.date, data_dir(), log, dominios_por_execucao=a.dominios, intervalo_s=a.intervalo))
    except Exception:
        log.exception("falha na coleta de sites_cnpj")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
