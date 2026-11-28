// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
// Lista principal de membros de um IXP externo com looking glass: os ASNs com sessão no route server (medido), com o cruzamento com o cadastro do PeeringDB (declarado).
import { useMemo, useState } from 'react'
import type { ExternalIXPDocument } from '../types/api'
import { Link } from '../components/layout/LinkDatado'
import { SeloMarca } from '../components/ui/SeloMarca'
import { ThOrdenavel } from '../components/ui/ThOrdenavel'
import { useOrdenacao } from '../lib/ordenacao'
import { palavra } from '../lib/sintese'
import type { DecixRouteServer, MembroRouteServer } from './ExternalIXPRouteServer'

const n = (v: number) => v.toLocaleString('pt-BR')
const LIMITE = 500

export interface LinhaMembroLg extends MembroRouteServer { br: boolean; noPeeringDb: boolean }

/**
 * Membros do route server com `br` e "está no PeeringDB". `br` vem do snapshot; no antigo, que não o traz, vale o cadastro do PeeringDB
 * e a lista de diretos brasileiros (sem isso, quem só tem sessão down e não está no cadastro aparece como não brasileiro: o dado não existe).
 */
export function linhasMembrosLg(rs: DecixRouteServer, members: ExternalIXPDocument['members']): LinhaMembroLg[] {
  const cadastro = new Map<number, boolean>()
  for (const m of members) cadastro.set(m.asn, (cadastro.get(m.asn) ?? false) || m.is_br)
  const diretosBr = new Set(rs.br_asns_direct ?? [])
  return (rs.membros ?? []).map((m) => ({ ...m, br: m.br ?? (diretosBr.has(m.asn) || cadastro.get(m.asn) === true), noPeeringDb: cadastro.has(m.asn) }))
}

export function MembrosRouteServer({ rs, members, nomes }: { rs: DecixRouteServer; members: ExternalIXPDocument['members']; nomes: Record<string, string> }) {
  const [brOnly, setBrOnly] = useState(false)
  const [busca, setBusca] = useState('')
  const todas = useMemo(() => linhasMembrosLg(rs, members), [rs, members])
  const filtradas = useMemo(() => todas.filter((m) => {
    if (brOnly && !m.br) return false
    const q = busca.trim()
    if (!q) return true
    return String(m.asn).includes(q.replace(/^AS/i, '')) || (nomes[String(m.asn)] || m.nome).toLowerCase().includes(q.toLowerCase())
  }), [todas, brOnly, busca, nomes])
  const { ordenados, props } = useOrdenacao(filtradas, {
    asn: { valor: (m) => m.asn, primeiro: 'asc' },
    nome: (m) => nomes[String(m.asn)] || m.nome || null,
    v6: (m) => m.v6.up,
    v4: (m) => m.v4.up,
    rv6: (m) => m.recebidas.v6,
    rv4: (m) => m.recebidas.v4,
    br: (m) => m.br,
    pdb: (m) => m.noPeeringDb,
  })
  if (todas.length === 0) return null
  return (
    <div className="space-y-2" data-testid="membros-route-server">
      <div className="flex items-center gap-2 flex-wrap">
        <h3 className="text-sm font-semibold text-gray-700">Membros com sessão no route server</h3>
        <SeloMarca selo="fato" legivel />
      </div>
      <div className="flex items-center gap-3 flex-wrap">
        <input type="text" aria-label="Buscar ASN ou nome" placeholder="Buscar ASN ou nome..." value={busca} onChange={(e) => setBusca(e.target.value)}
          className="border border-gray-200 rounded px-3 py-1.5 text-sm w-56 focus:outline-none focus:ring-1 focus:ring-primario-400" />
        <label className="flex items-center gap-1.5 text-sm text-gray-600 cursor-pointer">
          <input type="checkbox" checked={brOnly} onChange={(e) => setBrOnly(e.target.checked)} className="rounded" />
          Apenas BR
        </label>
        <span className="ml-auto text-xs text-gray-500">{n(filtradas.length)} {palavra(filtradas.length, 'ASN', 'ASNs')}</span>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-gray-500 border-b border-gray-100 bg-gray-50">
              <ThOrdenavel {...props('asn')} className="px-3 py-2 font-medium">ASN</ThOrdenavel>
              <ThOrdenavel {...props('nome')} className="px-3 py-2 font-medium">Nome</ThOrdenavel>
              <ThOrdenavel {...props('v6')} className="px-3 py-2 font-medium">Sessões IPv6 (ativas / total)</ThOrdenavel>
              <ThOrdenavel {...props('v4')} className="px-3 py-2 font-medium">Sessões IPv4 (ativas / total)</ThOrdenavel>
              <ThOrdenavel {...props('rv6')} className="px-3 py-2 font-medium">Rotas recebidas IPv6</ThOrdenavel>
              <ThOrdenavel {...props('rv4')} className="px-3 py-2 font-medium">Rotas recebidas IPv4</ThOrdenavel>
              <ThOrdenavel {...props('br')} className="px-3 py-2 font-medium">BR</ThOrdenavel>
              <ThOrdenavel {...props('pdb')} className="px-3 py-2 font-medium">Cadastro no PeeringDB</ThOrdenavel>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-50">
            {ordenados.slice(0, LIMITE).map((m) => (
              <tr key={m.asn} className="hover:bg-gray-50">
                <td className="px-3 py-2"><Link to={`/asn/${m.asn}`} className="text-primario-600 hover:underline font-mono">AS{m.asn}</Link></td>
                <td className="px-3 py-2 text-gray-700 max-w-xs truncate">{nomes[String(m.asn)] || m.nome || '—'}</td>
                <td className="px-3 py-2 tabular-nums">{n(m.v6.up)} / {n(m.v6.up + m.v6.down)}</td>
                <td className="px-3 py-2 tabular-nums">{n(m.v4.up)} / {n(m.v4.up + m.v4.down)}</td>
                <td className="px-3 py-2 tabular-nums text-gray-600">{n(m.recebidas.v6)}</td>
                <td className="px-3 py-2 tabular-nums text-gray-600">{n(m.recebidas.v4)}</td>
                <td className="px-3 py-2">{m.br ? <span className="text-gray-700 font-medium text-xs">BR</span> : <span className="text-gray-300 text-xs">—</span>}</td>
                <td className="px-3 py-2 text-xs text-gray-600">{m.noPeeringDb ? 'Sim' : 'Não'}</td>
              </tr>
            ))}
            {filtradas.length > LIMITE && (
              <tr><td colSpan={8} className="px-3 py-3 text-xs text-gray-400 text-center">Mostrando {n(LIMITE)} de {n(filtradas.length)} ASNs. Use os filtros para refinar.</td></tr>
            )}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-500">
        Sessões e rotas recebidas são as do route server na data da coleta (rotas: o maior valor entre os dois route servers). Um ASN sem sessão ativa tem sessão configurada, mas fora do ar. “Cadastro no PeeringDB” diz se o ASN declarou presença neste PTT; ficar fora do cadastro não impede a sessão.
      </p>
    </div>
  )
}
