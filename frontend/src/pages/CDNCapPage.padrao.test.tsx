// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen, within } from '@testing-library/react'
import { http, HttpResponse } from 'msw'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { server } from '../test/server'
import { useAppStore } from '../store/app'
import { CDNCapPage } from './CDNCapPage'
import { kpisCdn, sinteseCdn } from '../features/cdncap/numerosCdn'
import { PALAVRAS_PROIBIDAS } from '../lib/sintese'

vi.mock('../components/graphs/CDNIXPPresenceGraph', () => ({ CDNIXPPresenceGraph: () => <div /> }))
vi.mock('../components/graphs/CDNRelationsGraph', () => ({ CDNRelationsGraph: () => <div /> }))
vi.mock('../auth/AuthContext', async (original) => ({
  ...(await original<typeof import('../auth/AuthContext')>()),
  useAuth: () => ({ user: null, anon: null, loading: false, loginPrompt: null, requireLogin: () => true, closeLoginPrompt: () => {} }),
}))

const SNAP = '2026-11-22'
const pres = (d: { v4?: [boolean, boolean]; v6?: [boolean, boolean] }) => ({
  v4: d.v4 ? { direct: d.v4[0], origin: d.v4[1] } : undefined, v6: d.v6 ? { direct: d.v6[0], origin: d.v6[1] } : undefined,
})
/** Documento mínimo de um AS da CDN, só com o que a página agrega. */
function doc(asn: number, o: { v6?: string[]; v4?: string[]; ixp?: Record<string, ReturnType<typeof pres>>; ext?: string[]; pdb?: boolean; br?: boolean } = {}) {
  return {
    asn, name: `REDE-${asn}`, is_br: o.br ?? false, has_ipv6: (o.v6?.length ?? 0) > 0,
    rir_prefixes_v4: [], rir_prefixes_v6: [], global_prefixes_v4: o.v4 ?? [], global_prefixes_v6: o.v6 ?? [],
    external_ixps: o.ext ?? [], roa_list: [], rpki_validation: {}, aspa_providers: [], aspa_customers: [],
    ixp_presence: o.ixp ?? {}, ixp_member_codes: [], upstreams: [], downstreams: [],
    pdb: o.pdb ? { info_type: 'Content', info_traffic: '1-5Tbps', policy_general: 'Open', irr_as_set: 'AS-X' } : null,
    paths: { ixp_paths: {}, path_node_meta: {} },
  }
}

/** Três CDNs de formas diferentes: um AS só sem PTT; vários ASes com sessão, terceiros e IXPs fora; e uma com cadastro no PeeringDB. */
const CASOS = [
  { slug: 'cdn-um', row: { name: 'CDN Um', asns: [64500], ixbr: [], external: [] }, docs: [doc(64500, { v4: ['192.0.2.0/24'] })],
    kpis: { 'ASes no grupo': '1', 'Prefixos IPv6 na tabela global': '0', 'Prefixos IPv4 na tabela global': '1', 'PTTs do IX.br: membro': '0' } },
  { slug: 'cdn-varios', row: { name: 'CDN Vários', asns: [64510, 64511, 64512], ixbr: ['sp', 'rj'], external: ['amsix'] },
    docs: [doc(64510, { v6: ['2001:db8::/32', '2001:db8:1::/48'], v4: ['198.51.100.0/24'], ixp: { sp: pres({ v6: [true, true] }), ce: pres({ v4: [false, true] }) }, ext: ['amsix', 'decix'], br: true }),
      doc(64511, { v4: ['203.0.113.0/24'], ixp: { rj: pres({ v4: [true, true] }) } }), doc(64512)],
    kpis: { 'ASes no grupo': '3', 'Prefixos IPv6 na tabela global': '2', 'Prefixos IPv4 na tabela global': '2', 'PTTs do IX.br: membro': '2', 'PTTs do IX.br: sessão no route server': '2', 'PTTs do IX.br: só por terceiros': '1' } },
  { slug: 'cdn-pdb', row: { name: 'CDN PDB', asns: [64520, 64521], ixbr: ['sp'], external: [] }, docs: [doc(64520, { pdb: true, v6: ['2001:db8:2::/48'] }), doc(64521, { pdb: true })],
    kpis: { 'ASes no grupo': '2', 'Prefixos IPv6 na tabela global': '1' } },
]

beforeEach(() => {
  useAppStore.setState({ activeDate: null, latestSnapshot: SNAP })
  const linhas = CASOS.map((c) => ({ ...c.row, ixbr_count: c.row.ixbr.length, external_count: c.row.external.length }))
  server.use(
    http.get('*/api/v1/cdns/presence', () => HttpResponse.json({ snapshot_date: SNAP, cdns: linhas, ixbr_columns: [], external_columns: [] })),
    http.get('*/api/v1/asns', ({ request }) => {
      const pedidos = (new URL(request.url).searchParams.get('asns') ?? '').split(',').map(Number)
      return HttpResponse.json({ items: CASOS.flatMap((c) => c.docs).filter((d) => pedidos.includes(d.asn)) })
    }),
  )
})

function montar(slug: string) {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[`/cdncap/${slug}`]}><Routes><Route path="/cdncap/:slug" element={<CDNCapPage />} /></Routes></MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('página da CDN no padrão das páginas de entidade', () => {
  it.each(CASOS)('$slug: cabeçalho, ficha com cartões comuns e resumo depois, blocos em Section, sem cor solta', async (c) => {
    const { container } = montar(c.slug)
    expect(await screen.findByRole('heading', { level: 1, name: c.row.name })).toBeInTheDocument()
    const ficha = await screen.findByTestId('ficha-cdn')
    await within(ficha).findByText(`A lista curada do projeto atribui ${c.row.asns.length} ${c.row.asns.length === 1 ? 'AS' : 'ASes'} a ${c.row.name}.`, { exact: false })
    const kpis = within(ficha).getAllByTestId('kpi')
    expect(kpis).toHaveLength(6)
    for (const [rotulo, valor] of Object.entries(c.kpis)) {
      const k = kpis.find((x) => x.getAttribute('data-kpi-rotulo') === rotulo)!
      expect(k.querySelector('[data-kpi-valor]')!.textContent, rotulo).toBe(valor)
    }
    // resumo em texto depois dos cartões
    const resumo = within(ficha).getByTestId('resumo-em-texto')
    expect(kpis[kpis.length - 1].compareDocumentPosition(resumo) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy()
    // blocos padrão, com rodapé de proveniência
    expect(container.querySelector('#bloco-roa')).not.toBeNull()
    expect(container.querySelector('#bloco-tabela-global')).not.toBeNull()
    expect(container.querySelector('#bloco-relacoes')).not.toBeNull()
    // nenhuma cor própria em linha nem verde/vermelho de juízo fora dos gráficos (que estão simulados aqui)
    const corpo = [...container.querySelectorAll('section')].map((s) => s.outerHTML).join('')
    expect(container.querySelectorAll('section [style*="color"]')).toHaveLength(0)
    expect(corpo).not.toMatch(/\b(bg|text)-(ok|perigo)-\d/)
  })

  it('PeeringDB vira TabelaDados dentro de um bloco padrão', async () => {
    const { container } = montar('cdn-pdb')
    await screen.findByTestId('ficha-cdn')
    expect(await screen.findByRole('table', { name: /PeeringDB/ })).toBeInTheDocument()
    expect(container.querySelector('#bloco-peeringdb')).not.toBeNull()
  })
})

describe('números e resumo da CDN', () => {
  it('sem os documentos dos ASes, os cartões que dependem deles ficam vazios e o resumo não afirma zero', () => {
    const x = { asns: 2, prefixosV6: null, prefixosV4: null, membro: 1, sessao: null, terceiros: null, externos: null }
    expect(kpisCdn(x).filter((k) => k.valor == null).map((k) => k.id)).toEqual(['v6', 'v4', 'sessao', 'terceiros'])
    expect(sinteseCdn('X', x, SNAP)).toEqual([])
  })

  it('plural pelo número e nenhuma palavra de juízo', () => {
    const um = sinteseCdn('A', { asns: 1, prefixosV6: 1, prefixosV4: 1, membro: 1, sessao: 1, terceiros: 0, externos: 1 }, SNAP)
    const varios = sinteseCdn('B', { asns: 3, prefixosV6: 4, prefixosV4: 5, membro: 2, sessao: 2, terceiros: 1, externos: 2 }, SNAP)
    expect(um.map((f) => f.texto).join(' ')).toContain('1 prefixo IPv6 e 1 prefixo IPv4')
    expect(um.map((f) => f.texto).join(' ')).toContain('1 IXP no PeeringDB')
    expect(varios.map((f) => f.texto).join(' ')).toContain('Em 1 outro PTT, prefixos do grupo aparecem sem sessão própria')
    for (const f of [...um, ...varios]) expect(f.texto).not.toMatch(PALAVRAS_PROIBIDAS)
  })
})
