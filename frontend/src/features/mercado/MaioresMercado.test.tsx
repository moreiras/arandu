// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurapé.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it, vi } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../test/server'
import { MaioresMercado } from './MaioresMercado'

vi.mock('../panorama/useResumo', () => ({ useResumo: () => ({ date: '2026-11-01' }) }))
vi.mock('recharts', () => ({ ResponsiveContainer: ({ children }: { children: unknown }) => <div>{children as never}</div>, Treemap: () => <div /> }))

const base = {
  snapshot_date: '2026-11-01', mes_referencia: '2026-02', meses: ['2026-01', '2026-02'],
  operadoras: [{ cnpj: 'B', empresa: 'Beta', posicao: [2, 1], acessos: [90, 120] }],
  unidades: [], demais: { acessos: 0, share: null, unidades: 0 }, total_acessos: 350, natureza: 'fato com agrupamento inferido', aviso: 'Aviso.',
}
const porGrupo = { operadoras: [{ id: 'grp_1', grupo: true, nome: 'Delta', cnpjs: 2, posicao: [3, 1], acessos: [60, 130] }, { id: 'B', grupo: false, nome: 'Beta', cnpjs: 1, posicao: [2, 2], acessos: [90, 120] }], unidades: 3, aviso: 'Composição atual.' }

const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><MaioresMercado /></MemoryRouter></QueryClientProvider>)

describe('MaioresMercado: posição mês a mês', () => {
  it('abre por grupo econômico, com selo Inferido, e troca para CNPJ pelo teclado', async () => {
    let esquema: string | null = null
    server.use(http.get('*/api/v1/mercado/maiores', ({ request }) => { esquema = new URL(request.url).searchParams.get('esquema'); return HttpResponse.json({ ...base, por_grupo: porGrupo }) }))
    montar()
    const abaGrupo = await screen.findByRole('tab', { name: 'Por grupo econômico' })
    const abaCnpj = screen.getByRole('tab', { name: 'Por empresa (CNPJ)' })
    expect(esquema).toBe('2')
    expect(abaGrupo.getAttribute('aria-selected')).toBe('true')
    expect(abaCnpj.getAttribute('tabindex')).toBe('-1')
    const painel = screen.getByRole('tabpanel')
    expect(painel.getAttribute('aria-labelledby')).toBe(abaGrupo.id)
    expect(painel.textContent).toContain('Inferido')
    expect(painel.textContent).toContain('snapshot atual, aplicada a toda a série histórica')
    expect(screen.getByRole('heading', { name: /maiores operadoras por grupo econômico/ })).toBeTruthy()
    fireEvent.keyDown(abaGrupo, { key: 'ArrowRight' })
    expect(abaCnpj.getAttribute('aria-selected')).toBe('true')
    expect(screen.getByTestId('bump').getAttribute('aria-label')).toMatch(/maiores operadoras,/)
    fireEvent.keyDown(abaCnpj, { key: 'Home' })
    expect(abaGrupo.getAttribute('aria-selected')).toBe('true')
    expect(screen.getByTestId('bump').getAttribute('aria-label')).toMatch(/por grupo econômico/)
  })
  it('sem por_grupo na resposta mostra só a versão por CNPJ, sem abas', async () => {
    server.use(http.get('*/api/v1/mercado/maiores', () => HttpResponse.json(base)))
    montar()
    await screen.findByTestId('bump')
    expect(screen.queryByRole('tablist')).toBeNull()
  })
})
