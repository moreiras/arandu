// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { fixtures } from '../../test/server'
import type { LicitacoesAbertas, LicitacoesAbertasResumo } from '../../types/api'
import { prepararLicitacoes } from '../compras/abertas'
import type { MunicipioCtx } from '../municipio/contexto'
import { LicitacoesAbertasMunicipioBloco } from './LicitacoesAbertasMunicipioBloco'

const LISTA = fixtures.licitacoesAbertas as unknown as LicitacoesAbertas
const CLASSIF = (fixtures.licitacoesAbertasResumo as unknown as LicitacoesAbertasResumo).classificacao
const AGORA = Date.parse('2026-09-20T22:00:00Z')
const montar = (c: Partial<MunicipioCtx>) => render(<MemoryRouter><LicitacoesAbertasMunicipioBloco dados={c as MunicipioCtx} snapshot="2026-09-20" /></MemoryRouter>)

describe('licitações com propostas em aberto na página do município', () => {
  it('situação à vista e lista curta: data limite, órgão, classe, objeto e link de origem em outra aba; valor nulo não aparece como R$ 0', () => {
    const dados = { ...LISTA, total: 3, licitacoes: LISTA.licitacoes.slice(0, 3) }
    montar({ licitacoes: prepararLicitacoes(dados, true, AGORA), licitacoesClassificacao: CLASSIF })
    expect(screen.getByTestId('licitacoes-abertas-situacao').textContent).toContain('Situação segundo o PNCP em 20/09/2026 às 18h30 (horário de Brasília)')
    const linhas = screen.getAllByTestId('licitacoes-abertas-linha')
    expect(linhas).toHaveLength(3)
    expect(screen.getAllByRole('columnheader').map((c) => c.textContent)).toEqual(['Propostas até', 'Órgão', 'Classe de serviço (inferida)', 'Objeto', 'Origem'])
    expect(linhas[0].querySelector('th')!.textContent).toBe('21/09/2026 às 10h00')
    expect(linhas[0].textContent).toContain('Telefonia fixa')
    const link = within(linhas[0]).getByRole('link', { name: /ver no sistema de origem/ })
    expect(link).toHaveAttribute('target', '_blank')
    expect(link).toHaveAttribute('rel', 'noopener noreferrer')
    expect(within(linhas[2]).queryByRole('link')).toBeNull()
    expect(screen.getByTestId('licitacoes-abertas-municipio-resumo').textContent).toContain('3 licitações de telecomunicações de órgãos sediados neste município')
    expect(screen.getByTestId('licitacoes-abertas-municipio').textContent).not.toMatch(/R\$|[—–]/)
  })

  it('linha com prazo passado sai (relógio do navegador) e a quantidade é dita; se há mais na coleta que as mostradas, também', () => {
    const dados = { ...LISTA, total: 30, licitacoes: LISTA.licitacoes.slice(0, 3) }
    montar({ licitacoes: prepararLicitacoes(dados, true, Date.parse('2026-09-22T14:00:00Z')), licitacoesClassificacao: CLASSIF })
    expect(screen.getAllByTestId('licitacoes-abertas-linha')).toHaveLength(1)
    const t = screen.getByTestId('licitacoes-abertas-municipio-resumo').textContent ?? ''
    expect(t).toContain('1 licitação de telecomunicações')
    expect(t).toContain('A coleta traz 30; aqui estão as 3 de prazo mais próximo.')
    expect(t).toContain('2 ficaram fora porque o prazo já passou, pelo relógio deste navegador.')
  })

  it('cópia de snapshot antigo mostra tudo como estava e avisa que é histórico', () => {
    const dados = { ...LISTA, estado: undefined, snapshot_date: '2026-09-10', total: 3, licitacoes: LISTA.licitacoes.slice(0, 3) } as LicitacoesAbertas
    montar({ licitacoes: prepararLicitacoes(dados, false, Date.parse('2026-12-06T12:00:00Z')), licitacoesClassificacao: CLASSIF })
    expect(screen.getAllByTestId('licitacoes-abertas-linha')).toHaveLength(3)
    expect(screen.getByTestId('licitacoes-abertas-historico').textContent).toContain('cópia do snapshot de 2026-09-10, uma lista histórica')
  })

  it('sem a classificação publicada o id da classe aparece legível, nunca cru', () => {
    montar({ licitacoes: prepararLicitacoes({ ...LISTA, total: 1, licitacoes: [LISTA.licitacoes[2]] }, true, AGORA), licitacoesClassificacao: null })
    expect(screen.getByTestId('licitacoes-abertas-linha').textContent).toContain('Internet nao especificada')
  })

  it('sem leitura ou sem licitação não renderiza', () => {
    const { container } = montar({ licitacoes: null })
    expect(container).toBeEmptyDOMElement()
  })
})
