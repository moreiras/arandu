# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""RDAP do Registro.br: documento (CNPJ) do titular dos domínios `.br` corporativos, em rodízio lento.

`GET https://rdap.registro.br/domain/{dominio}`. Formato real, conferido em 2026-12-01 com `nic.br` e `registro.br` (só a forma; nenhum
valor foi copiado para o repositório): `objectClassName: domain`; `entities[]` com a entidade `roles: ["registrant"]` e `handle` igual aos
dígitos do documento do titular; nela, `publicIds: [{"type": "cnpj", "identifier": "00.000.000/0000-00"}]`, `vcardArray` (nome, endereço),
`legalRepresentative` e a entidade administrativa aninhada em `entities[]`; mais `entities[]` de topo com `roles: ["technical"]`. Ou seja,
**a resposta traz o documento do titular**: para pessoa jurídica, `publicIds` com `type: cnpj`; para pessoa física o tipo é de CPF (e o
`handle` são os dígitos do CPF).

Guarda o mínimo: domínio, data da leitura, CNPJ do titular (14 dígitos, DV conferido) e situação. **CPF nunca é gravado**: titular sem
`publicIds` de CNPJ válido fica `titular_sem_cnpj`, sem o documento. Nada de nome, endereço, e-mail, telefone nem representante legal.

Universo: domínios `.br` corporativos (fora de `contato.dominios_gratuitos` e de órgão público) dos e-mails das outorgas Anatel, dos contatos
RDAP de ASN e do website do PeeringDB (`core.dominios.universo_dominios`). Estado do rodízio: o `rdap_dominios.json.gz` da rodada anterior;
os nunca lidos vêm primeiro, depois os de leitura mais antiga, e o que foi lido há menos de `RDAP_DOMINIOS_MIN_IDADE_DIAS` (60) não volta.

Cortesia: uma consulta por vez, intervalo de `RDAP_DOMINIOS_INTERVALO_S` (10 s), `User-Agent` identificado, orçamento de requisições e de
tempo por execução; 429/403, conexão derrubada ou falhas seguidas encerram a rodada. O host é o mesmo do `rdap_contatos`: o executor
serializa as duas coletas (lock por host).

Normalizado: data/normalized/{date}/summary/rdap_dominios.json.gz (interno: nunca em `published/`).

Uso:
    python -m sources.rdap_dominios.collect --date 2026-12-01 [--dominios 300] [--intervalo 10]
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import sys
import time
from pathlib import Path
from typing import Callable, Optional

import httpx

from core import dominios as dom
from core import rodizio
from core.common import configure_logging, data_dir, normalized_path, now_iso, today_str, write_json_gz
from core.site import USER_AGENT
from core.vinculos import carregar_config

BASE_URL = "https://rdap.registro.br/domain/"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/rdap+json"}
INTERVALO_S = 10.0
DOMINIOS_POR_EXECUCAO = 300
TEMPO_MAX_S = 3 * 3600
MIN_IDADE_DIAS = 60
CHECKPOINT_A_CADA = 50
ARQUIVO = "rdap_dominios.json.gz"


class Bloqueio(RuntimeError):
    """429/403 do servidor: parar e não insistir."""


def extrair(resposta: object) -> Optional[dict]:
    """Reduz a resposta RDAP de `domain` a {"documento": CNPJ de 14 dígitos ou None, "situacao": ...}; None se não é um `domain` RDAP.

    situacao: `ok` (titular com CNPJ válido), `titular_sem_cnpj` (titular sem CNPJ: pessoa física ou documento inválido; nada é guardado),
    `incompleto` (resposta sem a entidade `registrant`, como o servidor faz sob ritmo alto)."""
    if not isinstance(resposta, dict) or resposta.get("objectClassName") != "domain":
        return None
    titular = None
    pilha = list(resposta.get("entities") or [])
    while pilha:
        e = pilha.pop(0)
        if not isinstance(e, dict):
            continue
        if "registrant" in (e.get("roles") or []):
            titular = e
            break
        pilha.extend(e.get("entities") or [])
    if titular is None:
        return {"documento": None, "situacao": "incompleto"}
    cnpj = None
    for pid in titular.get("publicIds") or []:
        if isinstance(pid, dict) and str(pid.get("type") or "").lower() == "cnpj":
            cnpj = dom.cnpj_valido(pid.get("identifier"))
            break
    return {"documento": cnpj, "situacao": "ok" if cnpj else "titular_sem_cnpj"}


def consulta(client: httpx.Client, dominio: str) -> tuple[str, Optional[dict]]:
    """Uma consulta. Devolve (situação, recorte): 'ok' (recorte), 'nao_encontrado' (404), 'invalida' (200 sem `domain` RDAP).
    Levanta `Bloqueio` em 429/403 e `httpx.HTTPError` em falha de rede."""
    r = client.get(BASE_URL + dominio)
    if r.status_code in (403, 429):
        raise Bloqueio(f"HTTP {r.status_code} em domain")
    if r.status_code == 404:
        return "nao_encontrado", None
    r.raise_for_status()
    try:
        recorte = extrair(r.json())
    except json.JSONDecodeError:
        recorte = None
    return ("ok", recorte) if recorte is not None else ("invalida", None)


def vez_do_rodizio(dominios: list[str], lidos: dict, limite: int, hoje: str, min_idade_dias: int = MIN_IDADE_DIAS) -> list[str]:
    """Nunca lidos primeiro; depois a leitura mais antiga. Lido há menos de `min_idade_dias` não volta (o titular de um domínio muda pouco)."""
    corte = (dt.date.fromisoformat(hoje) - dt.timedelta(days=min_idade_dias)).isoformat()

    def idade(d: str) -> Optional[str]:
        v = lidos.get(d) or {}
        return max(v.get("em") or "", v.get("tentou_em") or "") or None

    elegiveis = [d for d in dominios if not ((lidos.get(d) or {}).get("em") or "") > corte]
    return rodizio.escolher_por_idade(elegiveis, idade, limite)


def _salva_atomico(destino: Path, doc: dict) -> None:
    tmp = destino.with_name(destino.name + ".tmp")
    write_json_gz(tmp, doc)
    os.replace(tmp, destino)


def _documento(date_str: str, universo: int, lidos: dict, execucao: dict) -> dict:
    validos = [v for v in lidos.values() if v.get("em")]
    datas = sorted(v["em"] for v in validos)
    return {
        "snapshot_date": date_str, "fetched_at": now_iso(), "fonte": BASE_URL,
        "aviso": "Dado interno do vínculo entre empresas: só em normalized/, nunca em published/, API ou MCP. CPF não é gravado.",
        "cobertura": {"dominios_no_universo": universo, "com_leitura_valida": len(validos),
                      "com_cnpj": sum(1 for v in validos if v.get("documento")),
                      "titular_sem_cnpj": sum(1 for v in validos if v.get("status") == "titular_sem_cnpj"),
                      "nao_encontrado": sum(1 for v in validos if v.get("status") == "nao_encontrado"),
                      "leitura_mais_antiga": datas[0] if datas else None, "leitura_mais_recente": datas[-1] if datas else None},
        "dominios": dict(sorted(lidos.items())), "ultima_execucao": execucao,
    }


def run(date_str: str, base: Path, log, dominios_por_execucao: Optional[int] = None, intervalo_s: Optional[float] = None,
        tempo_max_s: Optional[float] = None, client: Optional[httpx.Client] = None, relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep) -> dict:
    limite = dominios_por_execucao or int(os.environ.get("RDAP_DOMINIOS_POR_EXECUCAO") or DOMINIOS_POR_EXECUCAO)
    intervalo = float(intervalo_s if intervalo_s is not None else (os.environ.get("RDAP_DOMINIOS_INTERVALO_S") or INTERVALO_S))
    tempo_max = float(tempo_max_s if tempo_max_s is not None else (os.environ.get("RDAP_DOMINIOS_TEMPO_MAX_S") or TEMPO_MAX_S))
    min_idade = int(os.environ.get("RDAP_DOMINIOS_MIN_IDADE_DIAS") or MIN_IDADE_DIAS)
    gratuitos = (carregar_config().get("contato") or {}).get("dominios_gratuitos") or []
    todos, _ = dom.universo_dominios(base, date_str, gratuitos)
    universo = sorted(d for d in todos if dom.e_br(d))
    if not universo:
        raise RuntimeError("rdap_dominios: universo de domínios .br vazio (sem outorgas, rdap_contatos nem peeringdb_networks)")
    vivos = set(universo)
    antes = rodizio.anterior_normalizado(base, date_str, ARQUIVO, incluir_data=True)
    lidos: dict[str, dict] = {k: v for k, v in (antes.get("dominios") or {}).items() if k in vivos}
    destino = normalized_path(base, date_str, "summary")
    destino.mkdir(parents=True, exist_ok=True)
    arquivo = destino / ARQUIVO
    lim = rodizio.Limitador(intervalo, relogio=relogio, dormir=dormir)
    orc = rodizio.Orcamento(requisicoes=limite, tempo_max_s=tempo_max, falhas_seguidas_max=3, relogio=relogio)
    motivo: Optional[str] = None
    proprio = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(30, read=60), headers=HEADERS, follow_redirects=False)
    cont = {"com_cnpj": 0, "titular_sem_cnpj": 0, "incompletas": 0, "nao_encontrado": 0, "invalidas": 0}

    def grava(parcial: bool) -> None:
        _salva_atomico(arquivo, _documento(date_str, len(universo), lidos, {**cont, **orc.resumo(), "parou": motivo, "parcial": parcial}))

    try:
        for d in vez_do_rodizio(universo, lidos, limite, date_str, min_idade):
            motivo = orc.motivo_parada()
            if motivo:
                break
            lim.esperar()
            orc.gastar()
            ant = lidos.get(d) or {}
            try:
                situacao, rec = consulta(client, d)
            except Bloqueio as exc:
                motivo = f"sinal de bloqueio: {exc}"
                break
            except httpx.HTTPError as exc:
                orc.falha()
                log.warning("rdap_dominios: falha de rede", erro=type(exc).__name__, falhas_seguidas=orc.falhas_seguidas)
                continue
            orc.sucesso()
            if situacao == "nao_encontrado":
                lidos[d] = {"em": date_str, "tentou_em": date_str, "status": "nao_encontrado", "documento": None}
                cont["nao_encontrado"] += 1
            elif situacao == "invalida" or rec["situacao"] == "incompleto":
                # não é leitura válida: a anterior (com a data dela) continua valendo; só anota a tentativa
                cont["invalidas" if situacao == "invalida" else "incompletas"] += 1
                lidos[d] = {"em": ant.get("em"), "tentou_em": date_str, "status": ant.get("status") or "incompleto", "documento": ant.get("documento")}
            else:
                lidos[d] = {"em": date_str, "tentou_em": date_str, "status": rec["situacao"], "documento": rec["documento"]}
                cont["com_cnpj" if rec["documento"] else "titular_sem_cnpj"] += 1
            if orc.gastas % CHECKPOINT_A_CADA == 0:
                grava(True)
    finally:
        if proprio:
            client.close()
    grava(False)
    medicao = {**cont, **orc.resumo(), "limite": limite, "intervalo_s": lim.intervalo_s, "parou": motivo, "dominios_no_universo": len(universo),
               "com_leitura_valida": sum(1 for v in lidos.values() if v.get("em"))}
    log.info("rdap_dominios written", **medicao)
    return medicao


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="RDAP do Registro.br: CNPJ do titular dos domínios .br corporativos (rodízio lento)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; a coleta é sempre incremental")
    p.add_argument("--dominios", type=int, default=None, help="consultas nesta execução (padrão: RDAP_DOMINIOS_POR_EXECUCAO ou %d)" % DOMINIOS_POR_EXECUCAO)
    p.add_argument("--intervalo", type=float, default=None, help="segundos entre consultas (padrão: RDAP_DOMINIOS_INTERVALO_S ou %g)" % INTERVALO_S)
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        print(run(a.date, data_dir(), log, dominios_por_execucao=a.dominios, intervalo_s=a.intervalo))
    except Exception:
        log.exception("falha na coleta de rdap_dominios")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
