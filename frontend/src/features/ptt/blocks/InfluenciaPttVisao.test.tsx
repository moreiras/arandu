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
import { server } from '../../../test/server'
import { useAppStore } from '../../../store/app'
import { TONS_PARCELA } from '../../../lib/influencia'
import { AREA_PTT, VISAO_ALCANCE_DIRETOS, VISAO_ALCANCE_TODOS } from '../areaInfluencia.fixture'
import { INFLUENCIA_PTT, INFLUENCIA_PTT_VAZIO } from '../influencia.fixture'
import { AreaInfluenciaBloco, visoesDoBloco } from './AreaInfluenciaBloco'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })      // a curva de alcance (recharts) mede o contêiner
const propsMapa = vi.fn()
vi.mock('../../../components/maps/Coropletico', () => ({ Coropletico: (p: { descricao: string }) => { propsMapa(p); return <div data-testid="coropletico" aria-label={p.descricao} /> } }))
vi.mock('../../../hooks/entidades', async (original) => ({ ...(await original<object>()), useCentroides: () => ({ data: { '9900001': [-46.7, -23.6], '9900002': [-43.2, -22.9] } }) }))

/** Documento da área observada num snapshot novo: só as visões de alcance e a lista das aposentadas. */
const AREA_NOVA = { ...AREA_PTT, totais: {}, visoes: { alcance_diretos: VISAO_ALCANCE_DIRETOS, alcance_todos: VISAO_ALCANCE_TODOS }, visoes_aposentadas: ['diretos', 'todos'] as Array<'diretos' | 'todos'> }

beforeEach(() => { propsMapa.mockClear(); useAppStore.setState({ activeDate: null, latestSnapshot: '2026-12-01' }) })
const servir = (influencia: object | null, area: object | null = AREA_NOVA) => server.use(
  http.get('*/api/v1/ixps/za/influencia', ({ request }) => {
    expect(new URL(request.url).searchParams.get('opcional')).toBe('true')
    return influencia ? HttpResponse.json(influencia) : new HttpResponse(null, { status: 204 })
  }),
  http.get('*/api/v1/ixps/za/area-influencia', () => (area ? HttpResponse.json(area) : new HttpResponse(null, { status: 204 }))),
)
const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><AreaInfluenciaBloco {...({ dados: { code: 'za' }, snapshot: '2026-12-01' } as any)} /></MemoryRouter></QueryClientProvider>)
const ultimo = () => propsMapa.mock.calls[propsMapa.mock.calls.length - 1][0]

describe('visões do bloco', () => {
  it('influência primeiro; aposentadas só quando o documento antigo as traz', () => {
    expect(visoesDoBloco(AREA_NOVA, true)).toEqual(['influencia', 'alcance_diretos', 'alcance_todos'])
    expect(visoesDoBloco(AREA_PTT, false)).toEqual(['diretos', 'todos', 'alcance_diretos', 'alcance_todos'])
    expect(visoesDoBloco(null, true)).toEqual(['influencia'])
  })
})

describe('bloco Área de influência do PTT com a influência estimada', () => {
  it('abre na influência estimada, seguida só das visões de alcance', async () => {
    servir(INFLUENCIA_PTT)
    montar()
    await screen.findByTestId('influencia-ptt-kpis')
    const botoes = within(screen.getByTestId('seletor-visao')).getAllByRole('button')
    expect(botoes.map((b) => b.textContent)).toEqual(['Influência estimada', 'Alcance dos diretamente conectados', 'Alcance de todos que anunciam'])
    expect(botoes[0].getAttribute('aria-pressed')).toBe('true')
  })

  it('cartões, resumo, mapa de parcela com PIX e anéis, curva, origem e municípios', async () => {
    servir(INFLUENCIA_PTT)
    montar()
    const kpis = (await screen.findByTestId('influencia-ptt-kpis')).textContent ?? ''
    for (const v of ['4.000', '66,7% dos atribuídos no país; só com vínculos fortes: 3.950', '120 km', '480 km', '4 Tbps', '1,6', 'de 3 municípios com parcela']) expect(kpis).toContain(v)
    expect(screen.getByTestId('resumo-em-texto').textContent).toContain('Metade desses acessos está a até 120 km do PTT')
    await screen.findByTestId('coropletico')
    const p = ultimo()
    expect(p.pontos).toEqual([{ lat: -23.6, lon: -46.7 }, { lat: -23.5, lon: -46.6 }])
    expect(p.aneis).toEqual([{ lat: -23.6, lon: -46.7, raioKm: 120 }, { lat: -23.6, lon: -46.7, raioKm: 480 }])
    expect(p.cor).toContain(TONS_PARCELA[4])
    expect(p.rotulo('9900002', 'Tupãnópolis', 'RJ')).toBe('Tupãnópolis/RJ: 26,7% dos acessos do município vão a este PTT (800 acessos atribuídos)')
    expect(p.rotulo('9900009', 'Longe', 'AM')).toBe('Longe/AM: nenhum acesso atribuído a este PTT')
    expect((await screen.findByTestId('curva-alcance')).textContent).toContain('Pontos da curva, em tabela')
    expect(screen.getByTestId('influencia-origem').textContent).toContain('Sessão própria da operadora no PTT: 63,5%')
    const lista = screen.getByTestId('influencia-municipios')
    expect(within(lista).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['Arandurápolis/SP', 'Tupãnópolis/RJ', 'Curumim do Sul/RS'])
    expect(screen.getByTestId('influencia-pix-aproximado').textContent).toContain('1 PIX deste PTT não tem coordenada')
  })

  it('a lista de municípios pagina no navegador, sem nova chamada', async () => {
    const muitos = Object.fromEntries(Array.from({ length: 45 }, (_, i) => [String(9100000 + i), [1000 - i, 0.1] as [number, number]]))
    servir({ ...INFLUENCIA_PTT, ptt: { ...INFLUENCIA_PTT.ptt, municipios_parcela: muitos }, municipios_nomes: {} })
    montar()
    const lista = await screen.findByTestId('influencia-municipios')
    expect(within(lista).getAllByRole('row')).toHaveLength(21)
    fireEvent.click(within(lista).getByRole('button', { name: /Mostrar mais 20 \(25 restantes\)/ }))
    expect(within(lista).getAllByRole('row')).toHaveLength(41)
  })

  it('a visão de alcance continua disponível, com o "Como ler" do snapshot novo', async () => {
    servir(INFLUENCIA_PTT)
    montar()
    await screen.findByTestId('influencia-ptt-kpis')
    fireEvent.click(screen.getByRole('button', { name: 'Alcance dos diretamente conectados' }))
    expect(screen.getByTestId('area-kpis').textContent).toContain('40 km')
    const t = screen.getByText('Como ler a área de influência').closest('details')!.textContent ?? ''
    expect(t).toContain('a influência estimada substitui as duas visões de influência provável')
    expect(t).not.toContain('As duas visões de influência provável fazem essa atribuição')
  })

  it('PTT sem carga mostra estado vazio honesto, sem mapa nem erro', async () => {
    servir({ ...INFLUENCIA_PTT_VAZIO, ixp: 'za' })
    montar()
    expect((await screen.findByTestId('influencia-ptt-vazio')).textContent).toBe('Nenhum acesso atribuído a este PTT no modelo deste snapshot.')
    expect(screen.queryByTestId('influencia-ptt-kpis')).toBeNull()
    expect(screen.queryByTestId('coropletico')).toBeNull()
    expect(screen.getByTestId('resumo-em-texto').textContent).toContain('O modelo não atribui nenhum acesso de banda larga fixa ao PTT Curumim.')
  })

  it('só a influência (sem documento da área observada): sem seletor', async () => {
    servir(INFLUENCIA_PTT, null)
    montar()
    await screen.findByTestId('influencia-ptt-kpis')
    expect(screen.queryByTestId('seletor-visao')).toBeNull()
  })

  it('snapshot antigo: 204 da influência mantém as quatro visões', async () => {
    servir(null, AREA_PTT)
    montar()
    await screen.findByTestId('area-kpis')
    await waitFor(() => expect(within(screen.getByTestId('seletor-visao')).getAllByRole('button')).toHaveLength(4))
    expect(screen.queryByTestId('influencia-ptt')).toBeNull()
  })
})
