// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { lazy, Suspense, useId, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Link } from '../../components/layout/LinkDatado'
import { ComoLer } from '../../components/ui/ComoLer'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto, type FraseResumo } from '../../components/ui/ResumoEmTexto'
import { ThOrdenavel } from '../../components/ui/ThOrdenavel'
import { COR_PIX, COR_SEM_DADO } from '../../components/maps/coresCoropletico'
import { corPtt, type Faixa } from '../../lib/areaInfluencia'
import {
  expressaoFora, expressaoParcela, expressaoPrincipalInfluencia, faixaRazao, FONTE_INFLUENCIA, foraDoIxbr, formatarRazao, km, lerMunicipios, linhasFora,
  matizesInfluencia, parcelasDoPtt, pctDe, pctFracao, QUEBRAS_FORA, QUEBRAS_PARCELA, ROTULO_CONCENTRACAO, ROTULO_MOTIVO_FORA, rotuloMunicipio, rotulosClasses,
  TONS_FORA, TONS_PARCELA, frasesInfluenciaNacional, type MunicipioInfluencia,
} from '../../lib/influencia'
import { useOrdenacao } from '../../lib/ordenacao'
import { palavra } from '../../lib/sintese'
import { FONTE_TRAFEGO, formatarBps } from '../../lib/trafego'
import type { InfluenciaNacional as Dados, InfluenciaPttResumo } from '../../types/influencia'
import { ComoLerInfluencia } from './InfluenciaComoLer'
import { DispersaoExplicadoMedido } from './InfluenciaGraficos'
import { CLASSE_SELECT } from './ui'

const Coropletico = lazy(() => import('../../components/maps/Coropletico').then((m) => ({ default: m.Coropletico })))
const n = (v: number) => v.toLocaleString('pt-BR')
const TONS_CONCENTRACAO: Record<Faixa, string> = { 1: 'hsl(0, 0%, 30%)', 2: 'hsl(0, 0%, 55%)', 3: 'hsl(0, 0%, 80%)' }
const LINHAS_INICIAIS = 12

export type LeituraMapa = 'principal' | 'parcela' | 'fora'
export const LEITURAS: Array<{ id: LeituraMapa; rotulo: string }> = [
  { id: 'principal', rotulo: 'PTT principal' },
  { id: 'parcela', rotulo: 'Parcela de um PTT' },
  { id: 'fora', rotulo: 'Fora do IX.br' },
]

/**
 * Aba "Influência estimada" da página /ixps: cartões, resumo, mapa por município com três leituras, tabela por PTT, conferência com o
 * tráfego e o "Como ler" recolhido. Recebe o documento já carregado (a aba só existe quando o snapshot tem o modelo).
 */
export function InfluenciaNacional({ d }: { d: Dados }) {
  const navigate = useNavigate()
  const municipios = useMemo(() => lerMunicipios(d), [d])
  const t = d.totais
  const mesSici = d.fontes?.sici ?? null
  const trafegoEm = d.fontes?.trafego_lido_em ?? null
  const fora = foraDoIxbr(t)
  const comCarga = Object.values(d.ptts).filter((p) => p.acessos_atribuidos > 0).length
  const total = Object.keys(d.ptts).length
  const faixa = faixaRazao(d.ptts)
  const fortes = t.somas_fortes?.atribuidos
  const frases: FraseResumo[] = useMemo(() => frasesInfluenciaNacional(d, municipios)
    .map((f) => ({ ...f, selo: 'inferido' as const, fonte: f.id === 'trafego' ? `${FONTE_INFLUENCIA}; ${FONTE_TRAFEGO}` : FONTE_INFLUENCIA, dataRef: f.id === 'trafego' ? trafegoEm : mesSici })), [d, municipios, mesSici, trafegoEm])

  return (
    <div className="space-y-4" data-testid="influencia-nacional">
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerInfluencia d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="influencia-kpis">
          <Kpi rotulo="Acessos atribuídos a algum PTT" valor={n(t.atribuidos)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
            referencia={`${pctDe(t.atribuidos, t.acessos)} dos ${n(t.acessos)} acessos do SICI${fortes != null ? `; só com vínculos fortes: ${n(fortes)}` : ''}`}
            explicacao="Acessos de banda larga fixa declarados ao SICI que o modelo reparte entre os PTTs do IX.br. Um acesso pode ser dividido entre vários PTTs, e a soma dos PTTs dá este total." />
          <Kpi rotulo="Fora do IX.br" valor={pctDe(fora, t.acessos)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
            referencia={`${n(fora)} ${palavra(fora, 'acesso', 'acessos')}`}
            explicacao={`Acessos do SICI que o modelo não atribui a nenhum PTT, somando quatro motivos: ${linhasFora(t).map((l) => `${ROTULO_MOTIVO_FORA[l.motivo].replace(/^./, (c) => c.toLowerCase())}, ${pctDe(l.acessos, t.acessos)}`).join('; ')}. A tabela abaixo dos cartões traz os números.`} />
          <Kpi rotulo="PTTs com acessos atribuídos" valor={`${n(comCarga)} de ${n(total)}`} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici} />
          {faixa && (
            <Kpi rotulo="Medido ÷ explicado, mediana dos PTTs" valor={formatarRazao(faixa.mediana)} selo="inferido" fonte={`${FONTE_INFLUENCIA}; ${FONTE_TRAFEGO}`} dataRef={trafegoEm}
              referencia={`metade dos ${n(faixa.n)} PTTs com tráfego lido entre ${formatarRazao(faixa.q1)} e ${formatarRazao(faixa.q3)}`}
              explicacao="Tráfego médio medido no PTT dividido pelo tráfego que o modelo explica com os acessos atribuídos a ele. Perto de 1, o modelo acompanha a medida; a tabela por PTT traz cada razão." />
          )}
        </div>
        <TabelaFora d={d} />
        <ResumoEmTexto frases={frases} regras="influencia-1" snapshot={d.snapshot_date} notaComoLer="Os números são inferidos por um modelo que reparte os acessos do SICI entre os PTTs; não medem a rede nem o tráfego de cada município." />
      </GrupoFontes>

      <MapaInfluencia d={d} municipios={municipios} navegar={(ibge) => navigate(`/municipio/${ibge}`)} />

      <TabelaPtts ptts={d.ptts} />

      <ComoLer titulo="Conferência: tráfego explicado pelo modelo e tráfego medido">
        <DispersaoExplicadoMedido ptts={d.ptts} />
      </ComoLer>
    </div>
  )
}

function TabelaFora({ d }: { d: Dados }) {
  const t = d.totais
  const temFortes = !!t.somas_fortes
  return (
    <details className="text-sm text-gray-700" data-testid="influencia-fora">
      <summary className="cursor-pointer select-none text-xs font-medium text-primario-700 hover:text-primario-900">Por que parte dos acessos fica fora do IX.br</summary>
      <div className="mt-2 overflow-x-auto">
        <table className="min-w-full text-sm">
          <caption className="sr-only">Acessos fora do IX.br por motivo</caption>
          <thead className="text-xs text-gray-600"><tr>
            <th scope="col" className="px-2 py-1 text-left">Motivo</th>
            <th scope="col" className="px-2 py-1 text-right">Acessos</th>
            <th scope="col" className="px-2 py-1 text-right">Parcela dos acessos do SICI</th>
            {temFortes && <th scope="col" className="px-2 py-1 text-right">Só com vínculos fortes</th>}
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {linhasFora(t).map((l) => (
              <tr key={l.motivo}>
                <th scope="row" className="px-2 py-1 text-left font-normal">{ROTULO_MOTIVO_FORA[l.motivo]}</th>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.acessos)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{pctDe(l.acessos, t.acessos)}</td>
                {temFortes && <td className="px-2 py-1 text-right tabular-nums">{l.fortes == null ? '—' : n(l.fortes)}</td>}
              </tr>
            ))}
          </tbody>
        </table>
        {t.sem_centroide > 0 && <p className="mt-1 text-xs text-gray-600">{n(t.sem_centroide)} {palavra(t.sem_centroide, 'acesso fica', 'acessos ficam')} de fora da conta por falta do centroide do município.</p>}
      </div>
    </details>
  )
}

function MapaInfluencia({ d, municipios, navegar }: { d: Dados; municipios: Map<string, MunicipioInfluencia>; navegar: (ibge: string) => void }) {
  const base = useId()
  const [leitura, setLeitura] = useState<LeituraMapa>('principal')
  const lista = useMemo(() => Object.entries(d.ptts).filter(([, p]) => p.acessos_atribuidos > 0).sort((a, b) => b[1].acessos_atribuidos - a[1].acessos_atribuidos), [d.ptts])
  // O seletor segue a ordem alfabética; a escolha inicial é o PTT com mais acessos atribuídos.
  const alfabetica = useMemo(() => [...lista].sort((a, b) => a[1].nome.localeCompare(b[1].nome, 'pt-BR') || a[0].localeCompare(b[0])), [lista])
  const [ptt, setPtt] = useState<string>(() => lista[0]?.[0] ?? '')
  const matizes = useMemo(() => matizesInfluencia(d.ptts), [d.ptts])
  const cor = useMemo(() => {
    if (leitura === 'principal') return expressaoPrincipalInfluencia(municipios, matizes)
    if (leitura === 'parcela') return ptt ? expressaoParcela(parcelasDoPtt(municipios, ptt)) : COR_SEM_DADO
    return expressaoFora(municipios)
  }, [leitura, ptt, municipios, matizes])
  const pontos = useMemo(() => Object.values(d.ptts).filter((p) => p.ponto).map((p) => ({ lat: p.ponto![0], lon: p.ponto![1] })), [d.ptts])
  const nomePtt = d.ptts[ptt] ? `${d.ptts[ptt].nome}/${d.ptts[ptt].uf}` : ''
  const descricao = leitura === 'principal'
    ? 'Mapa dos municípios do Brasil. Cada município tem a cor do PTT que recebe a maior parcela dos seus acessos, em tom mais escuro quando essa parcela concentra mais dos acessos atribuídos. Os PTTs são marcados por pontos. Os números por PTT estão na tabela abaixo.'
    : leitura === 'parcela'
    ? `Mapa dos municípios do Brasil em tons de uma só cor: quanto mais escuro, maior a parcela dos acessos do município atribuída ao PTT ${nomePtt}. Os números por PTT estão na tabela abaixo.`
    : 'Mapa dos municípios do Brasil em tons de uma só cor: quanto mais escuro, maior a parcela dos acessos do município que fica fora do IX.br. Os totais por motivo estão na tabela acima.'

  return (
    <section className="space-y-2" aria-labelledby={`${base}-titulo`} data-testid="mapa-influencia">
      <h3 id={`${base}-titulo`} className="text-sm font-semibold text-gray-800">Mapa por município</h3>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-2">
        <fieldset className="flex flex-wrap items-center gap-x-1" data-testid="seletor-leitura">
          <legend className="mb-1 text-xs text-gray-600">Leitura do mapa</legend>
          <div className="inline-flex flex-wrap overflow-hidden rounded-md border border-gray-200 text-xs">
            {LEITURAS.map((l) => (
              <label key={l.id} className={`cursor-pointer px-3 py-1.5 focus-within:outline focus-within:outline-2 focus-within:outline-primario-500 ${leitura === l.id ? 'bg-primario-600 text-white' : 'bg-white text-gray-700 hover:bg-gray-50'}`}>
                <input type="radio" name={`${base}-leitura`} value={l.id} checked={leitura === l.id} onChange={() => setLeitura(l.id)} className="sr-only" />
                {l.rotulo}
              </label>
            ))}
          </div>
        </fieldset>
        {leitura === 'parcela' && (
          <label className="flex items-center gap-2 text-xs text-gray-700">
            PTT
            <select value={ptt} onChange={(e) => setPtt(e.target.value)} className={CLASSE_SELECT} data-testid="seletor-ptt">
              {alfabetica.map(([c, p]) => <option key={c} value={c}>{p.nome}/{p.uf}</option>)}
            </select>
          </label>
        )}
      </div>
      <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_16rem]">
        <Suspense fallback={<div className="h-[520px] animate-pulse rounded-lg bg-gray-100" role="status" aria-label="Carregando o mapa" />}>
          <Coropletico cor={cor} nivel="municipio" altura={520} pontos={pontos} descricao={descricao}
            rotulo={(ibge, nome, uf) => rotuloMunicipio(nome, uf, municipios.get(ibge), d.ptts)}
            aoClicar={(codigo, nivel) => { if (nivel === 'municipio') navegar(codigo) }} />
        </Suspense>
        <Legenda leitura={leitura} lista={lista} matizes={matizes} />
      </div>
    </section>
  )
}

function Chip({ cor, redondo = false }: { cor: string; redondo?: boolean }) {
  return <span className={`inline-block shrink-0 border border-gray-300 ${redondo ? 'h-3 w-3 rounded-full' : 'h-3 w-5 rounded-sm'}`} style={{ background: cor }} aria-hidden="true" />
}

function Legenda({ leitura, lista, matizes }: { leitura: LeituraMapa; lista: Array<[string, InfluenciaPttResumo]>; matizes: Record<string, number> }) {
  return (
    <figure aria-label="Legenda do mapa" className="space-y-2 text-xs text-gray-600" data-testid="legenda-influencia">
      <figcaption className="font-medium text-gray-800">Como ler as cores</figcaption>
      {leitura === 'principal' && (
        <>
          <p>O matiz identifica o PTT que recebe a maior parcela dos acessos do município. O tom diz quanto dos acessos atribuídos vai a ele.</p>
          <ul className="space-y-0.5" aria-label="Tons da concentração">
            {([1, 2, 3] as Faixa[]).map((f) => <li key={f} className="flex items-center gap-2"><Chip cor={TONS_CONCENTRACAO[f]} />{ROTULO_CONCENTRACAO[f]}</li>)}
            <li className="flex items-center gap-2"><Chip cor={COR_SEM_DADO} />Nenhum acesso atribuído a PTT</li>
          </ul>
          <ul className="grid max-h-64 grid-cols-1 gap-0.5 overflow-y-auto" aria-label="PTTs e suas cores" data-testid="legenda-ptts">
            {lista.map(([c, p]) => <li key={c} className="flex items-center gap-2"><Chip cor={corPtt(matizes[c] ?? 0, 1)} /><Link to={`/ixp/${c}`} className="inline-block min-h-6 leading-6 text-primario-700 hover:underline">{p.nome}/{p.uf}</Link></li>)}
          </ul>
          <p>Há menos matizes que PTTs; PTTs distantes podem repetir a cor. O nome aparece ao passar o mouse sobre o município.</p>
        </>
      )}
      {leitura === 'parcela' && (
        <>
          <p>Parcela dos acessos do município atribuída ao PTT escolhido. A escala é a mesma para todos os PTTs.</p>
          <ul className="space-y-0.5" aria-label="Classes da parcela">
            {rotulosClasses(QUEBRAS_PARCELA).map((r, i) => <li key={r} className="flex items-center gap-2"><Chip cor={TONS_PARCELA[i]} />{r}</li>)}
            <li className="flex items-center gap-2"><Chip cor={COR_SEM_DADO} />Nenhum acesso do município vai a este PTT</li>
          </ul>
        </>
      )}
      {leitura === 'fora' && (
        <>
          <p>Parcela dos acessos do município que o modelo não atribui a nenhum PTT.</p>
          <ul className="space-y-0.5" aria-label="Classes da parcela fora do IX.br">
            {rotulosClasses(QUEBRAS_FORA).map((r, i) => <li key={r} className="flex items-center gap-2"><Chip cor={TONS_FORA[i]} />{r}</li>)}
            <li className="flex items-center gap-2"><Chip cor={COR_SEM_DADO} />Sem acessos de banda larga fixa no SICI</li>
          </ul>
        </>
      )}
      {leitura !== 'principal' && <p>Tons de uma cor só: a cor ordena os valores e não indica melhora nem alerta.</p>}
      <p className="flex items-center gap-2"><Chip cor={COR_PIX} redondo />Ponto do PTT (média dos PIX)</p>
    </figure>
  )
}

interface LinhaPtt {
  codigo: string; nome: string; acessos: number; fortes: number | null; municipios80: number; p50: number | null; p80: number | null
  medido: number | null; explicado: number | null; razao: number | null; sessao: number | null; terceiros: number | null
}

function TabelaPtts({ ptts }: { ptts: Record<string, InfluenciaPttResumo> }) {
  const linhas = useMemo<LinhaPtt[]>(() => Object.entries(ptts).map(([codigo, p]) => ({
    codigo, nome: `${p.nome}/${p.uf}`, acessos: p.acessos_atribuidos, fortes: p.acessos_atribuidos_fortes ?? null, municipios80: p.municipios_80,
    p50: p.p50_km, p80: p.p80_km, medido: p.trafego?.medio_bps ?? null, explicado: p.trafego?.explicado_bps ?? null, razao: p.trafego?.medido_sobre_explicado ?? null,
    sessao: p.origem?.sessao_propria ?? null, terceiros: p.origem?.terceiros ?? null,
  })).sort((a, b) => b.acessos - a.acessos || a.nome.localeCompare(b.nome, 'pt-BR')), [ptts])
  const { ordenados, props } = useOrdenacao(linhas, {
    nome: (l) => l.nome, acessos: (l) => l.acessos, fortes: (l) => l.fortes, municipios80: (l) => l.municipios80, p50: (l) => l.p50, p80: (l) => l.p80,
    medido: (l) => l.medido, explicado: (l) => l.explicado, razao: (l) => l.razao, sessao: (l) => l.sessao,
  })
  const [todos, setTodos] = useState(false)
  const visiveis = todos ? ordenados : ordenados.slice(0, LINHAS_INICIAIS)
  const temFortes = linhas.some((l) => l.fortes != null)
  const th = 'px-2 py-1 font-medium'
  return (
    <section className="space-y-2" data-testid="tabela-influencia">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <caption className="mb-1 text-left text-sm font-semibold text-gray-800">Influência estimada por PTT</caption>
          <thead className="text-xs text-gray-600"><tr>
            <ThOrdenavel {...props('nome')} className={`${th} text-left`}>PTT</ThOrdenavel>
            <ThOrdenavel {...props('acessos')} className={th} alinhar="right">Acessos atribuídos</ThOrdenavel>
            {temFortes && <ThOrdenavel {...props('fortes')} className={th} alinhar="right">Só com vínculos fortes</ThOrdenavel>}
            <ThOrdenavel {...props('municipios80')} className={th} alinhar="right">Municípios que somam 80%</ThOrdenavel>
            <ThOrdenavel {...props('p50')} className={th} alinhar="right">P50</ThOrdenavel>
            <ThOrdenavel {...props('p80')} className={th} alinhar="right">P80</ThOrdenavel>
            <ThOrdenavel {...props('medido')} className={th} alinhar="right">Tráfego médio medido</ThOrdenavel>
            <ThOrdenavel {...props('explicado')} className={th} alinhar="right">Tráfego explicado</ThOrdenavel>
            <ThOrdenavel {...props('razao')} className={th} alinhar="right">Medido ÷ explicado</ThOrdenavel>
            <ThOrdenavel {...props('sessao')} className={th} alinhar="right">Sessão própria</ThOrdenavel>
            <th scope="col" className={`${th} text-right`}>Terceiros</th>
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {visiveis.map((l) => (
              <tr key={l.codigo}>
                <th scope="row" className="px-2 py-1 text-left font-normal"><Link to={`/ixp/${l.codigo}`} className="text-primario-700 hover:underline">{l.nome}</Link></th>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.acessos)}</td>
                {temFortes && <td className="px-2 py-1 text-right tabular-nums">{l.fortes == null ? '—' : n(l.fortes)}</td>}
                <td className="px-2 py-1 text-right tabular-nums">{l.acessos > 0 ? n(l.municipios80) : '—'}</td>
                <td className="px-2 py-1 text-right tabular-nums">{km(l.p50)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{km(l.p80)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{formatarBps(l.medido)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{formatarBps(l.explicado)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{formatarRazao(l.razao)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{pctFracao(l.sessao)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{pctFracao(l.terceiros)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {linhas.length > LINHAS_INICIAIS && (
        <button type="button" onClick={() => setTodos(!todos)} aria-expanded={todos} className="text-xs font-medium text-primario-700 hover:underline">
          {todos ? `Mostrar só os ${n(LINHAS_INICIAIS)} primeiros` : `Mostrar os ${n(linhas.length)} PTTs`}
        </button>
      )}
      <p className="max-w-[80ch] text-xs text-gray-600">
        P50 e P80: distância em linha reta até a qual estão metade e 80% dos acessos atribuídos ao PTT. Sessão própria e terceiros: parcela dos acessos que vem de
        prefixos anunciados pela própria operadora no PTT e de prefixos levados por outro participante. Valor ausente aparece como um traço.
      </p>
    </section>
  )
}
