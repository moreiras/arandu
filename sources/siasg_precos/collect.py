# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Preços homologados de serviços de telecomunicações em compras do Compras.gov.br (módulo de pesquisa de preço), por código do catálogo de serviços.

Fonte: API aberta e sem chave `dadosabertos.compras.gov.br`, `/modulo-pesquisa-preco/3_consultarServico` (`codigoItemCatalogo` obrigatório, `dataCompraInicio/Fim`, páginas de até
500 itens). Os códigos, a janela e o orçamento ficam em `config/siasg_precos.yaml`.

Leitura: a primeira de cada código vai desde `inicio` (2021-01-01); as seguintes, só as compras dos últimos `janela_dias` (o resultado sai até ~4 meses depois da compra); a cada
`releitura_completa_dias`, o código é relido inteiro, porque a API não filtra por data de atualização e item antigo também muda. Mescla por `idItemCompra` com o estado da rodada
anterior (`rodizio.anterior_normalizado`); na releitura completa terminada, item do código que a fonte não devolve mais sai (contado em `removidos`). Depois, com o orçamento
que sobra, o número de controle do PNCP de cada compra (`2.1_consultarItensContratacoes_PNCP_14133_Id`, um GET por compra), primeiro das compras com observação de preço
utilizável (`core.precos_servicos`), das mais recentes para as mais antigas; a compra sem número na resposta fica registrada com a data e só é consultada de novo depois de
`pncp.reconsulta_sem_resposta_dias`.

Lista branca (`core.siasg_precos.item_compacto`): só fornecedor pessoa jurídica (CNPJ de 14 dígitos; o CPF não é guardado e o registro é descartado e contado); o nome do
fornecedor não é guardado. Parada: HTTP 403, 429 repetido ou resposta que não é JSON encerra a rodada na hora, grava o que já foi lido e sai com código 3.

Normalizado: data/normalized/{date}/summary/siasg_precos.json.gz (carrega o estado da execução anterior).

Uso:
    python -m sources.siasg_precos.collect --date 2026-12-06 [--requisicoes 400] [--force]
"""
from __future__ import annotations

import argparse
import sys
import time
from datetime import date as _date, timedelta
from pathlib import Path
from typing import Optional

import httpx

from core import rodizio, siasg, siasg_precos
from core.common import configure_logging, data_dir, normalized_path, now_iso, today_str, write_json_gz
from core.site import USER_AGENT
from sources.siasg_contratos.collect import Api, Bloqueio

ARQUIVO = "siasg_precos.json.gz"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}


def _dias(de: Optional[str], ate: str) -> Optional[int]:
    if not de:
        return None
    return (_date.fromisoformat(ate) - _date.fromisoformat(str(de)[:10])).days


def releitura_completa(estado: Optional[dict], hoje: str, intervalo_dias: int) -> bool:
    """O código nunca foi lido inteiro, ou a última leitura completa tem `intervalo_dias` ou mais."""
    d = _dias((estado or {}).get("completa_em"), hoje)
    return d is None or d >= intervalo_dias


def ler_codigo(api: Api, codigo: int, inicio: str, fim: str, cfg: dict) -> Optional[dict]:
    """{itens: {id: item}, total, descartados_sem_cnpj, incompleto} das compras com data entre `inicio` e `fim`; None se uma página falhou."""
    itens: dict[str, dict] = {}
    total = descartados = 0
    incompleto = False
    paginas_max = int(cfg.get("paginas_max_por_consulta") or 60)
    for pagina in range(1, paginas_max + 1):
        if pagina > 1 and api.orc.motivo_parada():          # orçamento no meio do código: fica o que foi lido, marcado incompleto
            incompleto = True
            break
        d = api.get(siasg_precos.ENDPOINT_PRECOS, {"codigoItemCatalogo": codigo, "dataCompraInicio": inicio, "dataCompraFim": fim,
                                                   "tamanhoPagina": int(cfg.get("tamanho_pagina") or 500), "pagina": pagina})
        if d is None:
            return None
        for r in d.get("resultado") or []:
            it = siasg_precos.item_compacto(r)
            if it is None:
                descartados += 1
                continue
            itens[it["id"]] = it
        total = d.get("totalRegistros") or total
        if pagina >= (d.get("totalPaginas") or 0):
            break
        if pagina == paginas_max:
            incompleto = True
    return {"itens": itens, "total": total, "descartados_sem_cnpj": descartados, "incompleto": incompleto}


def fila_pncp(itens: dict[str, dict], pncp: dict[str, dict], hoje: str, reconsulta_dias: int, utilizavel=None) -> list[str]:
    """Compras (`idCompra` de 17 dígitos) ainda sem número de controle do PNCP, sem as consultadas há menos de `reconsulta_dias` sem resposta.

    Primeiro as que têm alguma observação utilizável (`utilizavel(item)`), depois as demais; em cada grupo, a compra mais recente primeiro (empate pelo id)."""
    data: dict[str, str] = {}
    boa: set[str] = set()
    for it in itens.values():
        c = it.get("compra")
        if not c or len(c) != siasg_precos.TAMANHO_ID_COMPRA:
            continue
        p = pncp.get(c)
        if p and (p.get("numero") or (_dias(p.get("em"), hoje) or 0) < reconsulta_dias):
            continue
        data[c] = max(data.get(c, ""), it.get("data_compra") or "")
        if utilizavel and utilizavel(it):
            boa.add(c)
    return sorted(data, key=lambda c: (c not in boa, _neg(data[c]), c))


def _neg(d: str) -> str:
    """Chave de ordenação decrescente para data ISO."""
    return "".join(chr(0x7f - ord(ch)) for ch in d)


def _utilizavel():
    """Predicado do extrator de preço (importado só aqui: a coleta não depende dele para gravar)."""
    from core import precos_servicos

    return lambda it: precos_servicos.extrair(it).get("utilizavel", False)


def run(date_str: str, base: Path, log, client: Optional[httpx.Client] = None, orcamento_requisicoes: Optional[int] = None, espera_s: Optional[float] = None,
        relogio=time.monotonic, dormir=time.sleep, cfg: Optional[dict] = None) -> dict:
    t0 = time.time()
    cfg = cfg or siasg_precos.config()
    codigos = {int(k): dict(v) for k, v in (cfg.get("codigos") or {}).items()}
    antes = rodizio.anterior_normalizado(base, date_str, ARQUIVO, incluir_data=True)
    itens: dict[str, dict] = dict(antes.get("itens") or {})
    por_codigo: dict[str, dict] = {k: dict(v) for k, v in (antes.get("por_codigo") or {}).items()}
    pncp: dict[str, dict] = dict(antes.get("pncp") or {})
    orc = rodizio.Orcamento(requisicoes=orcamento_requisicoes if orcamento_requisicoes is not None else int(cfg.get("orcamento_requisicoes") or 400),
                            tempo_max_s=float(cfg.get("tempo_max_s") or 3600), falhas_seguidas_max=int(cfg.get("falhas_seguidas_max") or 8), relogio=relogio)
    proprio = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(60, read=180), headers=HEADERS)
    api = Api(client, rodizio.Limitador(espera_s if espera_s is not None else float(cfg.get("espera_s") or 1.1), relogio=relogio, dormir=dormir), orc)
    janela = int(cfg.get("janela_dias") or 120)
    intervalo = int(cfg.get("releitura_completa_dias") or 30)
    inicio_total = str(cfg.get("inicio") or "2021-01-01")
    parada, bloqueio = None, False
    m = {"codigos_lidos": 0, "codigos_relidos_inteiros": 0, "codigos_com_falha": 0, "itens_novos": 0, "itens_alterados": 0, "removidos": 0, "descartados_sem_cnpj": 0,
         "pncp_consultadas": 0, "pncp_com_numero": 0, "pncp_sem_resposta": 0}
    try:
        for codigo in codigos:
            parada = orc.motivo_parada()
            if parada:
                break
            st = por_codigo.get(str(codigo)) or {}
            completa = releitura_completa(st, date_str, intervalo)
            inicio = inicio_total if completa else max(inicio_total, (_date.fromisoformat(date_str) - timedelta(days=janela)).isoformat())
            lido = ler_codigo(api, codigo, inicio, date_str, cfg)
            if lido is None:
                orc.falha()
                m["codigos_com_falha"] += 1
                continue
            orc.sucesso()
            m["codigos_lidos"] += 1
            m["descartados_sem_cnpj"] += lido["descartados_sem_cnpj"]
            for k, it in lido["itens"].items():
                ant = itens.get(k)
                if ant is None:
                    m["itens_novos"] += 1
                elif {x: y for x, y in ant.items() if x != "lido_em"} != it:
                    m["itens_alterados"] += 1
                itens[k] = {**it, "lido_em": date_str}
            if completa and not lido["incompleto"]:
                for k in [k for k, it in itens.items() if it.get("codigo") == codigo and k not in lido["itens"]]:
                    del itens[k]
                    m["removidos"] += 1
                st["completa_em"] = date_str
                m["codigos_relidos_inteiros"] += 1
            st.update({"lida_em": date_str, "desde": inicio, "total_ultima_consulta": lido["total"], **({"incompleto": True} if lido["incompleto"] else {})})
            if not lido["incompleto"]:
                st.pop("incompleto", None)
            por_codigo[str(codigo)] = st
        if not parada:
            pc = cfg.get("pncp") or {}
            fila = fila_pncp(itens, pncp, date_str, int(pc.get("reconsulta_sem_resposta_dias") or 30), _utilizavel())
            for c in fila[: max(int(pc.get("por_rodada") or 0), 0)]:
                parada = orc.motivo_parada()
                if parada:
                    break
                d = api.get(siasg_precos.ENDPOINT_ITENS_PNCP, {"tipo": "idCompra", "codigo": c})
                if d is None:
                    orc.falha()
                    continue
                orc.sucesso()
                m["pncp_consultadas"] += 1
                n = siasg_precos.numero_pncp(d.get("resultado") or [])
                pncp[c] = {"numero": n, "em": date_str}
                m["pncp_com_numero" if n else "pncp_sem_resposta"] += 1
    except Bloqueio as exc:
        bloqueio, parada = True, str(exc)
        log.error("siasg_precos: sinal de bloqueio; rodada encerrada", motivo=parada)
    finally:
        if proprio:
            client.close()
    compras = {it.get("compra") for it in itens.values()}
    pncp = {k: v for k, v in sorted(pncp.items()) if k in compras}
    medicao = {**m, **orc.resumo(), "parada": parada, "bloqueio": bloqueio, "abortada_por_falhas": bool(parada) and "falhas seguidas" in parada,
               "itens": len(itens), "compras": len(compras), "compras_com_numero_pncp": sum(1 for v in pncp.values() if v.get("numero")),
               "segundos_totais": round(time.time() - t0, 1)}
    destino = normalized_path(base, date_str, "summary")
    destino.mkdir(parents=True, exist_ok=True)
    write_json_gz(destino / ARQUIVO, {
        "snapshot_date": date_str, "fetched_at": now_iso(), "fonte": siasg_precos.FONTE_URL, "api": siasg_precos.FONTE_URL + siasg_precos.ENDPOINT_PRECOS, "licenca": siasg.LICENCA,
        "inicio": inicio_total, "janela_dias": janela, "releitura_completa_dias": intervalo,
        "codigos": {str(k): v for k, v in codigos.items()}, "por_codigo": dict(sorted(por_codigo.items())),
        "itens": dict(sorted(itens.items(), key=lambda kv: (int(kv[0]) if kv[0].isdigit() else 0, kv[0]))), "pncp": pncp, "ultima_execucao": medicao})
    log.info("siasg_precos written", **{k: v for k, v in medicao.items() if k != "parada"}, parada=parada)
    return medicao


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Preços homologados de serviços de telecomunicações no Compras.gov.br (módulo de pesquisa de preço)")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; a coleta é sempre incremental (repetir continua de onde parou)")
    p.add_argument("--requisicoes", type=int, default=None, help="orçamento de requisições da rodada (padrão: config/siasg_precos.yaml)")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        m = run(a.date, data_dir(), log, orcamento_requisicoes=a.requisicoes)
    except Exception:
        log.exception("falha na coleta de siasg_precos")
        return 1
    return 3 if (m.get("bloqueio") or m.get("abortada_por_falhas")) else 0


if __name__ == "__main__":
    sys.exit(main())
