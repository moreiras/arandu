// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { TrafegoPtt } from '../types/api'

const UNIDADES: Array<[number, string]> = [[1e12, 'Tbps'], [1e9, 'Gbps'], [1e6, 'Mbps'], [1e3, 'kbps']]

/** bits por segundo → texto com a unidade em que o número fica entre 1 e 1000, como na legenda do gráfico do IX.br (14260000000 → "14,26 Gbps"). */
export function formatarBps(v: number | null | undefined): string {
  if (v == null) return '—'
  const [div, un] = UNIDADES.find(([d]) => v >= d) ?? [1, 'bps']
  return `${(v / div).toLocaleString('pt-BR', { maximumFractionDigits: 2 })} ${un}`
}

/** Fonte de toda medida de tráfego mostrada no site. */
export const FONTE_TRAFEGO = 'IX.br, gráfico semanal de tráfego agregado'

/** Explicação comum aos lugares que mostram o tráfego (quadro do PTT, aba e colunas da lista). */
export const COMO_LER_TRAFEGO = [
  'Os números vêm do gráfico semanal de tráfego agregado que o IX.br publica para cada PTT. No gráfico, cada ponto é a média de 30 minutos, e a semana tem cerca de 400 pontos.',
  'Máximo, média e atual são os valores escritos na legenda do gráfico. O atual é a última média de 30 minutos antes da coleta, então depende da hora em que ela foi feita.',
  'O percentil 95 é estimado: o site mede a altura da área verde em cada coluna do gráfico e calcula o valor que 95% dos pontos não ultrapassam. É o percentil das médias de 30 minutos, em geral mais baixo que o de amostras de 5 minutos usado em contratos de trânsito. Para conferir a medida, a média das colunas é comparada com a média da legenda; quando a diferença passa de 3%, o percentil não é mostrado.',
]

/** Texto para a ausência de p95 num PTT lido (motivo vem do coletor). */
export function semP95(t: TrafegoPtt | undefined): string | null {
  return t && t.p95_bps == null ? 'percentil 95 não estimado: a média medida no gráfico não confere com a da legenda' : null
}
