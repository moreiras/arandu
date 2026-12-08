// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { FraseResumo } from '../../components/ui/ResumoEmTexto'
import { n0, palavra } from '../../lib/sintese'
import type { LicitacoesAbertasResumo } from '../../types/api'
import { ESFERA } from '../contratos/classes'
import { dataHoraBr, FONTE_ABERTAS } from './abertas'
import { listaE, pct0 } from './formato'

export const REGRAS_COMPRAS_ABERTAS = 'compras-abertas-1'

/** Esfera como informada na fonte; id sem rótulo conhecido aparece sem os sublinhados. */
export const rotuloEsfera = (e: string) => ESFERA[e] ?? e.replace(/_/g, ' ')

/**
 * Texto de "fora da lista": o que a coleta viu e não entrou na tabela. Suspensas não têm janela; revogadas, anuladas, prazo já encerrado e sem data de encerramento
 * só são contadas dentro da janela publicada (`janela_fora_da_lista_dias`). Contagem zero não gera frase.
 */
export function foraDaLista(d: LicitacoesAbertasResumo): string[] {
  const f = d.resumo.fora_da_lista
  if (!f) return []        // no recorte por UF a API manda nulo: a contagem é nacional e não pode passar por número da UF
  const dias = d.resumo.janela_fora_da_lista_dias
  const itens: string[] = []
  if (f.suspensas > 0) itens.push(`${n0(f.suspensas)} ${palavra(f.suspensas, 'suspensa', 'suspensas')}`)
  const recentes: string[] = []
  if (f.revogadas > 0) recentes.push(`${n0(f.revogadas)} ${palavra(f.revogadas, 'revogada', 'revogadas')}`)
  if (f.anuladas > 0) recentes.push(`${n0(f.anuladas)} ${palavra(f.anuladas, 'anulada', 'anuladas')}`)
  if (f.encerramento_passado > 0) recentes.push(`${n0(f.encerramento_passado)} com o prazo de propostas já encerrado`)
  if ((f.sem_data_de_encerramento ?? 0) > 0) recentes.push(`${n0(f.sem_data_de_encerramento ?? 0)} sem data de encerramento`)
  if ((f.ausentes_da_consulta ?? 0) > 0) itens.push(`${n0(f.ausentes_da_consulta ?? 0)} que ${palavra(f.ausentes_da_consulta, 'deixou', 'deixaram')} de constar na consulta do PNCP`)
  const frases: string[] = []
  if (itens.length > 0) frases.push(`Ficaram fora da lista ${listaE(itens)}`)
  if (recentes.length > 0) frases.push(`${frases.length > 0 ? 'Também ficaram' : 'Ficaram'} fora da lista, nos últimos ${n0(dias)} dias, ${listaE(recentes)}`)
  return frases.map((t) => `${t}.`)
}

/**
 * Resumo da aba "Em aberto": só contagens do que o PNCP trazia na coleta, sem juízo. Os números são os do resumo (nacional ou da UF filtrada); frase cujo dado falta não é gerada.
 */
export function frasesAbertas(d: LicitacoesAbertasResumo, uf?: string): FraseResumo[] {
  const t = d.resumo.total
  const base = { selo: 'inferido' as const, fonte: FONTE_ABERTAS, dataRef: d.coletado_em }
  const onde = uf ? ` em ${uf}` : ''
  const frases: FraseResumo[] = [{
    id: 'total', paragrafo: 'a', ...base,
    texto: `Na coleta de ${dataHoraBr(d.coletado_em)}, o PNCP trazia ${n0(t.licitacoes)} ${palavra(t.licitacoes, 'licitação', 'licitações')} de telecomunicações${onde} com recebimento de propostas até data futura, das quais ${n0(t.conectividade)} ${palavra(t.conectividade, 'é', 'são')} de conectividade.`,
  }]
  const esferas = d.resumo.por_esfera.filter((e) => e.licitacoes > 0)
  if (esferas.length > 0) {
    frases.push({
      id: 'esfera', paragrafo: 'a', ...base,
      texto: `Por esfera do órgão, como informada na fonte: ${esferas.map((e) => `${rotuloEsfera(e.esfera).toLowerCase()}, ${n0(e.licitacoes)}`).join('; ')}.`,
    })
  }
  const enc = d.resumo.encerramento
  if (t.licitacoes > 0 && enc.primeiro && enc.ultimo) {
    frases.push({
      id: 'prazos', paragrafo: 'b', ...base,
      texto: `Os prazos para o recebimento de propostas vão de ${dataHoraBr(enc.primeiro)} a ${dataHoraBr(enc.ultimo)}.`,
    })
  }
  if (t.licitacoes > 0) {
    frases.push({
      id: 'valor', paragrafo: 'b', ...base,
      texto: `${n0(t.com_valor_estimado)} ${palavra(t.com_valor_estimado, 'informa', 'informam')} valor estimado e ${n0(t.sem_valor_estimado)} ${palavra(t.sem_valor_estimado, 'não informa', 'não informam')}; valor não informado não é valor zero.`,
    })
  }
  const fora = foraDaLista(d)
  if (fora.length > 0) frases.push({ id: 'fora', paragrafo: 'c', ...base, texto: fora.join(' ') })
  // A precisão da regra fica à vista, não só no "Como ler": nesta lista o erro da classe põe na tabela licitação que não é de telecomunicações.
  const a = d.classificacao?.avaliacao
  if (a?.telecom && a?.conectividade) {
    frases.push({
      id: 'precisao', paragrafo: 'd', ...base, dataRef: a.medida_em,
      texto: `A classe de serviço é inferida por regra sobre o texto do objeto. Numa amostra de teste de ${n0(a.n)} objetos de editais, ${pct0(a.telecom.precisao)} do que a regra marcou como telecomunicações era de telecomunicações pela leitura feita à parte, e ${pct0(a.conectividade.precisao)} do que marcou como conectividade era de conectividade. Há licitações na lista que não são de telecomunicações.`,
    })
  }
  return frases
}
