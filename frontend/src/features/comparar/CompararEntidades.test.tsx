// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurapé.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

vi.mock('../../services/api', async (orig) => ({
  ...(await orig<typeof import('../../services/api')>()),
  // consulta que não termina: o quadro fica carregando
  fetchMunicipioPerfil: vi.fn(() => new Promise(() => {})),
}))

import { CompararEntidades } from './CompararEntidades'

describe('CompararEntidades enquanto carrega', () => {
  it('não avisa "sem dado" para entidade que ainda não respondeu', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/comparar?tipo=municipio&ids=3550308,3304557']}>
          <CompararEntidades tipo="municipio" />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(screen.queryByText(/Sem dado neste snapshot/)).toBeNull()
  })
})
