// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { memo, useMemo } from 'react'
import { CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, ZAxis } from 'recharts'
import { palavra } from '../../lib/sintese'
import type { PrecosObservacao } from '../../types/api'
import { dataBr, n, reais2 } from './formato'

// Um só tom: a cor não distingue nem julga, só desenha.
const AZUL = 'hsl(212, 55%, 38%)'

interface Ponto { preco: number; capacidade: number; data: string; uf: string }

/**
 * Dispersão do preço (R$ por Mbps por mês) contra a capacidade (Mbps), os dois eixos em escala logarítmica, um ponto por observação carregada. É memoizada: o gráfico só
 * redesenha quando as observações mudam, nunca por causa do hover (o tooltip é do próprio gráfico). A alternativa em texto é a tabela de observações logo abaixo.
 */
export const DispersaoPrecos = memo(function DispersaoPrecos({ observacoes, total }: { observacoes: PrecosObservacao[]; total: number }) {
  const pontos = useMemo<Ponto[]>(() => observacoes.flatMap((o) => (o.capacidade_mbps && o.capacidade_mbps > 0 && o.preco_mbps_mes > 0
    ? [{ preco: o.preco_mbps_mes, capacidade: o.capacidade_mbps, data: o.data_compra ?? '', uf: o.uf ?? '' }] : [])), [observacoes])
  if (pontos.length < 2) return null
  const xs = pontos.map((p) => p.capacidade)
  const ys = pontos.map((p) => p.preco)
  const dominio = (v: number[]): [number, number] => [Math.min(...v) / 1.5, Math.max(...v) * 1.5]
  const parcial = pontos.length < total
  return (
    <figure className="space-y-1" data-testid="compras-dispersao">
      <figcaption className="text-sm font-medium text-gray-800">Preço por Mbps por mês e capacidade do link</figcaption>
      <div role="img" aria-label={`Gráfico de dispersão com ${pontos.length} ${palavra(pontos.length, 'observação', 'observações')}: no eixo horizontal, a capacidade em Mbps; no vertical, o preço em reais por Mbps por mês, os dois em escala logarítmica. Os valores estão na tabela de observações abaixo.`}>
        <ResponsiveContainer width="100%" height={320}>
          <ScatterChart margin={{ top: 8, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis type="number" dataKey="capacidade" name="Capacidade" scale="log" domain={dominio(xs)} allowDataOverflow tick={{ fontSize: 10 }} tickFormatter={(v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 0 })}
              label={{ value: 'Capacidade (Mbps)', position: 'insideBottom', offset: -14, fontSize: 11 }} />
            <YAxis type="number" dataKey="preco" name="Preço" scale="log" domain={dominio(ys)} allowDataOverflow tick={{ fontSize: 10 }} width={64} tickFormatter={(v: number) => v.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}
              label={{ value: 'R$ por Mbps por mês', angle: -90, position: 'insideLeft', fontSize: 11 }} />
            <ZAxis range={[36, 36]} />
            <Tooltip cursor={{ strokeDasharray: '3 3' }} content={({ active, payload }) => {
              if (!active || !payload?.length) return null
              const p = payload[0].payload as Ponto
              return (
                <div className="rounded border border-gray-200 bg-white px-2 py-1 text-xs shadow">
                  <div>{reais2(p.preco)} por Mbps por mês</div>
                  <div>{n(p.capacidade)} Mbps</div>
                  <div>{p.uf ? `${p.uf}, ` : ''}{dataBr(p.data)}</div>
                </div>
              )
            }} />
            <Scatter data={pontos} fill={AZUL} isAnimationActive={false} />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="text-xs text-gray-600" data-testid="compras-dispersao-legenda">
        {n(pontos.length)} {palavra(pontos.length, 'observação está', 'observações estão')} no gráfico, uma por ponto.
        {parcial ? ` São as ${n(pontos.length)} mais recentes do filtro, que tem ${n(total)}.` : ' São todas as do filtro.'} Cada marca dos eixos vale dez vezes a anterior.
      </p>
    </figure>
  )
})
