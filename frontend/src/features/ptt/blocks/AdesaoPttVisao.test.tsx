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
import { onLoginRequired } from '../../../services/api'
import { ADESAO_PTT, ADESAO_PTT_VAZIO, grupo, paginaGrupos } from '../adesao.fixture'
import { PotencialBloco } from './PotencialBloco'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })

const POTENCIAL = { nearby_asn_count: 7, v6_prefixes_48: 11, v4_prefixes_24: 22, estimated_users_total: 3000, raio_km: 150.2, raio_origem: 'p80_diretos_do_ptt' }
beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-12-01' }) })

const servir = (adesao: object | null) => server.use(
  http.get('*/api/v1/ixps/za/adesao', ({ request }) => {
    expect(new URL(request.url).searchParams.get('opcional')).toBe('true')
    return adesao ? HttpResponse.json(adesao) : new HttpResponse(null, { status: 204 })
  }),
)
const montar = (potential: object = POTENCIAL) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><PotencialBloco {...({ dados: { code: 'za', potential }, snapshot: '2026-12-01' } as any)} /></MemoryRouter>
  </QueryClientProvider>,
)
const antes = (a: HTMLElement, b: HTMLElement) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

describe('seção de sessões próprias no bloco do PTT', () => {
  it('cartões primeiro, resumo depois, "Como ler" recolhido, gráficos, lista e, no fim, os indicadores antigos com o raio', async () => {
    servir(ADESAO_PTT)
    montar()
    const kpis = await screen.findByTestId('adesao-ptt-kpis')
    const t = kpis.textContent ?? ''
    for (const v of ['Grupos com sessão própria', '50', 'só com vínculos fortes: 51', '20 km', '150 km', 'mediana dos acessos: 35 km', 'mediana dos acessos: 210 km',
      'ASNs com sessão no PTT', '70', '45 em grupos com acessos declarados', 'ASNs sem acessos declarados', '25']) expect(t, v).toContain(v)
    const resumo = screen.getByTestId('resumo-em-texto')
    const fontes = screen.getByTestId('fontes-e-datas')
    const curva = await screen.findByTestId('curva-sessao-propria')
    const barras = await screen.findByTestId('barras-faixas')
    const lista = screen.getByTestId('lista-grupos-sem-sessao')
    const indicadores = screen.getByTestId('potencial-indicadores-raio')
    const ordem = [kpis, resumo, fontes, curva, barras, lista, indicadores]
    for (let i = 1; i < ordem.length; i++) antes(ordem[i - 1], ordem[i])
    expect(fontes.tagName).toBe('DETAILS')
    expect((fontes as HTMLDetailsElement).open).toBe(false)
    const raio = screen.getByTestId('potencial-raio').textContent
    expect(raio).toBe('Raio usado: 150 km (P80 da distância dos grupos com sessão própria no próprio PTT).')
    expect(indicadores.textContent).toContain('+ ASes op. perto (150 km)')
    expect(indicadores.textContent).toMatch(/Esse raio é o P80 da distância dos grupos com sessão própria no próprio PTT/)
  })

  it('o "Como ler" traz a unidade, as duas distâncias, as cinco situações com exemplo, a ausência de previsão e os limites da API', async () => {
    servir(ADESAO_PTT)
    montar()
    await screen.findByTestId('adesao-ptt-kpis')
    const c = screen.getByTestId('como-ler-adesao')
    expect(c.textContent).toContain('A contagem é por grupo econômico')
    expect(c.textContent).toContain('Duas distâncias')
    expect(within(screen.getByTestId('como-ler-situacoes')).getAllByRole('term')).toHaveLength(5)
    expect(screen.getByTestId('como-ler-situacoes').textContent).toContain('Exemplo:')
    expect(screen.getByTestId('como-ler-sem-previsao').textContent).toContain('Não estima quantos grupos vão abrir sessão')
    expect(screen.getByTestId('como-ler-limites').textContent).toContain('O produto não estima quantos grupos vão abrir sessão.')
    expect(c.textContent).toContain('guarda só os 300 mais próximos')
    expect(c.textContent).toContain('SICI (mês dos acessos) 2026-09')
    expect(c.textContent).not.toContain('grupos_societarios')
  })

  it('a curva tem as duas linhas e a tabela dos pontos', async () => {
    servir(ADESAO_PTT)
    montar()
    const curva = await screen.findByTestId('curva-sessao-propria')
    expect(curva.textContent).toContain('Município atendido mais próximo (linha cheia; P50 e P80 marcados)')
    expect(curva.textContent).toContain('Mediana dos acessos (linha tracejada)')
    expect(curva.querySelector('[role="img"]')?.getAttribute('aria-label')).toContain('Metade dos grupos tem o município atendido mais próximo a até 20 km e 80% a até 150 km')
    expect(within(curva).getByTestId('ver-dados').textContent).toContain('Município atendido mais próximo (%)')
  })

  it('as barras trazem a tabela com a taxa por faixa e os controles trocam as situações da legenda', async () => {
    servir(ADESAO_PTT)
    montar()
    const barras = await screen.findByTestId('barras-faixas')
    const legenda = () => within(screen.getByTestId('legenda-situacoes')).getAllByRole('listitem').map((l) => l.textContent)
    expect(legenda()).toHaveLength(5)
    const tabela = within(within(barras).getByTestId('ver-dados')).getAllByRole('row')
    expect(tabela[0].textContent).toContain('Taxa de grupos com sessão')
    expect(tabela[1].textContent).toContain('até 25 km')
    expect(tabela[1].textContent).toContain('68,2%')                                         // 30 de 44 grupos com ASN: os sem ASN ficam fora do denominador
    expect(tabela[4].textContent).toContain('mais de 200 km')
    fireEvent.click(screen.getByRole('radio', { name: 'Só as sem sessão' }))
    expect(legenda()).toEqual(['Sem sessão, com prefixos levados por terceiros', 'Sem sessão neste PTT, com sessão em outro', 'Com ASN, sem sessão em nenhum PTT', 'Sem ASN identificado'])
    fireEvent.click(screen.getByRole('checkbox', { name: 'Incluir os grupos sem ASN identificado' }))
    expect(legenda()).toHaveLength(3)
    expect(legenda().join()).not.toContain('Com sessão própria')
    expect(legenda().join()).not.toContain('Sem ASN')
    expect(within(within(barras).getByTestId('ver-dados')).getAllByRole('row')[1].textContent).toContain('68,2%')   // a tabela não muda com o recorte
  })

  it('snapshot anterior ao produto: 204 mantém só os indicadores de antes', async () => {
    servir(null)
    montar({ ...POTENCIAL, raio_origem: 'mediana_operadora_alcance_diretos' })
    expect(await screen.findByText('+ ASes op. perto (150 km)')).toBeTruthy()
    await waitFor(() => expect(screen.queryByTestId('adesao-ptt')).toBeNull())
    expect(screen.queryByTestId('potencial-com-adesao')).toBeNull()
    expect(screen.queryByTestId('potencial-raio')).toBeNull()
  })

  it('raio da origem nacional e do padrão aparecem com o texto certo', async () => {
    servir(ADESAO_PTT)
    const a = montar({ ...POTENCIAL, raio_km: 61.4, raio_origem: 'mediana_operadora_alcance_diretos' })
    expect((await screen.findByTestId('potencial-raio')).textContent).toBe('Raio usado: 61 km (raio nacional, igual para todos os PTTs).')
    a.unmount()
    montar({ ...POTENCIAL, raio_km: 80, raio_origem: 'padrao_80km' })
    expect((await screen.findByTestId('potencial-raio')).textContent).toContain('raio padrão')
  })

  it('PTT sem grupo com sessão e sem arquivo da lista: cartões com traço, sem curva, barras nem lista', async () => {
    server.use(http.get('*/api/v1/ixps/za/adesao', () => HttpResponse.json({ ...ADESAO_PTT_VAZIO, code: 'za', lista_total: null })))
    montar()
    const kpis = await screen.findByTestId('adesao-ptt-kpis')
    expect(kpis.textContent).toContain('—')
    expect(screen.queryByTestId('curva-sessao-propria')).toBeNull()
    expect(screen.queryByTestId('barras-faixas')).toBeNull()
    expect(screen.queryByTestId('lista-grupos-sem-sessao')).toBeNull()
    expect(screen.getByTestId('frase-sessao-propria').textContent).toContain('Nenhum grupo econômico')
  })

  it('o texto visível não usa travessão como pontuação', async () => {
    servir(ADESAO_PTT)
    montar()
    await screen.findByTestId('barras-faixas')
    for (const id of ['adesao-ptt-kpis', 'resumo-em-texto', 'como-ler-adesao', 'lista-grupos-sem-sessao']) expect(screen.getByTestId(id).textContent, id).not.toMatch(/[—–]/)
  })
})

describe('lista nominal dos grupos sem sessão', () => {
  let pedidos: URL[] = []
  beforeEach(() => {
    pedidos = []
    servir(ADESAO_PTT)
  })
  const servirLista = (resposta: (u: URL) => Response | Promise<Response>) => server.use(http.get('*/api/v1/ixps/za/adesao/grupos', ({ request }) => { const u = new URL(request.url); pedidos.push(u); return resposta(u) }))
  const abrir = async () => {
    montar()
    const lista = await screen.findByTestId('lista-grupos-sem-sessao')
    fireEvent.click(within(lista).getByRole('button', { name: 'Ver a lista dos grupos' }))
    return lista
  }

  it('só carrega ao abrir, 100 por vez, e diz o total e o teto da lista', async () => {
    servirLista((u) => HttpResponse.json(paginaGrupos(Number(u.searchParams.get('offset')), 100, { total: 250 })))
    montar()
    const lista = await screen.findByTestId('lista-grupos-sem-sessao')
    expect(lista.textContent).toContain('São 80 grupos com ASN e sem sessão própria neste PTT.')
    expect(lista.textContent).toContain('A lista guarda só os 300 mais próximos.')
    expect(pedidos).toHaveLength(0)
    fireEvent.click(within(lista).getByRole('button', { name: 'Ver a lista dos grupos' }))
    await within(lista).findByRole('table')
    expect(pedidos).toHaveLength(1)
    expect(pedidos[0].searchParams.get('limit')).toBe('100')
    expect(pedidos[0].searchParams.get('offset')).toBe('0')
    expect(pedidos[0].searchParams.has('situacao')).toBe(false)
    expect(within(lista).getAllByRole('rowheader')).toHaveLength(100)
    expect(screen.getByTestId('lista-grupos-contagem').textContent).toContain('100 grupos mostrados de 250')
  })

  it('mantém a ordem recebida e mostra empresa, "e mais N empresas", marca de vínculo provável, as duas distâncias, a situação e os ASNs com link', async () => {
    servirLista(() => HttpResponse.json(paginaGrupos(0, 3, { total: 3 }, (i) => i === 1
      ? grupo(i, { empresas: 3, vinculo_provavel: true, asns: [64501, 64502], acessos: 123456, situacao: 'sessao_em_outro_ptt' })
      : grupo(i, { empresas: 1 }))))
    const lista = await abrir()
    await within(lista).findByRole('table')
    const nomes = within(lista).getAllByRole('rowheader').map((c) => c.textContent)
    expect(nomes[0]).toBe('Provedora Fictícia 0')
    expect(nomes[1]).toBe('Provedora Fictícia 1 e mais 2 empresasvínculo provável')
    expect(nomes[2]).toBe('Provedora Fictícia 2')
    expect(within(lista).getAllByText('vínculo provável')).toHaveLength(1)
    const linha = within(lista).getAllByRole('row')[2]
    expect(linha.textContent).toContain('123.456')
    expect(linha.textContent).toContain('11 km')
    expect(linha.textContent).toContain('51 km')
    expect(linha.textContent).toContain('Sem sessão neste PTT, com sessão em outro')
    const links = within(linha).getAllByRole('link')
    expect(links.map((l) => [l.textContent, l.getAttribute('href')])).toEqual([['AS64501', '/asn/64501'], ['AS64502', '/asn/64502']])
    expect(screen.queryByRole('button', { name: /Mostrar mais/ })).toBeNull()
  })

  it('o filtro de situação refaz o pedido com a situação', async () => {
    servirLista((u) => HttpResponse.json(paginaGrupos(0, 2, { total: 80, total_na_lista: 2, situacao: u.searchParams.get('situacao') as never })))
    const lista = await abrir()
    await within(lista).findByRole('table')
    fireEvent.change(within(lista).getByTestId('filtro-situacao'), { target: { value: 'em_nenhum_ptt' } })
    await waitFor(() => expect(pedidos[pedidos.length - 1].searchParams.get('situacao')).toBe('em_nenhum_ptt'))
    expect(within(lista).getByRole('combobox', { name: 'Situação' })).toBeTruthy()
    expect(within(lista).getAllByRole('option').map((o) => o.textContent)).toEqual(['Todas as três sem sessão', 'Sem sessão, com prefixos levados por terceiros', 'Sem sessão neste PTT, com sessão em outro', 'Com ASN, sem sessão em nenhum PTT'])
  })

  it('"mostrar mais" passa pelo login: o 401 abre o modal e a lista mantém o que já tinha, sem erro cru', async () => {
    servirLista((u) => (Number(u.searchParams.get('offset')) > 0
      ? HttpResponse.json({ detail: 'Esta ação exige login.', login_required: true, reason: 'lista-expandida' }, { status: 401 })
      : HttpResponse.json(paginaGrupos(0, 100, { total: 250 }))))
    const aoLogin = vi.fn()
    const sair = onLoginRequired(aoLogin)
    const lista = await abrir()
    await within(lista).findByRole('table')
    const mais = within(lista).getByRole('button', { name: 'Mostrar mais 100 (150 restantes)' })
    fireEvent.click(mais)
    await waitFor(() => expect(aoLogin).toHaveBeenCalledWith('lista-expandida'))
    expect(pedidos[pedidos.length - 1].searchParams.get('offset')).toBe('100')
    await waitFor(() => expect(within(lista).getByText('Entre para ver este dado')).toBeTruthy())
    expect(within(lista).getAllByRole('rowheader')).toHaveLength(100)
    expect(lista.textContent).not.toContain('login_required')
    sair()
  })

  it('logado, "mostrar mais" acrescenta os 100 seguintes até o teto da lista', async () => {
    servirLista((u) => { const off = Number(u.searchParams.get('offset')); return HttpResponse.json(paginaGrupos(off, Math.min(100, 150 - off), { total: 400, total_na_lista: 150, lista_max: 150 })) })
    const lista = await abrir()
    await within(lista).findByRole('table')
    fireEvent.click(within(lista).getByRole('button', { name: 'Mostrar mais 50 (50 restantes)' }))
    await waitFor(() => expect(within(lista).getAllByRole('rowheader')).toHaveLength(150))
    expect(screen.getByTestId('lista-grupos-contagem').textContent).toContain('150 grupos mostrados de 150; a lista guarda só os 150 mais próximos dos 400 grupos sem sessão')
    expect(screen.queryByRole('button', { name: /Mostrar mais/ })).toBeNull()
  })

  it('situação sem grupo mostra aviso de vazio, e falha de rede não vira "sem dado"', async () => {
    servirLista(() => HttpResponse.json(paginaGrupos(0, 0, { total: 80, total_na_lista: 0 })))
    const lista = await abrir()
    expect(await within(lista).findByText('Nenhum grupo nesta situação.')).toBeTruthy()
  })

  it('falha do servidor mostra a mensagem de falha com causa', async () => {
    servirLista(() => new HttpResponse('boom', { status: 500 }))
    const lista = await abrir()
    expect(await within(lista).findByRole('alert')).toHaveTextContent('Não foi possível carregar a lista de grupos agora')
  })
})
