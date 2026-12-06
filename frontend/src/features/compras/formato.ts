// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { ContratosClassificacao, FormaCompra } from '../../types/api'
import { rotuloClasse } from '../contratos/classes'

export const n = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))
export const dataBr = (d?: string | null) => (d ? d.slice(0, 10).split('-').reverse().join('/') : '—')
/** Reais com centavos: o preço por Mbps é pequeno (R$ 6,75), arredondar para inteiro apagaria a diferença. */
export const reais2 = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }))
export const pct0 = (v: number) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 0 })}%`
export const mbps = (v?: number | null) => (v == null ? '—' : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 2 })} Mbps`)

export const FONTE_COMPRAS = 'Compras.gov.br, com a classe de serviço inferida por regra'
export const FONTE_PRECOS = 'Compras.gov.br (módulo de pesquisa de preço), extraído por regra do texto do item'

export const FONTE_COMPRAS_PNCP = 'PNCP, resultados de itens, com a classe de serviço inferida por regra'
export const FONTE_PRECOS_PNCP = 'PNCP, resultados de itens, preço extraído por regra do texto do item'

/** Plataforma de origem de uma observação do PNCP: `null` é "não identificada", não "outra". */
export const plataformaRotulo = (via: boolean | null | undefined) => (via === true ? 'Compras.gov.br' : via === false ? 'Outra plataforma' : 'Não identificada')

/** Primeira letra maiúscula, para usar no começo de frase um texto publicado em minúsculas. */
export const iniciaisMaiusculas = (t: string) => (t ? t.charAt(0).toUpperCase() + t.slice(1) : t)

export const ROTULO_FORMA: Record<FormaCompra, string> = { compra_firme: 'Compra firme', registro_de_preco: 'Registro de preço' }

/** Rótulo da classe: o publicado com os dados; sem ele, o id sem sublinhados (não é invenção, só deixa o id legível). */
export function nomeClasse(c: ContratosClassificacao | null | undefined, id: string): string {
  const r = rotuloClasse(c, id)
  if (r) return r
  const t = id.replace(/_/g, ' ')
  return t.charAt(0).toUpperCase() + t.slice(1)
}

/** CNPJ com a pontuação usual; valor que não tem 14 dígitos fica como veio. */
export function cnpjFormatado(c: string): string {
  const d = c.replace(/\D/g, '')
  return d.length === 14 ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : c
}

/** Por que uma célula de preço não tem estatística, em palavras, com os mínimos que a resposta publica. */
export function motivoSemEstatistica(por: 'n' | 'compras' | null, nMin: number, comprasMin: number): string {
  if (por === 'compras') return `menos de ${n(comprasMin)} compras distintas`
  if (por === 'n') return `menos de ${n(nMin)} observações`
  return 'sem estatística'
}

/** "a, b e c": lista em português, com o "e" só antes do último item. */
export function listaE(itens: string[]): string {
  return itens.length < 2 ? itens.join('') : `${itens.slice(0, -1).join(', ')} e ${itens[itens.length - 1]}`
}
