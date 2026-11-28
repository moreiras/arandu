// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurapé.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useId, useRef, useState, type KeyboardEvent } from 'react'
import { Link } from '../../components/layout/LinkDatado'
import { useQuery } from '@tanstack/react-query'
import { ResponsiveContainer, Treemap } from 'recharts'
import { ComoLer } from '../../components/ui/ComoLer'
import { SeloMarca } from '../../components/ui/SeloMarca'
import { palavra } from '../../lib/sintese'
import { fetchMercadoMaiores } from '../../services/api'
import type { MercadoMaiores } from '../../types/api'
import { useResumo } from '../panorama/useResumo'
import { BumpChart } from './BumpChart'

const COR_GRUPO = '#2563eb', COR_CNPJ = '#6b7280', COR_DEMAIS = '#d1d5db'
const pct = (v: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR', { maximumFractionDigits: 1 }) + '%')

/** Célula do treemap: o rótulo só aparece onde cabe (o que não cabe está na tabela logo abaixo). */
function Celula(p: { x?: number; y?: number; width?: number; height?: number; name?: string; cor?: string; share?: number | null }) {
  const { x = 0, y = 0, width = 0, height = 0, name = '', cor = COR_CNPJ, share } = p
  return (
    <g>
      <rect x={x} y={y} width={width} height={height} fill={cor} stroke="#fff" strokeWidth={2} />
      {width > 70 && height > 34 && <text x={x + 6} y={y + 17} fontSize="12" fill={cor === COR_DEMAIS ? '#1f2937' : '#fff'}>{name.length > Math.floor(width / 7) ? name.slice(0, Math.max(3, Math.floor(width / 7) - 1)) + '…' : name}<tspan x={x + 6} dy="15" fontSize="11">{pct(share ?? null)}</tspan></text>}
    </g>
  )
}

type Visao = 'grupo' | 'cnpj'
const ABAS_POSICAO: Array<{ id: Visao; rotulo: string }> = [
  { id: 'grupo', rotulo: 'Por grupo econômico' },
  { id: 'cnpj', rotulo: 'Por empresa (CNPJ)' },
]

/**
 * Posição mês a mês das maiores operadoras em duas abas: por grupo econômico (inferido, a que abre) e por empresa (CNPJ). Teclado: setas, Home e End movem o foco e abrem a aba.
 * Sem `por_grupo` na resposta (snapshot servido por uma versão antiga), só a aba por CNPJ.
 */
function PosicaoMesAMes({ d }: { d: MercadoMaiores }) {
  const abas = d.por_grupo ? ABAS_POSICAO : ABAS_POSICAO.filter((a) => a.id === 'cnpj')
  const [aba, setAba] = useState<Visao>(abas[0].id)
  const base = useId()
  const refs = useRef<Record<string, HTMLButtonElement | null>>({})
  const aoTecla = (e: KeyboardEvent<HTMLButtonElement>, i: number) => {
    const destino = e.key === 'ArrowRight' ? (i + 1) % abas.length : e.key === 'ArrowLeft' ? (i + abas.length - 1) % abas.length : e.key === 'Home' ? 0 : e.key === 'End' ? abas.length - 1 : null
    if (destino === null) return
    e.preventDefault()
    setAba(abas[destino].id)
    refs.current[abas[destino].id]?.focus()
  }
  const titulo = d.por_grupo ? `Posição das ${d.por_grupo.operadoras.length} maiores ${palavra(d.por_grupo.operadoras.length, 'operadora', 'operadoras')} por grupo econômico, mês a mês` : null
  return (
    <section className="space-y-2" data-testid="posicao-mes-a-mes">
      <h2 className="text-sm font-semibold text-gray-700">{aba === 'grupo' && titulo ? titulo : `Posição das ${d.operadoras.length} maiores ${palavra(d.operadoras.length, 'operadora', 'operadoras')}, mês a mês`}</h2>
      {abas.length > 1 && (
        <div role="tablist" aria-label="Posição mês a mês: recorte" className="flex flex-wrap gap-1 border-b border-gray-200">
          {abas.map((a, i) => (
            <button key={a.id} id={`${base}-aba-${a.id}`} ref={(el) => { refs.current[a.id] = el }} type="button" role="tab" aria-selected={aba === a.id} aria-controls={`${base}-painel-${a.id}`}
              tabIndex={aba === a.id ? 0 : -1} onClick={() => setAba(a.id)} onKeyDown={(e) => aoTecla(e, i)}
              className={`-mb-px border-b-2 px-3 py-1.5 text-sm ${aba === a.id ? 'border-primario-600 font-medium text-primario-700' : 'border-transparent text-gray-600 hover:text-gray-900'}`}>
              {a.rotulo}
            </button>
          ))}
        </div>
      )}
      <div id={`${base}-painel-${aba}`} role="tabpanel" aria-labelledby={abas.length > 1 ? `${base}-aba-${aba}` : undefined} tabIndex={0} className="space-y-2">
        {aba === 'grupo' && d.por_grupo ? <PosicaoPorGrupo d={d} g={d.por_grupo} /> : <PosicaoPorCnpj d={d} />}
      </div>
    </section>
  )
}

function PosicaoPorGrupo({ d, g }: { d: MercadoMaiores; g: NonNullable<MercadoMaiores['por_grupo']> }) {
  return (
    <>
      <BumpChart rotulo="operadoras por grupo econômico" meses={d.meses} series={g.operadoras.map((o) => ({ id: o.id, nome: o.nome, posicao: o.posicao }))} />
      <p className="text-xs text-gray-500"><SeloMarca selo="inferido" legivel className="mr-1.5 align-middle" /> Posição por acessos declarados ao SICI (banda larga fixa), somando os CNPJs do mesmo grupo econômico, entre todos os {g.unidades.toLocaleString('pt-BR')} {palavra(g.unidades, 'grupo ou CNPJ avulso', 'grupos ou CNPJs avulsos')} que declararam em {d.mes_referencia}; os mostrados são os maiores nesse mês. Linha interrompida = sem declaração no mês.</p>
      <ComoLer>
        <p>O grupo econômico é inferido do quadro societário (Receita Federal): CNPJs com sócios em comum contam como um só. É uma inferência, e pode juntar empresas que operam separadamente.</p>
        <p>A composição de cada grupo é a do snapshot atual, aplicada a toda a série histórica: o que as empresas declararam antes de passarem ao grupo aparece somado como se já fossem um só.</p>
        <p>O nome do grupo é o da empresa do grupo com mais acessos. CNPJ que não pertence a grupo com mais de uma empresa entra com o próprio nome.</p>
      </ComoLer>
      <details className="text-xs"><summary className="cursor-pointer text-primario-700">Ver dados (posição e acessos no último mês)</summary>
        <table className="mt-2 text-xs min-w-full" data-tabela="grade"><thead className="text-gray-500"><tr><th className="px-2 py-1 text-left">Grupo ou empresa</th><th className="px-2 py-1 text-right">CNPJs com acessos</th><th className="px-2 py-1 text-right">Posição em {d.mes_referencia}</th><th className="px-2 py-1 text-right">Posição há {d.meses.length - 1} {palavra(d.meses.length - 1, 'mês', 'meses')}</th><th className="px-2 py-1 text-right">Acessos</th></tr></thead>
          <tbody>{g.operadoras.map((o) => <tr key={o.id} className="border-t border-gray-100"><td className="px-2 py-1"><Link to={o.grupo ? `/grupo/${o.id}` : `/operadora/${o.id}`} className="text-primario-700 hover:underline">{o.nome}</Link>{o.grupo && <span className="text-gray-400"> (grupo inferido)</span>}</td><td className="px-2 py-1 text-right tabular-nums">{o.cnpjs}</td><td className="px-2 py-1 text-right tabular-nums">{o.posicao[o.posicao.length - 1] ?? '—'}</td><td className="px-2 py-1 text-right tabular-nums">{o.posicao[0] ?? '—'}</td><td className="px-2 py-1 text-right tabular-nums">{(o.acessos[o.acessos.length - 1] ?? 0).toLocaleString('pt-BR')}</td></tr>)}</tbody></table></details>
    </>
  )
}

function PosicaoPorCnpj({ d }: { d: MercadoMaiores }) {
  return (
    <>
      <BumpChart meses={d.meses} series={d.operadoras.map((o) => ({ id: o.cnpj, nome: o.empresa, posicao: o.posicao }))} />
      <p className="text-xs text-gray-500">Posição por acessos declarados ao SICI (banda larga fixa), entre todos os CNPJs que declararam no mês; as operadoras mostradas são as maiores em {d.mes_referencia}. Linha interrompida = sem declaração no mês. É por CNPJ: um grupo econômico com vários CNPJs aparece dividido.</p>
      <details className="text-xs"><summary className="cursor-pointer text-primario-700">Ver dados (posição e acessos no último mês)</summary>
        <table className="mt-2 text-xs min-w-full" data-tabela="grade"><thead className="text-gray-500"><tr><th className="px-2 py-1 text-left">Operadora</th><th className="px-2 py-1 text-right">Posição em {d.mes_referencia}</th><th className="px-2 py-1 text-right">Posição há {d.meses.length - 1} meses</th><th className="px-2 py-1 text-right">Acessos</th></tr></thead>
          <tbody>{d.operadoras.map((o) => <tr key={o.cnpj} className="border-t border-gray-100"><td className="px-2 py-1"><Link to={`/operadora/${o.cnpj}`} className="text-primario-700 hover:underline">{o.empresa}</Link></td><td className="px-2 py-1 text-right tabular-nums">{o.posicao[o.posicao.length - 1] ?? '—'}</td><td className="px-2 py-1 text-right tabular-nums">{o.posicao[0] ?? '—'}</td><td className="px-2 py-1 text-right tabular-nums">{(o.acessos[o.acessos.length - 1] ?? 0).toLocaleString('pt-BR')}</td></tr>)}</tbody></table></details>
    </>
  )
}

/** Maiores do mercado fixo (Panorama de mercado): bump chart das maiores operadoras e treemap por empresa ou grupo (inferido). */
export function MaioresMercado() {
  const { date } = useResumo()
  const q = useQuery({ queryKey: ['mercado-maiores', date], queryFn: () => fetchMercadoMaiores({ date: date ?? undefined }), staleTime: 10 * 60 * 1000, retry: false })
  if (q.isLoading) return <div className="h-40 bg-gray-50 rounded animate-pulse" />
  if (!q.data) return <p className="text-sm text-gray-500">O recorte dos maiores do mercado não está disponível neste snapshot.</p>
  const d = q.data
  const dados = [...d.unidades.map((u) => ({ name: u.nome, size: u.acessos, cor: u.grupo ? COR_GRUPO : COR_CNPJ, share: u.share })), { name: `Demais (${d.demais.unidades.toLocaleString('pt-BR')})`, size: d.demais.acessos, cor: COR_DEMAIS, share: d.demais.share }]
  return (
    <div className="space-y-6" data-testid="maiores-mercado">
      <PosicaoMesAMes d={d} />
      <section className="space-y-2">
        <h2 className="text-sm font-semibold text-gray-700">Maiores empresas ou grupos econômicos, por acessos declarados</h2>
        <div className="h-72 w-full" role="img" aria-label="Treemap das maiores empresas ou grupos pelos acessos declarados" data-testid="treemap">
          <ResponsiveContainer width="100%" height="100%">
            <Treemap data={dados} dataKey="size" isAnimationActive={false} content={<Celula />} />
          </ResponsiveContainer>
        </div>
        <p className="text-xs text-gray-600"><span className="inline-block h-2.5 w-2.5 rounded-sm align-middle" style={{ background: COR_GRUPO }} /> grupo econômico (inferido do quadro societário, com mais de um CNPJ) · <span className="inline-block h-2.5 w-2.5 rounded-sm align-middle" style={{ background: COR_CNPJ }} /> CNPJ sem grupo · <span className="inline-block h-2.5 w-2.5 rounded-sm align-middle" style={{ background: COR_DEMAIS }} /> demais. Área proporcional aos acessos declarados; total de {d.total_acessos.toLocaleString('pt-BR')} acessos em {d.mes_referencia}.</p>
        <details className="text-xs"><summary className="cursor-pointer text-primario-700">Ver dados</summary>
          <table className="mt-2 text-xs min-w-full" data-tabela="grade"><thead className="text-gray-500"><tr><th className="px-2 py-1 text-left">Empresa ou grupo</th><th className="px-2 py-1 text-right">CNPJs com acessos</th><th className="px-2 py-1 text-right">Acessos</th><th className="px-2 py-1 text-right">Parcela</th></tr></thead>
            <tbody>{d.unidades.map((u) => <tr key={u.id} className="border-t border-gray-100"><td className="px-2 py-1">{u.grupo ? <Link to={`/grupo/${u.id}`} className="text-primario-700 hover:underline">{u.nome}</Link> : u.nome}{u.grupo && <span className="text-gray-400"> (grupo inferido)</span>}</td><td className="px-2 py-1 text-right tabular-nums">{u.cnpjs}</td><td className="px-2 py-1 text-right tabular-nums">{u.acessos.toLocaleString('pt-BR')}</td><td className="px-2 py-1 text-right tabular-nums">{pct(u.share)}</td></tr>)}</tbody></table></details>
      </section>
      <p className="text-xs text-gray-500">{d.aviso} Natureza: {d.natureza}. Snapshot {d.snapshot_date}.</p>
    </div>
  )
}
