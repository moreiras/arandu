// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useMemo } from 'react'
import type { ColumnDef } from '@tanstack/react-table'
import { Link } from '../../components/layout/LinkDatado'
import { TabelaDados } from '../../components/ui/TabelaDados'
import { SeloMarca } from '../../components/ui/SeloMarca'
import type { LinhaFixoGrupo } from '../../types/api'
import { palavra } from '../../lib/sintese'
import { fmt, fmtCnpj } from './ui'
import { ehPessoaNatural } from './quemAtende'

const LINHAS_POR_PAGINA = 20
const pct = (v: number) => `${v.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`
const ehCnpjCompleto = (c: string | null) => !!c && /^\d{14}$/.test(c.replace(/\D/g, '')) && !c.includes('*')

/** Nome com link: o grupo vai a `/grupo/{id}`; a empresa sem grupo, a `/operadora/{cnpj}`. Empresário individual fica sem link, com o rótulo que a API já mascara. */
function Nome({ cnpj, nome, grupoId }: { cnpj: string | null; nome: string; grupoId?: string }) {
  if (grupoId) return <Link to={`/grupo/${grupoId}`} className="text-primario-600 hover:underline font-medium">{nome}</Link>
  if (ehCnpjCompleto(cnpj) && !ehPessoaNatural(nome)) return <Link to={`/operadora/${cnpj}`} className="text-primario-600 hover:underline font-medium">{nome || fmtCnpj(cnpj!)}</Link>
  return <span className="font-medium text-gray-800">{nome}</span>
}

function Participacao({ valor }: { valor: number }) {
  return (
    <div className="flex items-center justify-end gap-2">
      <span className="h-2 w-16 overflow-hidden rounded-sm bg-gray-100" aria-hidden="true"><span className="block h-full bg-primario-500/70" style={{ width: `${Math.min(100, valor)}%` }} /></span>
      <span className="w-16 tabular-nums text-gray-600">{pct(valor)}</span>
    </div>
  )
}

/** Quem atende o município no fixo, por grupo econômico (inferido). Pagina no cliente (a lista chega inteira numa resposta só) e cada grupo expande para as suas empresas. */
export function TabelaFixoGrupos({ titulo, linhas }: { titulo: string; linhas: LinhaFixoGrupo[] }) {
  const colunas = useMemo<ColumnDef<LinhaFixoGrupo, any>[]>(() => [
    {
      id: 'nome', header: 'Operadora ou grupo', accessorFn: (l) => l.nome, meta: { cartao: true },
      cell: ({ row: { original: l } }) => (
        <>
          <Nome cnpj={l.cnpj} nome={l.nome} grupoId={l.tipo === 'grupo' ? l.id : undefined} />
          <div className="text-xs text-gray-500">
            {l.tipo === 'grupo'
              ? <>Grupo inferido · {fmt(l.n_empresas)} {palavra(l.n_empresas, 'empresa', 'empresas')} <SeloMarca selo="inferido" className="ml-1 align-middle" /></>
              : !ehPessoaNatural(l.nome) && <span className="font-mono">{fmtCnpj(l.cnpj ?? '')}</span>}
          </div>
        </>
      ),
    },
    {
      id: 'acessos', header: 'Acessos', accessorFn: (l) => l.acessos, meta: { alinhar: 'right' },
      cell: ({ row: { original: l } }) => fmt(l.acessos),
    },
    {
      id: 'share', header: 'Participação', accessorFn: (l) => l.share, meta: { alinhar: 'right' },
      cell: ({ row: { original: l } }) => <Participacao valor={l.share} />,
    },
  ], [])

  return (
    <div className="space-y-2" data-testid="tabela-fixo-grupos">
      <div className="text-sm font-semibold text-gray-700">{titulo}</div>
      <TabelaDados
        colunas={colunas} dados={linhas} rotulo={titulo} tamanhoPagina={LINHAS_POR_PAGINA} tamanhos={[20, 50, 100]}
        podeExpandir={(l) => l.tipo === 'grupo'}
        linhaExpandida={(r) => <Empresas linha={r.original} />}
      />
    </div>
  )
}

function Empresas({ linha }: { linha: LinhaFixoGrupo }) {
  return (
    <ul className="space-y-1" aria-label={`Empresas de ${linha.nome}`} data-testid="empresas-do-grupo">
      {linha.empresas.map((e) => (
        <li key={e.cnpj} className="flex flex-wrap items-baseline justify-between gap-x-4 text-sm">
          <span>
            <Nome cnpj={e.cnpj} nome={e.empresa || fmtCnpj(e.cnpj)} />
            {!ehPessoaNatural(e.empresa ?? '') && <span className="ml-2 font-mono text-xs text-gray-500">{fmtCnpj(e.cnpj)}</span>}
          </span>
          <span className="tabular-nums text-gray-700">{fmt(e.acessos)} acessos · {pct(e.share)}</span>
        </li>
      ))}
    </ul>
  )
}
