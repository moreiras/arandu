// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { lazy, Suspense } from 'react'
import { GrupoFontes } from '../../../components/ui/FontesEDatas'
import { Kpi } from '../../../components/ui/Kpi'
import { ResumoEmTexto, type FraseResumo } from '../../../components/ui/ResumoEmTexto'
import { FONTE_ADESAO, frasesAdesaoPtt, km } from '../../../lib/adesao'
import type { AdesaoPtt } from '../../../types/adesao'
import { ComoLerAdesao } from '../AdesaoComoLer'
import { ListaGruposSemSessao } from '../AdesaoListaGrupos'

const Curva = lazy(() => import('../AdesaoGraficos').then((m) => ({ default: m.CurvaDiretos })))
const Barras = lazy(() => import('../AdesaoGraficos').then((m) => ({ default: m.BarrasFaixas })))
const n = (v: number) => v.toLocaleString('pt-BR')
const Carregando = () => <p className="text-sm text-gray-400" role="status">Carregando o gráfico…</p>

/** Grupos com sessão própria num PTT, por distância: cartões, resumo, "Como ler" recolhido, os dois gráficos e a lista nominal dos grupos sem sessão. */
export function AdesaoPttVisao({ d }: { d: AdesaoPtt }) {
  const p = d.ptt
  const s = p.sessoes
  const mesSici = d.fontes?.sici ?? null
  const dist = p.distancia
  const fortes = p.fortes
  const frases: FraseResumo[] = frasesAdesaoPtt(d).map((f) => ({ ...f, selo: 'inferido' as const, fonte: FONTE_ADESAO, dataRef: mesSici }))
  const comDistancia = s.grupos > 0 && dist?.mais_proximo.p50_km != null
  const ref = (v: number | null | undefined, rotulo: string) => (v == null ? undefined : `${rotulo}: ${km(v)}`)

  return (
    <div className="space-y-4" data-testid="adesao-ptt">
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerAdesao d={d} />}>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5" data-testid="adesao-ptt-kpis">
          <Kpi rotulo="Grupos com sessão própria" valor={n(s.grupos)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={fortes?.grupos != null ? `só com vínculos fortes: ${n(fortes.grupos)}` : undefined}
            explicacao="Grupos econômicos de operadoras com acessos de banda larga fixa declarados ao SICI em que algum ASN é vizinho direto do route server do PTT." />
          <Kpi rotulo="P50 da distância" valor={comDistancia ? km(dist!.mais_proximo.p50_km) : null} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={[ref(dist?.mediana.p50_km, 'mediana dos acessos'), ref(fortes?.distancia?.mais_proximo.p50_km, 'só vínculos fortes')].filter(Boolean).join('; ') || undefined}
            explicacao="Distância em linha reta até a qual está metade dos grupos com sessão própria, medida do município atendido mais próximo do grupo ao PIX mais próximo." />
          <Kpi rotulo="P80 da distância" valor={comDistancia ? km(dist!.mais_proximo.p80_km) : null} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={[ref(dist?.mediana.p80_km, 'mediana dos acessos'), ref(fortes?.distancia?.mais_proximo.p80_km, 'só vínculos fortes')].filter(Boolean).join('; ') || undefined}
            explicacao="Distância em linha reta até a qual estão 80% dos grupos com sessão própria, medida do município atendido mais próximo do grupo ao PIX mais próximo." />
          <Kpi rotulo="ASNs com sessão no PTT" valor={n(s.asns)} selo="fato" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={`${n(s.asns_de_grupos_com_acessos)} em grupos com acessos declarados`}
            explicacao="ASNs vizinhos diretos do route server do PTT, em IPv6 ou em IPv4. A soma dos dois cartões de ASNs fecha neste total." />
          <Kpi rotulo="ASNs sem acessos declarados" valor={n(s.asns_sem_acessos_declarados)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={`de ${n(s.asns)} ${s.asns === 1 ? 'ASN com sessão' : 'ASNs com sessão'}`}
            explicacao="ASNs com sessão no PTT cujo grupo não tem acessos de banda larga fixa declarados ao SICI, como redes de conteúdo e de trânsito. Não entram na contagem de grupos." />
        </div>
        <ResumoEmTexto frases={frases} regras="adesao-ptt-1" snapshot={d.snapshot_date} notaComoLer="Os números são contagens medidas na data do snapshot, por grupo econômico inferido; o site não estima quem vai abrir sessão." />
      </GrupoFontes>

      <Suspense fallback={<Carregando />}>
        <Curva perfil={p.perfil} p50={dist?.mais_proximo.p50_km} p80={dist?.mais_proximo.p80_km} />
      </Suspense>
      <Suspense fallback={<Carregando />}>
        <Barras faixas={p.faixas} />
      </Suspense>
      {d.lista_total != null && <ListaGruposSemSessao code={d.code} listaTotal={d.lista_total} listaMax={d.parametros?.lista_max} />}
    </div>
  )
}
