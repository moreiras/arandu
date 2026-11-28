// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { Selo } from '../../components/entidade/proveniencia'
import { limitar, n0, palavra, type FraseSintese } from '../../lib/sintese'

export const REGRAS_FICHA_CDN = 'ficha-cdn-1'

/** Números agregados da CDN, os mesmos que a página já calculava; `null` enquanto os documentos dos ASes não chegaram. */
export interface NumerosCdn {
  asns: number
  prefixosV6: number | null
  prefixosV4: number | null
  membro: number
  sessao: number | null
  terceiros: number | null
  externos: number | null
}

export interface KpiCdn { id: string; rotulo: string; valor: number | null; selo: Selo; fonte: string }

/** Cartões da ficha da CDN, na ordem e com os selos e fontes que a faixa de números grandes já usava. IPv6 antes de IPv4. */
export function kpisCdn(x: NumerosCdn): KpiCdn[] {
  return [
    { id: 'asns', rotulo: 'ASes no grupo', valor: x.asns, selo: 'inferido', fonte: 'lista de ASNs da CDN (curadoria do projeto)' },
    { id: 'v6', rotulo: 'Prefixos IPv6 na tabela global', valor: x.prefixosV6, selo: 'fato', fonte: 'tabela global (RouteViews)' },
    { id: 'v4', rotulo: 'Prefixos IPv4 na tabela global', valor: x.prefixosV4, selo: 'fato', fonte: 'tabela global (RouteViews)' },
    { id: 'membro', rotulo: 'PTTs do IX.br: membro', valor: x.membro, selo: 'fato', fonte: 'cadastro de participantes do IX.br' },
    { id: 'sessao', rotulo: 'PTTs do IX.br: sessão no route server', valor: x.sessao, selo: 'fato', fonte: 'looking glass do IX.br' },
    { id: 'terceiros', rotulo: 'PTTs do IX.br: só por terceiros', valor: x.terceiros, selo: 'inferido', fonte: 'looking glass do IX.br' },
  ]
}

/** Resumo em texto da CDN, por regras fixas, dos mesmos números dos cartões; sem os documentos dos ASes sobra uma frase e o resumo não aparece (`limitar`). */
export function sinteseCdn(nome: string, x: NumerosCdn, dataRef: string | null | undefined): FraseSintese[] {
  const prefixos = x.prefixosV6 != null && x.prefixosV4 != null
  return limitar([
    { id: 'grupo', selo: 'inferido', fonte: 'lista de ASNs da CDN (curadoria do projeto)', dataRef,
      texto: `A lista curada do projeto atribui ${n0(x.asns)} ${palavra(x.asns, 'AS', 'ASes')} a ${nome}.` },
    prefixos && { id: 'prefixos', selo: 'fato', fonte: 'tabela global (RouteViews)', dataRef,
      texto: `Juntos, ${palavra(x.asns, 'ele anuncia', 'eles anunciam')} ${n0(x.prefixosV6!)} ${palavra(x.prefixosV6, 'prefixo', 'prefixos')} IPv6 e ${n0(x.prefixosV4!)} ${palavra(x.prefixosV4, 'prefixo', 'prefixos')} IPv4 na tabela global.` },
    x.sessao != null && { id: 'ixbr', selo: 'fato', fonte: 'cadastro de participantes e looking glass do IX.br', dataRef,
      texto: `No IX.br, o grupo consta do cadastro de participantes de ${n0(x.membro)} ${palavra(x.membro, 'PTT', 'PTTs')} e tem sessão com o route server em ${n0(x.sessao)}.`
        + (x.terceiros ? ` Em ${n0(x.terceiros)} ${palavra(x.terceiros, 'outro PTT', 'outros PTTs')}, prefixos do grupo aparecem sem sessão própria, entregues por outro participante.` : '') },
    x.externos != null && x.externos > 0 && { id: 'externos', selo: 'fato', fonte: 'PeeringDB (autodeclarado)', dataRef,
      texto: `Fora do IX.br, os ASes do grupo declaram presença em ${n0(x.externos)} ${palavra(x.externos, 'IXP', 'IXPs')} no PeeringDB.` },
  ])
}
