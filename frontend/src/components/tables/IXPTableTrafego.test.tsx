// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { IXPTable } from './IXPTable'
import type { IXPIndexEntry } from '../../types/api'

const afi = { coleta: 'ok', total_routes: 10, unique_prefixes: 10, ixp_space: 0, ixp_space_units: 0, asn_direct_count: 0, asn_origin_count: 0, asn_stub_count: 0, br_asns_origin_count: 0, br_prefix_coverage_pct: 1, ixp_vs_fulltable_space_pct: 1 }
const ptt = (code: string, nome: string, extra: Partial<IXPIndexEntry>): IXPIndexEntry => ({ code, name: nome, uf: 'SP', status: 'ok', v4: afi, v6: afi, ...extra } as IXPIndexEntry)
const ixps = [
  ptt('sp', 'São Paulo', { trafego: { maximo_bps: 34_500_000_000_000, p95_bps: 31_126_170_000_000, media_bps: 19_960_000_000_000, atual_bps: 29_950_000_000_000, lido_em: '2026-11-29T01:55:00+00:00' } }),
  ptt('ap', 'Macapá', { trafego: { maximo_bps: 29_360_000, p95_bps: null, media_bps: 2_240_000, atual_bps: 1_180_000, p95_motivo: 'média reconstruída difere -3.32%', lido_em: '2026-11-29T01:51:00+00:00' } }),
  ptt('fec', 'Feira de Santana', {}),
]
const montar = () => render(<MemoryRouter initialEntries={['/ixps?colunas=trafego']}><IXPTable ixps={ixps} dataSnapshot="2026-11-29" /></MemoryRouter>)
const linha = (nome: string) => screen.getAllByRole('row').find((l) => l.textContent?.includes(nome))!

describe('grupo "Tráfego" da lista de PTTs', () => {
  it('máximo, percentil 95 estimado e média na unidade da legenda; PTT sem leitura fica com travessão, nunca zero', () => {
    montar()
    expect(screen.getByRole('tab', { name: 'Tráfego' })).toHaveAttribute('aria-selected', 'true')
    const cab = screen.getAllByRole('columnheader').map((c) => c.textContent ?? '')
    expect(cab.some((t) => t.startsWith('Máximo'))).toBe(true)
    expect(cab.some((t) => t.startsWith('Percentil 95 (est.)'))).toBe(true)
    expect(linha('São Paulo').textContent).toContain('34,5 Tbps')
    expect(linha('São Paulo').textContent).toContain('31,13 Tbps')
    expect(linha('São Paulo').textContent).toContain('19,96 Tbps')
    expect(linha('Macapá').textContent).toContain('29,36 Mbps')
    expect(linha('Macapá').textContent).toContain('percentil 95 não estimado')       // explicação acessível no lugar do número
    expect(linha('Feira de Santana').textContent).not.toMatch(/bps/)
  })

  it('traz fonte, selo estimado e a data da leitura mais recente, e o aviso sobre médias de 30 minutos', () => {
    montar()
    expect(screen.getByText(/Estimado · IX\.br, gráfico semanal de tráfego agregado.*ref\. 2026-11-29/)).toBeInTheDocument()
    expect(document.body.textContent).toMatch(/Médias de 30 minutos dos últimos 7 dias/)
  })

  it('ordena pelo máximo com o PTT sem leitura no fim nas duas direções', () => {
    montar()
    const nomes = () => Array.from(document.querySelectorAll('tbody tr')).map((l) => l.querySelector('a')?.textContent)
    const th = screen.getAllByRole('columnheader').find((c) => c.textContent?.startsWith('Máximo'))!
    fireEvent.click(within(th).getAllByRole('button')[0])
    expect(nomes()).toEqual(['Macapá', 'São Paulo', 'Feira de Santana'])
    fireEvent.click(within(th).getAllByRole('button')[0])
    expect(nomes()).toEqual(['São Paulo', 'Macapá', 'Feira de Santana'])
  })
})
