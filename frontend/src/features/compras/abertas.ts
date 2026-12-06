// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { LicitacaoAberta, LicitacoesAbertas } from '../../types/api'

const FUSO = 'America/Sao_Paulo'
const partes = new Intl.DateTimeFormat('pt-BR', { timeZone: FUSO, day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })

function campos(iso: string): Record<string, string> | null {
  const t = Date.parse(iso)
  if (Number.isNaN(t)) return null
  return Object.fromEntries(partes.formatToParts(new Date(t)).map((p) => [p.type, p.value]))
}

/** "21/09/2026 às 10h00", no horário de Brasília (a fonte e as coletas trazem o fuso explícito); sem valor ou ilegível, "—". */
export function dataHoraBr(iso?: string | null): string {
  const c = iso ? campos(iso) : null
  return c ? `${c.day}/${c.month}/${c.year} às ${c.hour}h${c.minute}` : '—'
}

/** "21/09/2026", a data no horário de Brasília. */
export function dataBrasilia(iso?: string | null): string {
  const c = iso ? campos(iso) : null
  return c ? `${c.day}/${c.month}/${c.year}` : '—'
}

/** AAAA-MM-DD no horário de Brasília, para a linha de proveniência dos cartões. */
export function diaIsoBrasilia(iso?: string | null): string | null {
  const c = iso ? campos(iso) : null
  return c ? `${c.year}-${c.month}-${c.day}` : null
}

/** Texto publicado pela API sem as marcações de código (os limites citam campos entre crases). */
export const semCodigo = (t: string) => t.replace(/`/g, '')

/** O prazo de propostas ainda não chegou segundo o relógio informado? Linha sem data de encerramento fica (a API só a publica quando tem a data). */
export function prazoFuturo(l: Pick<LicitacaoAberta, 'encerramento_propostas'>, agora: number): boolean {
  if (!l.encerramento_propostas) return true
  const t = Date.parse(l.encerramento_propostas)
  return Number.isNaN(t) || t > agora
}

/** Só endereços http e https viram link: o campo vem de terceiros. */
export const linkSeguro = (u?: string | null): string | null => (u && /^https?:\/\//i.test(u) ? u : null)

/** A frase de situação que fica sempre à vista, com a data e a hora da coleta em horário de Brasília. */
export const fraseSituacao = (coletadoEm?: string | null) =>
  `Situação segundo o PNCP em ${dataHoraBr(coletadoEm)} (horário de Brasília). A situação de uma licitação muda em horas: confira no sistema de origem antes de qualquer decisão.`

export const FONTE_ABERTAS = 'PNCP, com a classe de serviço inferida por regra'
export const OBJETO_MAX = 140
export const resumirObjeto = (o: string | null) => (o && o.length > OBJETO_MAX ? `${o.slice(0, OBJETO_MAX).trimEnd()}…` : o)

/**
 * A lista de licitações de um órgão sediado num lugar (bloco do município) já com o relógio aplicado: no estado atual, linhas com prazo passado saem e são contadas;
 * na cópia datada tudo fica, como estava naquela coleta.
 */
export interface LicitacoesDoLugar { dados: LicitacoesAbertas; linhas: LicitacaoAberta[]; ocultas: number; atual: boolean }
export function prepararLicitacoes(dados: LicitacoesAbertas | undefined, atual: boolean, agora: number): LicitacoesDoLugar | null {
  if (!dados) return null
  const linhas = atual ? dados.licitacoes.filter((l) => prazoFuturo(l, agora)) : dados.licitacoes
  return { dados, linhas, ocultas: dados.licitacoes.length - linhas.length, atual }
}
