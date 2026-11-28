// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
/** Consentimento do OAuth do MCP: mostra quem pede e para onde volta, manda a decisão com X-Arandu-Acao e explica os erros sem texto cru. */
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { describe, expect, it, vi } from 'vitest'
import { server } from '../test/server'
import { Autorizar } from './Autorizar'

const montar = (url: string) => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <MemoryRouter initialEntries={[url]}><Autorizar /></MemoryRouter>
  </QueryClientProvider>,
)

describe('/autorizar', () => {
  it('mostra o aplicativo e o host de retorno e envia a autorização', async () => {
    const destino = 'https://chatgpt.com/connector_platform_oauth_redirect?code=x&state=s&iss=https%3A%2F%2Fsite.example'
    const ir = vi.fn()
    vi.stubGlobal('location', { ...window.location, assign: ir })
    let decisao: unknown = null
    server.use(
      http.post('*/oauth/pedido', () => HttpResponse.json({ cliente: 'ChatGPT', host: 'chatgpt.com', recurso: 'https://site.example/mcp', registrado_em: '2026-11-20', aviso_nome: false })),
      http.post('*/oauth/consentimento', async ({ request }) => {
        expect(request.headers.get('X-Arandu-Acao')).toBe('1')
        decisao = await request.json()
        return HttpResponse.json({ redirect: destino })
      }),
    )
    montar('/autorizar?pedido=abc')
    expect(await screen.findByText('ChatGPT')).toBeInTheDocument()
    expect(screen.getByText('chatgpt.com')).toBeInTheDocument()
    expect(screen.getByText('20/11/2026')).toBeInTheDocument()
    expect(screen.getByText(/declarado pelo próprio aplicativo/)).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Autorizar' }))
    await waitFor(() => expect(ir).toHaveBeenCalledWith(destino))
    expect(decisao).toEqual({ pedido: 'abc', autorizar: true })
    vi.unstubAllGlobals()
  })

  it('nome que imita serviço conhecido com retorno variável traz o aviso', async () => {
    server.use(http.post('*/oauth/pedido', () => HttpResponse.json({ cliente: 'ChatGPT', host: 'chatgpt.com', recurso: 'x', registrado_em: '2026-11-28', aviso_nome: true })))
    montar('/autorizar?pedido=abc')
    expect(await screen.findByRole('alert')).toHaveTextContent(/conector criado por outra pessoa/)
  })

  it('erro do pedido é explicado em linguagem simples', () => {
    montar('/autorizar?erro=redirect')
    expect(screen.getByRole('alert')).toHaveTextContent(/endereço de retorno/)
  })

  it('pedido expirado orienta a voltar ao aplicativo', async () => {
    server.use(http.post('*/oauth/pedido', () => new HttpResponse(null, { status: 404 })))
    montar('/autorizar?pedido=velho')
    expect(await screen.findByRole('alert')).toHaveTextContent(/Volte ao aplicativo/)
  })

  it('sem login, convida a entrar e volta ao mesmo pedido', async () => {
    server.use(http.post('*/oauth/pedido', () => new HttpResponse(null, { status: 401 })))
    montar('/autorizar?pedido=abc')
    const link = await screen.findByRole('link', { name: 'Entrar' })
    expect(link.getAttribute('href')).toContain(encodeURIComponent('/autorizar?pedido=abc'))
  })
})
