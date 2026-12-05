// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useMemo } from 'react'
import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { VerDados } from '../../components/ui/VerDados'
import { formatarKm } from '../../lib/areaInfluencia'
import { formatarRazao, pontosPerfil } from '../../lib/influencia'
import { palavra } from '../../lib/sintese'
import { formatarBps } from '../../lib/trafego'
import type { InfluenciaPttResumo } from '../../types/influencia'

// Um só tom (azul) nos dois gráficos: a cor não distingue nem julga, só desenha.
const AZUL = 'hsl(212, 55%, 38%)'

interface PontoDispersao { codigo: string; nome: string; explicado: number; medido: number; razao: number | null }

/**
 * Conferência do modelo: tráfego explicado (acessos atribuídos × constante) contra o tráfego médio medido, um ponto por PTT, nos dois
 * eixos em escala logarítmica. Na diagonal, medido e explicado coincidem. A tabela por PTT, na mesma aba, traz os números.
 */
export function DispersaoExplicadoMedido({ ptts }: { ptts: Record<string, InfluenciaPttResumo> }) {
  const dados = useMemo<PontoDispersao[]>(() => Object.entries(ptts)
    .flatMap(([codigo, p]) => {
      const t = p.trafego
      return t?.medio_bps && t.explicado_bps ? [{ codigo, nome: `${p.nome}/${p.uf}`, explicado: t.explicado_bps, medido: t.medio_bps, razao: t.medido_sobre_explicado }] : []
    }), [ptts])
  if (dados.length < 2) return <p className="text-sm text-gray-600" data-testid="dispersao-vazia">Poucos PTTs têm tráfego lido e carga atribuída para desenhar a conferência.</p>
  const valores = dados.flatMap((d) => [d.explicado, d.medido])
  const min = Math.min(...valores) / 1.5, max = Math.max(...valores) * 1.5
  return (
    <div className="space-y-1" data-testid="dispersao-influencia">
      <div role="img" aria-label={`Gráfico de dispersão com ${dados.length} ${palavra(dados.length, 'PTT', 'PTTs')}: no eixo horizontal, o tráfego explicado pelo modelo; no vertical, o tráfego médio medido, os dois em escala logarítmica. A diagonal marca medido igual ao explicado. Os números estão na tabela por PTT.`}>
        <ResponsiveContainer width="100%" height={320}>
          <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis type="number" dataKey="explicado" name="Explicado" scale="log" domain={[min, max]} allowDataOverflow tick={{ fontSize: 10 }} tickFormatter={(v: number) => formatarBps(v)}
              label={{ value: 'Tráfego explicado pelo modelo', position: 'insideBottom', offset: -14, fontSize: 11 }} />
            <YAxis type="number" dataKey="medido" name="Medido" scale="log" domain={[min, max]} allowDataOverflow tick={{ fontSize: 10 }} tickFormatter={(v: number) => formatarBps(v)} width={76}
              label={{ value: 'Tráfego médio medido', angle: -90, position: 'insideLeft', fontSize: 11 }} />
            <ZAxis range={[36, 36]} />
            <ReferenceLine segment={[{ x: min, y: min }, { x: max, y: max }]} stroke="#6b7280" strokeDasharray="4 3" ifOverflow="hidden" />
            <Tooltip cursor={{ strokeDasharray: '3 3' }} content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload as PontoDispersao
              return (
                <div className="rounded border border-gray-200 bg-white px-2 py-1 text-xs shadow">
                  <div className="font-semibold text-gray-800">{p.nome}</div>
                  <div>Medido: {formatarBps(p.medido)}</div>
                  <div>Explicado: {formatarBps(p.explicado)}</div>
                  <div>Medido ÷ explicado: {formatarRazao(p.razao)}</div>
                </div>
              )
            }} />
            <Scatter data={dados} fill={AZUL} isAnimationActive={false} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-gray-600">Cada ponto é um PTT. Acima da diagonal, o tráfego medido é maior que o explicado; abaixo, menor. Cada marca dos eixos vale dez vezes a anterior.</p>
    </div>
  )
}

/** Curva de alcance de um PTT: a parcela acumulada dos acessos atribuídos até cada distância, com a tabela dos mesmos pontos. */
export function CurvaAlcance({ perfil, p50, p80 }: { perfil: Array<[number, number]> | null | undefined; p50: number | null; p80: number | null }) {
  const dados = useMemo(() => pontosPerfil(perfil), [perfil])
  if (dados.length < 2) return null
  return (
    <figure className="space-y-1" data-testid="curva-alcance">
      <figcaption className="text-sm font-medium text-gray-800">Curva de alcance: parcela acumulada dos acessos atribuídos até cada distância</figcaption>
      <div role="img" aria-label={`Gráfico de linha: parcela acumulada dos acessos atribuídos ao PTT, de 0 a 100%, pela distância ao PTT em quilômetros. ${p50 != null ? `Metade dos acessos está a até ${formatarKm(p50)}` : ''}${p80 != null ? ` e 80% a até ${formatarKm(p80)}` : ''}. Os pontos estão na tabela abaixo do gráfico.`}>
        <ResponsiveContainer width="100%" height={240}>
          {/* margem de cima folgada: os rótulos P50 e P80 ficam acima da área do gráfico e, sem ela, subiam sobre o título */}
          <LineChart data={dados} margin={{ top: 24, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis type="number" dataKey="km" domain={[0, 'dataMax']} tick={{ fontSize: 10 }} tickFormatter={(v: number) => `${v.toLocaleString('pt-BR')} km`}
              label={{ value: 'Distância ao PTT, em linha reta', position: 'insideBottom', offset: -14, fontSize: 11 }} />
            <YAxis type="number" domain={[0, 100]} tick={{ fontSize: 10 }} tickFormatter={(v: number) => `${v}%`} width={44} />
            {p50 != null && <ReferenceLine x={p50} stroke="#6b7280" strokeDasharray="4 3" label={{ value: 'P50', position: 'top', fontSize: 10 }} />}
            {p80 != null && <ReferenceLine x={p80} stroke="#6b7280" strokeDasharray="4 3" label={{ value: 'P80', position: 'top', fontSize: 10 }} />}
            <Tooltip formatter={(v: number) => [`${v.toLocaleString('pt-BR')}%`, 'Acessos até esta distância']} labelFormatter={(v: number) => `Até ${v.toLocaleString('pt-BR')} km`} />
            <Line type="monotone" dataKey="pct" stroke={AZUL} strokeWidth={2} dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <VerDados dados={dados.map((d) => ({ 'Até (km)': d.km, 'Acessos atribuídos até a distância (%)': d.pct }))} titulo="Pontos da curva, em tabela" />
    </figure>
  )
}
