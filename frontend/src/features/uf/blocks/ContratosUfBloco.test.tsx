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
import { fixtures, server } from '../../../test/server'
import { useAppStore } from '../../../store/app'
import { AccessError, onLoginRequired } from '../../../services/api'
import type { ContratosUf, ContratosUfFornecedor, ContratosUfGrupo } from '../../../types/api'
import type { UfCtx } from '../contexto'
import { ContratosUfBloco } from './ContratosUfBloco'
import { frasesContratosUf } from '../sinteseContratosUf'

const BASE = fixtures.contratosUf as unknown as ContratosUf
const PNCP_UF = fixtures.contratosPncpUf as unknown as ContratosUf
const forn = (i: number, o: Partial<ContratosUfFornecedor> = {}): ContratosUfFornecedor => ({
  raiz: String(90000000 + i), cnpj: `${90000000 + i}000100`, empresa: `Provedor ${String(i).padStart(3, '0')} Telecom Ltda`, grupo_id: null, vinculo_provavel: false,
  asns: [64500 + i], ptts: [], acessos_uf: null, contratacoes_telecom: 2, contratacoes_conectividade: 1, orgaos: 1, esferas: ['municipal'], classes: ['internet_dedicada'], marcadores: [], ultimo_resultado: '2026-08-03', ...o,
})
const grupo = (i: number, o: Partial<ContratosUfGrupo> = {}): ContratosUfGrupo => ({
  grupo_id: `grp_${i}`, empresas: 2, asns: [64501, 64502], asns_total: 2, ptts: ['sp'], contratacoes_telecom: 5, contratacoes_conectividade: 3, orgaos: 4, vinculo_provavel: false,
  fortes: { empresas: 2, contratacoes_telecom: 5, contratacoes_conectividade: 3, orgaos: 4 }, ...o,
})
const uf = (o: Partial<ContratosUf> = {}): ContratosUf => ({ ...BASE, ...o })
const ctx = (contratos: ContratosUf | null, extra: Partial<UfCtx> = {}) => ({ uf: 'RJ', contratos, ...extra } as unknown as UfCtx)

beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-09-20' }) })

const montar = (c: UfCtx) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter><ContratosUfBloco dados={c} snapshot="2026-09-20" /></MemoryRouter>
  </QueryClientProvider>,
)
const antes = (a: HTMLElement, b: HTMLElement) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

describe('linha do PNCP no fim do bloco', () => {
  it('traz as contagens do PNCP para a UF e o link para a aba com origem PNCP, depois de tudo no bloco', async () => {
    let pedido: URL | null = null
    server.use(http.get('*/api/v1/contratos/pncp/ufs/RJ', ({ request }) => { pedido = new URL(request.url); return HttpResponse.json(PNCP_UF) }))
    montar(ctx(uf()))
    const linha = await screen.findByTestId('contratos-uf-pncp')
    const r = PNCP_UF.resumo
    expect(linha.textContent).toContain(`${r.contratacoes_telecom} contratações homologadas de telecomunicações`)
    expect(linha.textContent).toContain(`${r.contratacoes_conectividade} de conectividade`)
    expect(linha.textContent).toContain(`${r.fornecedores_conectividade} empresas fornecedoras de conectividade`)
    expect(linha.textContent).toContain('não some com os números do Compras.gov.br')
    expect(within(linha).getByRole('link', { name: 'ver no PNCP, todas as plataformas' })).toHaveAttribute('href', '/compras-publicas?aba=fornecedores&origem=pncp')
    expect(pedido!.searchParams.get('opcional')).toBe('true')
    expect(pedido!.searchParams.get('esquema')).toBeTruthy()
    expect(pedido!.searchParams.get('date')).toBe('2026-09-20')
    antes(screen.getByTestId('contratos-uf-fornecedores'), linha)
    expect(linha.textContent).not.toMatch(/[—–]/)
  })

  it('sem leitura do PNCP (204) a linha não aparece e o resto do bloco fica igual', async () => {
    montar(ctx(uf()))
    await screen.findByTestId('contratos-uf-kpis')
    await waitFor(() => expect(screen.queryByTestId('contratos-uf-pncp')).toBeNull())
    expect(screen.getByTestId('contratos-uf-fornecedores')).toBeInTheDocument()
  })
})

describe('contratações de telecomunicações de uma UF (Compras.gov.br)', () => {
  it('cartões primeiro, resumo em texto depois, "Como ler" recolhido; grupos com a contagem só de vínculos fortes ao lado', () => {
    montar(ctx(uf()))
    const kpis = screen.getByTestId('contratos-uf-kpis')
    const t = kpis.textContent ?? ''
    for (const v of ['Contratações de conectividade lidas', 'Órgãos atendidos', 'Empresas fornecedoras', 'Grupos econômicos', 'só com vínculos fortes: 1', '1 em telecomunicações']) expect(t, v).toContain(v)
    const resumo = screen.getByTestId('resumo-em-texto')
    const fontes = screen.getByTestId('fontes-e-datas')
    antes(kpis, resumo)
    antes(resumo, fontes)
    expect((fontes as HTMLDetailsElement).open).toBe(false)
    expect(screen.getByTestId('frase-conectividade').textContent).toBe('Nas leituras do Compras.gov.br, órgãos de Rio de Janeiro aparecem em 1 contratação de conectividade (Internet dedicada ou banda larga), feitas com 1 empresa fornecedora. Somando todas as classes de telecomunicações, são 1 contratação.')
    expect(screen.getByTestId('frase-grupos').textContent).toContain('contando só vínculos de grau forte, 1.')
  })

  it('o "Como ler" traz o alcance, a UF do comprador, "ausência não é zero" e a medida das regras com os números publicados', () => {
    montar(ctx(uf()))
    const c = screen.getByTestId('como-ler-contratos-uf').textContent ?? ''
    for (const v of ['Lei 14.133', 'sistema Compras.gov.br', 'órgãos federais', 'PNCP por outra plataforma', 'Só o CNPJ de matriz', 'universo de telecom consultado', '7 de 43 empresas',
      'A UF é a do órgão comprador', 'local onde o serviço é prestado', 'Órgãos federais sediados na UF pesam muito',
      'Não indicam participação de mercado nem valor pago', 'ausência não é zero', 'não é contrato assinado nem pagamento',
      'precisão de 100% e revocação de 97%', 'precisão de 96% e revocação de 94%', 'acurácia de 88%', '149 objetos',
      'Sem medida, por falta de exemplos na amostra: Trânsito IP; Segurança de rede e mitigação de DDoS',
      'Entre contratos de fornecedores de telecomunicações, a separação entre']) expect(c, v).toContain(v)
    expect(c).not.toMatch(/[—–]/)
  })

  it('quebra por classe (rótulos da classificação) e por esfera, com o selo de inferido', () => {
    montar(ctx(uf()))
    const classes = screen.getByTestId('contratos-uf-por-classe')
    expect(within(classes).getByRole('rowheader', { name: 'Internet dedicada' })).toBeTruthy()
    expect(screen.getByTestId('contratos-uf-por-esfera')).toHaveTextContent('Municipal')
    expect(screen.getAllByTestId('classe-inferida')[0]).toHaveTextContent('Inferido')
    expect(screen.getAllByTestId('classe-inferida')[0]).toHaveTextContent('classe de serviço inferida por regra sobre o texto do objeto')
  })

  it('tabela de fornecedores: em ordem alfabética declarada, links de operadora, AS e PTT, acessos, datas, sem valor, posição nem destaque', () => {
    const f = [
      forn(1, { empresa: 'Alfa Net Ltda', cnpj: '90000001000129', asns: [64501, 64502, 64503, 64504, 64505], ptts: ['sp', 'rj'], acessos_uf: 12345, contratacoes_conectividade: 4, contratacoes_telecom: 6, orgaos: 3, ultimo_resultado: '2026-08-03', grupo_id: 'grp_1', vinculo_provavel: true }),
      forn(2, { empresa: 'Beta Fibra Ltda', cnpj: null, asns: [], ptts: [] }),
    ]
    montar(ctx(uf({ fornecedores: f, total_fornecedores: 2, grupos: [grupo(1, { empresas: 2, vinculo_provavel: true, fortes: { empresas: 1, contratacoes_telecom: 2, contratacoes_conectividade: 1, orgaos: 2 } })] })))
    const sec = screen.getByTestId('contratos-uf-fornecedores')
    expect(screen.getByTestId('contratos-uf-ordem').textContent).toContain('Em ordem alfabética pelo nome da empresa')
    expect(screen.getByTestId('contratos-uf-ordem').textContent).toContain('A tabela não traz valor por empresa')
    const nomes = within(sec).getAllByRole('rowheader').map((c) => c.textContent)
    expect(nomes).toEqual(['Alfa Net Ltdavínculo provável', 'Beta Fibra Ltda'])
    expect(within(sec).getByRole('link', { name: 'Alfa Net Ltda' })).toHaveAttribute('href', '/operadora/90000001000129')
    expect(within(sec).queryByRole('link', { name: 'Beta Fibra Ltda' })).toBeNull()
    const linha = within(sec).getAllByRole('row')[1]
    expect(within(linha).getAllByRole('link').map((l) => [l.textContent, l.getAttribute('href')])).toEqual([
      ['Alfa Net Ltda', '/operadora/90000001000129'], ['AS64501', '/asn/64501'], ['AS64502', '/asn/64502'], ['AS64503', '/asn/64503'], ['SP', '/ixp/sp'], ['RJ', '/ixp/rj']])
    expect(linha.textContent).toContain('e mais 2')
    expect(linha.textContent).toContain('12.345')
    expect(linha.textContent).toContain('03/08/2026')
    const cab = within(sec).getAllByRole('columnheader').map((c) => c.textContent)
    expect(cab).toEqual(['Empresa', 'ASNs', 'PTTs com sessão própria', 'Acessos de banda larga fixa na UF', 'Contratações de conectividade', 'Contratações de telecomunicações', 'Órgãos', 'Última contratação'])
    expect(within(sec).queryByRole('button', { name: /ordenar|▲|▼/ })).toBeNull()
    expect(sec.textContent).not.toMatch(/R\$|Valor|1º|maior/)
    expect(within(sec).queryByRole('button', { name: /Mostrar mais/ })).toBeNull()
  })

  it('grupos: tabela com a versão só de vínculos fortes ao lado, vínculo provável rotulado e link para a página do grupo', () => {
    const f = [forn(1, { empresa: 'Alfa Net Ltda', grupo_id: 'grp_1' })]
    montar(ctx(uf({ fornecedores: f, total_fornecedores: 1, grupos: [
      grupo(1, { empresas: 3, vinculo_provavel: true, contratacoes_telecom: 9, contratacoes_conectividade: 7, orgaos: 5, fortes: { empresas: 2, contratacoes_telecom: 4, contratacoes_conectividade: 3, orgaos: 2 } }),
      grupo(2, { empresas: 1 }),
    ] })))
    const sec = screen.getByTestId('contratos-uf-grupos')
    const cab = within(sec).getAllByRole('columnheader').map((c) => c.textContent ?? '')
    expect(cab.filter((c) => c.includes('só vínculos fortes'))).toHaveLength(4)
    const linhas = within(sec).getAllByRole('row')
    expect(linhas[1].textContent).toContain('Grupo de Alfa Net Ltda e mais 2 empresas')
    expect(linhas[1].textContent).toContain('vínculo provável')
    expect(Array.from(linhas[1].querySelectorAll('td')).map((c) => c.textContent)).toEqual(['3', '7', '9', '5', '2', '3', '4', '2'])
    expect(within(linhas[1]).getByRole('link')).toHaveAttribute('href', '/grupo/grp_1')
    expect(linhas[2].textContent).toContain('Grupo econômico')
    expect(within(sec).getAllByText('vínculo provável')).toHaveLength(1)
  })

  it('sem grupos, a seção de grupos não aparece', () => {
    montar(ctx(uf({ grupos: [] })))
    expect(screen.queryByTestId('contratos-uf-grupos')).toBeNull()
  })

  it('sem dado (204) o bloco não desenha nada', () => {
    const { container } = montar(ctx(null))
    expect(container).toBeEmptyDOMElement()
  })

  it('orçamento anônimo esgotado ou login pedido na primeira leitura: o bloco avisa, sem erro cru', () => {
    montar(ctx(null, { contratosErro: new AccessError('limit', 'O tempo de uso das páginas avançadas sem login acabou. Entre gratuitamente para continuar.') }))
    expect(screen.getByText(/tempo de uso|Entre/)).toBeInTheDocument()
  })

  describe('"mostrar mais"', () => {
    let pedidos: URL[] = []
    const cem = (de: number, qtd: number) => Array.from({ length: qtd }, (_, i) => forn(de + i))
    const servir = (resposta: (u: URL) => Response) => server.use(http.get('*/api/v1/contratos/ufs/RJ', ({ request }) => { const u = new URL(request.url); pedidos.push(u); return resposta(u) }))
    beforeEach(() => { pedidos = [] })

    it('pede o offset e o limite seguintes, acrescenta as linhas e some ao chegar no total', async () => {
      servir((u) => HttpResponse.json(uf({ fornecedores: cem(100, Number(u.searchParams.get('limit')) > 50 ? 50 : 0), total_fornecedores: 150, offset: Number(u.searchParams.get('offset')) })))
      montar(ctx(uf({ fornecedores: cem(0, 100), total_fornecedores: 150 })))
      const sec = screen.getByTestId('contratos-uf-fornecedores')
      expect(within(sec).getAllByRole('rowheader')).toHaveLength(100)
      expect(screen.getByTestId('contratos-uf-contagem').textContent).toContain('100 empresas mostradas de 150')
      fireEvent.click(within(sec).getByRole('button', { name: 'Mostrar mais 50 (50 restantes)' }))
      await waitFor(() => expect(within(sec).getAllByRole('rowheader')).toHaveLength(150))
      expect(pedidos[0].searchParams.get('offset')).toBe('100')
      expect(pedidos[0].searchParams.get('limit')).toBe('100')
      expect(pedidos[0].searchParams.get('date')).toBe('2026-09-20')
      expect(within(sec).queryByRole('button', { name: /Mostrar mais/ })).toBeNull()
      expect(screen.getByTestId('contratos-uf-contagem').textContent).toContain('150 empresas mostradas de 150')
    })

    it('anônimo: o 401 abre o modal de login, a tabela mantém o que tinha e não mostra erro cru', async () => {
      servir(() => HttpResponse.json({ detail: 'Esta ação exige login.', login_required: true, reason: 'lista-expandida' }, { status: 401 }))
      const aoLogin = vi.fn()
      const sair = onLoginRequired(aoLogin)
      montar(ctx(uf({ fornecedores: cem(0, 100), total_fornecedores: 250 })))
      const sec = screen.getByTestId('contratos-uf-fornecedores')
      fireEvent.click(within(sec).getByRole('button', { name: 'Mostrar mais 100 (150 restantes)' }))
      await waitFor(() => expect(aoLogin).toHaveBeenCalledWith('lista-expandida'))
      await waitFor(() => expect(within(sec).getByText('Entre para ver este dado')).toBeTruthy())
      expect(within(sec).getAllByRole('rowheader')).toHaveLength(100)
      expect(sec.textContent).not.toContain('login_required')
      sair()
    })
  })
})

describe('frases do resumo', () => {
  it('só contagens, sem juízo, e o singular e o plural seguem o número', () => {
    const d = uf({ resumo: { ...BASE.resumo, contratacoes_conectividade: 3, contratacoes_telecom: 8, orgaos_conectividade: 2, fornecedores_conectividade: 2, grupos_conectividade: 2, grupos_conectividade_fortes: 1,
      por_esfera: [{ esfera: 'federal', contratacoes_telecom: 5, contratacoes_conectividade: 2, orgaos_conectividade: 1, fornecedores_conectividade: 1 }, { esfera: 'municipal', contratacoes_telecom: 3, contratacoes_conectividade: 1, orgaos_conectividade: 1, fornecedores_conectividade: 1 }] } })
    const texto = frasesContratosUf(d).map((f) => f.texto).join(' ')
    expect(texto).toContain('3 contratações de conectividade')
    expect(texto).toContain('2 empresas fornecedoras')
    expect(texto).toContain('2 órgãos, assim distribuídos por esfera: federal, 2 contratações; municipal, 1 contratação.')
    expect(texto).not.toMatch(/[—–]|\w\(s\)|\b(melhor|pior|maior|menor|líder)\b/i)
  })
})
