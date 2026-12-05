// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { server } from '../../test/server'
import { useAppStore } from '../../store/app'
import { ADESAO_NACIONAL } from './adesao.fixture'
import { AdesaoNacionalSecao } from './AdesaoNacional'

beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-12-01' }) })
const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><AdesaoNacionalSecao /></MemoryRouter></QueryClientProvider>)
const servir = () => server.use(http.get('*/api/v1/ixps/adesao', ({ request }) => {
  expect(new URL(request.url).searchParams.get('opcional')).toBe('true')
  return HttpResponse.json(ADESAO_NACIONAL)
}))

describe('seção Grupos com sessão própria, por distância em /ixps', () => {
  it('cartões, resumo com os totais e "Como ler" recolhido, nesta ordem', async () => {
    servir()
    montar()
    const kpis = await screen.findByTestId('adesao-kpis')
    for (const v of ['1.000', '5.000.000 acessos de banda larga fixa', '180', '60% dos 300 com ASN; só com vínculos fortes: 181', '700', '400.000 acessos']) expect(kpis.textContent, v).toContain(v)
    const resumo = screen.getByTestId('resumo-em-texto')
    expect(resumo.textContent).toContain('1.000 grupos econômicos com acessos de banda larga fixa')
    const fontes = screen.getByTestId('fontes-e-datas')
    for (const [a, b] of [[kpis, resumo], [resumo, fontes], [fontes, screen.getByTestId('tabela-adesao')]]) expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    expect((fontes as HTMLDetailsElement).open).toBe(false)
    expect(screen.getByRole('heading', { name: 'Grupos com sessão própria, por distância' })).toBeTruthy()
    expect(screen.getByTestId('como-ler-sem-previsao').textContent).toContain('Sem número esperado e sem probabilidade')
  })

  it('tabela por PTT: nome com link, alfabética, com as duas distâncias e traço para valor ausente', async () => {
    servir()
    montar()
    const t = await screen.findByTestId('tabela-adesao')
    const nomes = () => within(t).getAllByRole('rowheader').map((c) => c.textContent)
    expect(nomes()).toEqual(['Água Branca/PR', 'Arandurápolis/SP', 'Curumim/RS', 'Tupãnópolis/RJ'])
    expect(within(t).getAllByRole('rowheader').map((c) => within(c).getByRole('link').getAttribute('href'))).toEqual(['/ixp/zc', '/ixp/za', '/ixp/zd', '/ixp/zb'])
    const cab = within(t).getAllByRole('columnheader').map((c) => c.textContent?.replace(/[↕▲▼]/g, '').trim())
    expect(cab).toEqual(['PTT', 'CDNs', 'Membros', 'ASNs com sessão', 'Grupos com sessão', 'Só com vínculos fortes', 'P50, município atendido mais próximo', 'P80, município atendido mais próximo', 'P50, mediana dos acessos', 'P80, mediana dos acessos'])
    const za = within(t).getAllByRole('row').find((r) => r.textContent?.startsWith('Arandurápolis'))!
    expect(za.textContent).toBe('Arandurápolis/SP8120705051' + '20 km150 km35 km210 km')
    const zd = within(t).getAllByRole('row').find((r) => r.textContent?.startsWith('Curumim'))!
    expect(zd.textContent).toBe('Curumim/RS04000' + '————')
  })

  it('a tabela ordena pelo cabeçalho', async () => {
    servir()
    montar()
    const t = await screen.findByTestId('tabela-adesao')
    const nomes = () => within(t).getAllByRole('rowheader').map((c) => c.textContent)
    fireEvent.click(within(t).getByRole('button', { name: /Grupos com sessão/ }))
    expect(nomes()[0]).toBe('Arandurápolis/SP')                                   // maior primeiro
    fireEvent.click(within(t).getByRole('button', { name: /^PTT/ }))
    expect(nomes()[0]).toBe('Água Branca/PR')
  })

  it('snapshot anterior ao produto (204): a seção não aparece', async () => {
    montar()
    await waitFor(() => expect(screen.queryByTestId('adesao-nacional')).toBeNull())
    expect(screen.queryByRole('heading')).toBeNull()
  })

  it('falha do servidor não some em silêncio nem vira "sem dado"', async () => {
    server.use(http.get('*/api/v1/ixps/adesao', () => new HttpResponse('boom', { status: 500 })))
    montar()
    expect(await screen.findByRole('alert')).toHaveTextContent('Não foi possível carregar os grupos com sessão própria, por distância agora')
  })

  it('o texto visível não usa travessão como pontuação (o "—" sozinho marca valor ausente na tabela)', async () => {
    servir()
    montar()
    await screen.findByTestId('adesao-nacional')
    for (const id of ['adesao-kpis', 'resumo-em-texto', 'fontes-e-datas']) expect(screen.getByTestId(id).textContent, id).not.toMatch(/[—–]/)
  })
})
