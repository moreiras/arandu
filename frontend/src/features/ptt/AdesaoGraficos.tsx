// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useId, useMemo, useState } from 'react'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { VerDados } from '../../components/ui/VerDados'
import { COR_SITUACAO, km, linhasFaixas, pctTaxa, pontosCurva, ROTULO_SITUACAO, situacoesVisiveis, type OpcoesFaixas } from '../../lib/adesao'
import type { AdesaoFaixa, AdesaoPerfil, SituacaoAdesao } from '../../types/adesao'

// Duas linhas de um mesmo matiz (a principal cheia e escura, a secundária tracejada e clara): a forma do traço também as distingue.
const AZUL = 'hsl(212, 55%, 38%)'
const AZUL_CLARO = 'hsl(212, 45%, 62%)'

/**
 * Curva acumulada dos grupos com sessão própria por distância ao PTT. A linha principal usa o município atendido mais próximo (com P50 e
 * P80 marcados); a secundária, tracejada, a mediana dos acessos. A tabela dos mesmos pontos fica logo abaixo.
 */
export function CurvaDiretos({ perfil, p50, p80 }: { perfil: AdesaoPerfil | null | undefined; p50: number | null | undefined; p80: number | null | undefined }) {
  const dados = useMemo(() => pontosCurva(perfil), [perfil])
  if (dados.length < 2) return null
  const iguais = p50 != null && p80 != null && p50 === p80
  return (
    <figure className="space-y-1" data-testid="curva-sessao-propria">
      <figcaption className="text-sm font-medium text-gray-800">Curva acumulada dos grupos com sessão própria, por distância ao PTT</figcaption>
      <div role="img" aria-label={`Gráfico de linhas: parcela acumulada dos grupos com sessão própria no PTT, de 0 a 100%, pela distância ao PTT em quilômetros, em duas medidas: o município atendido mais próximo e a mediana dos acessos do grupo. ${p50 != null ? `Metade dos grupos tem o município atendido mais próximo a até ${km(p50)}` : ''}${p80 != null ? ` e 80% a até ${km(p80)}` : ''}. Os pontos estão na tabela abaixo do gráfico.`}>
        <ResponsiveContainer width="100%" height={260}>
          {/* margem de cima folgada: os rótulos P50 e P80 ficam acima da área do gráfico e, sem ela, subiam sobre o título */}
          <LineChart data={dados} margin={{ top: 24, right: 16, bottom: 24, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
            <XAxis type="number" dataKey="km" domain={[0, 'dataMax']} tick={{ fontSize: 10 }} tickFormatter={(v: number) => `${v.toLocaleString('pt-BR')} km`}
              label={{ value: 'Distância ao PTT, em linha reta', position: 'insideBottom', offset: -14, fontSize: 11 }} />
            <YAxis type="number" domain={[0, 100]} tick={{ fontSize: 10 }} tickFormatter={(v: number) => `${v}%`} width={44} />
            {p50 != null && <ReferenceLine x={p50} stroke="#6b7280" strokeDasharray="4 3" label={{ value: iguais ? 'P50 e P80' : 'P50', position: 'top', fontSize: 10 }} />}
            {p80 != null && !iguais && <ReferenceLine x={p80} stroke="#6b7280" strokeDasharray="4 3" label={{ value: 'P80', position: 'top', fontSize: 10 }} />}
            <Tooltip formatter={(v: number, nome: string) => [`${v.toLocaleString('pt-BR')}%`, nome]} labelFormatter={(v: number) => `Até ${v.toLocaleString('pt-BR')} km`} />
            <Line type="monotone" name="Município atendido mais próximo" dataKey="principal" stroke={AZUL} strokeWidth={2.5} dot={false} isAnimationActive={false} />
            <Line type="monotone" name="Mediana dos acessos" dataKey="mediana" stroke={AZUL_CLARO} strokeWidth={1.75} strokeDasharray="6 4" dot={false} isAnimationActive={false} />
          </LineChart>
        </ResponsiveContainer>
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-700" aria-label="Linhas do gráfico">
        <li className="flex items-center gap-1.5"><span className="inline-block h-0 w-6 border-t-[3px]" style={{ borderColor: AZUL }} aria-hidden="true" />Município atendido mais próximo (linha cheia; P50 e P80 marcados)</li>
        <li className="flex items-center gap-1.5"><span className="inline-block h-0 w-6 border-t-2 border-dashed" style={{ borderColor: AZUL_CLARO }} aria-hidden="true" />Mediana dos acessos (linha tracejada)</li>
      </ul>
      <VerDados dados={dados.map((d) => ({ 'Até (km)': d.km, 'Município atendido mais próximo (%)': d.principal, 'Mediana dos acessos (%)': d.mediana }))} titulo="Pontos da curva, em tabela" />
    </figure>
  )
}

const OPCOES_INICIAIS: OpcoesFaixas = { somenteSemSessao: false, incluirSemAsn: true }

/**
 * Barras empilhadas por faixa de distância (município atendido mais próximo), uma cor por situação. Dois controles: ver só os grupos sem
 * sessão e incluir ou não os sem ASN. A tabela equivalente traz sempre as cinco situações e a taxa de grupos com sessão por faixa.
 */
export function BarrasFaixas({ faixas }: { faixas: AdesaoFaixa[] | null | undefined }) {
  const base = useId()
  const [opcoes, setOpcoes] = useState<OpcoesFaixas>(OPCOES_INICIAIS)
  const linhas = useMemo(() => linhasFaixas(faixas), [faixas])
  const visiveis = useMemo(() => situacoesVisiveis(opcoes), [opcoes])
  const dados = useMemo(() => linhas.map((l) => ({ faixa: l.rotulo, ...l.contagens })), [linhas])
  const tabela = useMemo(() => linhas.map((l) => ({
    Faixa: l.rotulo,
    'Grupos com ASN': l.grupos,
    ...Object.fromEntries((Object.keys(ROTULO_SITUACAO) as SituacaoAdesao[]).map((s) => [ROTULO_SITUACAO[s], l.contagens[s]])),
    'Taxa de grupos com sessão': l.taxa == null ? '—' : pctTaxa(l.taxa),
  })), [linhas])
  if (!linhas.length) return null
  return (
    <figure className="space-y-2" data-testid="barras-faixas">
      <figcaption className="text-sm font-medium text-gray-800">Grupos por faixa de distância e situação diante do PTT</figcaption>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-2" data-testid="controles-faixas">
        <fieldset className="flex flex-wrap items-center gap-x-1">
          <legend className="mb-1 text-xs text-gray-600">Situações mostradas</legend>
          <div className="inline-flex flex-wrap overflow-hidden rounded-md border border-gray-200 text-xs">
            {([[false, 'Todas'], [true, 'Só as sem sessão']] as const).map(([valor, rotulo]) => (
              <label key={rotulo} className={`cursor-pointer px-3 py-1.5 focus-within:outline focus-within:outline-2 focus-within:outline-primario-500 ${opcoes.somenteSemSessao === valor ? 'bg-primario-600 text-white' : 'bg-white text-gray-700 hover:bg-gray-50'}`}>
                <input type="radio" name={`${base}-recorte`} checked={opcoes.somenteSemSessao === valor} onChange={() => setOpcoes((o) => ({ ...o, somenteSemSessao: valor }))} className="sr-only" />
                {rotulo}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="flex items-center gap-2 text-xs text-gray-700">
          <input type="checkbox" checked={opcoes.incluirSemAsn} onChange={(e) => setOpcoes((o) => ({ ...o, incluirSemAsn: e.target.checked }))} />
          Incluir os grupos sem ASN identificado
        </label>
      </div>
      <div role="img" aria-label={`Gráfico de barras empilhadas: grupos por faixa de distância do município atendido mais próximo ao PTT, divididos nas situações ${visiveis.map((s) => ROTULO_SITUACAO[s].toLowerCase()).join('; ')}. Os números estão na tabela abaixo do gráfico.`}>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={dados} margin={{ top: 8, right: 16, bottom: 36, left: 8 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
            <XAxis dataKey="faixa" tick={{ fontSize: 10 }} interval={0} label={{ value: 'Distância do município atendido mais próximo ao PTT', position: 'insideBottom', offset: -26, fontSize: 11 }} />
            <YAxis tick={{ fontSize: 10 }} tickFormatter={(v: number) => v.toLocaleString('pt-BR')} width={48} allowDecimals={false} />
            <Tooltip formatter={(v: number, nome: string) => [v.toLocaleString('pt-BR'), nome]} />
            {visiveis.map((s) => <Bar key={s} dataKey={s} name={ROTULO_SITUACAO[s]} stackId="situacao" fill={COR_SITUACAO[s]} isAnimationActive={false} />)}
          </BarChart>
        </ResponsiveContainer>
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-700" aria-label="Situações e suas cores" data-testid="legenda-situacoes">
        {visiveis.map((s) => (
          <li key={s} className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-sm border border-gray-300" style={{ background: COR_SITUACAO[s] }} aria-hidden="true" />{ROTULO_SITUACAO[s]}</li>
        ))}
      </ul>
      <p className="max-w-[80ch] text-xs text-gray-600">
        A taxa de cada faixa é a de grupos com sessão própria entre os grupos com ASN da faixa; os grupos sem ASN não entram nela. A tabela abaixo traz sempre as cinco situações.
      </p>
      <VerDados dados={tabela} titulo="Tabela das faixas, com a taxa de grupos com sessão" />
    </figure>
  )
}
