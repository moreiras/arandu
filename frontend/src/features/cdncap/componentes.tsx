// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
/** Tabelas de ROA e ASPA e caixa de prefixos da página de CDN/CAP. */
import { Link } from '../../components/layout/LinkDatado'
import { useState } from 'react'
import type { RoaEntry, AspaProviderEntry, AspaCustomerEntry } from '../../types/api'
import { TA_COLORS } from '../asn/ui'
import { palavra } from '../../lib/sintese'

export function fmtN(n: number | null | undefined): string {
  return n == null ? '—' : n.toLocaleString('pt-BR')
}

export { TA_COLORS }

/** Família de IP do bloco: a cor só identifica a família (tokens `v6`/`v4` do tema), nunca o valor. */
export type Familia = 'v6' | 'v4'
const FAMILIA = {
  v6: { marca: 'bg-v6-500', texto: 'text-v6-700' },
  v4: { marca: 'bg-v4-500', texto: 'text-v4-700' },
} as const

/** Estado RPKI por forma em um só tom (cor não expressa juízo): cheio = válido, vazado = inválido, claro = sem ROA. O texto vai junto. */
export const RPKI_DOT: Record<string, string> = {
  valid:     'bg-gray-700',
  invalid:   'bg-white ring-1 ring-inset ring-gray-700',
  not_found: 'bg-gray-300',
}

export const RPKI_LABEL: Record<string, string> = {
  valid:     'válido',
  invalid:   'inválido',
  not_found: 'sem ROA',
}

// ─── ROAs autorizados (agregado de todos os ASNs do grupo) ────────────────────

/** Resumo agregado dos ROAs: quantos, por trust anchor e por maxLength; a lista fica recolhida (a de uma CDN grande passa de mil linhas). */
function RoaAgregado({ roaList }: { roaList: RoaEntry[] }) {
  const porTa = new Map<string, number>()
  const folga = { exato: 0, maior: 0 }
  for (const r of roaList) {
    porTa.set(r.ta.toLowerCase(), (porTa.get(r.ta.toLowerCase()) ?? 0) + 1)
    const base = Number(r.prefix.split('/')[1])
    if (Number.isFinite(base) && r.maxLength > base) folga.maior++; else folga.exato++
  }
  return (
    <p className="text-xs text-gray-600" data-testid="roa-agregado">
      {[...porTa.entries()].sort((a, b) => b[1] - a[1]).map(([ta, n]) => `${ta.toUpperCase()}: ${fmtN(n)}`).join(' · ')}
      {' · '}maxLength igual ao prefixo: {fmtN(folga.exato)} · maxLength maior que o prefixo: {fmtN(folga.maior)}
    </p>
  )
}

export function RoaTable({ title, familia, roaList }: { title: string; familia: Familia; roaList: RoaEntry[] }) {
  const cor = FAMILIA[familia]
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-800 mb-1.5 flex items-center gap-2">
        <span aria-hidden="true" className={`inline-block w-3 h-3 rounded-sm ${cor.marca}`} />
        {title} ({fmtN(roaList.length)})
      </h3>
      {roaList.length === 0 ? (
        <div className="bg-gray-50 rounded border border-gray-200 p-4 flex items-center justify-center text-sm text-gray-400">
          Nenhum ROA encontrado
        </div>
      ) : (
        <div className="space-y-2">
          <RoaAgregado roaList={roaList} />
          <details className="text-xs">
            <summary className="cursor-pointer text-primario-600 hover:underline">Ver a lista dos {fmtN(roaList.length)} ROAs</summary>
            <div className="mt-2">
        <div className="bg-gray-50 rounded border border-gray-200 overflow-hidden max-h-56 overflow-y-auto font-mono text-xs">
          <div className="flex items-center gap-2 px-3 py-1 bg-white border-b border-gray-200 text-gray-400 font-sans font-medium sticky top-0">
            <span className="flex-1">Prefixo</span>
            <span className="w-14 text-right">maxLen</span>
            <span className="w-14">TA</span>
          </div>
          <div className="grid grid-cols-1 gap-y-0.5 p-3">
            {roaList.map((roa) => (
              <div key={`${roa.prefix}-${roa.maxLength}-${roa.ta}`} className="flex items-center gap-2">
                <span className={`${cor.texto} flex-1`}>{roa.prefix}</span>
                <span className="text-gray-500 w-14 text-right">/{roa.maxLength}</span>
                <span className={`inline-block px-1 rounded font-sans font-medium uppercase leading-4 ${TA_COLORS[roa.ta.toLowerCase()] ?? 'bg-gray-100 text-gray-600'}`}>
                  {roa.ta}
                </span>
              </div>
            ))}
          </div>
        </div>
            </div>
          </details>
        </div>
      )}
    </div>
  )
}

// ─── ASPA ─────────────────────────────────────────────────────────────────────

export function AspaProvidersTable({ aspaProviders }: { aspaProviders: AspaProviderEntry[] }) {
  const allProviders = aspaProviders.flatMap((e) =>
    e.providers.map((asn) => ({ asn, tal: e.tal }))
  )
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-800 mb-1.5 flex items-center gap-2">
        <span className="inline-block w-3 h-3 rounded-sm bg-primario-400" />
        ASPA: provedores declarados ({allProviders.length})
      </h3>
      {allProviders.length === 0 ? (
        <div className="bg-gray-50 rounded border border-gray-200 p-4 flex items-center justify-center text-sm text-gray-400">
          Nenhum objeto ASPA publicado
        </div>
      ) : (
        <div className="bg-gray-50 rounded border border-gray-200 overflow-hidden max-h-56 overflow-y-auto font-mono text-xs">
          <div className="flex items-center gap-2 px-3 py-1 bg-white border-b border-gray-200 text-gray-400 font-sans font-medium sticky top-0">
            <span className="flex-1">Provider AS</span>
            <span className="w-14">TAL</span>
          </div>
          <div className="grid grid-cols-1 gap-y-0.5 p-3">
            {allProviders.map(({ asn, tal }, i) => (
              <div key={`${asn}-${i}`} className="flex items-center gap-2">
                <Link to={`/asn/${asn}`} className="text-primario-700 hover:underline flex-1">
                  AS{asn}
                </Link>
                <span className={`inline-block px-1 rounded font-sans font-medium uppercase leading-4 ${TA_COLORS[tal.toLowerCase()] ?? 'bg-gray-100 text-gray-600'}`}>
                  {tal}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

export function AspaCustomersTable({ aspaCustomers }: { aspaCustomers: AspaCustomerEntry[] }) {
  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-800 mb-1.5 flex items-center gap-2">
        <span className="inline-block w-3 h-3 rounded-sm bg-v6-400" />
        ASPA: declarado como provedor por ({aspaCustomers.length})
      </h3>
      {aspaCustomers.length === 0 ? (
        <div className="bg-gray-50 rounded border border-gray-200 p-4 flex items-center justify-center text-sm text-gray-400">
          Nenhum AS declarou este grupo como provedor
        </div>
      ) : (
        <div className="bg-gray-50 rounded border border-gray-200 overflow-hidden max-h-56 overflow-y-auto font-mono text-xs">
          <div className="flex items-center gap-2 px-3 py-1 bg-white border-b border-gray-200 text-gray-400 font-sans font-medium sticky top-0">
            <span className="flex-1">Customer AS</span>
            <span className="w-14">TAL</span>
          </div>
          <div className="grid grid-cols-1 gap-y-0.5 p-3">
            {aspaCustomers.map(({ customer, tal }) => (
              <div key={`${customer}-${tal}`} className="flex items-center gap-2">
                <Link to={`/asn/${customer}`} className="text-v6-700 hover:underline flex-1">
                  AS{customer}
                </Link>
                <span className={`inline-block px-1 rounded font-sans font-medium uppercase leading-4 ${TA_COLORS[tal.toLowerCase()] ?? 'bg-gray-100 text-gray-600'}`}>
                  {tal}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

// ─── caixa de prefixos ──────────────────────────────────────────────────────

export function PrefixBox({
  title, familia, rirCount, prefixes, rpkiValidation,
}: {
  title: string
  familia: Familia
  rirCount: number
  prefixes: string[]
  rpkiValidation?: Record<string, string>
}) {
  const cor = FAMILIA[familia]
  const [showAll, setShowAll] = useState(false)
  const shown = showAll ? prefixes : prefixes.slice(0, 60)
  // Validação RPKI sempre exibida para todo prefixo — sem ROA cobrindo conta como "sem ROA".
  const counts = { valid: 0, invalid: 0, not_found: 0 }
  for (const p of prefixes) {
    const s = (rpkiValidation?.[p] ?? 'not_found') as keyof typeof counts
    if (s in counts) counts[s]++
  }

  return (
    <div>
      <h3 className="text-sm font-semibold text-gray-800 mb-1.5 flex items-center gap-2 flex-wrap">
        <span aria-hidden="true" className={`inline-block w-3 h-3 rounded-sm ${cor.marca}`} />
        {title} ({fmtN(prefixes.length)})
        <span className="text-xs font-normal text-gray-400">· {fmtN(rirCount)} no Registro.br</span>
        {prefixes.length > 0 && (
          <span className="flex items-center gap-2 ml-auto">
            {(['valid', 'invalid', 'not_found'] as const).filter((k) => counts[k] > 0).map((k) => (
              <span key={k} className="inline-flex items-center gap-1 text-xs font-normal text-gray-600">
                <span aria-hidden="true" className={`w-1.5 h-1.5 rounded-full ${RPKI_DOT[k]}`} />{fmtN(counts[k])} {k === 'valid' ? palavra(counts[k], 'válido', 'válidos') : k === 'invalid' ? palavra(counts[k], 'inválido', 'inválidos') : 'sem ROA'}
              </span>
            ))}
          </span>
        )}
      </h3>
      {prefixes.length === 0 ? (
        <div className="bg-gray-50 rounded border border-gray-200 p-3 text-xs text-gray-400">Nenhum prefixo</div>
      ) : (
        <div className="bg-gray-50 rounded border border-gray-200 p-3 max-h-48 overflow-y-auto font-mono text-xs">
          <div className="grid grid-cols-2 gap-x-3 gap-y-0.5">
            {shown.map((p) => {
              const rpkiStatus = rpkiValidation?.[p] ?? 'not_found'
              return (
                <div key={p} className="flex items-center gap-1.5">
                  <span className={cor.texto}>{p}</span>
                  <span
                    role="img"
                    aria-label={`RPKI: ${RPKI_LABEL[rpkiStatus] ?? 'sem ROA'}`}
                    title={RPKI_LABEL[rpkiStatus]}
                    className={`w-1.5 h-1.5 rounded-full flex-shrink-0 ${RPKI_DOT[rpkiStatus] ?? 'bg-gray-300'}`}
                  />
                </div>
              )
            })}
          </div>
        </div>
      )}
      {prefixes.length > 60 && !showAll && (
        <button onClick={() => setShowAll(true)} className="mt-1.5 text-xs text-primario-600 hover:underline">
          Ver todos os {fmtN(prefixes.length)} prefixos
        </button>
      )}
      {prefixes.length > 0 && (
        <p className="text-xs text-gray-400 mt-1">Ponto = estado RPKI (cheio = válido, vazado = inválido, claro = sem ROA cobrindo)</p>
      )}
    </div>
  )
}
