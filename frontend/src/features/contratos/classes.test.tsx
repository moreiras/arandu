// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { beforeEach, describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { http, HttpResponse } from 'msw'
import { fixtures, server } from '../../test/server'
import { useAppStore } from '../../store/app'
import type { ContratosClassificacao, ContratosMunicipio, ContratosOperadora } from '../../types/api'
import { ContratosMunicipioBloco, ContratosOperadoraBloco } from './blocos'
import { QuebraPorClasse } from './classes'
import { GrupoContratosBloco } from '../grupo'

const CLASSIF = (fixtures.contratosUf as unknown as { classificacao: ContratosClassificacao }).classificacao
const tot = (contratacoes: number, valor: number) => ({ itens: contratacoes, contratacoes, valor })
const QUEBRA = {
  por_classe: [{ classe: 'internet_dedicada', ...tot(2, 10000) }, { classe: 'telefonia_fixa', ...tot(1, 3000) }, { classe: 'fora_telecom', ...tot(1, 500) }],
  telecom: tot(3, 13000), conectividade: tot(2, 10000), fora_telecom: tot(1, 500), nao_classificada: tot(0, 0),
}
const CAB = {
  snapshot_date: '2026-11-10', coletado_em: null, natureza: 'inferido', licenca: 'dados abertos', aviso: 'Cada linha é um resultado de item.', limites: 'Só a Lei 14.133.',
  cobertura: { raizes_no_universo: 10, raizes_faixa_a: 5, raizes_com_leitura: 4, raizes_sem_leitura: 6, raizes_com_resultado: 3, raizes_incompletas: 0, leitura_mais_antiga: '2026-11-08', leitura_mais_recente: '2026-11-10', janela_inicio: '2021-04-01',
    itens: 5, contratacoes: 4, contratacoes_com_detalhe: 4, contratacoes_com_municipio: 4, municipios_com_contratacao: 2 },
  fonte: { nome: 'Compras.gov.br', url: 'https://dadosabertos.compras.gov.br', licenca: 'dados abertos', consultado_em: '2026-11-10' },
}
const op = (o: Partial<ContratosOperadora> = {}): ContratosOperadora => ({
  ...CAB, raiz: '11222333', nome: 'FIBRA UM LTDA', cnpj_consultado: '11222333000181', faixa: 'A', lida_em: '2026-11-08', idade_dias: 2, desde: '2021-04-01', incompleto: false,
  resultado: 'com_resultado', itens: 4, contratacoes: 4, itens_cancelados: 0, orgaos: 2, valor_homologado: 13500, primeiro_resultado: '2025-11-20', ultimo_resultado: '2026-08-03', contratacoes_detalhadas: 4,
  por_ano: [], por_uf: [], por_esfera: [],
  recentes: [
    { contratacao: 'c1', data: '2026-08-03', orgao: 'ORGAO X', orgao_detalhado: true, esfera: 'federal', uf: 'DF', municipio: 'Brasília', ibge: '5300108', modalidade: null, objeto: 'Link de Internet com BGP e proteção anti-DDoS', itens: 1, valor: 5000,
      classe: 'internet_dedicada', marcadores: ['bgp_as', 'anti_ddos'] },
    { contratacao: 'c2', data: '2026-07-03', orgao: 'ORGAO Y', orgao_detalhado: true, esfera: 'federal', uf: 'DF', municipio: 'Brasília', ibge: '5300108', modalidade: null, objeto: 'Telefonia', itens: 1, valor: 3000, classe: 'telefonia_fixa', marcadores: [] },
  ],
  ...QUEBRA, classificacao: CLASSIF, ...o,
})

beforeEach(() => { useAppStore.setState({ activeDate: null, latestSnapshot: '2026-11-10' }) })

describe('quebra por classe de serviço', () => {
  it('telecom, conectividade e fora de telecom lado a lado, com contratações e valor homologado, e a lista por classe com os rótulos da classificação', () => {
    render(<QuebraPorClasse soma={QUEBRA} classificacao={CLASSIF} />)
    const t = screen.getByTestId('contratos-quebra-telecom')
    const l = (campo: string) => within(screen.getByTestId(`quebra-${campo}`)).getAllByRole('cell').map((c) => c.textContent)
    expect(l('telecom')).toEqual(['3', 'R$ 13.000'])
    expect(l('conectividade')).toEqual(['2', 'R$ 10.000'])
    expect(l('fora_telecom')).toEqual(['1', 'R$ 500'])
    expect(screen.getByTestId('quebra-fora_telecom').textContent).toContain('Fora de telecomunicações')
    expect(screen.getByTestId('quebra-nao_classificada').textContent).toContain('Sem objeto lido')
    expect(t.textContent).toContain('já está contada em telecomunicações')
    const porClasse = screen.getByTestId('contratos-por-classe')
    expect(within(porClasse).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['Internet dedicada', 'Telefonia fixa', 'Fora de telecomunicações'])
    expect(screen.getByTestId('classe-inferida')).toHaveTextContent('Inferido')
    expect(screen.getByTestId('classe-inferida')).toHaveTextContent('inferida por regra')
  })

  it('com a soma só de vínculos fortes, cada linha ganha as duas colunas ao lado', () => {
    render(<QuebraPorClasse soma={QUEBRA} fortes={{ ...QUEBRA, telecom: tot(2, 9000), conectividade: tot(1, 8000), por_classe: [{ classe: 'internet_dedicada', ...tot(1, 8000) }] }} classificacao={CLASSIF} />)
    expect(within(screen.getByTestId('contratos-quebra-telecom')).getAllByRole('columnheader').map((c) => c.textContent)).toEqual(
      ['Recorte', 'Contratações', 'Valor homologado', 'Contratações, só vínculos fortes', 'Valor, só vínculos fortes'])
    expect(within(screen.getByTestId('quebra-telecom')).getAllByRole('cell').map((c) => c.textContent)).toEqual(['3', 'R$ 13.000', '2', 'R$ 9.000'])
    expect(within(screen.getByTestId('contratos-por-classe')).getAllByRole('row')[1].textContent).toContain('R$ 8.000')
  })

  it('sem os campos (snapshot antigo) não desenha nada', () => {
    const { container } = render(<QuebraPorClasse soma={{ por_classe: null, telecom: null, conectividade: null }} classificacao={null} />)
    expect(container).toBeEmptyDOMElement()
  })

  it('sem a classificação a lista por classe não aparece (o id da regra não é texto para o leitor), mas os totais sim', () => {
    render(<QuebraPorClasse soma={QUEBRA} classificacao={null} />)
    expect(screen.getByTestId('quebra-telecom')).toBeTruthy()
    expect(screen.queryByTestId('contratos-por-classe')).toBeNull()
  })
})

describe('quebra por classe nos blocos da operadora e do município', () => {
  it('operadora: a quebra aparece e as contratações recentes trazem a classe (rótulo) e os marcadores, ditos como inferidos por regra', () => {
    render(<ContratosOperadoraBloco dados={{ contratos: op() } as never} snapshot={null} />)
    expect(screen.getByTestId('contratos-quebra-classe')).toBeTruthy()
    const recentes = screen.getAllByTestId('recente-classe').map((e) => e.textContent)
    expect(recentes[0]).toBe('Classe de serviço (inferida por regra): Internet dedicada. Marcas no objeto: Com BGP ou sistema autônomo; Com proteção contra DDoS.')
    expect(recentes[1]).toBe('Classe de serviço (inferida por regra): Telefonia fixa.')
  })

  it('operadora de snapshot antigo (sem os campos): o bloco fica como era, sem quebra nem classe', () => {
    const antigo = op({ por_classe: undefined, telecom: undefined, conectividade: undefined, fora_telecom: undefined, nao_classificada: undefined, classificacao: undefined,
      recentes: [{ contratacao: 'c1', data: '2026-08-03', orgao: 'ORGAO X', orgao_detalhado: true, esfera: 'federal', uf: 'DF', municipio: 'Brasília', ibge: '5300108', modalidade: null, objeto: 'Rede', itens: 1, valor: 5000 }] })
    render(<ContratosOperadoraBloco dados={{ contratos: antigo } as never} snapshot={null} />)
    expect(screen.getByTestId('contratos-resumo')).toBeTruthy()
    expect(screen.queryByTestId('contratos-quebra-classe')).toBeNull()
    expect(screen.queryByTestId('recente-classe')).toBeNull()
  })

  const mun = (o: Partial<ContratosMunicipio> = {}): ContratosMunicipio => ({
    ...CAB, ibge: '9900001', criterio_municipio: 'município do órgão comprador', municipio: 'Arandurápolis', uf: 'SP', itens: 3, contratacoes: 3, valor: 13000,
    fornecedores: [{ raiz: '11222333', cnpj: '11222333000181', nome: 'FIBRA UM LTDA', itens: 3, contratacoes: 3, valor: 13000, contratacoes_telecom: 3, contratacoes_conectividade: 2 }],
    ...QUEBRA, classificacao: CLASSIF, ...o,
  })
  it('município: a quebra aparece e cada fornecedor traz as contratações em telecomunicações e em conectividade', () => {
    render(<MemoryRouter><ContratosMunicipioBloco dados={{ contratos: mun() } as never} snapshot={null} /></MemoryRouter>)
    expect(screen.getByTestId('contratos-quebra-classe')).toBeTruthy()
    const t = screen.getByTestId('contratos-fornecedores')
    expect(within(t).getAllByRole('columnheader').map((c) => c.textContent)).toContain('Em conectividade')
    expect(within(t).getAllByRole('row')[1].textContent).toContain('FIBRA UM LTDA3')
  })
  it('município de snapshot antigo: sem quebra e sem as colunas novas', () => {
    const antigo = mun({ por_classe: undefined, telecom: undefined, conectividade: undefined, fora_telecom: undefined, nao_classificada: undefined, classificacao: undefined,
      fornecedores: [{ raiz: '11222333', cnpj: '11222333000181', nome: 'FIBRA UM LTDA', itens: 3, contratacoes: 3, valor: 13000 }] })
    render(<MemoryRouter><ContratosMunicipioBloco dados={{ contratos: antigo } as never} snapshot={null} /></MemoryRouter>)
    expect(screen.queryByTestId('contratos-quebra-classe')).toBeNull()
    expect(within(screen.getByTestId('contratos-fornecedores')).getAllByRole('columnheader').map((c) => c.textContent)).not.toContain('Em conectividade')
  })
})

describe('quebra por classe no bloco do grupo', () => {
  const g = fixtures.grupoContratos as unknown as { contratos: Record<string, unknown> }
  const montar = (contratos: object) => render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><GrupoContratosBloco dados={{ grupo: { snapshot_date: '2026-09-20', empresas: 2, contratos } } as never} snapshot="2026-09-20" /></MemoryRouter>
    </QueryClientProvider>,
  )
  it('com a soma do grupo e a só de vínculos fortes lado a lado; os rótulos vêm da classificação publicada', async () => {
    server.use(http.get('*/api/v1/contratos/resumo', () => HttpResponse.json({ ...CAB, classificacao: CLASSIF })))
    montar({ ...g.contratos, somas_fortes: { ...(g.contratos.somas_fortes as object), telecom: tot(1, 3000), conectividade: tot(0, 0), por_classe: [{ classe: 'telefonia_fixa', ...tot(1, 3000) }] } })
    const q = await screen.findByTestId('grupo-contratos-quebra')
    expect(within(q).getAllByRole('columnheader').map((c) => c.textContent)).toContain('Contratações, só vínculos fortes')
    expect(within(within(q).getByTestId('quebra-telecom')).getAllByRole('cell').map((c) => c.textContent)).toEqual(['3', 'R$ 13.000', '1', 'R$ 3.000'])
    expect(await within(q).findByRole('rowheader', { name: 'Telefonia fixa' })).toBeTruthy()
  })
  it('snapshot antigo (sem os campos): só os cartões de antes, sem quebra e sem pedir a classificação', () => {
    let pediu = false
    server.use(http.get('*/api/v1/contratos/resumo', () => { pediu = true; return HttpResponse.json({}) }))
    montar({ empresas_lidas: 1, empresas_com_resultado: 1, itens: 4, contratacoes: 3, valor_homologado: 250000, natureza: 'resultados de itens' })
    expect(screen.queryByTestId('grupo-contratos-quebra')).toBeNull()
    expect(screen.getByText('Itens publicados')).toBeTruthy()
    expect(pediu).toBe(false)
  })
})
