// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { PotencialBloco } from './PotencialBloco'

const base = { nearby_asn_count: 3, v6_prefixes_48: 10, v4_prefixes_24: 20, estimated_users_total: 1000 }
const mostrar = (potential: object) => render(<PotencialBloco dados={{ potential } as never} snapshot={null} />).container

describe('PotencialBloco', () => {
  it('mostra o raio medido, arredondado em km, e como ele é definido', () => {
    const c = mostrar({ ...base, raio_km: 61.4, raio_origem: 'mediana_operadora_alcance_diretos' })
    expect(c.textContent).toContain('+ ASes op. perto (61 km)')
    expect(c.textContent).toMatch(/mediana, entre os PTTs, da distância mediana das operadoras diretamente conectadas, sem ponderar por acessos/)
    expect(c.textContent).toMatch(/mesmo para todos os PTTs/)
    expect(c.textContent).not.toContain('80')
  })

  it('raio do próprio PTT: P80 dos grupos com sessão própria, que muda de PTT para PTT', () => {
    const c = mostrar({ ...base, raio_km: 150.2, raio_origem: 'p80_diretos_do_ptt' })
    expect(c.textContent).toContain('+ ASes op. perto (150 km)')
    expect(c.textContent).toMatch(/Esse raio é o P80 da distância dos grupos com sessão própria no próprio PTT/)
    expect(c.textContent).toMatch(/muda de PTT para PTT/)
    expect(c.textContent).not.toMatch(/mesmo para todos os PTTs/)
  })

  it('sem área de influência na data, mantém 80 km e diz que é o padrão', () => {
    const c = mostrar({ ...base, raio_km: 80, raio_origem: 'padrao_80km' })
    expect(c.textContent).toContain('(80 km)')
    expect(c.textContent).toMatch(/Esse raio é o padrão/)
  })
})
