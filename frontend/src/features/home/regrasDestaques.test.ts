// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
/** O número de um destaque tem de ser o que a página de destino mostra (HOME-E3), e a frase só fala do que veio na resposta. */
import { describe, expect, it } from 'vitest'
import { cartaoDe, consultaDoDestaque, DESTAQUES, fraseDoDestaque, numeroDoDestaque } from './regrasDestaques'

describe('destaques percentuais (ROV e IX.br)', () => {
  const rov = DESTAQUES.find((x) => x.id === 'rov-usuarios')!
  const ix = DESTAQUES.find((x) => x.id === 'ixbr-usuarios')!

  it('o número é o percentual com uma casa; sem dado, nada', () => {
    expect(numeroDoDestaque(rov, { valor: 6.7 })).toBe('6,7%')
    expect(numeroDoDestaque(rov, null)).toBeNull()
    expect(numeroDoDestaque(ix, { valor: null })).toBeNull()
  })

  it('a frase do ROV traz ROA e ASPA só quando há dado, com plural pelo número', () => {
    expect(fraseDoDestaque(rov, { valor: 6.7, roa_v6: 47.7, roa_v4: 40.4, asns_aspa: 1 })).toContain('48% do espaço IPv6 e 40% do IPv4 das rotas brasileiras têm a origem validada por ROA, e 1 rede já publica ASPA.')
    const sem = fraseDoDestaque(rov, { valor: 6.7, roa_v6: null, roa_v4: null, asns_aspa: 0 })
    expect(sem).not.toContain('Do lado de quem anuncia')
    expect(rov.selo).toBe('estimado')
  })

  it('a frase do IX.br diz que conta só a participação direta', () => {
    expect(fraseDoDestaque(ix, { valor: 67.6, asns: 3043 })).toContain('participam diretamente de ao menos um PTT do IX.br (3.043 redes membros)')
    expect(fraseDoDestaque(ix, { valor: 67.6, asns: 3043 })).toContain('só por um provedor de trânsito não entra na conta')
    expect(ix.selo).toBe('estimado')
  })
})

describe('destaque de ASes com mais de 50% dos usuários com IPv6', () => {
  const d = DESTAQUES.find((x) => x.id === 'ases-v6-maioria')!

  it('é Estimado, cita o APNIC Labs e usa a regra única: AS brasileiro com usuários medidos e pct_v6 acima de 50, sem mínimo', () => {
    expect(d.selo).toBe('estimado')
    expect(cartaoDe(d).fontes).toEqual(['apnic_pop'])
    const q = consultaDoDestaque(d) as unknown as { corpo: { filter: { and: Array<{ field: string; op: string; value: unknown }> } } }
    expect(q.corpo.filter.and).toEqual([
      { field: 'is_br', op: 'eq', value: true },
      { field: 'apnic_users', op: 'gt', value: 0 },
      { field: 'pct_v6', op: 'gt', value: 50 },
    ])
  })

  it('leva à lista filtrada no Explorar, com a mesma condição', () => {
    expect(d.to.startsWith('/explorar?c=asns&q=')).toBe(true)
  })
})
