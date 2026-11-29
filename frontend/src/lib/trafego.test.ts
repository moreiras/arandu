// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { formatarBps, semP95 } from './trafego'

describe('formatarBps', () => {
  it('usa a unidade da legenda do IX.br, com vírgula decimal', () => {
    expect(formatarBps(14_260_000_000)).toBe('14,26 Gbps')
    expect(formatarBps(34_500_000_000_000)).toBe('34,5 Tbps')
    expect(formatarBps(992_760_000_000)).toBe('992,76 Gbps')
    expect(formatarBps(29_360_000)).toBe('29,36 Mbps')
    expect(formatarBps(687_610)).toBe('687,61 kbps')
    expect(formatarBps(12)).toBe('12 bps')
  })
  it('ausente é travessão, não zero', () => {
    expect(formatarBps(null)).toBe('—')
    expect(formatarBps(undefined)).toBe('—')
    expect(formatarBps(0)).toBe('0 bps')
  })
})

describe('semP95', () => {
  it('só explica quando o PTT foi lido e o p95 saiu nulo', () => {
    expect(semP95(undefined)).toBeNull()
    expect(semP95({ maximo_bps: 1, media_bps: 1, atual_bps: 1, p95_bps: 1 })).toBeNull()
    expect(semP95({ maximo_bps: 1, media_bps: 1, atual_bps: 1, p95_bps: null })).toContain('não estimado')
  })
})
