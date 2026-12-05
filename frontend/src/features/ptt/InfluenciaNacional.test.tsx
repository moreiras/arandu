// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { server } from '../../test/server'
import { useAppStore } from '../../store/app'
import { TONS_FORA, TONS_PARCELA } from '../../lib/influencia'
import { INFLUENCIA_NACIONAL } from './influencia.fixture'
import { AreaInfluenciaAbas } from './AreaInfluenciaAbas'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
const propsMapa = vi.fn()
vi.mock('../../components/maps/Coropletico', () => ({ Coropletico: (p: { descricao: string }) => { propsMapa(p); return <div data-testid="coropletico" aria-label={p.descricao} /> } }))
vi.mock('../../components/maps/IXPVoronoiMap', () => ({ IXPVoronoiMap: () => <div data-testid="voronoi" /> }))

let antigasPedidas = 0
beforeEach(() => {
  propsMapa.mockClear(); antigasPedidas = 0
  useAppStore.setState({ activeDate: null, latestSnapshot: '2026-12-01' })
  server.use(
    http.get('*/api/v1/ixps/influencia', ({ request }) => {
      expect(new URL(request.url).searchParams.get('opcional')).toBe('true')
      return HttpResponse.json(INFLUENCIA_NACIONAL)
    }),
    http.get('*/api/v1/ixps/area-influencia', () => { antigasPedidas++; return new HttpResponse(null, { status: 204 }) }),
  )
})

const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><AreaInfluenciaAbas ixps={[]} date="2026-12-01" /></MemoryRouter></QueryClientProvider>)
const ultimo = () => propsMapa.mock.calls[propsMapa.mock.calls.length - 1][0]

describe('aba Influência estimada em /ixps (snapshot com o modelo)', () => {
  it('abre na influência estimada, sem as abas aposentadas e sem pedir a área antiga', async () => {
    montar()
    await screen.findByTestId('influencia-nacional')
    const abas = within(screen.getByRole('tablist')).getAllByRole('tab')
    expect(abas.map((a) => a.textContent)).toEqual(['Influência estimada', 'Áreas geométricas (Voronoi)', 'Tráfego'])
    expect(abas[0].getAttribute('aria-selected')).toBe('true')
    expect(antigasPedidas).toBe(0)
  })

  it('cartões primeiro, depois a decomposição de fora, o resumo e as fontes recolhidas', async () => {
    montar()
    const kpis = await screen.findByTestId('influencia-kpis')
    expect(kpis.textContent).toContain('6.000')
    expect(kpis.textContent).toContain('60% dos 10.000 acessos do SICI; só com vínculos fortes: 5.900')
    expect(kpis.textContent).toContain('40%')
    expect(kpis.textContent).toContain('3 de 4')
    expect(kpis.textContent).not.toContain('Medido ÷ explicado')                 // só 3 PTTs com razão: sem cartão de faixa
    const fora = screen.getByTestId('influencia-fora')
    expect(within(fora).getAllByRole('row')).toHaveLength(5)
    expect(fora.textContent).toContain('Endereços que a operadora não anuncia em nenhum PTT')
    const ordem = [kpis, fora, screen.getByTestId('resumo-em-texto'), screen.getByTestId('fontes-e-datas')]
    for (let i = 1; i < ordem.length; i++) expect(ordem[i - 1].compareDocumentPosition(ordem[i]) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    const comoLer = screen.getByTestId('como-ler-influencia').textContent ?? ''
    expect(comoLer).toContain('Inferência a partir do roteamento observado')
    expect(comoLer).toContain('Constante única de bps por acesso.')
    expect(comoLer).toContain('SICI (mês dos acessos) 2026-09')
    expect(comoLer).not.toContain('grupos_societarios')
  })

  it('o seletor de leitura troca a cor do mapa e o seletor de PTT só aparece na parcela', async () => {
    montar()
    await screen.findByTestId('coropletico')
    expect(ultimo().pontos).toHaveLength(4)
    expect(screen.queryByTestId('seletor-ptt')).toBeNull()
    expect(within(screen.getByTestId('legenda-ptts')).getAllByRole('listitem')).toHaveLength(3)
    fireEvent.click(screen.getByRole('radio', { name: 'Parcela de um PTT' }))
    expect((screen.getByRole('radio', { name: 'Parcela de um PTT' }) as HTMLInputElement).checked).toBe(true)
    const sel = screen.getByRole('combobox', { name: 'PTT' }) as HTMLSelectElement
    expect(sel.value).toBe('za')
    expect(ultimo().cor).toContain(TONS_PARCELA[4])
    expect(ultimo().descricao).toContain('Arandurápolis/SP')
    fireEvent.change(sel, { target: { value: 'zc' } })
    expect(JSON.stringify(ultimo().cor)).toContain('9900003')
    expect(JSON.stringify(ultimo().cor)).not.toContain('9900001')
    fireEvent.click(screen.getByRole('radio', { name: 'Fora do IX.br' }))
    expect(screen.queryByTestId('seletor-ptt')).toBeNull()
    expect(JSON.stringify(ultimo().cor)).toContain(TONS_FORA[4])
    expect(screen.getByTestId('legenda-influencia').textContent).toContain('Sem acessos de banda larga fixa no SICI')
  })

  it('o seletor de PTT segue o padrão dos outros seletores, em ordem alfabética, com nome acessível', async () => {
    montar()
    await screen.findByTestId('coropletico')
    fireEvent.click(screen.getByRole('radio', { name: 'Parcela de um PTT' }))
    const sel = screen.getByRole('combobox', { name: 'PTT' }) as HTMLSelectElement
    expect(sel.getAttribute('data-testid')).toBe('seletor-ptt')
    expect([...sel.options].map((o) => o.textContent)).toEqual(['Arandurápolis/SP', 'Guaraniópolis/PR', 'Tupãnópolis/RJ'])   // por acessos seria Arandurápolis, Tupãnópolis, Guaraniópolis
    expect(sel.value).toBe('za')                                                  // a escolha inicial segue sendo o PTT com mais acessos atribuídos
    for (const c of ['rounded', 'border', 'border-gray-300', 'bg-white', 'px-2', 'py-1']) expect(sel.classList.contains(c), c).toBe(true)
  })

  it('o nome de cada PTT na tabela e na legenda do mapa leva à página do PTT', async () => {
    montar()
    const t = await screen.findByTestId('tabela-influencia')
    const links = within(t).getAllByRole('rowheader').map((c) => within(c).getByRole('link'))
    expect(links.map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Arandurápolis/SP', '/ixp/za'], ['Tupãnópolis/RJ', '/ixp/zb'], ['Guaraniópolis/PR', '/ixp/zc'], ['Curumim/RS', '/ixp/zd'],
    ])
    const legenda = within(screen.getByTestId('legenda-ptts')).getAllByRole('link')
    expect(legenda.map((l) => l.getAttribute('href'))).toEqual(['/ixp/za', '/ixp/zb', '/ixp/zc'])
  })

  it('tooltip do município traz PTTs e motivos de fora', async () => {
    montar()
    await screen.findByTestId('coropletico')
    const r = ultimo().rotulo('9900002', 'Tupãnópolis', 'RJ')
    expect(r).toContain('Tupãnópolis/RJ: 3.000 acessos')
    expect(r).toContain('Tupãnópolis 40%, Arandurápolis 26,7%')
    expect(r).toContain('fora do IX.br: endereços fora dos PTTs 20%')
  })

  it('tabela por PTT ordenável, com "—" para valor ausente', async () => {
    montar()
    const t = await screen.findByTestId('tabela-influencia')
    const nomes = () => within(t).getAllByRole('rowheader').map((c) => c.textContent)
    expect(nomes()).toEqual(['Arandurápolis/SP', 'Tupãnópolis/RJ', 'Guaraniópolis/PR', 'Curumim/RS'])
    const linhaZd = within(t).getAllByRole('row').find((r) => r.textContent?.startsWith('Curumim'))!
    expect(linhaZd.textContent).toContain('—')
    fireEvent.click(within(t).getByRole('button', { name: /Medido ÷ explicado/ }))
    expect(nomes()[0]).toBe('Arandurápolis/SP')
    fireEvent.click(within(t).getByRole('button', { name: /Medido ÷ explicado/ }))
    expect(nomes()[0]).toBe('Tupãnópolis/RJ')                                   // a menor razão; sem razão vai ao fim
    expect(nomes()[3]).toBe('Curumim/RS')
  })

  it('o texto visível não usa travessão como pontuação (o "—" sozinho só marca valor ausente na tabela)', async () => {
    montar()
    await screen.findByTestId('influencia-nacional')
    for (const id of ['influencia-kpis', 'influencia-fora', 'resumo-em-texto', 'fontes-e-datas', 'legenda-influencia']) expect(screen.getByTestId(id).textContent, id).not.toMatch(/[—–]/)
  })
})

describe('/ixps em snapshot anterior ao modelo', () => {
  it('204 da influência mantém as quatro abas antigas', async () => {
    server.use(http.get('*/api/v1/ixps/influencia', () => new HttpResponse(null, { status: 204 })))
    montar()
    await waitFor(() => expect(screen.getAllByRole('tab').map((a) => a.textContent)).toEqual(['Área de influência total', 'Só diretamente conectados', 'Áreas geométricas (Voronoi)', 'Tráfego']))
    await waitFor(() => expect(antigasPedidas).toBe(1))
  })
})
