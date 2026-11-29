// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useMemo } from 'react'
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { ComoLer } from '../../components/ui/ComoLer'
import { VerDados } from '../../components/ui/VerDados'
import { LinhaProveniencia } from '../../components/ui/Kpi'
import { COMO_LER_TRAFEGO, FONTE_TRAFEGO, formatarBps } from '../../lib/trafego'
import { palavra } from '../../lib/sintese'
import type { IXPIndexEntry } from '../../types/api'

// três tons de um só matiz: a cor só distingue a medida, sem juízo
const TONS = { maximo: 'hsl(210, 45%, 30%)', p95: 'hsl(210, 45%, 50%)', media: 'hsl(210, 45%, 72%)' }
const ROTULOS = { maximo: 'Máximo', p95: 'Percentil 95 (est.)', media: 'Média' }

/** Aba "Tráfego" da página /ixps: máximo, percentil 95 estimado e média da última semana por PTT, em escala logarítmica (de Mbps a Tbps). */
export function TrafegoPttsGrafico({ ixps }: { ixps: IXPIndexEntry[] }) {
  const dados = useMemo(() => ixps.filter((i) => i.trafego).map((i) => ({
    ptt: i.code.toUpperCase(), nome: `${i.name}/${i.uf}`,
    maximo: i.trafego!.maximo_bps, p95: i.trafego!.p95_bps, media: i.trafego!.media_bps,
  })).sort((a, b) => b.maximo - a.maximo), [ixps])
  const sem = ixps.length - dados.length
  const lidoEm = ixps.map((i) => i.trafego?.lido_em?.slice(0, 10) ?? '').filter(Boolean).sort().pop()
  if (!dados.length) return <p className="text-sm text-gray-600" data-testid="trafego-vazio">O tráfego dos PTTs não foi lido para este snapshot.</p>
  return (
    <div className="space-y-2" data-testid="trafego-ptts">
      <p className="text-xs text-gray-600">Última semana antes da coleta, em escala logarítmica: cada marca do eixo vale dez vezes a anterior.</p>
      <div role="img" aria-label={`Gráfico de barras do tráfego de ${dados.length} ${palavra(dados.length, 'PTT', 'PTTs')} do IX.br na última semana: máximo, percentil 95 estimado e média. Os números estão na tabela abaixo do gráfico.`}>
        <ResponsiveContainer width="100%" height={340}>
          <BarChart data={dados} margin={{ top: 5, right: 16, left: 8, bottom: 40 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis dataKey="ptt" tick={{ fontSize: 10 }} angle={-45} textAnchor="end" interval={0} />
            <YAxis scale="log" domain={['auto', 'auto']} allowDataOverflow tick={{ fontSize: 10 }} tickFormatter={(v: number) => formatarBps(v)} width={72} />
            <Tooltip formatter={(v: number, n: string) => [formatarBps(v), n]} labelFormatter={(_, p) => (p?.[0]?.payload as { nome?: string } | undefined)?.nome ?? ''} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            {(['maximo', 'p95', 'media'] as const).map((k) => <Bar key={k} dataKey={k} name={ROTULOS[k]} fill={TONS[k]} radius={[2, 2, 0, 0]} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <VerDados dados={dados.map((d) => ({ PTT: d.nome, Máximo: formatarBps(d.maximo), 'Percentil 95 (est.)': formatarBps(d.p95), Média: formatarBps(d.media) }))}
        titulo={`Números por PTT, em tabela (${dados.length})`} />
      <div className="text-xs text-gray-600">
        <LinhaProveniencia selo="estimado" fonte={`${FONTE_TRAFEGO}: máximo e média da legenda; percentil 95 estimado pela altura das colunas`} dataRef={lidoEm} />
        {sem > 0 && <p>{sem} {palavra(sem, 'PTT ficou', 'PTTs ficaram')} sem leitura do gráfico nesta data e não {palavra(sem, 'aparece', 'aparecem')} no gráfico.</p>}
      </div>
      <ComoLer titulo="Como ler este gráfico">
        {COMO_LER_TRAFEGO.map((p, i) => <p key={i}>{p}</p>)}
      </ComoLer>
    </div>
  )
}
