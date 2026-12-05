// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { lazy, Suspense, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { GrupoFontes } from '../../../components/ui/FontesEDatas'
import { Kpi } from '../../../components/ui/Kpi'
import { ResumoEmTexto, type FraseResumo } from '../../../components/ui/ResumoEmTexto'
import { COR_PIX, COR_PIX_CONTORNO, COR_SEM_DADO } from '../../../components/maps/coresCoropletico'
import { useCentroides } from '../../../hooks/entidades'
import {
  expressaoParcela, FONTE_INFLUENCIA, formatarRazao, frasesInfluenciaPtt, km, pctDe, pctFracao, QUEBRAS_PARCELA, rotulosClasses, semCarga, TONS_PARCELA,
} from '../../../lib/influencia'
import { palavra } from '../../../lib/sintese'
import { FONTE_TRAFEGO, formatarBps } from '../../../lib/trafego'
import type { InfluenciaPtt } from '../../../types/influencia'
import { ComoLerInfluencia } from '../InfluenciaComoLer'

const Coropletico = lazy(() => import('../../../components/maps/Coropletico').then((m) => ({ default: m.Coropletico })))
const Curva = lazy(() => import('../InfluenciaGraficos').then((m) => ({ default: m.CurvaAlcance })))
const n = (v: number) => v.toLocaleString('pt-BR')
const POR_PAGINA = 20
// Dois tons de um só matiz para a composição por origem: distinguem as partes, que também têm nome e número em texto.
const TOM_SESSAO = 'hsl(212, 55%, 38%)'
const TOM_TERCEIROS = 'hsl(212, 45%, 74%)'

/** Visão "Influência estimada" do bloco de área de influência do PTT. */
export function InfluenciaPttVisao({ d }: { d: InfluenciaPtt }) {
  const p = d.ptt
  const vazio = semCarga(p)
  const mesSici = d.fontes?.sici ?? null
  const trafegoEm = d.fontes?.trafego_lido_em ?? null
  const tr = p.trafego
  const frases: FraseResumo[] = frasesInfluenciaPtt(d).map((f) => ({ ...f, selo: 'inferido', fonte: f.id === 'trafego' ? `${FONTE_INFLUENCIA}; ${FONTE_TRAFEGO}` : FONTE_INFLUENCIA, dataRef: f.id === 'trafego' ? trafegoEm : mesSici }))
  const aproximados = p.pix.pontos.filter((x) => x[2] !== 'coordenada').length

  return (
    <div className="space-y-4" data-testid="influencia-ptt">
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerInfluencia d={d} />}>
        {vazio ? (
          <p className="text-sm text-gray-700" data-testid="influencia-ptt-vazio">Nenhum acesso atribuído a este PTT no modelo deste snapshot.</p>
        ) : (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3" data-testid="influencia-ptt-kpis">
            <Kpi rotulo="Acessos atribuídos" valor={n(p.acessos_atribuidos)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
              referencia={`${pctDe(p.acessos_atribuidos, d.totais.atribuidos)} dos atribuídos no país${p.acessos_atribuidos_fortes != null ? `; só com vínculos fortes: ${n(p.acessos_atribuidos_fortes)}` : ''}`}
              explicacao="Parte dos acessos de banda larga fixa do SICI que o modelo reparte para este PTT. Um mesmo acesso pode ser dividido entre vários PTTs." />
            <Kpi rotulo="Municípios que somam 80%" valor={n(p.municipios_80)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
              referencia={`de ${n(p.municipios)} ${palavra(p.municipios, 'município', 'municípios')} com parcela`}
              explicacao="Menor número de municípios que, juntos, somam 80% dos acessos atribuídos a este PTT." />
            <Kpi rotulo="P50: metade dos acessos" valor={km(p.p50_km)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
              explicacao="Distância em linha reta até a qual está metade dos acessos atribuídos ao PTT." />
            <Kpi rotulo="P80" valor={km(p.p80_km)} selo="inferido" fonte={FONTE_INFLUENCIA} dataRef={mesSici}
              explicacao="Distância em linha reta até a qual estão 80% dos acessos atribuídos ao PTT." />
            <Kpi rotulo="Tráfego médio medido" valor={tr?.medio_bps != null ? formatarBps(tr.medio_bps) : null} selo="estimado" fonte={FONTE_TRAFEGO} dataRef={trafegoEm}
              referencia={tr?.explicado_bps != null ? `explicado pelo modelo: ${formatarBps(tr.explicado_bps)}` : undefined} />
            <Kpi rotulo="Medido ÷ explicado" valor={tr?.medido_sobre_explicado != null ? formatarRazao(tr.medido_sobre_explicado) : null} selo="inferido" fonte={`${FONTE_INFLUENCIA}; ${FONTE_TRAFEGO}`} dataRef={trafegoEm}
              explicacao="Tráfego médio medido no PTT dividido pelo tráfego que o modelo explica com os acessos atribuídos a ele. Perto de 1, o modelo acompanha a medida." />
          </div>
        )}
        <ResumoEmTexto frases={frases} regras="influencia-ptt-1" snapshot={d.snapshot_date} notaComoLer="Os números são inferidos por um modelo que reparte os acessos do SICI entre os PTTs; não medem a rede nem o tráfego de cada município." />
      </GrupoFontes>

      {p.pix.aproximado && aproximados > 0 && (
        <p className="text-sm text-gray-700" data-testid="influencia-pix-aproximado">
          {n(aproximados)} {palavra(aproximados, 'PIX deste PTT não tem coordenada no cadastro e teve a posição aproximada', 'PIX deste PTT não têm coordenada no cadastro e tiveram a posição aproximada')} pelo centroide do município.
          As distâncias deste PTT carregam essa imprecisão.
        </p>
      )}

      {!vazio && (
        <>
          <MapaParcela d={d} />
          <Suspense fallback={<p className="text-sm text-gray-400" role="status">Carregando o gráfico…</p>}>
            <Curva perfil={p.perfil_km} p50={p.p50_km} p80={p.p80_km} />
          </Suspense>
          {p.origem && <Origem sessao={p.origem.sessao_propria} terceiros={p.origem.terceiros} />}
          <ListaMunicipios parcelas={p.municipios_parcela} nomes={d.municipios_nomes} />
        </>
      )}
    </div>
  )
}

function MapaParcela({ d }: { d: InfluenciaPtt }) {
  const navigate = useNavigate()
  const { data: centroides } = useCentroides()
  const p = d.ptt
  const parcelas = useMemo(() => Object.fromEntries(Object.entries(p.municipios_parcela).map(([ibge, [, f]]) => [ibge, f])), [p.municipios_parcela])
  const cor = useMemo(() => expressaoParcela(parcelas), [parcelas])
  const pontos = useMemo(() => p.pix.pontos.map(([lat, lon]) => ({ lat, lon })), [p.pix.pontos])
  const aneis = useMemo(() => (p.ponto ? [p.p50_km, p.p80_km].filter((r): r is number => r != null && r > 0).map((raioKm) => ({ lat: p.ponto![0], lon: p.ponto![1], raioKm })) : []), [p.ponto, p.p50_km, p.p80_km])
  // Enquadra os municípios com parcela de 5% ou mais e os PIX; sem eles, o país inteiro.
  const caixa = useMemo<[[number, number], [number, number]] | undefined>(() => {
    const pts: Array<[number, number]> = p.pix.pontos.map(([lat, lon]) => [lon, lat])
    if (centroides) for (const [ibge, f] of Object.entries(parcelas)) if (f >= QUEBRAS_PARCELA[0] && centroides[ibge]) pts.push([centroides[ibge][0], centroides[ibge][1]])
    if (pts.length < 2) return undefined
    const lons = pts.map((x) => x[0]), lats = pts.map((x) => x[1])
    return [[Math.min(...lons) - 0.5, Math.min(...lats) - 0.5], [Math.max(...lons) + 0.5, Math.max(...lats) + 0.5]]
  }, [centroides, parcelas, p.pix.pontos])
  return (
    <div className="grid min-w-0 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_15rem]" data-testid="influencia-ptt-mapa">
      <Suspense fallback={<p className="text-sm text-gray-400" role="status">Carregando o mapa…</p>}>
        <Coropletico cor={cor} nivel="municipio" altura={420} caixa={caixa} pontos={pontos} aneis={aneis}
          descricao={`Mapa dos municípios em tons de uma só cor: quanto mais escuro, maior a parcela dos acessos do município atribuída ao PTT ${p.nome}. Os pontos marcam os PIX; os anéis tracejados, o P50 e o P80 da distância. A lista de municípios abaixo traz os números.`}
          rotulo={(ibge, nome, uf) => {
            const m = p.municipios_parcela[ibge]
            return m ? `${nome}/${uf}: ${pctFracao(m[1])} dos acessos do município vão a este PTT (${n(m[0])} ${palavra(m[0], 'acesso atribuído', 'acessos atribuídos')})` : `${nome}/${uf}: nenhum acesso atribuído a este PTT`
          }}
          aoClicar={(codigo, nivel) => navigate(nivel === 'uf' ? `/uf/${codigo}` : `/municipio/${codigo}`)} />
      </Suspense>
      <figure aria-label="Legenda do mapa" className="space-y-1 text-xs text-gray-600" data-testid="legenda-influencia-ptt">
        <figcaption className="font-medium text-gray-800">Parcela dos acessos do município que vai a este PTT</figcaption>
        <ul className="space-y-0.5">
          {rotulosClasses(QUEBRAS_PARCELA).map((r, i) => (
            <li key={r} className="flex items-center gap-2"><span className="inline-block h-3 w-5 rounded-sm border border-gray-300" style={{ background: TONS_PARCELA[i] }} aria-hidden="true" />{r}</li>
          ))}
          <li className="flex items-center gap-2"><span className="inline-block h-3 w-5 rounded-sm border border-gray-300" style={{ background: COR_SEM_DADO }} aria-hidden="true" />Nenhum acesso atribuído a este PTT</li>
          <li className="flex items-center gap-2"><span className="inline-block h-3 w-3 rounded-full border-2" style={{ background: COR_PIX, borderColor: COR_PIX_CONTORNO }} aria-hidden="true" />PIX do PTT</li>
          {aneis.length > 0 && <li className="flex items-center gap-2"><span className="inline-block h-0 w-5 border-t-2 border-dashed border-gray-800" aria-hidden="true" />Anéis do P50 ({km(p.p50_km)}) e do P80 ({km(p.p80_km)})</li>}
        </ul>
        <p>A escala é a mesma em todos os PTTs. Tons de uma cor só: a cor ordena os valores e não indica melhora nem alerta.</p>
      </figure>
    </div>
  )
}

function Origem({ sessao, terceiros }: { sessao: number; terceiros: number }) {
  const total = sessao + terceiros || 1
  return (
    <figure className="space-y-1" data-testid="influencia-origem">
      <figcaption className="text-sm font-medium text-gray-800">De onde vêm os acessos atribuídos</figcaption>
      <div className="flex h-4 w-full max-w-xl overflow-hidden rounded border border-gray-300" aria-hidden="true">
        <span style={{ width: `${(100 * sessao) / total}%`, background: TOM_SESSAO }} />
        <span style={{ width: `${(100 * terceiros) / total}%`, background: TOM_TERCEIROS }} />
      </div>
      <ul className="flex flex-wrap gap-x-4 text-xs text-gray-700">
        <li className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-sm" style={{ background: TOM_SESSAO }} aria-hidden="true" />Sessão própria da operadora no PTT: {pctFracao(sessao)}</li>
        <li className="flex items-center gap-1.5"><span className="inline-block h-3 w-3 rounded-sm" style={{ background: TOM_TERCEIROS }} aria-hidden="true" />Prefixos levados por terceiros: {pctFracao(terceiros)}</li>
      </ul>
    </figure>
  )
}

function ListaMunicipios({ parcelas, nomes }: { parcelas: Record<string, [number, number]>; nomes: Record<string, string> }) {
  const [ate, setAte] = useState(POR_PAGINA)
  const linhas = useMemo(() => Object.entries(parcelas)
    .map(([ibge, [acessos, parcela]]) => ({ ibge, nome: nomes[ibge] ?? ibge, acessos, parcela }))
    .sort((a, b) => b.acessos - a.acessos || a.nome.localeCompare(b.nome, 'pt-BR')), [parcelas, nomes])
  if (!linhas.length) return null
  const resto = linhas.length - ate
  return (
    <section className="space-y-2 text-sm text-gray-700" data-testid="influencia-municipios">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <caption className="mb-1 text-left text-sm font-semibold text-gray-800">Municípios com mais acessos atribuídos a este PTT ({n(linhas.length)})</caption>
          <thead className="text-xs text-gray-600"><tr>
            <th scope="col" className="px-2 py-1 text-left">Município</th>
            <th scope="col" className="px-2 py-1 text-right">Acessos atribuídos ao PTT</th>
            <th scope="col" className="px-2 py-1 text-right">Parcela dos acessos do município</th>
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {linhas.slice(0, ate).map((l) => (
              <tr key={l.ibge}>
                <th scope="row" className="px-2 py-1 text-left font-normal">{l.nome}</th>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.acessos)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{pctFracao(l.parcela)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {resto > 0 && (
        <button type="button" onClick={() => setAte(ate + POR_PAGINA)} className="text-xs font-medium text-primario-700 hover:underline">
          Mostrar mais {n(Math.min(POR_PAGINA, resto))} ({n(resto)} {palavra(resto, 'restante', 'restantes')})
        </button>
      )}
    </section>
  )
}
