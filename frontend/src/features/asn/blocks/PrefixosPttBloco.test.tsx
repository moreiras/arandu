// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { server } from '../../../test/server'
import { PrefixosPttBloco } from './PrefixosPttBloco'
import { frasePrefixosPtt } from '../sintese'
import type { FamiliaPrefixosPtt, LinhaPrefixosPtt, PrefixosPttAsn } from '../../../types/api'

const fam = (o: Partial<FamiliaPrefixosPtt>): FamiliaPrefixosPtt => ({
  status: 'ok', universo: 0, direto: 0, direto_e_terceiros: 0, so_terceiros: 0, coberto_por_agregado: 0, rejeitado: 0, ausente: 0, sem_dado: 0, fora_universo: 0, vizinhos_terceiros: [], ...o,
})
const sp: LinhaPrefixosPtt = {
  ixp: 'sp', nome: 'São Paulo', prefixos_total: 4,
  familias: { v6: fam({ universo: 2, direto: 1, so_terceiros: 1, vizinhos_terceiros: [{ asn: 64901, prefixos: 1 }] }), v4: fam({ universo: 2, direto_e_terceiros: 1, coberto_por_agregado: 1 }) },
  rejeicoes: { rotas: { v6: 0, v4: 3 }, motivos: [{ codigo: '26162:300:0', rotulo: 'RPKI inválido', rotas: 3 }], motivos_status: 'ok' },
  communities: { status: 'ok', perfil: 'seletivo', perfil_inferido: true, acoes: { nao_exportar_para: { fracao_max: 0.2, alvos_total: 1, alvos: [] } } },
}
const ce: LinhaPrefixosPtt = {
  ixp: 'ce', nome: 'Fortaleza', prefixos_total: 4,
  familias: { v6: fam({ status: 'sem_dado', universo: 2, sem_dado: 2 }), v4: fam({ universo: 2, direto: 1, ausente: 1 }) },
  rejeicoes: null, communities: { status: 'sem_dado' },
}
const pp: PrefixosPttAsn = { snapshot_date: '2026-11-22', asn: 64900, limites: 'x', resumo: { ptts: 2, ptts_avaliados: 2, ptts_todos_diretos: 0, ptts_com_so_terceiros: 1 }, ptts: [sp, ce] }
const montar = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
  <PrefixosPttBloco {...({ dados: { prefixosPtt: pp, doc: { asn: 64900 }, date: null } } as any)} /></MemoryRouter></QueryClientProvider>)

describe('bloco Prefixos nos PTTs', () => {
  it('uma linha por PTT, IPv6 antes de IPv4, com "x de N", rejeições e perfil inferido', () => {
    montar()
    const linha = screen.getByText('São Paulo').closest('tr')!
    const t = linha.textContent!
    expect(t.indexOf('IPv6')).toBeLessThan(t.indexOf('IPv4'))
    expect(t).toContain('1 de 2')
    expect(t).toContain('mais 1 coberto por agregado')
    expect(t).toContain('RPKI inválido (3)')
    expect(t).toContain('Perfil seletivo (inferido)')
  })

  it('família sem leitura diz "sem dado", nunca ausente nem zero', () => {
    montar()
    const linha = screen.getByText('Fortaleza').closest('tr')!
    expect(within(linha).getAllByText('sem dado').length).toBeGreaterThanOrEqual(4)
    expect(linha.textContent).toMatch(/IPv4:\s*1\b/)
  })

  it('expandir a linha busca e mostra o estado de cada prefixo', async () => {
    server.use(http.get('*/api/v1/asns/64900/prefixos-ptt', ({ request }) => {
      expect(new URL(request.url).searchParams.get('ptt')).toBe('sp')
      return HttpResponse.json({ ...sp, snapshot_date: '2026-11-22', asn: 64900, limit: 100, offset: 0, prefixos: [
        { p: '2001:db8:a::/48', f: 'v6', e: 'direto' },
        { p: '2001:db8:b::/48', f: 'v6', e: 'so_terceiros', via: [64901] },
        { p: '198.51.100.0/24', f: 'v4', e: 'direto_e_terceiros', via: [64901] },
        { p: '198.51.103.0/24', f: 'v4', e: 'coberto_por_agregado', agregado: '198.51.102.0/23', agregado_origem: 64902 },
      ] })
    }))
    montar()
    const botao = within(screen.getByText('São Paulo').closest('tr')!).getByRole('button', { name: 'Expandir linha' })
    fireEvent.click(botao)
    const lista = await screen.findByTestId('prefixos-ptt-lista-sp')
    expect(lista.textContent).toContain('Só via terceiros: AS64901')
    expect(lista.textContent).toContain('Coberto por agregado 198.51.102.0/23 (origem AS64902)')
    expect(botao.getAttribute('aria-expanded')).toBe('true')
  })

  it('frase do resumo segue a regra fixa', () => {
    expect(frasePrefixosPtt(pp)).toBe('Anuncia todos os seus prefixos direto ao route server em 0 dos 2 PTTs avaliados; em 1, parte deles só aparece levada por terceiros.')
    expect(frasePrefixosPtt({ ...pp, resumo: { ptts: 1, ptts_avaliados: 0, ptts_todos_diretos: 0, ptts_com_so_terceiros: 0 } })).toBeNull()
  })
})
