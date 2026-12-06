// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { MemoryRouter, useLocation } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { fixtures, server } from '../test/server'
import { useAppStore } from '../store/app'
import { onLoginRequired } from '../services/api'
import type { ContratosPrecos, ContratosPrecosObservacoes, ContratosServicos, LicitacaoAberta, LicitacoesAbertas, LicitacoesAbertasResumo, PrecosObservacao } from '../types/api'
import { frasesFornecedores, frasesPrecos } from '../features/compras/sinteseCompras'
import { frasesAbertas } from '../features/compras/sinteseAbertas'
import { ComprasPublicasPage } from './ComprasPublicasPage'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })

const SERVICOS = fixtures.contratosServicos as unknown as ContratosServicos
const PRECOS = fixtures.contratosPrecos as unknown as ContratosPrecos
const OBS = fixtures.contratosPrecosObservacoes as unknown as ContratosPrecosObservacoes
const RESUMO_ABERTAS = fixtures.licitacoesAbertasResumo as unknown as LicitacoesAbertasResumo
const LISTA_ABERTAS = fixtures.licitacoesAbertas as unknown as LicitacoesAbertas
const PROIBIDAS = /\b(caro|cara|baratos?|baratas?|preço de mercado|preço médio|preço justo|sobrepreço|melhor|melhores|pior|piores)\b/i

beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-09-20' }) })

function Url() { const l = useLocation(); return <output data-testid="url">{l.pathname + l.search}</output> }
const montar = (rota = '/compras-publicas') => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[rota]}><ComprasPublicasPage /><Url /></MemoryRouter>
  </QueryClientProvider>,
)
const antes = (a: HTMLElement, b: HTMLElement) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
const obs = (i: number, o: Partial<PrecosObservacao> = {}): PrecosObservacao => ({ ...OBS.observacoes[0], id: `o${i}`, data_compra: `2026-08-${String(28 - (i % 28)).padStart(2, '0')}`, preco_mbps_mes: 5 + i / 100, ...o })

let pedidos: URL[] = []
function servir(opts: { servicos?: unknown; precos?: (u: URL) => Response; observacoes?: (u: URL) => Response } = {}) {
  pedidos = []
  server.use(
    http.get('*/api/v1/contratos/servicos', () => (opts.servicos === null ? new HttpResponse(null, { status: 204 }) : HttpResponse.json(opts.servicos ?? SERVICOS))),
    http.get('*/api/v1/contratos/resumo', () => HttpResponse.json({ ...PRECOS, classificacao: SERVICOS.classificacao })),
    http.get('*/api/v1/contratos/precos/observacoes', ({ request }) => { const u = new URL(request.url); pedidos.push(u); return (opts.observacoes ?? (() => HttpResponse.json(OBS)))(u) }),
    http.get('*/api/v1/contratos/precos', ({ request }) => { const u = new URL(request.url); pedidos.push(u); return (opts.precos ?? (() => HttpResponse.json(PRECOS)))(u) }),
  )
}

describe('Compras públicas: página e abas', () => {
  it('título, três abas, "Em aberto" por padrão, "Quem fornece" e "Preços" por clique', async () => {
    servir()
    servirAbertas()
    montar()
    expect(screen.getByRole('heading', { level: 1, name: 'Compras públicas de telecomunicações' })).toBeInTheDocument()
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(['Em aberto', 'Quem fornece', 'Preços'])
    expect(screen.getByRole('tab', { name: 'Em aberto' })).toHaveAttribute('aria-selected', 'true')
    expect(await screen.findByTestId('compras-abertas')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'Quem fornece' }))
    expect(await screen.findByTestId('compras-fornecedores')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('tab', { name: 'Preços' }))
    expect(await screen.findByTestId('compras-precos')).toBeInTheDocument()
  })

  it('?aba=precos abre direto a aba de preços', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    expect(await screen.findByTestId('compras-precos')).toBeInTheDocument()
    expect(screen.queryByTestId('compras-fornecedores')).toBeNull()
  })
})

describe('aba "Quem fornece"', () => {
  it('cobertura dita, cartões primeiro, resumo depois, fontes recolhidas', async () => {
    servir()
    montar('/compras-publicas?aba=fornecedores')
    const kpis = await screen.findByTestId('compras-fornecedores-kpis')
    const t = kpis.textContent ?? ''
    for (const v of ['Contratações de conectividade lidas', 'Órgãos', 'Empresas fornecedoras', 'Grupos econômicos', '5 em telecomunicações', 'só com vínculos fortes: 3']) expect(t, v).toContain(v)
    const cobertura = screen.getByTestId('compras-cobertura').textContent ?? ''
    for (const v of ['Lei 14.133', 'Compras.gov.br', 'CNPJ de matriz', 'universo de telecomunicações', 'rodízio', '7 de 43', 'ausência não é zero', 'não participação de mercado']) expect(cobertura, v).toContain(v)
    antes(screen.getByTestId('compras-cobertura'), kpis)
    antes(kpis, screen.getByTestId('resumo-em-texto'))
    antes(screen.getByTestId('resumo-em-texto'), screen.getByTestId('fontes-e-datas'))
    expect((screen.getByTestId('fontes-e-datas') as HTMLDetailsElement).open).toBe(false)
  })

  it('tabelas por classe, região e UF; cada UF leva ao bloco de contratos da página da UF; sem valor nem ordem por valor', async () => {
    servir()
    montar('/compras-publicas?aba=fornecedores')
    const classes = await screen.findByTestId('compras-por-classe')
    expect(within(classes).getByRole('rowheader', { name: 'Banda larga' })).toBeInTheDocument()
    const regiao = screen.getByTestId('compras-por-regiao')
    expect(within(regiao).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['Sudeste', 'Sul'])
    const ufs = screen.getByTestId('compras-por-uf')
    expect(within(ufs).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['PR', 'RJ', 'SP'].filter((u) => SERVICOS.por_uf.some((x) => x.uf === u)).concat(SERVICOS.por_uf.map((x) => x.uf).filter((u) => !['PR', 'RJ', 'SP'].includes(u))).sort())
    expect(within(ufs).getByRole('link', { name: 'RJ' })).toHaveAttribute('href', '/uf/RJ?aba=qualidade#bloco-contratos-uf')
    const tudo = screen.getByTestId('compras-fornecedores').textContent ?? ''
    expect(tudo).not.toMatch(/R\$|\bValor\b|maior contratação/)
    expect(screen.getByTestId('compras-fornecedores').querySelectorAll('button[aria-sort]')).toHaveLength(0)
    expect(screen.getByTestId('compras-marcadores')).toHaveTextContent('Com BGP ou sistema autônomo')
    expect(screen.getByTestId('compras-marcadores')).toHaveTextContent('Com proteção contra DDoS')
  })

  it('a precisão medida do classificador fica recolhida em "Como ler"', async () => {
    servir()
    montar('/compras-publicas?aba=fornecedores')
    await screen.findByTestId('compras-fornecedores-kpis')
    const c = screen.getByTestId('como-ler-compras-fornecedores').textContent ?? ''
    for (const v of ['Quanto as regras acertam', 'acurácia de 85%', '149 objetos', 'precisão de 98%', 'ausência não é zero', 'Limites publicados com os dados']) expect(c, v).toContain(v)
    expect((screen.getByTestId('como-ler-compras-fornecedores').closest('details') as HTMLDetailsElement).open).toBe(false)
    expect(c).toContain('Amostra: 149 objetos de contratações')
    expect(c).toContain('Conectividade reúne as classes Internet dedicada, Banda larga, Acesso à Internet, tipo não informado, Transporte de dados e redes privadas, Trânsito IP e Satélite;')
    expect(c).not.toMatch(/[—–]/)
  })

  it('snapshot sem o dado (204): avisa, sem erro', async () => {
    servir({ servicos: null })
    montar('/compras-publicas?aba=fornecedores')
    expect(await screen.findByText('Este snapshot não tem este dado.')).toBeInTheDocument()
  })
})

describe('aba "Preços"', () => {
  it('primeiro pedido: Brasil, compra firme, com esquema; cartões, resumo e a medida da extração', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    const kpis = await screen.findByTestId('compras-precos-kpis')
    const t = kpis.textContent ?? ''
    for (const v of ['Observações de preço utilizáveis', '15', 'Itens lidos', '23', 'Aproveitados do que foi lido', '65%', '15 de 23 itens', '14 em compra firme, 1 em registro de preço']) expect(t, v).toContain(v)
    const p = pedidos.find((u) => u.pathname.endsWith('/contratos/precos'))!
    expect(p.searchParams.get('recorte')).toBe('brasil')
    expect(p.searchParams.get('forma')).toBe('compra_firme')
    expect(p.searchParams.get('esquema')).toBeTruthy()
    expect(p.searchParams.get('opcional')).toBe('true')
    expect(p.searchParams.get('date')).toBe('2026-09-20')
    antes(kpis, screen.getByTestId('resumo-em-texto'))
    const resumo = screen.getByTestId('resumo-em-texto').textContent ?? ''
    for (const v of ['preço homologado em contratações públicas realizadas no Compras.gov.br', 'reais por Mbps por mês', 'extraído por regra do texto do item', 'Dos 23 itens lidos, 15 viraram observações de preço utilizáveis (65% do que foi lido)',
      'Na amostra de teste, de 115 registros, a regra publicou 42 preços como utilizáveis. Em 91% deles o preço conferiu com a leitura feita à parte, com tolerância de 2%, e 10% eram casos que essa leitura considera não calculáveis']) expect(resumo, v).toContain(v)
    const c = screen.getByTestId('como-ler-compras-precisao').textContent ?? ''
    expect(c).toContain('rotulados por leitura por modelo de linguagem, sem revisão humana')
    expect(resumo + c).not.toMatch(PROIBIDAS)
  })

  it('tabela de faixas: cabeçalhos, estatística com mínimo, quartis, mediana e máximo; célula sem estatística mostra n e o motivo, nunca zero', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    const sec = await screen.findByTestId('compras-faixas')
    expect(within(sec).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(
      ['Classe de serviço', 'Faixa de capacidade', ...(new Set(PRECOS.agregados.map((a) => a.ano)).size > 1 ? ['Ano'] : []), 'Observações', 'Compras', 'Mínimo', 'P25', 'Mediana', 'P75', 'Máximo'])
    const linhas = within(sec).getAllByTestId('compras-faixa-linha')
    const ded = linhas.find((l) => l.textContent?.includes('Internet dedicada') && l.textContent.includes('de 100 a 300 Mbps'))!
    expect(Array.from(ded.querySelectorAll('td')).map((c) => c.textContent!.replace(/\u00a0/g, ' '))).toEqual(
      ['de 100 a 300 Mbps', '2026', '12', '12', 'R$ 4,00', 'R$ 5,38', 'R$ 6,75', 'R$ 8,13', 'R$ 9,50'])
    const sem = within(sec).getAllByTestId('compras-sem-estatistica')
    expect(sem[0].textContent).toBe('Sem estatística: menos de 10 observações')
    const linhaSem = sem[0].closest('tr')!
    expect(linhaSem.textContent).not.toMatch(/R\$\s*0|\b0,00/)
    expect(linhaSem.querySelectorAll('td')[2].textContent).toBe('1')
  })

  it('o motivo por compras distintas usa o mínimo publicado na resposta', async () => {
    const d = { ...PRECOS, compras_minimo: 7, agregados: [{ ...PRECOS.agregados[0], n: 20, compras: 3, preco_mbps_mes: null, sem_estatistica_por: 'compras' }] }
    servir({ precos: () => HttpResponse.json(d) })
    montar('/compras-publicas?aba=precos')
    expect((await screen.findByTestId('compras-sem-estatistica')).textContent).toBe('Sem estatística: menos de 7 compras distintas')
  })

  it('"o que não dá para afirmar": texto curto visível e a lista completa recolhida', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    const sec = await screen.findByTestId('compras-nao-afirma')
    expect(sec.textContent).toContain('empresas privadas pagam')
    const det = within(sec).getByTestId('compras-nao-afirma-detalhe') as HTMLDetailsElement
    expect(det.open).toBe(false)
    for (const item of PRECOS.nao_afirma) expect(det.textContent).toContain(item)
  })

  it('funil e descartes ficam recolhidos e trazem os motivos com contagem', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    const f = await screen.findByTestId('compras-funil') as HTMLDetailsElement
    expect(f.open).toBe(false)
    expect(f.textContent).toContain('Itens lidos')
    expect(within(f).getByTestId('compras-descartes').textContent).toContain('Sem capacidade em Mbps no texto')
    expect(within(f).getByTestId('compras-descartes').textContent).toContain('Preço fora da faixa admitida para a classe')
  })

  it('observações: ordem da API dita, sem ordenar por preço, empresa pelo nome ou pelo CNPJ, objeto resumido e número do PNCP em texto', async () => {
    const longo = 'Contratação de acesso à Internet '.repeat(10)
    const lista = { ...OBS, total: 3, observacoes: [
      obs(1, { empresa: 'Provedor Alfa Ltda', numero_pncp: '12345678000190-1-000012/2026', objeto: longo }),
      obs(2, { empresa: null, cnpj: '12312312000110', numero_pncp: null }),
      obs(3, { empresa: null, cnpj: null }),
    ] }
    servir({ observacoes: () => HttpResponse.json(lista) })
    montar('/compras-publicas?aba=precos')
    const sec = await screen.findByTestId('compras-observacoes')
    expect(screen.getByTestId('compras-observacoes-ordem').textContent).toContain('da mais recente para a mais antiga')
    expect(screen.getByTestId('compras-observacoes-ordem').textContent).toContain('não ordena por preço')
    const tab = within(sec).getAllByRole('table')[0]
    const cab = within(tab).getAllByRole('columnheader').map((c) => c.textContent)
    expect(cab).toEqual(['Data da compra', 'UF', 'Esfera', 'Forma', 'Classe de serviço', 'Capacidade', 'R$ por Mbps por mês', 'Mensalidade', 'Empresa', 'Objeto', 'Número no PNCP'])
    expect(within(tab).queryAllByRole('button')).toHaveLength(0)
    const linhas = within(tab).getAllByRole('row').slice(1)
    expect(linhas.map((l) => l.querySelector('th')!.textContent)).toEqual(['27/08/2026', '26/08/2026', '25/08/2026'])
    expect(linhas[0].textContent).toContain('Provedor Alfa Ltda')
    expect(linhas[0].textContent).toContain('12345678000190-1-000012/2026')
    expect(linhas[0].textContent).toContain('…')
    expect(linhas[0].textContent).not.toContain(longo.trim())
    expect(linhas[1].textContent).toContain('12.312.312/0001-10')
    expect(linhas[2].textContent).toContain('—')
    expect(within(tab).queryAllByRole('link')).toHaveLength(0)
    expect(screen.getByTestId('compras-observacoes-contagem').textContent).toContain('3 observações mostradas de 3')
  })

  it('o primeiro pedido de observações pede até 100, mostra 50 e "Mostrar mais" revela as já carregadas', async () => {
    const todas = Array.from({ length: 100 }, (_, i) => obs(i))
    servir({ observacoes: () => HttpResponse.json({ ...OBS, total: 100, observacoes: todas }) })
    montar('/compras-publicas?aba=precos')
    const sec = await screen.findByTestId('compras-observacoes')
    const pedido = pedidos.find((u) => u.pathname.endsWith('/observacoes'))!
    expect(pedido.searchParams.get('limit')).toBe('100')
    expect(pedido.searchParams.get('offset')).toBeNull()
    expect(pedido.searchParams.get('forma')).toBe('compra_firme')
    expect(within(sec).getAllByRole('table')[0].querySelectorAll('tbody tr')).toHaveLength(50)
    fireEvent.click(within(sec).getByRole('button', { name: 'Mostrar mais 50' }))
    await waitFor(() => expect(within(sec).getAllByRole('table')[0].querySelectorAll('tbody tr')).toHaveLength(100))
    expect(within(sec).queryByRole('button', { name: /Mostrar mais|Carregar mais/ })).toBeNull()
  })

  it('além das carregadas o pedido tem offset e exige login: o 401 abre o modal e a tabela mantém o que tinha', async () => {
    const todas = Array.from({ length: 100 }, (_, i) => obs(i))
    servir({ observacoes: (u) => (u.searchParams.get('offset') ? HttpResponse.json({ detail: 'Esta ação exige login.', login_required: true, reason: 'lista-expandida' }, { status: 401 }) : HttpResponse.json({ ...OBS, total: 250, observacoes: todas })) })
    const aoLogin = vi.fn()
    const sair = onLoginRequired(aoLogin)
    montar('/compras-publicas?aba=precos')
    const sec = await screen.findByTestId('compras-observacoes')
    fireEvent.click(within(sec).getByRole('button', { name: 'Mostrar mais 50' }))
    fireEvent.click(await within(sec).findByRole('button', { name: /Carregar mais 100 \(150 restantes; exige login\)/ }))
    await waitFor(() => expect(aoLogin).toHaveBeenCalledWith('lista-expandida'))
    await waitFor(() => expect(within(sec).getByText('Entre para ver este dado')).toBeInTheDocument())
    expect(within(sec).getAllByRole('table')[0].querySelectorAll('tbody tr')).toHaveLength(100)
    expect(sec.textContent).not.toContain('login_required')
    expect(pedidos.some((u) => u.searchParams.get('offset') === '100')).toBe(true)
    sair()
  })

  it('dispersão: legenda diz quantas observações estão no gráfico e que são as mais recentes quando há mais no filtro', async () => {
    const todas = Array.from({ length: 100 }, (_, i) => obs(i, { capacidade_mbps: 10 + i }))
    servir({ observacoes: () => HttpResponse.json({ ...OBS, total: 240, observacoes: todas }) })
    montar('/compras-publicas?aba=precos')
    const leg = await screen.findByTestId('compras-dispersao-legenda')
    expect(leg.textContent).toContain('100 observações estão no gráfico')
    expect(leg.textContent).toContain('São as 100 mais recentes do filtro, que tem 240.')
    expect(screen.getByRole('img', { name: /Gráfico de dispersão com 100 observações.*tabela de observações/ })).toBeInTheDocument()
  })

  it('filtros: a forma e o recorte mudam as chamadas (agregados e observações)', async () => {
    servir()
    montar('/compras-publicas?aba=precos')
    await screen.findByTestId('compras-precos-kpis')
    expect(screen.queryByTestId('compras-aviso-registro')).toBeNull()
    fireEvent.change(screen.getByLabelText('Forma da compra'), { target: { value: 'registro_de_preco' } })
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/contratos/precos') && u.searchParams.get('forma') === 'registro_de_preco')).toBe(true))
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/observacoes') && u.searchParams.get('forma') === 'registro_de_preco')).toBe(true))
    expect(screen.getByTestId('compras-aviso-registro').textContent).toContain('Não é despesa')
    fireEvent.change(screen.getByLabelText('Recorte'), { target: { value: 'uf' } })
    fireEvent.change(await screen.findByLabelText('UF do órgão comprador'), { target: { value: 'RJ' } })
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/contratos/precos') && u.searchParams.get('recorte') === 'uf' && u.searchParams.get('territorio') === 'RJ')).toBe(true))
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/observacoes') && u.searchParams.get('uf') === 'RJ')).toBe(true))
    fireEvent.change(screen.getByLabelText('Recorte'), { target: { value: 'regiao' } })
    fireEvent.change(await screen.findByLabelText('Região do órgão comprador'), { target: { value: 'Sudeste' } })
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/observacoes') && u.searchParams.get('regiao') === 'Sudeste')).toBe(true))
    fireEvent.change(screen.getByLabelText('Ano da compra'), { target: { value: '2026' } })
    await waitFor(() => expect(pedidos.some((u) => u.pathname.endsWith('/contratos/precos') && u.searchParams.get('ano') === '2026')).toBe(true))
  })

  it('snapshot sem o dado (204): avisa, sem erro', async () => {
    server.use(http.get('*/api/v1/contratos/precos', () => new HttpResponse(null, { status: 204 })))
    montar('/compras-publicas?aba=precos')
    expect(await screen.findByText('Este snapshot não tem este dado.')).toBeInTheDocument()
  })
})

describe('frases do resumo', () => {
  it('só contagens, sem juízo, com singular e plural pelo número', () => {
    const d = { ...SERVICOS, nacional: { ...SERVICOS.nacional, conectividade: { ...SERVICOS.nacional.conectividade, contratacoes: 1, orgaos: 1, fornecedores: 1, grupos: 1, grupos_fortes: 1 } } }
    const texto = frasesFornecedores(d).map((f) => f.texto).join(' ')
    expect(texto).toContain('1 contratação de conectividade (Internet dedicada ou banda larga) envolvem 1 órgão e 1 empresa fornecedora')
    expect(texto).toContain('somam 1 grupo')
    expect(texto + frasesPrecos(PRECOS).map((f) => f.texto).join(' ')).not.toMatch(/[—–]|\w\(s\)/)
    expect(texto + frasesPrecos(PRECOS).map((f) => f.texto).join(' ')).not.toMatch(PROIBIDAS)
  })

  it('sem a medida da extração, a frase da precisão não é gerada', () => {
    const d = { ...PRECOS, metodo: { ...PRECOS.metodo, avaliacao: null } }
    expect(frasesPrecos(d).map((f) => f.id)).toEqual(['o-que-e', 'funil'])
  })
})

// ---------- aba "Em aberto" ----------
const AGORA = '2026-09-20T22:00:00Z'   // depois da coleta do dataset sintético (20/09 21h30 UTC) e antes do primeiro prazo (21/09)
const linhaAb = (i: number, o: Partial<LicitacaoAberta> = {}): LicitacaoAberta => ({ ...LISTA_ABERTAS.licitacoes[0], numero_controle: `1100000000${String(i).padStart(4, '0')}-1-${String(i).padStart(6, '0')}/2026`, encerramento_propostas: '2026-10-05T10:00:00-03:00', ...o })

let pedidosAb: URL[] = []
function servirAbertas(opts: { resumo?: (u: URL) => Response; lista?: (u: URL) => Response } = {}) {
  pedidosAb = []
  server.use(
    http.get('*/api/v1/licitacoes/abertas/resumo', ({ request }) => { const u = new URL(request.url); pedidosAb.push(u); return (opts.resumo ?? (() => HttpResponse.json(RESUMO_ABERTAS)))(u) }),
    http.get('*/api/v1/licitacoes/abertas', ({ request }) => { const u = new URL(request.url); pedidosAb.push(u); return (opts.lista ?? (() => HttpResponse.json(LISTA_ABERTAS)))(u) }),
  )
}
const relogio = (iso: string) => { vi.useFakeTimers({ toFake: ['Date'] }); vi.setSystemTime(new Date(iso)) }
afterEach(() => { vi.useRealTimers() })

describe('aba "Em aberto"', () => {
  it('a frase de situação fica no topo com a data e a hora da coleta; cartões, depois o resumo em texto, e as fontes recolhidas', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    const kpis = await screen.findByTestId('abertas-kpis')
    const situacao = screen.getByTestId('abertas-situacao')
    expect(situacao.textContent).toBe('Situação segundo o PNCP em 20/09/2026 às 18h30 (horário de Brasília). A situação de uma licitação muda em horas: confira no sistema de origem antes de qualquer decisão.')
    antes(situacao, kpis)
    const t = kpis.textContent ?? ''
    for (const v of ['Licitações de telecomunicações com propostas até data futura', '12', 'Das quais, de conectividade', '6', 'Com valor estimado informado', '10', '2 sem valor informado', 'UFs com ao menos uma licitação', '5']) expect(t, v).toContain(v)
    antes(kpis, screen.getByTestId('resumo-em-texto'))
    antes(screen.getByTestId('resumo-em-texto'), screen.getByTestId('fontes-e-datas'))
    expect((screen.getByTestId('fontes-e-datas') as HTMLDetailsElement).open).toBe(false)
    const resumo = screen.getByTestId('resumo-em-texto').textContent ?? ''
    for (const v of ['Na coleta de 20/09/2026 às 18h30, o PNCP trazia 12 licitações de telecomunicações com recebimento de propostas até data futura, das quais 6 são de conectividade.',
      'Por esfera do órgão, como informada na fonte:', 'Os prazos para o recebimento de propostas vão de 21/09/2026 às 10h00 a 04/11/2026 às 10h00.',
      '10 informam valor estimado e 2 não informam; valor não informado não é valor zero.',
      'Ficaram fora da lista 1 suspensa', 'nos últimos 30 dias, 1 revogada, 1 anulada, 1 com o prazo de propostas já encerrado']) expect(resumo, v).toContain(v)
    expect(resumo).not.toMatch(/oportunidade|recomend|vale a pena|melhor|pior/i)
  })

  it('sem seleção ou com o snapshot mais recente pede o estado atual, sem `date`', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    await screen.findByTestId('abertas-lista')
    await screen.findAllByTestId('abertas-linha')
    expect(pedidosAb.length).toBeGreaterThanOrEqual(2)
    for (const u of pedidosAb) { expect(u.searchParams.has('date'), u.href).toBe(false); expect(u.searchParams.get('opcional')).toBe('true') }
    expect(screen.queryByTestId('abertas-historico')).toBeNull()
  })

  it('tabela na ordem da API, com a regra dita; valor não informado nunca vira R$ 0; link de origem em outra aba; número de controle em texto', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    const lista = await screen.findByTestId('abertas-lista')
    await within(lista).findAllByTestId('abertas-linha')
    const ordem = within(lista).getByTestId('abertas-ordem').textContent ?? ''
    for (const v of ['da mais próxima para a mais distante', 'número de controle do PNCP', 'não ordena por valor', '12 licitações atendem a estes filtros']) expect(ordem, v).toContain(v)
    const linhas = within(lista).getAllByTestId('abertas-linha')
    expect(linhas).toHaveLength(12)
    expect(within(lista).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(
      ['Propostas até', 'Órgão', 'Município e UF', 'Esfera', 'Modalidade', 'Classe de serviço (inferida)', 'Objeto', 'Valor estimado', 'Origem', 'Número de controle no PNCP'])
    expect(lista.querySelectorAll('button[aria-sort]')).toHaveLength(0)
    const prazos = linhas.map((l) => l.querySelector('th')!.textContent)
    expect(prazos[0]).toBe('21/09/2026 às 10h00')
    expect(prazos[11]).toBe('04/11/2026 às 10h00')
    const rj = linhas.find((l) => l.textContent?.includes('Banda larga'))!   // valor_estimado null
    expect(rj.textContent).toContain('não informado')
    expect(lista.textContent).not.toMatch(/R\$\s*0(,00)?\b/)
    const sp = linhas.find((l) => l.textContent?.includes('Internet dedicada'))!
    expect(sp.textContent).toContain('registro de preço')
    const link = within(sp).getByRole('link', { name: /ver no sistema de origem/ })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(link.getAttribute('href')).toMatch(/^https:\/\//)
    const pr = linhas.find((l) => l.textContent?.includes('Acesso à Internet, tipo não informado'))!   // sem link_origem
    expect(within(pr).queryByRole('link')).toBeNull()
    expect(pr.textContent).toContain('sem link informado')
    expect(pr.textContent).toContain('11000000000391-1-000003/2026')
    expect(within(lista).getAllByText(/Classe de serviço \(inferida\)/).length).toBeGreaterThan(0)
  })

  it('mudar um filtro muda a chamada e o endereço; o endereço com filtros já abre filtrado', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    await screen.findByTestId('abertas-filtros')
    fireEvent.change(screen.getByLabelText('UF do órgão'), { target: { value: 'SP' } })
    fireEvent.change(screen.getByLabelText('Grupo de serviços'), { target: { value: 'conectividade' } })
    fireEvent.change(screen.getByLabelText('Classe de serviço (inferida)'), { target: { value: 'internet_dedicada' } })
    fireEvent.change(screen.getByLabelText('Esfera do órgão'), { target: { value: 'estadual' } })
    await waitFor(() => expect(screen.getByTestId('url').textContent).toBe('/compras-publicas?uf=SP&grupo=conectividade&classe=internet_dedicada&esfera=estadual'))
    await waitFor(() => expect(pedidosAb.some((u) => u.pathname.endsWith('/licitacoes/abertas') && u.searchParams.get('uf') === 'SP' && u.searchParams.get('grupo') === 'conectividade' && u.searchParams.get('classe') === 'internet_dedicada' && u.searchParams.get('esfera') === 'estadual')).toBe(true))
    // o resumo só aceita UF
    const r = pedidosAb.filter((u) => u.pathname.endsWith('/resumo')).pop()!
    expect(r.searchParams.get('uf')).toBe('SP')
    expect(r.searchParams.has('grupo')).toBe(false)
    fireEvent.change(screen.getByLabelText('Grupo de serviços'), { target: { value: '' } })
    await waitFor(() => expect(screen.getByTestId('url').textContent).not.toContain('grupo='))
  })

  it('filtros vindos da URL são aplicados; valor desconhecido é ignorado', async () => {
    relogio(AGORA)
    servirAbertas()
    montar('/compras-publicas?aba=abertas&uf=SP&grupo=conectividade&esfera=marciana')
    await screen.findByTestId('abertas-filtros')
    expect(screen.getByLabelText('UF do órgão')).toHaveValue('SP')
    expect(screen.getByLabelText('Grupo de serviços')).toHaveValue('conectividade')
    expect(screen.getByLabelText('Esfera do órgão')).toHaveValue('')
    await waitFor(() => expect(pedidosAb.some((u) => u.pathname.endsWith('/licitacoes/abertas') && u.searchParams.get('uf') === 'SP' && u.searchParams.get('grupo') === 'conectividade' && !u.searchParams.has('esfera'))).toBe(true))
  })

  it('linha com prazo passado é escondida pelo relógio do navegador e a quantidade escondida é dita', async () => {
    relogio('2026-09-23T14:00:00Z')   // passaram os prazos de 21, 22 e 23/09 (10h de Brasília)
    servirAbertas()
    montar()
    const lista = await screen.findByTestId('abertas-lista')
    await within(lista).findAllByTestId('abertas-linha')
    const linhas = within(lista).getAllByTestId('abertas-linha')
    expect(linhas).toHaveLength(9)
    expect(linhas[0].querySelector('th')!.textContent).toBe('24/09/2026 às 10h00')
    const aviso = within(lista).getByTestId('abertas-ocultas').textContent ?? ''
    expect(aviso).toContain('3 licitações da última coleta ficaram fora da tabela porque o prazo de propostas já passou, pelo relógio deste navegador')
    expect(within(lista).getByTestId('abertas-contagem').textContent).toContain('9 licitações mostradas de 12')
  })

  it('uma só escondida usa o singular', async () => {
    relogio('2026-09-21T14:00:00Z')
    servirAbertas()
    montar()
    const lista = await screen.findByTestId('abertas-lista')
    await within(lista).findAllByTestId('abertas-linha')
    expect(within(lista).getByTestId('abertas-ocultas').textContent).toContain('1 licitação da última coleta ficou fora da tabela')
  })

  it('snapshot antigo escolhido: pede a cópia datada, mostra como estava e avisa que é histórico', async () => {
    relogio('2026-12-06T12:00:00Z')   // todos os prazos já passaram; na cópia datada nada é escondido
    useAppStore.setState({ activeDate: '2026-09-10', latestSnapshot: '2026-09-20' })
    servirAbertas({ resumo: () => HttpResponse.json({ ...RESUMO_ABERTAS, estado: undefined, snapshot_date: '2026-09-10' }), lista: () => HttpResponse.json({ ...LISTA_ABERTAS, estado: undefined, snapshot_date: '2026-09-10' }) })
    montar()
    const lista = await screen.findByTestId('abertas-lista')
    await within(lista).findAllByTestId('abertas-linha')
    expect(pedidosAb.length).toBeGreaterThanOrEqual(2)
    for (const u of pedidosAb) expect(u.searchParams.get('date'), u.href).toBe('2026-09-10')
    expect(within(lista).getAllByTestId('abertas-linha')).toHaveLength(12)
    expect(within(lista).queryByTestId('abertas-ocultas')).toBeNull()
    expect(within(lista).getByTestId('abertas-historico').textContent).toContain('cópia do snapshot de 2026-09-10, uma lista histórica')
    expect(screen.getByTestId('como-ler-compras-abertas').textContent).toContain('cópia do snapshot de 2026-09-10')
  })

  it('sem leitura (204): avisa sem erro', async () => {
    relogio(AGORA)
    servirAbertas({ resumo: () => new HttpResponse(null, { status: 204 }), lista: () => new HttpResponse(null, { status: 204 }) })
    montar()
    expect(await screen.findByText('Ainda não há leitura das licitações com propostas em aberto.')).toBeInTheDocument()
    expect(screen.queryByRole('alert')).toBeNull()
  })

  it('além das 100 carregadas o pedido tem offset e exige login: o 401 abre o modal e a tabela mantém o que tinha', async () => {
    relogio(AGORA)
    const cem = Array.from({ length: 100 }, (_, i) => linhaAb(i))
    servirAbertas({ lista: (u) => (u.searchParams.get('offset') ? HttpResponse.json({ detail: 'Esta ação exige login.', login_required: true, reason: 'lista-expandida' }, { status: 401 }) : HttpResponse.json({ ...LISTA_ABERTAS, total: 250, limit: 100, licitacoes: cem })) })
    const aoLogin = vi.fn()
    const sair = onLoginRequired(aoLogin)
    montar()
    const lista = await screen.findByTestId('abertas-lista')
    await within(lista).findAllByTestId('abertas-linha')
    expect(within(lista).getAllByTestId('abertas-linha')).toHaveLength(50)
    expect(pedidosAb.find((u) => u.pathname.endsWith('/licitacoes/abertas'))!.searchParams.get('limit')).toBe('100')
    fireEvent.click(within(lista).getByRole('button', { name: 'Mostrar mais 50' }))
    expect(within(lista).getAllByTestId('abertas-linha')).toHaveLength(100)
    fireEvent.click(await within(lista).findByRole('button', { name: /Carregar mais 100 \(150 restantes; exige login\)/ }))
    await waitFor(() => expect(aoLogin).toHaveBeenCalledWith('lista-expandida'))
    await waitFor(() => expect(within(lista).getByText('Entre para ver este dado')).toBeInTheDocument())
    expect(within(lista).getAllByTestId('abertas-linha')).toHaveLength(100)
    expect(lista.textContent).not.toContain('login_required')
    expect(pedidosAb.some((u) => u.searchParams.get('offset') === '100')).toBe(true)
    sair()
  })

  it('quebras por UF (alfabética, cada UF leva ao bloco da página) e por classe, na ordem publicada', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    const ufs = await screen.findByTestId('abertas-por-uf')
    expect(within(ufs).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['MG', 'PR', 'RJ', 'RS', 'SP'])
    expect(within(ufs).getByRole('link', { name: 'SP' })).toHaveAttribute('href', '/uf/SP?aba=qualidade#bloco-licitacoes-abertas-uf')
    const classes = screen.getByTestId('abertas-por-classe')
    expect(within(classes).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(RESUMO_ABERTAS.resumo.por_classe.map((c) => RESUMO_ABERTAS.classificacao.classes[c.classe]))
    expect(within(classes).getByRole('rowheader', { name: 'Internet dedicada' })).toBeInTheDocument()
  })

  it('"Como ler" recolhido: cobertura, limites publicados, medida do classificador e o aviso de que há telecom fora da lista e não telecom dentro', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    await screen.findByTestId('abertas-kpis')
    const el = screen.getByTestId('como-ler-compras-abertas')
    expect((el.closest('details') as HTMLDetailsElement).open).toBe(false)
    const c = el.textContent ?? ''
    for (const v of ['8 de 31 fatias tinham leitura', '23 sem leitura', 'O horizonte da consulta de propostas em aberto é de 90 dias', 'Fatia sem leitura não quer dizer fatia sem licitação',
      'Das 20 contratações com propostas em aberto lidas, 17 foram lidas como telecomunicações, 2 como fora de telecomunicações e 1 ficaram sem objeto lido'.replace('1 ficaram', '1 ficaram'),
      'há licitações de telecomunicações que não estão na lista e licitações que não são de telecomunicações dentro dela',
      'Quanto as regras acertam', 'acurácia de 85%', 'precisão de 98%', 'Amostra: 149 objetos', 'Limites publicados com os dados', 'A API de consulta do PNCP não filtra por texto',
      'Valor estimado ausente quer dizer não informado pela fonte', 'Este é o estado atual']) expect(c, v).toContain(v)
    expect(c).not.toContain('`')
    expect(c).not.toMatch(/[—–]/)
  })

  it('texto visível sem juízo, sem travessão e sem o nome da instância', async () => {
    relogio(AGORA)
    servirAbertas()
    montar()
    await screen.findAllByTestId('abertas-linha')
    const tudo = screen.getByTestId('compras-abertas').textContent ?? ''
    expect(tudo).not.toMatch(/oportunidade|recomendad|vale a pena|imperdível|ainda dá tempo/i)
    expect(tudo).not.toMatch(/[–]|\s—\s/)
    const frases = frasesAbertas(RESUMO_ABERTAS).map((f) => f.texto).join(' ')
    expect(frases).not.toMatch(/[—–]/)
  })
})
