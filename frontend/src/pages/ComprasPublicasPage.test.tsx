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
import { fixtures, server } from '../test/server'
import { useAppStore } from '../store/app'
import { onLoginRequired } from '../services/api'
import type { ContratosPrecos, ContratosPrecosObservacoes, ContratosServicos, PrecosObservacao } from '../types/api'
import { frasesFornecedores, frasesPrecos } from '../features/compras/sinteseCompras'
import { ComprasPublicasPage } from './ComprasPublicasPage'

vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })

const SERVICOS = fixtures.contratosServicos as unknown as ContratosServicos
const PRECOS = fixtures.contratosPrecos as unknown as ContratosPrecos
const OBS = fixtures.contratosPrecosObservacoes as unknown as ContratosPrecosObservacoes
const PROIBIDAS = /\b(caro|cara|baratos?|baratas?|preço de mercado|preço médio|preço justo|sobrepreço|melhor|melhores|pior|piores)\b/i

beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-09-20' }) })

const montar = (rota = '/compras-publicas') => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[rota]}><ComprasPublicasPage /></MemoryRouter>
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
  it('título, duas abas, "Quem fornece" por padrão e "Preços" por ?aba=', async () => {
    servir()
    montar()
    expect(screen.getByRole('heading', { level: 1, name: 'Compras públicas de telecomunicações' })).toBeInTheDocument()
    expect(screen.getAllByRole('tab').map((t) => t.textContent)).toEqual(['Quem fornece', 'Preços'])
    expect(screen.getByRole('tab', { name: 'Quem fornece' })).toHaveAttribute('aria-selected', 'true')
    expect(await screen.findByTestId('compras-fornecedores')).toBeInTheDocument()
    expect(screen.queryByText(/Em aberto/i)).toBeNull()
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
    montar()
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
    montar()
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
    montar()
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
    montar()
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
