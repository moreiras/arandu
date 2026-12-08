// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { fixtures } from '../../../test/server'
import { AccessError } from '../../../services/api'
import type { LicitacoesAbertasResumo } from '../../../types/api'
import type { UfCtx } from '../contexto'
import { LicitacoesAbertasUfBloco } from './LicitacoesAbertasUfBloco'

const BASE = fixtures.licitacoesAbertasResumo as unknown as LicitacoesAbertasResumo
const SP: LicitacoesAbertasResumo = {
  ...BASE, filtros: { uf: 'SP' },
  resumo: {
    ...BASE.resumo,
    total: { licitacoes: 4, conectividade: 2, com_valor_estimado: 2, sem_valor_estimado: 2, valor_estimado_informado: 1086000 },
    por_classe: BASE.resumo.por_classe.map((c) => (['internet_dedicada', 'outros_telecom', 'telefonia_movel', 'transporte_l2'].includes(c.classe) ? { ...c, licitacoes: 1 } : { ...c, licitacoes: 0 })),
  },
}
const montar = (d: UfCtx['licitacoes'], extra: Partial<UfCtx> = {}) => render(
  <MemoryRouter><LicitacoesAbertasUfBloco dados={{ uf: 'SP', licitacoes: d, ...extra } as unknown as UfCtx} snapshot="2026-09-20" /></MemoryRouter>,
)
const antes = (a: HTMLElement, b: HTMLElement) => expect(a.compareDocumentPosition(b) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()

describe('licitações com propostas em aberto na página da UF', () => {
  it('situação à vista, cartões pequenos, texto depois, fontes recolhidas, quebra por classe e link para a lista; sem tabela de linhas', () => {
    montar(SP)
    const situacao = screen.getByTestId('licitacoes-abertas-situacao')
    expect(situacao.textContent).toContain('Situação segundo o PNCP em 20/09/2026 às 18h30 (horário de Brasília)')
    expect(situacao.textContent).toContain('confira no sistema de origem antes de qualquer decisão')
    const kpis = screen.getByTestId('licitacoes-abertas-uf-kpis')
    const t = kpis.textContent ?? ''
    for (const v of ['Licitações de telecomunicações com propostas até data futura', '4', 'Das quais, de conectividade', '2', 'órgãos de SP, na coleta']) expect(t, v).toContain(v)
    antes(situacao, kpis)
    antes(kpis, screen.getByTestId('licitacoes-abertas-uf-texto'))
    expect((screen.getByTestId('fontes-e-datas') as HTMLDetailsElement).open).toBe(false)
    expect(screen.getByTestId('licitacoes-abertas-uf-texto').textContent).toContain('Na coleta de 20/09/2026 às 18h30, o PNCP trazia 4 licitações de telecomunicações de órgãos de SP com recebimento de propostas até data futura.')
    const classes = screen.getByTestId('licitacoes-abertas-uf-por-classe')
    expect(within(classes).getAllByRole('rowheader').map((c) => c.textContent)).toEqual(['Internet dedicada', 'Transporte de dados e redes privadas', 'Telefonia móvel', 'Outros serviços de telecomunicações'].sort((a, b) => Object.values(BASE.classificacao.classes).indexOf(a) - Object.values(BASE.classificacao.classes).indexOf(b)))
    expect(screen.getByRole('link', { name: 'Ver a lista das licitações de SP' })).toHaveAttribute('href', '/compras-publicas?aba=abertas&uf=SP')
    expect(screen.getByTestId('licitacoes-abertas-uf').querySelectorAll('tbody tr').length).toBe(4)   // só a quebra por classe
    expect(screen.queryByText(/sistema de origem$/)).toBeNull()
    const tudo = screen.getByTestId('licitacoes-abertas-uf').textContent ?? ''
    expect(tudo).not.toMatch(/[—–]|oportunidade|recomend|vale a pena/i)
  })

  it('recorte por UF chega com `fora_da_lista` nulo (a contagem é nacional): o bloco e o "como ler" abrem sem a frase do que ficou fora', () => {
    montar({ ...SP, resumo: { ...SP.resumo, fora_da_lista: null } })
    expect(screen.getByTestId('licitacoes-abertas-uf-kpis').textContent).toContain('4')
    expect(screen.getByTestId('licitacoes-abertas-uf-texto').textContent).not.toMatch(/fora da lista/i)
    expect(screen.getByTestId('como-ler-compras-abertas')).toBeInTheDocument()
    expect(screen.queryByTestId('como-ler-abertas-fora')).toBeNull()
  })

  it('UF sem licitação na coleta diz que a leitura é parcial, sem tratar como inexistência', () => {
    montar({ ...SP, resumo: { ...SP.resumo, total: { licitacoes: 0, conectividade: 0, com_valor_estimado: 0, sem_valor_estimado: 0, valor_estimado_informado: 0 }, por_classe: SP.resumo.por_classe.map((c) => ({ ...c, licitacoes: 0 })) } })
    expect(screen.getByTestId('licitacoes-abertas-uf-texto').textContent).toContain('0 licitações')
    expect(screen.getByTestId('licitacoes-abertas-uf-texto').textContent).toContain('nenhuma licitação na coleta não quer dizer nenhuma licitação publicada')
    expect(screen.queryByTestId('licitacoes-abertas-uf-por-classe')).toBeNull()
  })

  it('sem leitura (204) não aparece; erro de acesso vira aviso no bloco', () => {
    const { container, unmount } = montar(null)
    expect(container).toBeEmptyDOMElement()
    unmount()
    montar(null, { licitacoesErro: new AccessError('limit', 'O tempo de uso das páginas avançadas sem login acabou. Entre gratuitamente para continuar.') } as Partial<UfCtx>)
    expect(screen.getByText(/O tempo de uso das páginas avançadas sem login acabou/)).toBeInTheDocument()
  })
})
