# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""PNCP: contratações de telecomunicações publicadas e com recebimento de propostas em aberto, com itens e resultados, em rodadas da trilha contínua com orçamento de tempo e de requisições.

Fonte: API pública de consulta do PNCP (`pncp.gov.br/api/consulta/v1`) e, para itens e resultados, a API de integração (`pncp.gov.br/api/pncp/v1`), as duas sem chave.
Cinco frentes, nesta prioridade, cada uma até o seu teto acumulado do orçamento da rodada (`frentes` na configuração; a publicação não tem teto):

1. **Publicação** (`/contratacoes/publicacao`): para cada modalidade da configuração, os dias de publicação ainda não lidos por completo (na primeira rodada, os
   últimos `dias_iniciais`), consulta nacional; se a nacional der 5xx ou estourar o prazo, aquele dia e modalidade são lidos UF a UF. O dia corrente nunca fica
   completo: a rodada seguinte o retoma da última página.
2. **Reconciliação** (`/contratacoes/proposta`): rodízio das fatias (modalidade × UF, ou modalidade nacional quando a consulta nacional funciona), a de leitura mais
   antiga primeiro, com o que sobra do orçamento. É a frente que faz a carga das que já estavam em aberto e que vê suspensão, revogação e prorrogação. A contratação
   que deixa de constar numa leitura completa da sua fatia (feita numa rodada só) ganha `ausente_da_consulta_em`; nada é apagado.
3. **Itens** (`…/compras/{ano}/{sequencial}/itens`, rota rápida): todos os itens de cada contratação de telecom guardada ainda sem leitura, as de propostas em aberto
   primeiro (o valor estimado por item e a descrição servem às abertas). Revogadas e anuladas não são lidas.
4. **Resultados** (`…/itens/{n}/resultados`, rota rápida): revisita com recuo crescente depois do encerramento das propostas (`resultados.recuos_dias`), relendo os itens e os
   resultados dos itens com `temResultado` que mudaram, até todos os itens estarem em situação final ou a contratação passar da idade máxima. Só fornecedor pessoa jurídica
   com CNPJ válido é guardado; resultado de pessoa física (CPF) é descartado na leitura e contado. O nome do fornecedor nunca é gravado.
5. **Histórico**: a leitura por data de publicação anda para trás, um dia por vez, a partir do dia mais antigo já lido de cada modalidade, até `historico.ate`. Se chegar lá,
   o que sobra da rodada volta para a reconciliação.

Cada registro lido tem o objeto classificado por `core.contratos_classes`; só os de telecomunicações são guardados (lista branca de `core.pncp.registro_compacto`), e de
todos os lidos ficam só contagens (modalidade, UF, esfera, classe). Nada de `informacaoComplementar`, `usuarioNome`, `processo` ou nome de pessoa; da plataforma de origem
fica só o booleano `via_compras_gov`.

Cortesia: User-Agent do projeto (`core.site`), uma requisição por vez (o executor segura o lock do host), `intervalo_s` entre requisições (`intervalo_rapido_s`, nunca menos
de 1 s, antes das rotas rápidas), prazo TOTAL por requisição.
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
import email.utils
import re
import sys
import time
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from typing import Callable, Iterator, Optional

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
#: estado de itens e resultados de uma contratação, herdado quando a contratação é relida pela consulta
ESTADO_ITENS = ("itens", "itens_lidos_em", "itens_tentou_em", "itens_erro", "itens_incompletos", "resultados_lidos_em", "visitas", "proxima_visita", "revisita_encerrada")
FIM_DA_REVISITA = ("itens_finais", "idade_maxima", "revogada", "anulada")


class Bloqueio(RuntimeError):
    """403 ou resposta que não é JSON: sinal de bloqueio ou de desafio. A rodada para; não se contorna."""


class LimiteDeRequisicoes(Bloqueio):
    """429 que persiste depois das esperas e da redução do ritmo. A rodada para como num orçamento esgotado: o que leu vale e é registrado,
    salvo se não completou nenhuma fatia (aí é bloqueio de fato, e a saída é 3)."""


def _texto_html(corpo: bytes, limite: int = 600) -> str:
    """Texto legível de uma página de erro (sem marcação nem espaços repetidos), para o resumo da rodada."""
    t = re.sub(r"<[^>]+>", " ", corpo.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", t).strip()[:limite]


def _retry_after(valor: Optional[str], agora: Callable[[], _dt.datetime]) -> Optional[float]:
    """Segundos pedidos pelo cabeçalho Retry-After (número ou data HTTP, RFC 9110 §10.2.3); None se ausente ou ilegível."""
    if not valor:
        return None
    valor = valor.strip()
    if valor.isdigit():
        return float(valor)
    try:
        quando = email.utils.parsedate_to_datetime(valor)
    except (TypeError, ValueError):
        return None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=_dt.timezone.utc)
    return max(0.0, (quando - agora()).total_seconds())


class _PrazoEsgotado(Exception):
    pass


def carregar_config(caminho: Optional[Path] = None) -> dict:
    return yaml.safe_load((caminho or CONFIG).read_text(encoding="utf-8")) or {}


class Api:
    """GET com pausa mínima, prazo total, uma nova tentativa em erro transitório e contagem no orçamento e nas falhas por tipo.

    429: desde 2026-12-10 o PNCP limita as requisições por janela de tempo, sem documentar o limite e sem Retry-After (rodada de
    2026-12-22: o primeiro 429 na 80ª requisição, a 2 s; depois de esperar 120, 240 e 480 s, mais 46, 58 e 85 requisições até o
    seguinte; o corpo é uma página HTML "Limite de requisições excedido"). A espera sozinha só adia o próximo 429: além de esperar o
    que o Retry-After pede (ou `espera_429_s`, dobrando), cada 429 dobra a pausa entre requisições, até `intervalo_429_max_s`, pelo
    resto da rodada. Espera maior que `espera_429_max_s`, ou mais de `esperas_429_max` esperas, é `LimiteDeRequisicoes`. Cada 429 fica
    em `detalhes` com o texto do corpo, a requisição da rodada em que veio, os segundos desde o início e a pausa em uso."""

    def __init__(self, client: httpx.Client, limitador: rodizio.Limitador, orc: rodizio.Orcamento, cfg: dict, relogio: Callable[[], float], dormir: Callable[[float], None],
                 orc_rapido: Optional[rodizio.Orcamento] = None):
        self.client, self.limitador, self.orc, self.relogio, self.dormir = client, limitador, orc, relogio, dormir
        self.orc_rapido = orc_rapido or orc
        self.prazo = float(cfg.get("prazo_total_s") or 120)
        self.espera = float(cfg.get("espera_apos_erro_s") or 30)
        self.intervalo = float(cfg.get("intervalo_s") or 2)
        self.intervalo_rapido = max(1.0, float(cfg.get("intervalo_rapido_s") or self.intervalo))   # o piso do projeto vale mesmo nas rotas rápidas
        self.espera_429 = float(cfg.get("espera_429_s") or 120)
        self.espera_429_max = float(cfg.get("espera_429_max_s") or 900)
        self.esperas_429_max = int(cfg.get("esperas_429_max") or 4)
        self.esperas_429 = 0
        self.intervalo_max = max(self.intervalo, float(cfg.get("intervalo_429_max_s") or 16))
        self.intervalo_inicial = self.intervalo
        self.t0 = relogio()
        self.agora: Callable[[], _dt.datetime] = lambda: _dt.datetime.now(_dt.timezone.utc)
        self.falhas: Counter = Counter()
        self.detalhes: dict = {"429": [], "conexao": Counter()}
        self._cabecalhos: httpx.Headers = httpx.Headers()

    def _baixar(self, caminho: str, params: dict) -> tuple[int, bytes]:
        t0 = self.relogio()
        with self.client.stream("GET", pncp.BASE_URL + caminho, params=params) as r:
            self._cabecalhos = r.headers
            partes = []
            for pedaco in r.iter_bytes():
                partes.append(pedaco)
                if self.relogio() - t0 > self.prazo:
                    raise _PrazoEsgotado()
            if self.relogio() - t0 > self.prazo:
                raise _PrazoEsgotado()
            return r.status_code, b"".join(partes)

    def _esperar_429(self, caminho: str, corpo: bytes) -> None:
        """Registra o 429 e dorme o que o servidor pediu; levanta `Bloqueio` se a espera passa do teto ou as esperas acabaram."""
        h = self._cabecalhos
        pedido = _retry_after(h.get("retry-after"), self.agora)
        espera = pedido if pedido is not None else self.espera_429 * 2 ** self.esperas_429
        self.falhas["http_429"] += 1
        gastas = self.orc.gastas + (self.orc_rapido.gastas if self.orc_rapido is not self.orc else 0)
        self.detalhes["429"].append({"caminho": caminho, "retry_after": h.get("retry-after"), "espera_s": round(espera, 1),
                                     "requisicao": gastas, "segundos_desde_inicio": round(self.relogio() - self.t0, 1), "intervalo_s": self.intervalo,
                                     "cabecalhos": {k: v for k, v in h.items() if k.lower().startswith(("retry-", "x-ratelimit", "ratelimit", "server", "via", "x-cache"))},
                                     "corpo": _texto_html(corpo)})
        if espera > self.espera_429_max or self.esperas_429 >= self.esperas_429_max:
            raise LimiteDeRequisicoes(f"HTTP 429 em {caminho} (Retry-After {h.get('retry-after')!r}; {self.esperas_429} espera(s) na rodada, pausa de {self.intervalo:g} s)")
        self.esperas_429 += 1
        self.intervalo = min(self.intervalo * 2, self.intervalo_max)
        self.intervalo_rapido = min(max(self.intervalo_rapido * 2, 1.0), self.intervalo_max)
        self.dormir(espera + 1)

    def get(self, caminho: str, params: dict, rapida: bool = False):
        """(dados, None) ou (None, tipo da falha). 204 é página vazia. 429 espera o Retry-After e repete (`_esperar_429`); levanta `Bloqueio` em
        403, em 429 que passa dos limites e em corpo que não é JSON.

        `rapida`: rota da API de integração (itens, resultados), que responde uma lista JSON; conta no orçamento das rotas rápidas e espera `intervalo_rapido_s`."""
        import json

        tipo = None
        orc = self.orc_rapido if rapida else self.orc
        tentativa = 0
        while tentativa < 2:
            tentativa += 1
            self.limitador.intervalo_s = self.intervalo_rapido if rapida else self.intervalo
            self.limitador.esperar()
            orc.gastar()
            try:
                status, corpo = self._baixar(caminho, params)
            except _PrazoEsgotado:
                tipo = "prazo_total"
            except httpx.TimeoutException:
                tipo = "timeout"
            except httpx.TransportError as exc:
                tipo = "conexao"
                self.detalhes["conexao"][f"{type(exc).__name__}: {str(exc)[:80]}"] += 1
            else:
                if status == 204:
                    return ([] if rapida else {"data": [], "totalRegistros": 0, "totalPaginas": 0}), None
                if status == 429:
                    self._esperar_429(caminho, corpo)
                    tentativa -= 1                         # a requisição repetida depois da espera não gasta a nova tentativa do erro transitório
                    continue
                if status == 403:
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
                    if rapida:
                        if not isinstance(dados, list):
                            raise Bloqueio(f"resposta de {caminho} com formato inesperado")
                        return dados, None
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


def _somar_intervalo(intervalos: list, dia: str) -> list:
    """Intervalos [de, ate] de dias completos (ISO), ordenados e sem sobreposição, com `dia` incluído (dias vizinhos se fundem)."""
    d = _dt.date.fromisoformat(dia)
    todos = sorted([[_dt.date.fromisoformat(a), _dt.date.fromisoformat(b)] for a, b in intervalos] + [[d, d]])
    saida: list = []
    for a, b in todos:
        if saida and a <= saida[-1][1] + _dt.timedelta(days=1):
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return [[a.isoformat(), b.isoformat()] for a, b in saida]


class Rodada:
    """Uma rodada: estado herdado, as frentes e a medição."""

    def __init__(self, antes: dict, cfg: dict, api: Api, orc: rodizio.Orcamento, agora: Callable[[], _dt.datetime], log, orc_rapido: Optional[rodizio.Orcamento] = None):
        self.cfg, self.api, self.orc, self.agora, self.log = cfg, api, orc, agora, log
        self.orc_rapido = orc_rapido or orc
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
        self.limite_429 = False
        self.historico: dict[str, str] = dict(antes.get("historico") or {})      # modalidade → dia mais antigo lido por completo indo para trás
        self.historico_completo = False
        self.dias_lidos: dict[str, list] = {k: [list(x) for x in v] for k, v in (antes.get("dias_lidos") or {}).items()}
        for f in self.fatias.values():                        # normalizado anterior ao registro dos dias lidos: os dias completos que ainda estão nas fatias
            if f.get("frente") == "publicacao" and not f.get("uf") and f.get("completa") and f.get("dia"):
                self._marcar_dia(f["modalidade"], f["dia"])
        self.teto: Optional[float] = None                     # teto acumulado da frente em curso (fração do relógio e das requisições)
        self.teto_rapido = False                              # a frente em curso só faz requisições rápidas: o teto de requisições lentas não vale para ela
        self.frente_parada: Optional[str] = None
        self.propostas_feitas: set[str] = set()
        self.frentes: dict[str, dict] = {}
        self.n: Counter = Counter()                           # contadores das frentes novas (itens, visitas, resultados, descartes, histórico)

    def _marcar_dia(self, mod, dia: str) -> None:
        m = str(mod)
        self.dias_lidos[m] = _somar_intervalo(self.dias_lidos.get(m) or [], dia)

    # ── orçamento por frente ─────────────────────────────────────────────────────────────────────

    def _teto_atingido(self) -> Optional[str]:
        """Motivo para a frente em curso parar por ter chegado ao seu teto (a rodada continua nas frentes seguintes), ou None."""
        if self.teto is None or self.teto >= 1:
            return None
        if self.orc.tempo_max_s and self.orc.relogio() - self.orc.t0 >= self.teto * self.orc.tempo_max_s:
            return f"teto da frente: {self.teto:.0%} do relógio da rodada"
        if not self.teto_rapido and self.orc.requisicoes and self.orc.gastas >= self.teto * self.orc.requisicoes:
            return f"teto da frente: {self.teto:.0%} das requisições da rodada"
        return None

    def _parar(self, rapida: bool = False) -> bool:
        """Verdadeiro se a frente em curso deve parar. Esgotamento do orçamento da rodada vai para `self.parada` (a rodada acaba); o teto da frente, não."""
        self.parada = self.orc.motivo_parada() or (self.orc_rapido.motivo_parada() if rapida and self.orc_rapido is not self.orc else None)
        if self.parada:
            return True
        motivo = self._teto_atingido()
        if motivo:
            self.frente_parada = motivo
            return True
        return False

    @contextmanager
    def frente(self, nome: str, teto: Optional[float], rapida: bool = False) -> Iterator[None]:
        """Roda uma frente com o seu teto e registra a medição dela (requisições, segundos, motivo da parada)."""
        self.teto, self.teto_rapido, self.frente_parada = teto, rapida, None
        r0, q0, t0 = self.orc.gastas, self.orc_rapido.gastas if self.orc_rapido is not self.orc else 0, self.orc.relogio()
        try:
            yield
        except LimiteDeRequisicoes as exc:
            self.limite_429, self.parada = True, str(exc)
            raise
        except Bloqueio as exc:
            self.bloqueio, self.parada = True, str(exc)
            raise
        finally:
            m = self.frentes.setdefault(nome, {"requisicoes": 0, "requisicoes_rapidas": 0, "segundos": 0.0, "teto": teto, "parada": None})
            m["requisicoes"] += self.orc.gastas - r0
            m["requisicoes_rapidas"] += (self.orc_rapido.gastas - q0) if self.orc_rapido is not self.orc else 0
            m["segundos"] = round(m["segundos"] + self.orc.relogio() - t0, 1)
            m["parada"] = self.parada or self.frente_parada
            self.teto, self.teto_rapido = None, False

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
            cg = self.cfg.get("compras_gov") or {}
            novo = pncp.registro_compacto(r, lida_em, cls, via=pncp.via_compras_gov(r, cg.get("usuario_nome") or (), cg.get("hosts") or ()))
            if novo is None:
                continue
            if velho is None:
                self.novos_telecom += 1
            else:
                for k in ESTADO_ITENS:
                    if k in velho:
                        novo[k] = velho[k]
                if velho.get("encerramento_propostas") != novo.get("encerramento_propostas") and novo.get("revisita_encerrada") not in ("revogada", "anulada"):
                    novo.pop("proxima_visita", None)               # o encerramento mudou (prorrogação): a agenda de revisitas recomeça dele
                    novo.pop("revisita_encerrada", None)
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
            if self._parar():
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

    def _dia_publicacao(self, mod: int, dia: _dt.date, frente: str = "publicacao") -> Optional[str]:
        """Lê um dia de publicação de uma modalidade (nacional; UF a UF se a nacional falhar). "parada", "completa" ou None (falha ou dia corrente)."""
        d = dia.isoformat()
        corrente = dia >= self.hoje
        nac_k = f"{frente}:{mod}:{d}:{NACIONAL}"
        nac = self.fatias.setdefault(nac_k, {"frente": frente, "modalidade": mod, "uf": None, "dia": d, "lida_em": None, "completa": False})
        if nac.get("completa"):
            return "completa"
        params = {"dataInicial": d.replace("-", ""), "dataFinal": d.replace("-", ""), "codigoModalidadeContratacao": mod}
        if not nac.get("por_uf"):
            r = self._ler_fatia(nac_k, nac, pncp.ENDPOINT_PUBLICACAO, params, dia_corrente=corrente)
            if r == "parada":
                return r
            if r == "completa":
                if not nac.get("completa"):
                    return None
                self.dias_completos += 1 if frente == "publicacao" else 0
                self._marcar_dia(mod, d)
                return "completa"
            if nac.get("erro") not in TRANSITORIAS:
                return None
            nac["por_uf"] = True                                # a nacional falhou mesmo com nova tentativa: este dia e modalidade, UF a UF
            nac.pop("em_curso", None)
        todas = True
        for uf in pncp.UFS:
            k = f"{frente}:{mod}:{d}:{uf}"
            f = self.fatias.setdefault(k, {"frente": frente, "modalidade": mod, "uf": uf, "dia": d, "lida_em": None, "completa": False})
            if f.get("completa"):
                continue
            r = self._ler_fatia(k, f, pncp.ENDPOINT_PUBLICACAO, {**params, "uf": uf}, dia_corrente=corrente)
            if r == "parada":
                return r
            todas = todas and bool(f.get("completa"))
        if todas and not corrente:
            nac.update({"completa": True, "lida_em": pncp.utc_iso(self.agora()), "erro": None})
            self.dias_completos += 1 if frente == "publicacao" else 0
            self._marcar_dia(mod, d)
            for uf in pncp.UFS:
                self.fatias.pop(f"{frente}:{mod}:{d}:{uf}", None)
            return "completa"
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
        feitas = self.propostas_feitas                        # na rodada: a sobra que volta do histórico não relê o que já foi lido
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

    # ── itens e resultados ───────────────────────────────────────────────────────────────────────

    def _base_revisita(self, reg: dict) -> Optional[_dt.date]:
        """Dia a partir do qual se contam os recuos: o do encerramento das propostas ou, sem ele, o da publicação."""
        v = reg.get("encerramento_propostas") or reg.get("publicada_em")
        try:
            return _dt.date.fromisoformat(v[:10]) if v else None
        except ValueError:
            return None

    def _proxima_depois(self, reg: dict, dia: _dt.date) -> tuple[Optional[str], Optional[str]]:
        """(próxima visita, motivo do fim): o primeiro recuo que cai depois de `dia` e dentro da idade máxima, ou o fim da revisita."""
        cfg = self.cfg.get("resultados") or {}
        base = self._base_revisita(reg)
        if base is None:
            return None, "idade_maxima"
        idade = (dia - base).days
        for r in cfg.get("recuos_dias") or [7]:
            if int(r) > idade and int(r) <= int(cfg.get("idade_maxima_dias") or 365):
                return (base + _dt.timedelta(days=int(r))).isoformat(), None
        return None, "idade_maxima"

    def proxima_visita(self, reg: dict) -> Optional[str]:
        """Data da próxima visita para resultado (None: não há mais). Revogada e anulada não são revisitadas."""
        if reg.get("situacao_id") in (pncp.REVOGADA, pncp.ANULADA) or reg.get("revisita_encerrada"):
            return None
        if reg.get("proxima_visita"):
            return reg["proxima_visita"]
        if not reg.get("resultados_lidos_em"):
            base = self._base_revisita(reg)
            primeiro = int(((self.cfg.get("resultados") or {}).get("recuos_dias") or [7])[0])
            return (base + _dt.timedelta(days=primeiro)).isoformat() if base else None
        return self._proxima_depois(reg, _dt.date.fromisoformat(reg["resultados_lidos_em"][:10]))[0]

    def _vencida(self, reg: dict) -> bool:
        prox = self.proxima_visita(reg)
        return bool(prox) and prox <= self.hoje.isoformat()

    def _ler_itens(self, reg: dict) -> Optional[list]:
        """Todos os itens da contratação (página a página até a última), com os resultados já lidos de cada item preservados. None se falhou ou o orçamento acabou."""
        caminho = pncp.caminho_itens(reg)
        agora = pncp.utc_iso(self.agora())
        if caminho is None:
            reg.update({"itens_erro": "sem_chave", "itens_tentou_em": agora})
            return None
        cfg = self.cfg.get("itens") or {}
        tam, maximo = int(cfg.get("tamanho_pagina") or 50), int(cfg.get("paginas_max") or 40)
        brutos: list = []
        for pagina in range(1, maximo + 1):
            if self._parar(rapida=True):
                return None
            dados, falha = self.api.get(caminho, {"pagina": pagina, "tamanhoPagina": tam}, rapida=True)
            if dados is None:
                reg.update({"itens_erro": falha, "itens_tentou_em": agora})
                if falha in TRANSITORIAS:
                    self.orc.falha()
                self.n["itens_falhas"] += 1
                return None
            self.orc.sucesso()
            brutos += [x for x in dados if isinstance(x, dict)]
            if len(dados) < tam:
                break
        else:
            reg["itens_incompletos"] = True                        # passou de `paginas_max`: fica com o que leu, marcado
        velhos = {it.get("numero"): it for it in reg.get("itens") or []}
        itens = []
        for b in brutos:
            it = pncp.item_compacto(b)
            if it is None:
                continue
            v = velhos.get(it["numero"])
            if v and v.get("resultados") is not None:
                it["resultados"], it["resultados_de"] = v["resultados"], v.get("resultados_de")
                if v.get("resultados_descartados"):
                    it["resultados_descartados"] = v["resultados_descartados"]
            itens.append(it)
        itens.sort(key=lambda x: x["numero"])
        reg.update({"itens": itens, "itens_lidos_em": agora, "itens_erro": None})
        self.n["contratacoes_itens_lidas"] += 1
        self.n["itens_lidos"] += len(itens)
        return itens

    def _visitar(self, reg: dict) -> None:
        """Visita para resultado: relê os itens e lê os resultados dos itens com `temResultado` que não estão em situação final com resultado já lido sem mudança."""
        itens = self._ler_itens(reg)
        if itens is None:
            return
        base = pncp.caminho_itens(reg)
        completa = True
        for it in itens:
            if not it["tem_resultado"]:
                continue
            if it.get("resultados") is not None and it["situacao_id"] in pncp.ITEM_FINAL and it.get("resultados_de") == it.get("atualizado_em"):
                continue
            if self._parar(rapida=True):
                return                                             # a visita fica para a próxima rodada; a agenda não anda
            dados, falha = self.api.get(f"{base}/{it['numero']}/resultados", {}, rapida=True)
            if dados is None:
                self.n["resultados_falhas"] += 1
                if falha in TRANSITORIAS:                          # tenta de novo na próxima rodada: a visita não conta
                    self.orc.falha()
                    completa = False
                else:                                              # 404 e afins: o item fica sem resultado nesta visita, e a agenda anda (senão a mesma falha voltaria toda rodada)
                    it.update({"resultados": [], "resultados_de": None, "resultados_erro": falha})
                continue
            self.orc.sucesso()
            bons, fora = [], Counter()
            for x in dados:
                if not isinstance(x, dict):
                    continue
                c, motivo = pncp.resultado_compacto(x)
                if c is None:
                    fora[motivo] += 1
                else:
                    bons.append(c)
            bons.sort(key=lambda c: (c["sequencial"] or 0, c["ordem_srp"] or 0, c["cnpj"]))
            it.update({"resultados": bons, "resultados_de": it.get("atualizado_em")})
            it.pop("resultados_erro", None)
            if fora:
                it["resultados_descartados"] = dict(sorted(fora.items()))
            else:
                it.pop("resultados_descartados", None)
            self.n["resultados_lidos"] += 1
            self.n["resultados_pj"] += len(bons)
            for k, v in fora.items():
                self.n[f"descartados_{k}"] += v
        if not completa:
            return
        reg["resultados_lidos_em"] = pncp.utc_iso(self.agora())
        reg["visitas"] = int(reg.get("visitas") or 0) + 1
        self.n["visitas"] += 1
        if itens and all(it["situacao_id"] in pncp.ITEM_FINAL and (not it["tem_resultado"] or it.get("resultados") is not None) for it in itens):
            reg["proxima_visita"], reg["revisita_encerrada"] = None, "itens_finais"
        else:
            reg["proxima_visita"], reg["revisita_encerrada"] = self._proxima_depois(reg, self.hoje)
        if reg["revisita_encerrada"]:
            self.n[f"revisita_encerrada_{reg['revisita_encerrada']}"] += 1

    def _pode_ler_itens(self, reg: dict) -> bool:
        if reg.get("itens") is not None or reg.get("situacao_id") in (pncp.REVOGADA, pncp.ANULADA):
            return False
        if not reg.get("itens_erro") or not reg.get("itens_tentou_em"):
            return True
        espera = int((self.cfg.get("itens") or {}).get("reler_apos_falha_dias") or 3)
        return (self.hoje - _dt.date.fromisoformat(reg["itens_tentou_em"][:10])).days >= espera

    def frente_itens(self) -> None:
        """Itens das contratações guardadas ainda sem leitura: as de propostas em aberto primeiro, depois a publicada mais recente. A que já está na hora de buscar
        resultado é visitada de uma vez (itens e resultados)."""
        agora = self.agora()
        pend = [(nc, reg) for nc, reg in self.contratacoes.items() if self._pode_ler_itens(reg)]

        def chave(kv):
            nc, reg = kv
            enc = pncp.instante(reg.get("encerramento_propostas"))
            aberta = reg.get("situacao_id") == pncp.DIVULGADA and enc is not None and enc > agora
            return (not aberta, "".join(chr(0x7f - ord(c)) for c in (reg.get("publicada_em") or "")), nc)

        for _nc, reg in sorted(pend, key=chave):
            if self._parar(rapida=True):
                return
            if self._vencida(reg):
                self._visitar(reg)
            else:
                self._ler_itens(reg)

    def frente_resultados(self) -> None:
        """Revisitas vencidas (itens já lidos), a mais atrasada primeiro."""
        hoje = self.hoje.isoformat()
        vencidas = sorted((p, nc) for nc, reg in self.contratacoes.items() if reg.get("itens") is not None and (p := self.proxima_visita(reg)) and p <= hoje)
        for _p, nc in vencidas:
            if self._parar(rapida=True):
                return
            self._visitar(self.contratacoes[nc])

    # ── histórico ────────────────────────────────────────────────────────────────────────────────

    def frente_historico(self, ate: Optional[_dt.date] = None, tentativas: int = 1) -> None:
        """Publicação para trás: a modalidade com o dia mais antigo lido mais recente anda um dia, até `historico.ate`. Dia que falha encerra a frente na rodada.

        Na carga inicial, `ate` para a frente antes da data-limite (sem dar o histórico por completo) e `tentativas` relê o dia que falhou: a segunda leitura
        já vai UF a UF, e a fonte devolve 5xx com frequência suficiente para um dia perdido custar a carga inteira."""
        cfg = self.cfg.get("historico") or {}
        if not cfg.get("ate"):
            self.historico_completo = True
            return
        limite = _dt.date.fromisoformat(str(cfg["ate"]))
        ate = max(ate, limite) if ate else limite
        mods = [str(m) for m in cfg.get("modalidades") or self.cfg["publicacao"]["modalidades"]]
        ordem = {m: i for i, m in enumerate(mods)}
        inicio_padrao = (self.hoje - _dt.timedelta(days=int(self.cfg["publicacao"]["dias_iniciais"]) - 1)).isoformat()
        for m in mods:
            self.historico.setdefault(m, self.publicacao_inicio.get(m) or inicio_padrao)
        while True:
            cands = [m for m in mods if _dt.date.fromisoformat(self.historico[m]) - _dt.timedelta(days=1) >= ate]
            if not cands:
                self.historico_completo = ate <= limite
                return
            m = max(cands, key=lambda m: (self.historico[m], -ordem[m]))
            dia = _dt.date.fromisoformat(self.historico[m]) - _dt.timedelta(days=1)
            for _ in range(max(1, tentativas)):
                r = self._dia_publicacao(int(m), dia, frente="historico")
                if r in ("parada", "completa"):
                    break
            if r == "parada":
                return
            if r != "completa":
                self.n["historico_dias_com_falha"] += 1
                return
            self.historico[m] = dia.isoformat()
            self.fatias.pop(f"historico:{m}:{dia.isoformat()}:{NACIONAL}", None)
            self.n["historico_dias_completos"] += 1

    # ── fechamento ───────────────────────────────────────────────────────────────────────────────

    def reter(self) -> int:
        """Tira do normalizado a contratação publicada há mais de `retencao_dias` (e antes de `historico.ate`) cujo encerramento das propostas já passou (ou não existe)."""
        piso = (self.hoje - _dt.timedelta(days=int(self.cfg["retencao_dias"]))).isoformat()
        ate = str((self.cfg.get("historico") or {}).get("ate") or "")
        piso = min(piso, ate) if ate else piso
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
                "detalhes_falhas": {"429": self.api.detalhes["429"][-10:], "conexao": dict(self.api.detalhes["conexao"].most_common(10))},
                "fatias_completas": dict(sorted(self.completas.items())), "fatias_proposta": len(prop), "fatias_proposta_sem_leitura": sum(1 for f in prop if not f.get("lida_em")),
                "fatias_proposta_em_curso": sum(1 for f in prop if f.get("em_curso")), "dias_publicacao_completos": self.dias_completos, "dias_publicacao_pendentes": pub_pend,
                "registros_lidos": len(self.lidos), "telecom_lidos": sum(1 for t in self.lidos.values() if contratos_classes.eh_telecom(t[3])), "telecom_novos": self.novos_telecom,
                "ausentes_marcados": self.ausentes, "retiradas_por_retencao": retiradas, "contratacoes_guardadas": len(self.contratacoes),
                "contagens": licitacoes_abertas.contagem(self.lidos.values()), "parada": self.parada, "bloqueio": self.bloqueio,
                "limite_429": self.limite_429, "ritmo": {"intervalo_inicial_s": self.api.intervalo_inicial, "intervalo_final_s": self.api.intervalo},
                "abortada_por_falhas": bool(self.parada) and "falhas seguidas" in (self.parada or ""),
                "requisicoes_rapidas_gastas": self.orc_rapido.gastas if self.orc_rapido is not self.orc else 0, "frentes": self.frentes,
                "itens": {k: self.n.get(k, 0) for k in ("contratacoes_itens_lidas", "itens_lidos", "itens_falhas", "visitas", "resultados_lidos", "resultados_falhas", "resultados_pj",
                                                         "descartados_pessoa_fisica", "descartados_sem_cnpj", "revisita_encerrada_itens_finais", "revisita_encerrada_idade_maxima")},
                "historico": {"dias_completos": self.n.get("historico_dias_completos", 0), "dias_com_falha": self.n.get("historico_dias_com_falha", 0),
                              "completo": self.historico_completo, "dia_mais_antigo": dict(sorted(self.historico.items()))},
                "estado_itens": self.estado_itens()}

    def estado_itens(self) -> dict:
        """Retrato do estado de itens e resultados das contratações guardadas (para a medição e para a cobertura do produto)."""
        c: Counter = Counter()
        hoje = self.hoje.isoformat()
        for reg in self.contratacoes.values():
            c["contratacoes"] += 1
            if reg.get("itens") is not None:
                c["com_itens"] += 1
                if any(r for it in reg["itens"] for r in it.get("resultados") or []):
                    c["com_resultado_pj"] += 1
            elif reg.get("situacao_id") not in (pncp.REVOGADA, pncp.ANULADA):
                c["sem_itens"] += 1
            p = self.proxima_visita(reg)
            if p and reg.get("itens") is not None:
                c["revisita_vencida" if p <= hoje else "revisita_agendada"] += 1
            via = reg.get("via_compras_gov")
            c["via_compras_gov" if via else ("outras_plataformas" if via is False else "plataforma_desconhecida")] += 1
        return {k: c.get(k, 0) for k in ("contratacoes", "com_itens", "sem_itens", "com_resultado_pj", "revisita_vencida", "revisita_agendada", "via_compras_gov",
                                         "outras_plataformas", "plataforma_desconhecida")}


def run(date_str: str, base: Path, log, client: Optional[httpx.Client] = None, cfg: Optional[dict] = None, tempo_max_s: Optional[float] = None,
        requisicoes: Optional[int] = None, agora: Optional[Callable[[], _dt.datetime]] = None, relogio: Callable[[], float] = time.monotonic,
        dormir: Callable[[float], None] = time.sleep, gravar_cache: bool = True, carga_inicial_dias: Optional[int] = None,
        requisicoes_rapidas: Optional[int] = None) -> dict:
    """Uma rodada. `carga_inicial_dias` é a carga dirigida de uma instalação nova (ou de uma janela que faltou): depois da publicação, o histórico anda sem teto
    até N dias atrás, itens e resultados rodam sem teto e a reconciliação fica com o que sobrar. Sem ele, vale a divisão de `frentes` da configuração."""
    cfg = cfg or carregar_config()
    agora = agora or (lambda: _dt.datetime.now(_dt.timezone.utc))
    tempo = float(tempo_max_s if tempo_max_s is not None else float(cfg["tempo_max_min"]) * 60)
    orc = rodizio.Orcamento(requisicoes=int(requisicoes if requisicoes is not None else cfg["requisicoes_max"]), tempo_max_s=tempo,
                            falhas_seguidas_max=int(cfg["falhas_seguidas_max"]), relogio=relogio)
    orc_rapido = rodizio.Orcamento(requisicoes=int(requisicoes_rapidas if requisicoes_rapidas is not None else cfg.get("requisicoes_rapidas_max") or 0),
                                   tempo_max_s=tempo, relogio=relogio)
    orc_rapido.t0 = orc.t0
    proprio = client is None
    prazo = float(cfg.get("prazo_total_s") or 120)
    client = client or httpx.Client(timeout=httpx.Timeout(prazo, connect=30), headers=HEADERS)
    api = Api(client, rodizio.Limitador(float(cfg["intervalo_s"]), relogio=relogio, dormir=dormir), orc, cfg, relogio, dormir, orc_rapido=orc_rapido)
    api.agora = agora
    antes = anterior(base, date_str)
    # O ritmo aprendido passa à rodada seguinte pela metade: sem 429 ele volta ao `intervalo_s` em poucas rodadas; com 429, não recomeça rápido demais.
    final = ((antes.get("ultima_execucao") or {}).get("ritmo") or {}).get("intervalo_final_s")
    if isinstance(final, (int, float)) and final / 2 > api.intervalo:
        api.intervalo = min(final / 2, api.intervalo_max)
    api.intervalo_inicial = api.intervalo
    r = Rodada(antes, cfg, api, orc, agora, log, orc_rapido=orc_rapido)
    tetos = cfg.get("frentes") or {}
    try:
        with r.frente("publicacao", None):
            r.frente_publicacao()
        if carga_inicial_dias:
            with r.frente("historico", None):
                if not r.parada:
                    r.frente_historico(ate=r.hoje - _dt.timedelta(days=int(carga_inicial_dias) - 1), tentativas=3)
            with r.frente("itens", None, rapida=True):
                if not r.parada:
                    r.frente_itens()
            with r.frente("resultados", None, rapida=True):
                if not r.parada:
                    r.frente_resultados()
            with r.frente("proposta", None):
                if not r.parada:
                    r.frente_proposta()
        else:
            with r.frente("proposta", tetos.get("proposta_ate")):
                if not r.parada:
                    r.frente_proposta()
        if not carga_inicial_dias and tetos.get("itens_ate") is not None:              # sem tetos na configuração, as frentes novas não rodam
            with r.frente("itens", tetos.get("itens_ate"), rapida=True):
                if not r.parada:
                    r.frente_itens()
            with r.frente("resultados", tetos.get("resultados_ate"), rapida=True):
                if not r.parada:
                    r.frente_resultados()
            with r.frente("historico", tetos.get("historico_ate")):
                if not r.parada:
                    r.frente_historico()
            if r.historico_completo and not r.parada:      # o histórico chegou à data-limite: o que sobra volta para a reconciliação
                with r.frente("proposta", None):
                    r.frente_proposta()
    except LimiteDeRequisicoes as exc:
        r.limite_429, r.parada = True, str(exc)
        log.warning("pncp_contratacoes: limite de requisições do PNCP; rodada encerrada com o que leu", motivo=r.parada)
    except Bloqueio as exc:
        r.bloqueio, r.parada = True, str(exc)
        log.error("pncp_contratacoes: sinal de bloqueio; rodada encerrada", motivo=r.parada)
    finally:
        if proprio:
            client.close()
    retiradas = r.reter()
    medicao = r.medicao(retiradas)
    doc = {"snapshot_date": date_str, "fetched_at": medicao["fim"], "fonte": pncp.FONTE_URL,
           "api": [pncp.BASE_URL + pncp.ENDPOINT_PUBLICACAO, pncp.BASE_URL + pncp.ENDPOINT_PROPOSTA, pncp.BASE_URL + pncp.ENDPOINT_ITENS, pncp.BASE_URL + pncp.ENDPOINT_RESULTADOS],
           "licenca": pncp.LICENCA, "formato": pncp.FORMATO,
           "parametros": {"modalidades_publicacao": cfg["publicacao"]["modalidades"], "modalidades_proposta": cfg["proposta"]["modalidades"],
                          "por_uf": cfg["proposta"].get("por_uf") or [], "horizonte_dias": cfg["proposta"]["horizonte_dias"], "dias_iniciais": cfg["publicacao"]["dias_iniciais"],
                          "max_atraso_dias": cfg["publicacao"]["max_atraso_dias"], "retencao_dias": cfg["retencao_dias"], "intervalo_s": cfg["intervalo_s"],
                          "classificacao_metodo_versao": contratos_classes.metodo_versao(), "frentes": cfg.get("frentes") or {},
                          "recuos_dias": (cfg.get("resultados") or {}).get("recuos_dias"), "idade_maxima_dias": (cfg.get("resultados") or {}).get("idade_maxima_dias"),
                          "historico_ate": (cfg.get("historico") or {}).get("ate"), "modalidades_historico": (cfg.get("historico") or {}).get("modalidades")},
           "contratacoes": dict(sorted(r.contratacoes.items())), "fatias": dict(sorted(r.fatias.items())),
           "publicacao_inicio": dict(sorted(r.publicacao_inicio.items())), "modalidades_por_uf": dict(sorted(r.por_uf_desde.items())),
           "historico": dict(sorted(r.historico.items())), "dias_lidos": {k: v for k, v in sorted(r.dias_lidos.items(), key=lambda kv: int(kv[0]))}, "ultima_execucao": medicao}
    destino = normalized_path(base, date_str, "summary") / ARQUIVO
    licitacoes_abertas.gravar_atomico(destino, doc)
    if gravar_cache:
        try:
            licitacoes_abertas.gravar_atual(base, doc)
        except Exception:  # noqa: BLE001 — o normalizado já está gravado; o estado atual sai na próxima rodada
            log.exception("pncp_contratacoes: estado atual (cache) não gravado")
    log.info("pncp_contratacoes written", **{k: v for k, v in medicao.items() if k not in ("contagens", "parada", "frentes", "estado_itens")}, parada=medicao["parada"])
    return medicao


def codigo_de_saida(m: dict) -> int:
    """3 = bloqueio, falhas seguidas, ou limite de requisições sem nenhuma fatia completa; 0 nos demais. O limite com progresso sai 0 para o
    executor registrar a versão: com 3 ele não registra, e de 2026-12-10 a 2026-12-22 os snapshots publicaram o PNCP de 2026-12-09."""
    if m.get("bloqueio") or m.get("abortada_por_falhas"):
        return 3
    if m.get("limite_429") and not sum((m.get("fatias_completas") or {}).values()):
        return 3
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="PNCP: contratações de telecom publicadas e com propostas em aberto, em rodadas com orçamento")
    p.add_argument("--date", default=today_str())
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; a coleta é sempre incremental (repetir continua de onde parou)")
    p.add_argument("--tempo-max-min", type=float, default=None, help="relógio da rodada, em minutos (padrão: config/pncp_contratacoes.yaml)")
    p.add_argument("--requisicoes", type=int, default=None, help="orçamento de requisições da rodada (padrão: config/pncp_contratacoes.yaml)")
    p.add_argument("--requisicoes-rapidas", type=int, default=None, help="orçamento das rotas de itens e resultados (padrão: config/pncp_contratacoes.yaml)")
    p.add_argument("--carga-inicial-dias", type=int, default=None,
                   help="carga dirigida: depois da publicação, o histórico anda sem teto até N dias atrás, itens e resultados sem teto, reconciliação com o que sobrar")
    a = p.parse_args(argv)
    log = configure_logging()
    try:
        m = run(a.date, data_dir(), log, tempo_max_s=a.tempo_max_min * 60 if a.tempo_max_min is not None else None, requisicoes=a.requisicoes,
                carga_inicial_dias=a.carga_inicial_dias, requisicoes_rapidas=a.requisicoes_rapidas)
    except Exception:
        log.exception("falha na coleta de pncp_contratacoes")
        return 1
    return codigo_de_saida(m)


if __name__ == "__main__":
    sys.exit(main())
