// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { MemoryRouter } from 'react-router-dom'
import { render, screen } from '@testing-library/react'
import { MembrosRouteServer, linhasMembrosLg } from './ExternalIXPMembrosLg'
import { ExternalIXPRouteServer, RedesBrPorFonte, contagemRedes, redesBrPorFonte, sessoesPorFamilia, type DecixRouteServer } from './ExternalIXPRouteServer'

const base: DecixRouteServer = {
  coletado_em: '2026-11-10T12:00:00Z', rotas_coletadas_em: '2026-11-10T12:30:00Z', fonte: 'https://lg.de-cix.net (Alice-LG)', versao_alice: '6.2.0', aviso: 'Sessão BGP no route server; a origem é um piso.',
  cidade: 'São Paulo', criterio: { asn_direct: 'sessão up no route server', asn_origin: 'último ASN do AS_PATH das rotas lidas' },
  resumo: { rs: 4, rs_consultados: 4, sessoes: 5, sessoes_up: 4, sessoes_down: 1, membros: 4, membros_up: 3, asn_direct_count: 3, br_asn_direct_count: 2, asn_origin_count: 7, br_asn_origin_count: 5 },
  asn_direct: [64496, 64497, 64499],
  rotas: { parcial: true, vizinhos_lidos: 2, vizinhos_completos: 1, herdados: 0, rotas_total_dos_lidos: 603, rotas_lidas: 503, cobertura: { elegiveis: 3, lidos_na_rodada: 2, herdados: 0, sem_leitura: 1, idade_max_dias: 0 } },
  peeringdb: { cadastrados: 3, cadastrados_sem_sessao_up_total: 1, sessao_up_sem_cadastro_total: 1 },
  comparacao_cidade: {
    cidade: 'São Paulo', ixbr: { ptt: 'sp', asn_direct: 5, br_asn_origin: 2 }, decix: { ptt: 'decix-sp', asn_direct: 3, br_asn_direct: 2, asn_origin_piso: 7 },
    interseccao_direct: { ambos: 2, so_decix: 1, so_ixbr: 3, pct_do_decix_no_ixbr: 66.7 }, no_decix_sem_ixbr: { total: 1, asns: [64499], truncado: false },
    externos: { 'equinix-sp': { membros_peeringdb: 3, ambos_decix_sessao: 2, ambos_ixbr: 2 } },
  },
}

describe('cartões do route server do DE-CIX', () => {
  it('mostra sessões, diretos e origem como piso, com a cobertura e os critérios', () => {
    render(<MemoryRouter><ExternalIXPRouteServer rs={base} /></MemoryRouter>)
    expect(screen.getByText('4 de 5')).toBeTruthy()
    expect(screen.getByText('ASNs com sessão ativa')).toBeTruthy()
    expect(screen.getByText(/2 brasileiros; 4 ASNs têm sessão configurada/)).toBeTruthy()
    expect(screen.getByText('ASNs de origem (piso)')).toBeTruthy()
    expect(screen.getByText(/leitura parcial: é um mínimo/)).toBeTruthy()
    expect(document.body.textContent).not.toMatch(/rodízio|herdados|nesta coleta/)
    expect(screen.getByText(/Coletado em 2026-11-10/)).toBeTruthy()
    expect(screen.getByText(/sessão up no route server\./)).toBeTruthy()
  })

  it('compara com o IX.br da cidade sem dizer que é tráfego, e lista os ASNs só do DE-CIX com link', () => {
    render(<MemoryRouter><ExternalIXPRouteServer rs={base} /></MemoryRouter>)
    const tabela = screen.getByTestId('comparacao-cidade')
    expect(tabela.textContent).toContain('IX.br SP')
    expect(tabela.textContent).toContain('equinix-sp')
    expect(tabela.textContent).toContain('66,7% dos ASNs do DE-CIX também estão no IX.br')
    expect(tabela.textContent).toContain('não de tráfego')
    expect(screen.getByText('AS64499').getAttribute('href')).toBe('/asn/64499')
  })

  it('sem PTT do IX.br na cidade não inventa comparação e mostra o aviso de bloqueio', () => {
    const rs = { ...base, bloqueio: { motivo: 'HTTP 429' }, comparacao_cidade: { ...base.comparacao_cidade, ixbr: null, interseccao_direct: undefined, no_decix_sem_ixbr: undefined } }
    render(<MemoryRouter><ExternalIXPRouteServer rs={rs} /></MemoryRouter>)
    expect(screen.getByText(/sinal de bloqueio do servidor \(HTTP 429\)/)).toBeTruthy()
    expect(screen.queryByText(/IX\.br SP/)).toBeNull()
    expect(screen.queryByText(/ASNs estão nos dois/)).toBeNull()
  })
})

describe('sessões não são ASNs: unidade e família em cada cartão', () => {
  const rs: DecixRouteServer = { ...base, rs: [
    { numero: 'rs1', afi: 'v6', sessoes: 66, sessoes_up: 53 }, { numero: 'rs1', afi: 'v4', sessoes: 66, sessoes_up: 53 },
    { numero: 'rs2', afi: 'v6', sessoes: 66, sessoes_up: 53 }, { numero: 'rs2', afi: 'v4', sessoes: 66, sessoes_up: 53 },
  ] }
  it('separa IPv6 e IPv4 e conta os route servers distintos', () => {
    expect(sessoesPorFamilia(rs)).toEqual({ servidores: 2, v6: { up: 106, total: 132 }, v4: { up: 106, total: 132 }, temLista: true })
    expect(sessoesPorFamilia(base).temLista).toBe(false)
  })
  it('o cartão de sessões diz a unidade e a divisão por família, e o de ASNs diz que são ASNs', () => {
    render(<MemoryRouter><ExternalIXPRouteServer rs={rs} /></MemoryRouter>)
    expect(screen.getByText(/2 route servers, em IPv6 e IPv4: 106 de 132 em IPv6 e 106 de 132 em IPv4/)).toBeTruthy()
    expect(screen.getByText('Sessões BGP ativas')).toBeTruthy()
    expect(screen.getByText(/uma conexão BGP de um ASN com um route server/)).toBeTruthy()
  })
})

describe('redes, portas e redes brasileiras por fonte (IXE-E1, IXE-E2)', () => {
  const m = (asn: number, is_br: boolean) => ({ asn, name: '', speed: 10000, is_br })
  // 16 portas de 14 redes; BR: 9 portas de 8 redes (duas redes com duas portas, uma delas brasileira)
  const portas = [...Array.from({ length: 8 }, (_, i) => m(64500 + i, true)), m(64500, true), ...Array.from({ length: 6 }, (_, i) => m(65000 + i, false)), m(65000, false)]

  it('conta redes distintas, não portas', () => {
    expect(contagemRedes(portas)).toEqual({ redes: 14, redesBr: 8, portas: 16 })
    expect(contagemRedes([])).toEqual({ redes: 0, redesBr: 0, portas: 0 })
  })

  it('reconcilia cadastro e sessão: cadastradas, com sessão, sessão sem cadastro e cadastro sem sessão', () => {
    const rs = { ...base, asn_direct: [64500, 64501, 64502, 64503, 64504, 64505, 65000, 64999], resumo: { ...base.resumo, br_asn_direct_count: 9 } }
    expect(redesBrPorFonte(portas, rs)).toEqual({ cadastradas: 8, sessao: 9, sessaoSemCadastro: 3, cadastradasSemSessao: 2 })
    render(<RedesBrPorFonte members={portas} rs={rs} />)
    expect(screen.getByTestId('redes-br-por-fonte').textContent).toContain('Com sessão up e sem cadastro no PeeringDB3')
  })
})

describe('lista de membros vinda do route server (medido), com o PeeringDB como cruzamento', () => {
  const mem = (asn: number, v6: [number, number], v4: [number, number], extra: object = {}) => ({ asn, nome: `Rede ${asn}`, up: v6[0] + v4[0], down: v6[1] + v4[1], v6: { up: v6[0], down: v6[1] }, v4: { up: v4[0], down: v4[1] }, recebidas: { v4: 10, v6: 5 }, ...extra })
  const rs: DecixRouteServer = { ...base, br_asns_direct: [64496], membros: [mem(64496, [2, 0], [2, 0]), mem(64498, [0, 2], [0, 2]), mem(64999, [2, 0], [2, 0], { br: false })] }
  const pdb = [{ asn: 64496, name: 'A', speed: 10000, is_br: true }, { asn: 64498, name: 'B', speed: 10000, is_br: true }]

  it('decide BR pelo campo do snapshot e, sem ele, pelo cadastro e pelos diretos brasileiros', () => {
    const l = linhasMembrosLg(rs, pdb)
    expect(l.map((m) => [m.asn, m.br, m.noPeeringDb])).toEqual([[64496, true, true], [64498, true, true], [64999, false, false]])
  })

  it('mostra sessões por família (IPv6 antes de IPv4) e o selo de fato, sem esconder o ASN que só tem sessão down', () => {
    render(<MemoryRouter><MembrosRouteServer rs={rs} members={pdb} nomes={{}} /></MemoryRouter>)
    const t = screen.getByTestId('membros-route-server')
    expect(t.querySelector('[data-selo="fato"]')).toBeTruthy()
    const cab = [...t.querySelectorAll('th')].map((h) => h.textContent ?? '')
    expect(cab.findIndex((c) => c.includes('IPv6'))).toBeLessThan(cab.findIndex((c) => c.includes('IPv4')))
    expect(screen.getByText('AS64498').getAttribute('href')).toBe('/asn/64498')
    expect(t.textContent).toContain('0 / 2')
    expect(t.textContent).toContain('Cadastro no PeeringDB')
  })

  it('sem membros no documento não desenha nada', () => {
    const { container } = render(<MemoryRouter><MembrosRouteServer rs={{ ...base }} members={[]} nomes={{}} /></MemoryRouter>)
    expect(container.textContent).toBe('')
  })
})
