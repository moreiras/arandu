// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import type { PttCtx } from '../contexto'
import { TrafegoBloco } from './TrafegoBloco'
import { blocosDe } from '../../entidade/registry'
import '../index'

const montar = (trafego: PttCtx['trafego']) => render(<TrafegoBloco snapshot={null} dados={{ code: 'se', trafego } as unknown as PttCtx} />)

describe('quadro Tráfego do PTT', () => {
  it('mostra máximo, percentil 95 estimado, média e atual, com a fonte e o link do gráfico no "como ler"', () => {
    montar({ maximo_bps: 14_260_000_000, p95_bps: 11_883_333_333, media_bps: 5_990_000_000, atual_bps: 10_790_000_000, lido_em: '2026-11-29T01:55:00+00:00', url: 'https://old.ix.br/x.png' })
    expect(screen.getByText('Tráfego')).toBeTruthy()
    expect(screen.getByText('14,26 Gbps')).toBeTruthy()
    expect(screen.getByText('11,88 Gbps')).toBeTruthy()
    expect(screen.getByText('5,99 Gbps')).toBeTruthy()
    expect(screen.getByText('10,79 Gbps')).toBeTruthy()
    expect(screen.getByText('Percentil 95 (est.)')).toBeTruthy()
    expect(document.body.textContent).toMatch(/Gráfico lido em 2026-11-29/)
    expect(screen.getByRole('link', { name: /ver o gráfico no IX\.br/ })).toHaveAttribute('href', 'https://old.ix.br/x.png')
    expect(document.body.textContent).toMatch(/O percentil 95 é estimado/)
    expect(document.body.textContent).not.toMatch(/[–]|\s—\s/)
  })

  it('sem p95 explica o motivo em vez de mostrar um número; sem leitura não desenha nada', () => {
    montar({ maximo_bps: 29_360_000, p95_bps: null, media_bps: 2_240_000, atual_bps: 1_180_000 })
    expect(screen.getByText('29,36 Mbps')).toBeTruthy()
    expect(screen.getByText(/Percentil 95 não estimado: a média medida no gráfico não confere com a da legenda\./)).toBeTruthy()
    const { container } = render(<TrafegoBloco snapshot={null} dados={{ code: 'fec' } as unknown as PttCtx} />)
    expect(container.textContent).toBe('')
  })

  it('fica no resumo, depois dos indicadores de AS e antes do potencial, e só aparece com leitura', () => {
    const ids = blocosDe('ixp').map((b) => b.id)
    expect(ids.indexOf('indicadores-as')).toBeLessThan(ids.indexOf('trafego'))
    expect(ids.indexOf('trafego')).toBeLessThan(ids.indexOf('potencial'))
    const b = blocosDe('ixp').find((x) => x.id === 'trafego')!
    expect(b.aba).toBe('resumo')
    expect(b.aplicavel?.({ trafego: undefined } as PttCtx)).toBe(false)
  })
})
