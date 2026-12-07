// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { CARTOES, type Cartao } from './cartoes'
import { estadoInicial, paraUrl } from '../explorar/consulta'
import type { Selo } from '../../components/entidade/proveniencia'
import { palavra } from '../../lib/sintese'
import type { ValorDestaque } from '../../services/api'

/**
 * Destaque do snapshot: uma pergunta pronta reescrita como **um número com uma frase**. O de contagem reaproveita a consulta de um cartão
 * (`cartoes.json`, com `limit` 1: só o `total` interessa); o percentual é medido na API (`formato: 'pct'`) e traz as próprias fontes. Cada um leva
 * à lista completa e roda a cada snapshot, sem texto escrito à mão sobre o dado.
 */
export interface Destaque {
  id: string
  /** Cartão de origem (consulta e fontes) dos destaques de contagem. */
  cartaoId?: string
  /** Fontes dos destaques sem cartão (ids do catálogo). */
  fontes?: string[]
  /** `pct`: o número é o `valor` percentual da API; sem ele, a contagem `total`. */
  formato?: 'pct'
  /** O que o número conta, no plural ("operadoras"). */
  unidade: string
  /** Continuação da frase depois do número e da unidade; a função monta a frase com os números da resposta. */
  frase: string | ((v: ValorDestaque) => string)
  to: string
  rotulo: string
  /** Natureza do número, quando não é fato medido (o padrão do selo compacto é `fato`). */
  selo?: Selo
}

/** Lista filtrada dos ASes com mais de 50% dos usuários com IPv6: a mesma consulta do cartão, aberta no Explorar (regra em `api/routes/brasil.py`). */
const LISTA_V6_MAIORIA = `/explorar?${paraUrl({
  ...estadoInicial('asns'),
  condicoes: [{ campo: 'is_br', op: 'eq', valor: 'true' }, { campo: 'apnic_users', op: 'gt', valor: '0' }, { campo: 'pct_v6', op: 'gt', valor: '50' }],
  colunas: ['asn', 'name', 'apnic_users', 'apnic_v6_users', 'pct_v6'],
  ordem: { campo: 'apnic_users', dir: 'desc' },
  limite: 100,
})}`

const pct0 = (v: number | null | undefined) => (v == null ? null : `${v.toLocaleString('pt-BR', { maximumFractionDigits: 0 })}%`)

/** ROV no número; ROA e ASPA, do lado de quem anuncia, na frase (só as partes com dado na data). */
function fraseRov(v: ValorDestaque): string {
  const base = 'estimados pelo APNIC Labs não alcançam rotas com origem inválida, pela medição de validação de rotas (ROV)'
  const v6 = pct0(v.roa_v6), v4 = pct0(v.roa_v4)
  const roa = v6 && v4 ? `${v6} do espaço IPv6 e ${v4} do IPv4 das rotas brasileiras têm a origem validada por ROA` : null
  const aspa = v.asns_aspa ? `${v.asns_aspa.toLocaleString('pt-BR')} ${palavra(v.asns_aspa, 'rede já publica', 'redes já publicam')} ASPA` : null
  const lado = [roa, aspa].filter(Boolean).join(', e ')
  return lado ? `${base}. Do lado de quem anuncia, ${lado}.` : base
}

function fraseIxbr(v: ValorDestaque): string {
  const n = v.asns
  return `estimados pelo APNIC Labs estão em redes que participam diretamente de ao menos um PTT do IX.br${n ? ` (${n.toLocaleString('pt-BR')} ${palavra(n, 'rede membro', 'redes membros')})` : ''}. Quem chega ao IX.br só por um provedor de trânsito não entra na conta`
}

export const DESTAQUES: Destaque[] = [
  { id: 'rov-usuarios', formato: 'pct', fontes: ['apnic_irov', 'apnic_pop', 'rpki_collector', 'fulltable_routeviews'], unidade: 'dos usuários brasileiros', frase: fraseRov, to: '/seguranca-de-roteamento', rotulo: 'Ver a segurança de roteamento', selo: 'estimado' },
  { id: 'ases-v6-maioria', cartaoId: 'ases-v6-maioria', unidade: 'ASes brasileiros', frase: 'com mais de 50% dos usuários com IPv6, pela estimativa do APNIC Labs (todo AS com usuários medidos, sem mínimo)', to: LISTA_V6_MAIORIA, rotulo: 'Ver a lista', selo: 'estimado' },
  { id: 'monopolio-local', cartaoId: 'monopolio-local', unidade: 'municípios', frase: 'com mil acessos ou mais têm uma única operadora com 80% ou mais da banda larga fixa declarada (a contagem inclui municípios com declaração atípica, mais de um acesso por domicílio)', to: '/municipios?ordem=hhi', rotulo: 'Ver os municípios por concentração' },
  { id: 'ixbr-usuarios', formato: 'pct', fontes: ['ixbr_api', 'apnic_pop'], unidade: 'dos usuários brasileiros', frase: fraseIxbr, to: '/ixps', rotulo: 'Ver os PTTs', selo: 'estimado' },
]

/** O texto do número: contagem ou percentual com uma casa. */
export function numeroDoDestaque(d: Destaque, v: ValorDestaque | null | undefined): string | null {
  const n = d.formato === 'pct' ? v?.valor : v?.total
  if (n == null) return null
  return d.formato === 'pct' ? `${n.toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%` : n.toLocaleString('pt-BR')
}

/** A frase do destaque com os números da resposta. */
export const fraseDoDestaque = (d: Destaque, v: ValorDestaque | null | undefined) => (typeof d.frase === 'function' ? d.frase(v ?? {}) : d.frase)

/** As fontes do destaque: as próprias ou as do cartão de origem. */
export const fontesDoDestaque = (d: Destaque): string[] => d.fontes ?? cartaoDe(d).fontes

/** O cartão de origem de um destaque (a consulta e as fontes). */
export function cartaoDe(d: Destaque): Cartao {
  const c = d.cartaoId ? CARTOES.find((x) => x.id === d.cartaoId) : undefined
  if (!c) throw new Error(`destaque ${d.id}: cartão ${d.cartaoId} não existe em cartoes.json`)
  return c
}

/** Só as consultas que respondem `total` numa única chamada (`query` e `get`); a consulta pede 1 linha, não 5. */
export function consultaDoDestaque(d: Destaque): { tipo: 'query'; colecao: string; corpo: Record<string, unknown> } | { tipo: 'get'; caminho: string; params: Record<string, string | number | boolean> } {
  const c = cartaoDe(d).consulta
  if (c.tipo === 'query') return { tipo: 'query', colecao: c.colecao, corpo: { ...c.corpo, limit: 1 } }
  if (c.tipo === 'get') return { tipo: 'get', caminho: c.caminho, params: { ...(c.params ?? {}), limit: 1 } }
  throw new Error(`destaque ${d.id}: consulta derivada não cabe num número só`)
}
