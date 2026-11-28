// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { DESCRICAO_SELO, ROTULO_SELO, type Selo } from '../components/entidade/proveniencia'
import { Sobre, SECOES_SOBRE } from './Sobre'

describe('Sobre: definição pública dos selos', () => {
  it('traz exatamente os selos de proveniencia.ts, com rótulo e descrição idênticos às constantes', () => {
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Sobre /></MemoryRouter></QueryClientProvider>)
    const secao = screen.getByTestId('sobre-selos')
    const chaves = Object.keys(ROTULO_SELO) as Selo[]
    expect(Object.keys(DESCRICAO_SELO).sort()).toEqual([...chaves].sort())
    expect(secao.querySelectorAll('[data-selo-def]')).toHaveLength(chaves.length)
    for (const k of chaves) {
      const def = secao.querySelector(`[data-selo-def="${k}"]`) as HTMLElement
      expect(def.textContent).toBe(DESCRICAO_SELO[k])
      expect(within(secao).getByText(`${ROTULO_SELO[k]}:`)).toBeInTheDocument()
    }
  })
})

describe('Sobre: sem contagem escrita à mão', () => {
  it('não traz número aproximado fixo de CNPJs ou PTTs (o número vem do snapshot ou sai do texto)', () => {
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Sobre /></MemoryRouter></QueryClientProvider>)
    expect(document.body.textContent).not.toMatch(/~\s?\d[\d.]*\s*(CNPJs|PTTs|IXPs)/)
  })

  it('sem SITE_MANTENEDOR no .env, não mostra frase de mantenedor', () => {
    render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Sobre /></MemoryRouter></QueryClientProvider>)
    expect(screen.queryByTestId('sobre-mantenedor')).toBeNull()
    expect(document.body.textContent).not.toContain('gratuito')
  })
})

describe('Sobre: índice e aviso', () => {
  const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter><Sobre /></MemoryRouter></QueryClientProvider>)

  it('o índice "Nesta página" tem um link por seção e cada link aponta para um id existente, com o título da seção', () => {
    montar()
    const indice = screen.getByRole('navigation', { name: 'Nesta página' })
    const links = within(indice).getAllByRole('link')
    expect(links).toHaveLength(SECOES_SOBRE.length)
    for (const a of links) {
      const id = a.getAttribute('href')!.replace(/^#/, '')
      const alvo = document.getElementById(id)
      expect(alvo, id).not.toBeNull()
      expect(alvo!.querySelector('h2')?.textContent, id).toBe(a.textContent)
    }
    expect(new Set(SECOES_SOBRE.map((s) => s.id)).size).toBe(SECOES_SOBRE.length)
  })

  it('traz só o aviso de uso de IA generativa, sem "versão preliminar"', () => {
    montar()
    expect(document.body.textContent).not.toMatch(/Versão preliminar|ainda está em desenvolvimento/)
    expect(screen.getByTestId('sobre-aviso-ia')).toHaveTextContent('IA generativa (Claude, da Anthropic)')
  })
})
