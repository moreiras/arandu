// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { MetGroup, MetCell } from '../ui'
import { ComoLer } from '../../../components/ui/ComoLer'
import { COMO_LER_TRAFEGO, formatarBps, semP95 } from '../../../lib/trafego'
import type { BlocoProps } from '../../entidade/registry'
import type { PttCtx } from '../contexto'

/** Tráfego agregado do PTT na última semana, do gráfico semanal do IX.br: máximo, percentil 95 estimado, média e o valor atual. */
export function TrafegoBloco({ dados }: BlocoProps<PttCtx>) {
  const t = dados.trafego
  if (!t) return null
  const aviso = semP95(t)
  return (
    <MetGroup title="Tráfego" borderClass="border-gray-200" titleClass="text-gray-500">
      <MetCell label="Máximo na semana" value={formatarBps(t.maximo_bps)}
        tooltip="Maior média de 30 minutos dos últimos 7 dias, como escrito na legenda do gráfico semanal do IX.br" />
      <MetCell label="Percentil 95 (est.)" value={formatarBps(t.p95_bps)}
        tooltip={aviso ?? 'Valor que 95% das médias de 30 minutos da semana não ultrapassam, estimado pela altura de cada coluna do gráfico'} />
      <MetCell label="Média na semana" value={formatarBps(t.media_bps)}
        tooltip="Média dos últimos 7 dias, como escrita na legenda do gráfico semanal do IX.br" />
      <MetCell label="Atual" value={formatarBps(t.atual_bps)}
        tooltip="Última média de 30 minutos antes da coleta (legenda do gráfico); depende da hora da coleta" />
      {aviso && <p className="col-span-full text-xs text-gray-600">{aviso.charAt(0).toUpperCase() + aviso.slice(1)}.</p>}
      <ComoLer className="col-span-full">
        {COMO_LER_TRAFEGO.map((p, i) => <p key={i}>{p}</p>)}
        {t.lido_em && <p>Gráfico lido em {t.lido_em.slice(0, 10)}{t.url ? <>; <a href={t.url} className="text-primario-700 underline" target="_blank" rel="noreferrer">ver o gráfico no IX.br</a></> : null}.</p>}
      </ComoLer>
    </MetGroup>
  )
}
