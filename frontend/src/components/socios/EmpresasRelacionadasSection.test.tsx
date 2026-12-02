// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurapé.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const base = { asns: [], has_scm: false, has_smp: false, has_stfc: false, has_seac: false }

// a API devolve uma linha por (CNPJ, tipo de ligação): a mesma empresa vem em `mesmo_grupo` e duas vezes em `relacionadas_parcial`
vi.mock('../../services/api', async (orig) => ({
  ...(await orig<typeof import('../../services/api')>()),
  fetchEmpresasRelacionadas: vi.fn(async () => ({
    snapshot_date: '2026-12-01', cnpj: '39510823000100', grupo_id: 'grp_12839749',
    mesmo_grupo: [{ ...base, cnpj: '22939150000106', empresa: 'CLICK IP', tipo_relacao: 'quadro_identico', grau: 'forte' }],
    relacionadas_parcial: [
      { ...base, cnpj: '39303628000100', empresa: 'N C PARTICIPACOES LTDA', tipo_relacao: 'controle_parcial_recebido', grau: 'forte' },
      { ...base, cnpj: '22939150000106', empresa: 'CLICK IP', tipo_relacao: 'gestao', grau: 'forte' },
      { ...base, cnpj: '39303628000100', empresa: 'N C PARTICIPACOES LTDA', tipo_relacao: 'gestao', grau: 'forte' },
    ],
  })),
}))

import { EmpresasRelacionadasSection } from './EmpresasRelacionadasSection'

function montar(compact: boolean) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <EmpresasRelacionadasSection cnpj="39510823000100" compact={compact} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('EmpresasRelacionadasSection', () => {
  it('no modo compacto, cada empresa aparece uma vez só', async () => {
    montar(true)
    expect(await screen.findAllByText('CLICK IP')).toHaveLength(1)
    expect(screen.getAllByText('N C PARTICIPACOES LTDA')).toHaveLength(1)
  })

  it('na lista completa, a empresa fica numa linha com todas as ligações', async () => {
    montar(false)
    expect(await screen.findAllByText('CLICK IP')).toHaveLength(1)
    expect(screen.getAllByText('N C PARTICIPACOES LTDA')).toHaveLength(1)
    expect(screen.getAllByText('Mesma administração')).toHaveLength(2)
    expect(screen.getByText('Mesmo quadro societário')).toBeTruthy()
  })
})
