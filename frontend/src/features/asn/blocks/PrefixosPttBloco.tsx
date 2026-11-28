// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import type { ColumnDef } from '@tanstack/react-table'
import { Link } from '../../../components/layout/LinkDatado'
import { TabelaDados } from '../../../components/ui/TabelaDados'
import { EstadoDados } from '../../../components/ui/EstadoDados'
import { fetchPrefixosPttLista } from '../../../services/api'
import { palavra } from '../../../lib/sintese'
import type { BlocoProps } from '../../entidade/registry'
import type { AsnCtx } from '../contexto'
import type { EstadoPrefixoPtt, FamiliaPrefixosPtt, LinhaPrefixosPtt, PrefixoPtt } from '../../../types/api'

const n = (v: number | null | undefined) => (v == null ? '—' : v.toLocaleString('pt-BR'))
const AFIS = ['v6', 'v4'] as const
const NOME_AFI = { v6: 'IPv6', v4: 'IPv4' } as const
const POR_PAGINA = 100

export const ROTULO_ESTADO: Record<EstadoPrefixoPtt, string> = {
  direto: 'Direto',
  direto_e_terceiros: 'Direto e via terceiros',
  so_terceiros: 'Só via terceiros',
  coberto_por_agregado: 'Coberto por agregado',
  rejeitado: 'Rejeitado pelo route server',
  ausente: 'Ausente',
  sem_dado: 'Sem dado',
}
const ACAO: Record<string, string> = {
  nao_exportar_para: 'não exportar para AS', exportar_somente_para: 'exportar somente para AS', nao_exportar_rir: 'não exportar por RIR', exportar_somente_rir: 'exportar somente por RIR',
  nao_exportar_ptt: 'não exportar para PTT', nao_exportar_rtt: 'não exportar por RTT', nao_exportar_perda: 'não exportar por perda',
}

const familias = (l: LinhaPrefixosPtt) => AFIS.filter((a) => l.familias[a] && (l.familias[a]!.universo > 0 || l.familias[a]!.fora_universo > 0 || l.familias[a]!.status === 'sem_dado'))
const soma = (l: LinhaPrefixosPtt, f: (x: FamiliaPrefixosPtt) => number) => AFIS.reduce((s, a) => s + (l.familias[a]?.status === 'ok' ? f(l.familias[a]!) : 0), 0)

/** Uma linha por família (IPv6 antes de IPv4); a família sem leitura diz "sem dado", nunca zero. */
function PorFamilia({ linha, valor }: { linha: LinhaPrefixosPtt; valor: (f: FamiliaPrefixosPtt) => string }) {
  const fs = familias(linha)
  if (!fs.length) return <span>—</span>
  return (
    <ul className="space-y-0.5">
      {fs.map((a) => {
        const f = linha.familias[a]!
        return <li key={a} className="whitespace-nowrap"><span className="text-xs text-gray-500">{NOME_AFI[a]}:</span> {f.status === 'sem_dado' ? <span className="italic text-gray-600">sem dado</span> : valor(f)}</li>
      })}
    </ul>
  )
}

function Rejeitados({ linha }: { linha: LinhaPrefixosPtt }) {
  const r = linha.rejeicoes
  if (!r) return <span title="sem sessão no route server">—</span>
  const fs = AFIS.filter((a) => r.rotas[a] != null)
  const principal = r.motivos?.[0]
  return (
    <div className="space-y-0.5">
      {fs.length ? fs.map((a) => <div key={a} className="whitespace-nowrap"><span className="text-xs text-gray-500">{NOME_AFI[a]}:</span> {n(r.rotas[a])}</div>)
        : r.rotas_total != null ? <div>{n(r.rotas_total)}</div> : <div className="italic text-gray-600">sem dado</div>}
      {principal && <div className="text-xs text-gray-600">{principal.rotulo ?? principal.codigo} ({n(principal.rotas)})</div>}
      {r.motivos_status === 'sem_dado' && fs.some((a) => (r.rotas[a] ?? 0) > 0) && <div className="text-xs italic text-gray-600">motivo sem dado</div>}
    </div>
  )
}

function Communities({ linha }: { linha: LinhaPrefixosPtt }) {
  const c = linha.communities
  if (!c) return <span title="sem sessão no route server">—</span>
  if (c.status === 'sem_dado') return <span className="italic text-gray-600">sem dado</span>
  const acoes = Object.entries(c.acoes ?? {})
  return (
    <div className="space-y-0.5">
      <div>Perfil {c.perfil ?? 'indeterminado'} <span className="text-xs text-gray-500">(inferido)</span></div>
      {acoes.length > 0 && <div className="text-xs text-gray-600">{acoes.map(([k, a]) => `${ACAO[k] ?? k} (${a.fracao_max == null ? '—' : `${Math.round(a.fracao_max * 100)}%`} das rotas)`).join('; ')}</div>}
    </div>
  )
}

/** Texto do estado de um prefixo, com quem leva, o agregado ou o motivo. */
export function detalhePrefixo(x: PrefixoPtt): string {
  const via = x.via?.length ? `: ${x.via.map((a) => `AS${a}`).join(', ')}` : ''
  if (x.e === 'direto_e_terceiros' || x.e === 'so_terceiros') return `${ROTULO_ESTADO[x.e]}${via}`
  if (x.e === 'coberto_por_agregado') return `${ROTULO_ESTADO[x.e]} ${x.agregado ?? ''}${x.agregado_origem != null ? ` (origem AS${x.agregado_origem})` : ''}`
  if (x.e === 'rejeitado') return `${ROTULO_ESTADO[x.e]}${x.rejeicao?.length ? ` (${x.rejeicao.join(', ')})` : ''}`
  return ROTULO_ESTADO[x.e]
}

/** Lista de prefixos de um PTT, pedida ao abrir a linha; 100 por página no servidor (da 2ª em diante a API pede login). */
function ListaPrefixos({ asn, linha, date }: { asn: number; linha: LinhaPrefixosPtt; date: string | null }) {
  const [pagina, setPagina] = useState(1)
  const q = useQuery({ queryKey: ['prefixos-ptt', asn, linha.ixp, pagina, date], queryFn: () => fetchPrefixosPttLista(asn, linha.ixp, pagina, date ?? undefined), staleTime: 10 * 60 * 1000, retry: false })
  if (q.isLoading) return <div className="h-16 rounded bg-gray-100 animate-pulse" />
  if (q.isError || !q.data) return <EstadoDados variante="bloco" erro={q.error} oQue={`a lista de prefixos do AS${asn} no PTT ${linha.nome}`} aoTentarDeNovo={() => void q.refetch()} />
  const d = q.data
  const paginas = Math.max(1, Math.ceil(d.prefixos_total / POR_PAGINA))
  return (
    <div className="space-y-2" data-testid={`prefixos-ptt-lista-${linha.ixp}`}>
      <table className="min-w-full text-xs" aria-label={`Prefixos do AS${asn} no PTT ${linha.nome}`}>
        <thead className="text-gray-600"><tr>
          <th scope="col" className="px-2 py-1 text-left">Prefixo</th>
          <th scope="col" className="px-2 py-1 text-left">Família</th>
          <th scope="col" className="px-2 py-1 text-left">Estado no route server</th>
        </tr></thead>
        <tbody className="divide-y divide-gray-100">
          {d.prefixos.map((x) => (
            <tr key={`${x.f}-${x.p}`}>
              <td className="px-2 py-1 font-mono">{x.p}</td>
              <td className="px-2 py-1">{NOME_AFI[x.f]}</td>
              <td className="px-2 py-1">{detalhePrefixo(x)}{x.fora_universo ? ' (fora dos prefixos do AS na tabela global)' : ''}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {paginas > 1 && (
        <nav className="flex flex-wrap items-center gap-2 text-xs text-gray-600" aria-label={`Paginação dos prefixos no PTT ${linha.nome}`}>
          <button type="button" className="min-h-8 rounded border border-gray-300 px-3 py-1 hover:bg-gray-50 disabled:opacity-40" disabled={pagina <= 1} onClick={() => setPagina((p) => p - 1)}>Anterior</button>
          <span aria-live="polite">Página {pagina} de {paginas} · {n(d.prefixos_total)} {palavra(d.prefixos_total, 'prefixo', 'prefixos')}</span>
          <button type="button" className="min-h-8 rounded border border-gray-300 px-3 py-1 hover:bg-gray-50 disabled:opacity-40" disabled={pagina >= paginas} onClick={() => setPagina((p) => p + 1)}>Próxima</button>
        </nav>
      )}
    </div>
  )
}

/**
 * Prefixos do AS nos PTTs do IX.br: dos prefixos que o AS origina na tabela global, como cada um aparece no route server de cada PTT (direto, também ou só
 * via terceiros, coberto por agregado, ausente, rejeitado). Contagens são medidas no route server; o perfil por communities é inferido. A família sem leitura
 * do looking glass aparece como "sem dado", nunca como ausente.
 */
export function PrefixosPttBloco({ dados }: BlocoProps<AsnCtx>) {
  const pp = dados.prefixosPtt!
  const colunas: ColumnDef<LinhaPrefixosPtt, any>[] = [
    { id: 'ptt', header: 'PTT', accessorFn: (l) => l.nome, cell: ({ row }) => <Link to={`/ixp/${row.original.ixp}`} className="text-primario-700 hover:underline">{row.original.nome}</Link> },
    { id: 'direto', header: 'Anuncia direto', accessorFn: (l) => soma(l, (f) => f.direto + f.direto_e_terceiros), meta: { alinhar: 'left', dica: 'Prefixos que o route server recebe com o próprio AS como vizinho, de quantos o AS origina na tabela global.' },
      cell: ({ row }) => <PorFamilia linha={row.original} valor={(f) => `${n(f.direto + f.direto_e_terceiros)} de ${n(f.universo)}`} /> },
    { id: 'tambem', header: 'Também via terceiros', accessorFn: (l) => soma(l, (f) => f.direto_e_terceiros), meta: { dica: 'Prefixos que chegam direto e também por outros vizinhos, com o AS como origem.' },
      cell: ({ row }) => <PorFamilia linha={row.original} valor={(f) => n(f.direto_e_terceiros)} /> },
    { id: 'so', header: 'Só via terceiros', accessorFn: (l) => soma(l, (f) => f.so_terceiros), meta: { dica: 'Prefixos do AS que o route server só recebe de outros vizinhos.' },
      cell: ({ row }) => <PorFamilia linha={row.original} valor={(f) => n(f.so_terceiros)} /> },
    { id: 'ausentes', header: 'Ausentes', accessorFn: (l) => soma(l, (f) => f.ausente), meta: { dica: 'Prefixos do AS que não aparecem no PTT nem cobertos por um agregado. Os cobertos por agregado aparecem à parte.' },
      cell: ({ row }) => <PorFamilia linha={row.original} valor={(f) => `${n(f.ausente)}${f.coberto_por_agregado ? `, mais ${n(f.coberto_por_agregado)} ${palavra(f.coberto_por_agregado, 'coberto', 'cobertos')} por agregado` : ''}`} /> },
    { id: 'rejeitados', header: 'Rejeitados pelo RS', accessorFn: (l) => AFIS.reduce((s, a) => s + (l.rejeicoes?.rotas[a] ?? 0), 0), meta: { dica: 'Rotas do AS filtradas pelo route server, por família, e o motivo mais frequente.' },
      cell: ({ row }) => <Rejeitados linha={row.original} /> },
    { id: 'communities', header: 'Restrição por communities', accessorFn: (l) => l.communities?.perfil ?? '', meta: { dica: 'Perfil inferido das communities de ação nas rotas recebidas: é a declaração do membro, o efeito é inferido.' },
      cell: ({ row }) => <Communities linha={row.original} /> },
  ]
  return (
    <div className="space-y-2 text-sm" data-testid="prefixos-ptt">
      <TabelaDados colunas={colunas} dados={pp.ptts} rotulo={`Prefixos do AS${pp.asn} nos PTTs do IX.br`} snapshot={pp.snapshot_date} tamanhos={[]}
        vazio="O AS não aparece em PTTs do IX.br neste snapshot."
        podeExpandir={(l) => l.prefixos_total > 0}
        linhaExpandida={(r) => <ListaPrefixos asn={pp.asn} linha={r.original} date={dados.date} />} />
    </div>
  )
}
