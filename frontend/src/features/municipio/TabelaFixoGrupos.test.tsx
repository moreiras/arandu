// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { TabelaFixoGrupos } from './TabelaFixoGrupos'
import { MercadoFixoBloco } from './blocks/MercadoFixoBloco'
import { agregarMunicipios } from './agregado'
import type { FixoGruposMunicipio, LinhaFixoGrupo, PerfilMunicipio } from '../../types/api'

const empresa = (cnpj: string, nome: string, acessos: number, share: number) => ({ cnpj, empresa: nome, acessos, share, asns: [] })
const grupo = (id: string, nome: string, empresas: ReturnType<typeof empresa>[]): LinhaFixoGrupo => ({
  id, tipo: 'grupo', nome, cnpj: null, acessos: empresas.reduce((t, e) => t + e.acessos, 0), share: empresas.reduce((t, e) => t + e.share, 0), n_empresas: empresas.length, asns: [], empresas,
})
const avulsa = (cnpj: string, nome: string, acessos: number, share = 1): LinhaFixoGrupo => ({ id: cnpj, tipo: 'empresa', nome, cnpj, acessos, share, n_empresas: 1, asns: [], empresas: [] })
const montar = (linhas: LinhaFixoGrupo[]) => render(<MemoryRouter><TabelaFixoGrupos titulo="Quem oferece" linhas={linhas} /></MemoryRouter>)

describe('TabelaFixoGrupos', () => {
  const linhas = [
    grupo('grp_x', 'Rede Alfa', [empresa('11111111000111', 'Rede Alfa Ltda', 600, 50), empresa('22222222000122', 'Alfa Sul Ltda', 200, 16.67)]),
    avulsa('33333333000133', 'Provedor Beta', 400, 33.33),
    avulsa('44444444000144', 'Empresário individual (AS65000, CNPJ **.***.678/0001-**)', 5),
  ]

  it('liga o grupo a /grupo/{id} e a empresa sem grupo a /operadora/{cnpj}; empresário individual fica sem link nem CNPJ', () => {
    montar(linhas)
    expect(screen.getByRole('link', { name: 'Rede Alfa' })).toHaveAttribute('href', '/grupo/grp_x')
    expect(screen.getByRole('link', { name: 'Provedor Beta' })).toHaveAttribute('href', '/operadora/33333333000133')
    expect(screen.queryByRole('link', { name: /Empresário individual/ })).toBeNull()
    expect(screen.getByText(/Grupo inferido · 2 empresas/)).toBeInTheDocument()
    expect(screen.getByText('800')).toBeInTheDocument()
  })

  it('só o grupo expande, por botão com aria-expanded, e mostra as empresas com os acessos de cada uma', () => {
    montar(linhas)
    const botoes = screen.getAllByRole('button', { name: 'Expandir linha' })
    expect(botoes).toHaveLength(1)
    expect(botoes[0]).toHaveAttribute('aria-expanded', 'false')
    fireEvent.click(botoes[0])
    expect(screen.getByRole('button', { name: 'Recolher linha' })).toHaveAttribute('aria-expanded', 'true')
    const lista = screen.getByTestId('empresas-do-grupo')
    expect(within(lista).getAllByRole('listitem')).toHaveLength(2)
    expect(lista).toHaveTextContent('Alfa Sul Ltda')
    expect(lista).toHaveTextContent('200 acessos')
  })

  it('pagina no cliente em 20 linhas por página', () => {
    const muitas = Array.from({ length: 45 }, (_, i) => avulsa(String(10000000000000 + i), `Provedor ${String(i).padStart(2, '0')}`, 1000 - i))
    montar(muitas)
    expect(screen.getAllByRole('link')).toHaveLength(20)
    expect(screen.getByText(/Página 1 de 3 · 45 linhas/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Próxima' }))
    expect(screen.getByText(/Página 2 de 3/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Provedor 20' })).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Próxima' }))
    expect(screen.getAllByRole('link')).toHaveLength(5)
  })
})

describe('MercadoFixoBloco por grupo', () => {
  it('mostra o HHI por grupo vindo da API ao lado do HHI por CNPJ', () => {
    const fg = { acessos: 1000, n_unidades: 2, n_grupos: 1, n_cnpjs: 3, hhi_grupo: 5100, faixa_grupo: 'concentrado', linhas: [avulsa('3', 'Beta', 1000)], natureza: '', limites: '' } as FixoGruposMunicipio
    render(<MemoryRouter><MercadoFixoBloco dados={{ ibge: '1', proximos: [], carregandoPtts: false, fixoGrupos: fg, fixo: { nome: 'Alfa', hhi: 3000, acessos: 1000, operadores: [] } as never }} {...({} as any)} /></MemoryRouter>)
    expect(screen.getByTestId('hhi-grupo')).toHaveTextContent('HHI 5.100')
    expect(screen.getByTestId('tabela-fixo-grupos')).toBeInTheDocument()
  })
})

describe('agregarMunicipios: fixo por grupo no raio', () => {
  const fg = (linhas: LinhaFixoGrupo[]): FixoGruposMunicipio => ({ acessos: 0, n_unidades: 0, n_grupos: 0, n_cnpjs: 0, hhi_grupo: null, faixa_grupo: null, linhas, natureza: '', limites: '' })
  const p = (ibge: string, g: FixoGruposMunicipio): PerfilMunicipio => ({ snapshot_date: '2026-11-02', ibge, nome: ibge, uf: 'ES', fixo_grupos: g })

  it('soma a linha do mesmo grupo e a empresa do mesmo CNPJ, e refaz participação e HHI no conjunto', () => {
    const a = p('1', fg([grupo('grp_x', 'Rede Alfa', [empresa('1', 'A', 600, 60)]), avulsa('3', 'Beta', 400, 40)]))
    const b = p('2', fg([grupo('grp_x', 'Rede Alfa', [empresa('1', 'A', 100, 50), empresa('2', 'A2', 100, 50)]), avulsa('4', 'Gama', 1, 0)]))
    const r = agregarMunicipios([a, b])!.fixoGrupos!
    const g = r.linhas.find((l) => l.id === 'grp_x')!
    expect(g.acessos).toBe(800)
    expect(g.n_empresas).toBe(2)
    expect(g.empresas.map((e) => [e.cnpj, e.acessos])).toEqual([['1', 700], ['2', 100]])
    expect(r.acessos).toBe(1201)
    expect(r.n_grupos).toBe(1)
    expect(r.n_cnpjs).toBe(4)
    expect(r.hhi_grupo).toBe(Math.round(((800 / 1201) * 100) ** 2 + ((400 / 1201) * 100) ** 2 + ((1 / 1201) * 100) ** 2))
  })
})
