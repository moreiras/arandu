# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""PNCP: contratações de telecomunicações publicadas e com recebimento de propostas em aberto, em rodadas da trilha contínua com orçamento de tempo e de requisições.

Fonte: API pública de consulta do PNCP (`pncp.gov.br/api/consulta/v1`), sem chave. Duas frentes, nesta prioridade dentro do orçamento da rodada:

1. **Publicação** (`/contratacoes/publicacao`): para cada modalidade da configuração, os dias de publicação ainda não lidos por completo (na primeira rodada, os
   últimos `dias_iniciais`), consulta nacional; se a nacional der 5xx ou estourar o prazo, aquele dia e modalidade são lidos UF a UF. O dia corrente nunca fica
   completo: a rodada seguinte o retoma da última página.
2. **Reconciliação** (`/contratacoes/proposta`): rodízio das fatias (modalidade × UF, ou modalidade nacional quando a consulta nacional funciona), a de leitura mais
   antiga primeiro, com o que sobra do orçamento. É a frente que faz a carga das que já estavam em aberto e que vê suspensão, revogação e prorrogação. A contratação
   que deixa de constar numa leitura completa da sua fatia (feita numa rodada só) ganha `ausente_da_consulta_em`; nada é apagado.

Cada registro lido tem o objeto classificado por `core.contratos_classes`; só os de telecomunicações são guardados (lista branca de `core.pncp.registro_compacto`), e de
todos os lidos ficam só contagens (modalidade, UF, esfera, classe). Nada de `informacaoComplementar`, `usuarioNome`, `processo` ou nome de pessoa.

Cortesia: User-Agent do projeto (`core.site`), uma requisição por vez (o executor segura o lock do host), `intervalo_s` entre requisições, prazo TOTAL por requisição.
HTTP 403 ou 429, ou resposta que não é JSON, encerram a rodada na hora (sem contornar), gravam o que já foi lido e saem com código 3. 5xx, prazo esgotado e conexão
derrubada: uma nova tentativa depois de `espera_apos_erro_s`; se persistir, a fatia fica para a próxima rodada e a falha é registrada por tipo.

Estado: o normalizado da rodada anterior (o mais recente entre as últimas datas, pelo `fetched_at`), restaurado do armazém pelo pipeline ou deixado pela trilha contínua.
Saídas: `normalized/{date}/summary/pncp_contratacoes.json.gz` e, ao fim de toda rodada, o estado atual em `cache/licitacoes/abertas_atual.json.gz` (`core.licitacoes_abertas`).

Uso:
    python -m sources.pncp_contratacoes.collect --date 2026-12-06 [--tempo-max-min 150] [--requisicoes 700] [--force]
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Callable, Optional

import httpx
import yaml

from core import contratos_classes, licitacoes_abertas, pncp, rodizio
from core.common import configure_logging, data_dir, normalized_path, read_json_gz, today_str
from core.site import USER_AGENT

CONFIG = Path(__file__).resolve().parents[2] / "config" / "pncp_contratacoes.yaml"
ARQUIVO = "pncp_contratacoes.json.gz"
HEADERS = {"User-Agent": USER_AGENT, "Accept": "application/json"}
NACIONAL = "BR"
TRANSITORIAS = ("http_500", "http_502", "http_503", "http_504", "prazo_total", "timeout", "conexao")


class Bloqueio(RuntimeError):
    """403, 429 ou resposta que não é JSON: sinal de bloqueio ou de desafio. A rodada para; não se contorna."""


class _PrazoEsgotado(Exception):
    pass


def carregar_config(caminho: Optional[Path] = None) -> dict:
    return yaml.safe_load((caminho or CONFIG).read_text(encoding="utf-8")) or {}


class Api:
    """GET com pausa mínima, prazo total, uma nova tentativa em erro transitório e contagem no orçamento e nas falhas por tipo."""

    def __init__(self, client: httpx.Client, limitador: rodizio.Limitador, orc: rodizio.Orcamento, cfg: dict, relogio: Callable[[], float], dormir: Callable[[float], None]):
        self.client, self.limitador, self.orc, self.relogio, self.dormir = client, limitador, orc, relogio, dormir
        self.prazo = float(cfg.get("prazo_total_s") or 120)
        self.espera = float(cfg.get("espera_apos_erro_s") or 30)
        self.falhas: Counter = Counter()

    def _baixar(self, caminho: str, params: dict) -> tuple[int, bytes]:
        t0 = self.relogio()
        with self.client.stream("GET", pncp.BASE_URL + caminho, params=params) as r:
            partes = []
            for pedaco in r.iter_bytes():
                partes.append(pedaco)
                if self.relogio() - t0 > self.prazo:
                    raise _PrazoEsgotado()
            if self.relogio() - t0 > self.prazo:
                raise _PrazoEsgotado()
            return r.status_code, b"".join(partes)

    def get(self, caminho: str, params: dict) -> tuple[Optional[dict], Optional[str]]:
        """(dados, None) ou (None, tipo da falha). 204 é página vazia. Levanta `Bloqueio` em 403, 429 e corpo que não é JSON."""
        import json

        tipo = None
        for tentativa in (1, 2):
            self.limitador.esperar()
            self.orc.gastar()
            try:
                status, corpo = self._baixar(caminho, params)
            except _PrazoEsgotado:
                tipo = "prazo_total"
            except httpx.TimeoutException:
                tipo = "timeout"
            except httpx.TransportError:
                tipo = "conexao"
            else:
                if status == 204:
                    return {"data": [], "totalRegistros": 0, "totalPaginas": 0}, None
                if status in (403, 429):
                    raise Bloqueio(f"HTTP {status} em {caminho}")
                if status >= 500:
                    tipo = f"http_{status}"
                elif status >= 400:
                    self.falhas[f"http_{status}"] += 1
                    return None, f"http_{status}"
                else:
                    try:
                        dados = json.loads(corpo)
                    except ValueError:
                        raise Bloqueio(f"resposta de {caminho} não é JSON (desafio ou bloqueio?)")
                    if not isinstance(dados, dict) or not isinstance(dados.get("data", []), list):
                        raise Bloqueio(f"resposta de {caminho} com formato inesperado")
                    return dados, None
            self.falhas[tipo] += 1
            if tentativa == 1:
                self.dormir(self.espera)
        return None, tipo


def _somar(a: Optional[dict], b: dict) -> dict:
    """Soma de duas contagens (`core.licitacoes_abertas.contagem`)."""
    if not a:
        return b
    out = {"lidos": a.get("lidos", 0) + b.get("lidos", 0)}
    for k in ("modalidade", "uf", "esfera", "classe"):
        c = Counter(a.get(k) or {})
        c.update(b.get(k) or {})
        out[k] = dict(sorted(c.items()))
    return out


def anterior(base: Path, date_str: str, recuo: int = 3) -> dict:
    """Estado da rodada anterior: entre as `recuo` datas mais recentes até `date_str` (inclusive), o normalizado de `fetched_at` mais novo.

    Mais novo pelo `fetched_at`, não pela data da pasta: o pipeline restaura na data dele a última versão registrada no armazém, que pode ser mais velha
    que a rodada que falhou e não foi registrada (mas gravou o normalizado)."""
    raiz = base / "normalized"
    if not raiz.is_dir():
        return {}
    melhores = []
    for d in sorted((p.name for p in raiz.iterdir() if p.is_dir() and p.name <= date_str), reverse=True):
        arq = raiz / d / "summary" / ARQUIVO
        if arq.is_file():
            try:
                melhores.append(read_json_gz(arq))
            except (OSError, ValueError, EOFError):
                continue
            if len(melhores) >= recuo:
                break
    return max(melhores, key=lambda x: x.get("fetched_at") or "") if melhores else {}


class Rodada:
    """Uma rodada: estado herdado, as duas frentes e a medição."""

    def __init__(self, antes: dict, cfg: dict, api: Api, orc: rodizio.Orcamento, agora: Callable[[], _dt.datetime], log):
        self.cfg, self.api, self.orc, self.agora, self.log = cfg, api, orc, agora, log
        self.inicio = agora()
        self.id = pncp.utc_iso(self.inicio)
        self.hoje = pncp.dia_brasilia(self.inicio)
        self.contratacoes: dict[str, dict] = dict(antes.get("contratacoes") or {})
        self.fatias: dict[str, dict] = {k: dict(v) for k, v in (antes.get("fatias") or {}).items()}
        self.publicacao_inicio: dict[str, str] = dict(antes.get("publicacao_inicio") or {})
        self.por_uf_desde: dict[str, str] = dict(antes.get("modalidades_por_uf") or {})
        self.lidos: dict[str, tuple] = {}                    # número de controle → (modalidade, UF, esfera, classe), distintos na rodada
        self.completas: Counter = Counter()
        self.dias_completos = 0
        self.novos_telecom = 0
        self.ausentes = 0
        self.parada: Optional[str] = None
        self.bloqueio = False

    # ── registros ────────────────────────────────────────────────────────────────────────────────

    def _absorver(self, dados: list, frente: str, lida_em: str, vistos: Optional[set]) -> dict:
        tuplas = []
        for r in dados:
            if not isinstance(r, dict):
                continue
            nc = pncp.chave(r)
            if not nc:
                continue
            cls = contratos_classes.classificar(r.get("objetoCompra"))
            org, un = r.get("orgaoEntidade") or {}, r.get("unidadeOrgao") or {}
            t = (r.get("modalidadeId"), (un.get("ufSigla") or "").upper() or None, pncp.ESFERAS.get(str(org.get("esferaId") or "").upper()), cls["classe"])
            tuplas.append(t)
            self.lidos[nc] = t
            if vistos is not None:
                vistos.add(nc)
            velho = self.contratacoes.get(nc)
            if not contratos_classes.eh_telecom(cls["classe"]):
                if velho is not None:                         # o objeto mudou e deixou de ser de telecom
                    del self.contratacoes[nc]
                continue
            novo = pncp.registro_compacto(r, lida_em, cls)
            if novo is None:
                continue
            if velho is None:
                self.novos_telecom += 1
            else:
                novo["itens"] = velho.get("itens")
                if velho.get("vista_em_aberto_em"):
                    novo["vista_em_aberto_em"] = velho["vista_em_aberto_em"]
                if velho.get("ausente_da_consulta_em") and frente != "proposta" and novo.get("atualizada_em") == velho.get("atualizada_em"):
                    novo["ausente_da_consulta_em"] = velho["ausente_da_consulta_em"]
            if frente == "proposta":
                novo["vista_em_aberto_em"] = lida_em
            self.contratacoes[nc] = novo
        return licitacoes_abertas.contagem(tuplas)

    def _marcar_ausentes(self, f: dict, vistos: set, iniciada_em: str, lida_em: str) -> None:
        """Leitura completa da fatia numa rodada só: a contratação divulgada ou suspensa dessa fatia, com encerramento dentro do horizonte e lida antes do início
        da leitura, que não apareceu, ganha `ausente_da_consulta_em` (deixou de constar na consulta de propostas em aberto)."""
        agora = self.agora()
        limite = _dt.datetime.combine(self.hoje + _dt.timedelta(days=int(self.cfg["proposta"]["horizonte_dias"])), _dt.time(23, 59, 59), tzinfo=pncp.BRT)
        for nc, reg in self.contratacoes.items():
            if nc in vistos or reg.get("modalidade_id") != f["modalidade"] or (f.get("uf") and reg.get("uf") != f["uf"]):
                continue
            if reg.get("situacao_id") not in (pncp.DIVULGADA, pncp.SUSPENSA) or (reg.get("lida_em") or "") >= iniciada_em:
                continue
            enc = pncp.instante(reg.get("encerramento_propostas"))
            if enc is None or enc <= agora or enc > limite or reg.get("ausente_da_consulta_em"):
                continue
            reg["ausente_da_consulta_em"] = lida_em
            self.ausentes += 1

    # ── fatias ───────────────────────────────────────────────────────────────────────────────────

    def _ler_fatia(self, chave: str, f: dict, caminho: str, params: dict, dia_corrente: bool = False) -> str:
        """Lê a fatia da página em que parou até a última. Devolve "completa", "falha" ou "parada" (orçamento)."""
        em = f.get("em_curso") or {"proxima_pagina": 1, "iniciada_em": pncp.utc_iso(self.agora()), "rodada": self.id}
        f["em_curso"] = em
        vistos: Optional[set] = set() if (f["frente"] == "proposta" and em["proxima_pagina"] == 1) else None
        if vistos is not None:
            em["rodada"] = self.id
        pagina = int(em["proxima_pagina"])
        while True:
            self.parada = self.orc.motivo_parada()
            if self.parada:
                return "parada"
            dados, falha = self.api.get(caminho, {**params, "pagina": pagina, "tamanhoPagina": pncp.TAMANHO_PAGINA})
            agora = pncp.utc_iso(self.agora())
            f["tentou_em"] = agora
            if dados is None:
                f["erro"] = falha
                self.orc.falha()
                return "falha"
            self.orc.sucesso()
            em["contagem"] = _somar(em.get("contagem"), self._absorver(dados.get("data") or [], f["frente"], agora, vistos))
            total_paginas = int(dados.get("totalPaginas") or 0)
            f["total"] = int(dados.get("totalRegistros") or 0)
            f["paginas"] = total_paginas
            if pagina >= total_paginas:
                if dia_corrente:                               # o dia ainda recebe publicações: a próxima rodada relê a última página
                    em["proxima_pagina"] = max(1, total_paginas)
                    f["lida_ate"], f["erro"], f["completa"] = agora, None, False
                    return "completa"
                f.pop("em_curso", None)
                f.update({"lida_em": agora, "completa": True, "erro": None, "contagem": em.get("contagem") or licitacoes_abertas.contagem([])})
                if vistos is not None and em.get("rodada") == self.id:
                    self._marcar_ausentes(f, vistos, em["iniciada_em"], agora)
                self.completas[f["frente"]] += 1
                return "completa"
            pagina += 1
            em["proxima_pagina"] = pagina

    def frente_publicacao(self) -> None:
        cfg = self.cfg["publicacao"]
        piso = self.hoje - _dt.timedelta(days=int(cfg["max_atraso_dias"]) - 1)
        for mod in cfg["modalidades"]:
            m = str(mod)
            inicio = self.publicacao_inicio.setdefault(m, (self.hoje - _dt.timedelta(days=int(cfg["dias_iniciais"]) - 1)).isoformat())
            dia = max(_dt.date.fromisoformat(inicio), piso)
            while dia <= self.hoje:
                if self._dia_publicacao(mod, dia) == "parada":
                    return
                dia += _dt.timedelta(days=1)
        for k in [k for k, f in self.fatias.items() if f.get("frente") == "publicacao" and (f.get("dia") or "") < (piso - _dt.timedelta(days=5)).isoformat()]:
            del self.fatias[k]

    def _dia_publicacao(self, mod: int, dia: _dt.date) -> Optional[str]:
        d = dia.isoformat()
        corrente = dia >= self.hoje
        nac_k = f"publicacao:{mod}:{d}:{NACIONAL}"
        nac = self.fatias.setdefault(nac_k, {"frente": "publicacao", "modalidade": mod, "uf": None, "dia": d, "lida_em": None, "completa": False})
        if nac.get("completa"):
            return None
        params = {"dataInicial": d.replace("-", ""), "dataFinal": d.replace("-", ""), "codigoModalidadeContratacao": mod}
        if not nac.get("por_uf"):
            r = self._ler_fatia(nac_k, nac, pncp.ENDPOINT_PUBLICACAO, params, dia_corrente=corrente)
            if r == "parada":
                return r
            if r == "completa":
                self.dias_completos += 1 if nac.get("completa") else 0
                return None
            if nac.get("erro") not in TRANSITORIAS:
                return None
            nac["por_uf"] = True                                # a nacional falhou mesmo com nova tentativa: este dia e modalidade, UF a UF
            nac.pop("em_curso", None)
        todas = True
        for uf in pncp.UFS:
            k = f"publicacao:{mod}:{d}:{uf}"
            f = self.fatias.setdefault(k, {"frente": "publicacao", "modalidade": mod, "uf": uf, "dia": d, "lida_em": None, "completa": False})
            if f.get("completa"):
                continue
            r = self._ler_fatia(k, f, pncp.ENDPOINT_PUBLICACAO, {**params, "uf": uf}, dia_corrente=corrente)
            if r == "parada":
                return r
            todas = todas and bool(f.get("completa"))
        if todas and not corrente:
            nac.update({"completa": True, "lida_em": pncp.utc_iso(self.agora()), "erro": None})
            self.dias_completos += 1
            for uf in pncp.UFS:
                self.fatias.pop(f"publicacao:{mod}:{d}:{uf}", None)
        return None

    def fatias_proposta(self) -> list[str]:
        """Fatias esperadas da reconciliação: UF a UF para as modalidades `por_uf` (e as que caíram para UF há menos de `reavaliar_nacional_dias`), nacional nas demais."""
        cfg = self.cfg["proposta"]
        fixo = {int(x) for x in cfg.get("por_uf") or []}
        saida = []
        for mod in cfg["modalidades"]:
            desde = self.por_uf_desde.get(str(mod))
            if desde and (self.hoje - _dt.date.fromisoformat(desde)).days >= int(cfg["reavaliar_nacional_dias"]):
                del self.por_uf_desde[str(mod)]
                desde = None
            if int(mod) in fixo or desde:
                saida += [f"proposta:{mod}:{uf}" for uf in pncp.UFS]
            else:
                saida.append(f"proposta:{mod}:{NACIONAL}")
        return saida

    def frente_proposta(self) -> None:
        cfg = self.cfg["proposta"]
        ordem = {int(m): i for i, m in enumerate(cfg["modalidades"])}
        data_final = (self.hoje + _dt.timedelta(days=int(cfg["horizonte_dias"]))).strftime("%Y%m%d")
        feitas: set[str] = set()
        while True:
            esperadas = self.fatias_proposta()
            for k in esperadas:
                _, mod, uf = k.split(":")
                self.fatias.setdefault(k, {"frente": "proposta", "modalidade": int(mod), "uf": None if uf == NACIONAL else uf, "lida_em": None, "completa": False})
            for k in [k for k, f in self.fatias.items() if f.get("frente") == "proposta" and k not in esperadas]:
                del self.fatias[k]
            pendentes = [k for k in esperadas if k not in feitas]
            if not pendentes:
                return
            k = min(pendentes, key=lambda k: (self.fatias[k].get("lida_em") or "", ordem.get(self.fatias[k]["modalidade"], 99), self.fatias[k].get("uf") or ""))
            f = self.fatias[k]
            feitas.add(k)
            params = {"dataFinal": data_final, "codigoModalidadeContratacao": f["modalidade"], **({"uf": f["uf"]} if f.get("uf") else {})}
            r = self._ler_fatia(k, f, pncp.ENDPOINT_PROPOSTA, params)
            if r == "parada":
                return
            if r == "falha" and not f.get("uf") and f.get("erro") in TRANSITORIAS:
                self.por_uf_desde[str(f["modalidade"])] = self.hoje.isoformat()      # a nacional falhou: a modalidade passa a UF a UF (as UFs entram já nesta rodada)

    # ── fechamento ───────────────────────────────────────────────────────────────────────────────

    def reter(self) -> int:
        """Tira do normalizado a contratação publicada há mais de `retencao_dias` cujo encerramento das propostas já passou (ou não existe)."""
        piso = (self.hoje - _dt.timedelta(days=int(self.cfg["retencao_dias"]))).isoformat()
        agora = self.agora()
        fora = []
        for nc, reg in self.contratacoes.items():
            enc = pncp.instante(reg.get("encerramento_propostas"))
            if (reg.get("publicada_em") or "")[:10] < piso and (enc is None or enc <= agora):
                fora.append(nc)
        for nc in fora:
            del self.contratacoes[nc]
        return len(fora)

    def medicao(self, retiradas: int) -> dict:
        fim = self.agora()
        prop = [f for f in self.fatias.values() if f.get("frente") == "proposta"]
        pub_pend = sum(1 for f in self.fatias.values() if f.get("frente") == "publicacao" and not f.get("uf") and not f.get("completa"))
        return {"inicio": self.id, "fim": pncp.utc_iso(fim), **self.orc.resumo(), "falhas_por_tipo": dict(sorted(self.api.falhas.items())),
                "fatias_completas": dict(sorted(self.completas.items())), "fatias_proposta": len(prop), "fatias_proposta_sem_leitura": sum(1 for f in prop if not f.get("lida_em")),
                "fatias_proposta_em_curso": sum(1 for f in prop if f.get("em_curso")), "dias_publicacao_completos": self.dias_completos, "dias_publicacao_pendentes": pub_pend,
                "registros_lidos": len(self.lidos), "telecom_lidos": sum(1 for t in self.lidos.values() if contratos_classes.eh_telecom(t[3])), "telecom_novos": self.novos_telecom,
                "ausentes_marcados": self.ausentes, "retiradas_por_retencao": retiradas, "contratacoes_guardadas": len(self.contratacoes),
                "contagens": licitacoes_abertas.contagem(self.lidos.values()), "parada": self.parada, "bloqueio": self.bloqueio,
                "abortada_por_falhas": bool(self.parada) and "falhas seguidas" in (self.parada or "")}


def run(date_str: str, base: Path, log, client: Optional[httpx.Client] = None, cfg: Optional[dict] = None, tempo_max_s: Optional[float] = None,
        requisicoes: Optional[int] = None, agora: Optional[Callable[[], _dt.datetime]] = None, relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep, gravar_cache: bool = True) -> dict:
    cfg = cfg or carregar_config()
    agora = agora or (lambda: _dt.datetime.now(_dt.timezone.utc))
    orc = rodizio.Orcamento(requisicoes=int(requisicoes if requisicoes is not None else cfg["requisicoes_max"]),
                            tempo_max_s=float(tempo_max_s if tempo_max_s is not None else float(cfg["tempo_max_min"]) * 60),
                            falhas_seguidas_max=int(cfg["falhas_seguidas_max"]), relogio=relogio)
    proprio = client is None
    prazo = float(cfg.get("prazo_total_s") or 120)
    client = client or httpx.Client(timeout=httpx.Timeout(prazo, connect=30), headers=HEADERS)
    api = Api(client, rodizio.Limitador(float(cfg["intervalo_s"]), relogio=relogio, dormir=dormir), orc, cfg, relogio, dormir)
    antes = anterior(base, date_str)
    r = Rodada(antes, cfg, api, orc, agora, log)
    try:
        r.frente_publicacao()
        if not r.parada:
            r.frente_proposta()
    except Bloqueio as exc:
        r.bloqueio, r.parada = True, str(exc)
        log.error("pncp_contratacoes: sinal de bloqueio; rodada encerrada", motivo=r.parada)
    finally:
        if proprio:
            client.close()
    retiradas = r.reter()
    medicao = r.medicao(retiradas)
    doc = {"snapshot_date": date_str, "fetched_at": medicao["fim"], "fonte": pncp.FONTE_URL,
           "api": [pncp.BASE_URL + pncp.ENDPOINT_PUBLICACAO, pncp.BASE_URL + pncp.ENDPOINT_PROPOSTA], "licenca": pncp.LICENCA, "formato": pncp.FORMATO,
           "parametros": {"modalidades_publicacao": cfg["publicacao"]["modalidades"], "modalidades_proposta": cfg["proposta"]["modalidades"],
                          "por_uf": cfg["proposta"].get("por_uf") or [], "horizonte_dias": cfg["proposta"]["horizonte_dias"], "dias_iniciais": cfg["publicacao"]["dias_iniciais"],
                          "max_atraso_dias": cfg["publicacao"]["max_atraso_dias"], "retencao_dias": cfg["retencao_dias"], "intervalo_s": cfg["intervalo_s"],
                          "classificacao_metodo_versao": contratos_classes.metodo_versao()},
           "contratacoes": dict(sorted(r.contratacoes.items())), "fatias": dict(sorted(r.fatias.items())),
           "publicacao_inicio": dict(sorted(r.publicacao_inicio.items())), "modalidades_por_uf": dict(sorted(r.por_uf_desde.items())), "ultima_execucao": medicao}
    destino = normalized_path(base, date_str, "summary") / ARQUIVO
    licitacoes_abertas.gravar_atomico(destino, doc)
    if gravar_cache:
        try:
            licitacoes_abertas.gravar_atual(base, doc)
        except Exception:  # noqa: BLE001 — o normalizado já está gravado; o estado atual sai na próxima rodada
            log.exception("pncp_contratacoes: estado atual (cache) não gravado")
    log.info("pncp_contratacoes written", **{k: v for k, v in medicao.items() if k not in ("contagens", "parada")}, parada=medicao["parada"])
    return medicao


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="PNCP: contratações de telecom publicadas e com propostas em aberto, em rodadas com orçamento")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; a coleta é sempre incremental (repetir continua de onde parou)")
    p.add_argument("--tempo-max-min", type=float, default=None, help="relógio da rodada, em minutos (padrão: config/pncp_contratacoes.yaml)")
    p.add_argument("--requisicoes", type=int, default=None, help="orçamento de requisições da rodada (padrão: config/pncp_contratacoes.yaml)")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        m = run(a.date, data_dir(), log, tempo_max_s=a.tempo_max_min * 60 if a.tempo_max_min is not None else None, requisicoes=a.requisicoes)
    except Exception:
        log.exception("falha na coleta de pncp_contratacoes")
        return 1
    return 3 if (m.get("bloqueio") or m.get("abortada_por_falhas")) else 0


if __name__ == "__main__":
    sys.exit(main())
