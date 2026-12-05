// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useMemo, useState } from 'react'
import { Link } from '../../components/layout/LinkDatado'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto, type FraseResumo } from '../../components/ui/ResumoEmTexto'
import { ThOrdenavel } from '../../components/ui/ThOrdenavel'
import { useAdesaoNacional } from '../../hooks/entidades'
import { FONTE_ADESAO, frasesAdesaoNacional, km, linhasAdesaoPtts } from '../../lib/adesao'
import { pctDe } from '../../lib/influencia'
import { useOrdenacao } from '../../lib/ordenacao'
import { palavra } from '../../lib/sintese'
import type { AdesaoNacional as Dados } from '../../types/adesao'
import { ComoLerAdesao } from './AdesaoComoLer'

const n = (v: number) => v.toLocaleString('pt-BR')
const LINHAS_INICIAIS = 12

/**
 * Seção "Grupos com sessão própria, por distância" da página /ixps. Busca o próprio documento e, quando o snapshot é anterior ao produto
 * (204), não desenha nada: a página fica como estava.
 */
export function AdesaoNacionalSecao() {
  const q = useAdesaoNacional()
  if (q.isError) return <EstadoDados erro={q.error} oQue="os grupos com sessão própria, por distância" />
  if (!q.data) return null
  return <AdesaoNacional d={q.data} />
}

export function AdesaoNacional({ d }: { d: Dados }) {
  const t = d.totais
  const mesSici = d.fontes?.sici ?? null
  const comAsn = t.grupos - t.grupos_sem_asn
  const frases: FraseResumo[] = useMemo(() => frasesAdesaoNacional(d).map((f) => ({ ...f, selo: 'inferido' as const, fonte: FONTE_ADESAO, dataRef: mesSici })), [d, mesSici])
  return (
    <section className="space-y-4" aria-labelledby="adesao-nacional-titulo" data-testid="adesao-nacional">
      <h2 id="adesao-nacional-titulo" className="text-base font-semibold text-gray-800">Grupos com sessão própria, por distância</h2>
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerAdesao d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="adesao-kpis">
          <Kpi rotulo="Grupos econômicos com acessos" valor={n(t.grupos)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={`${n(t.acessos)} ${palavra(t.acessos, 'acesso', 'acessos')} de banda larga fixa`}
            explicacao="Grupos econômicos das operadoras com acessos de banda larga fixa declarados ao SICI. Uma operadora sem grupo conta como o próprio grupo." />
          <Kpi rotulo="Com sessão própria em algum PTT" valor={n(t.grupos_com_sessao_em_algum_ptt)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={`${pctDe(t.grupos_com_sessao_em_algum_ptt, comAsn)} dos ${n(comAsn)} com ASN${t.fortes ? `; só com vínculos fortes: ${n(t.fortes.grupos_com_sessao_em_algum_ptt)}` : ''}`}
            explicacao="Grupos em que algum ASN é vizinho direto do route server de pelo menos um PTT do IX.br." />
          <Kpi rotulo="Sem ASN identificado" valor={n(t.grupos_sem_asn)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici}
            referencia={`${n(t.acessos_sem_asn)} ${palavra(t.acessos_sem_asn, 'acesso', 'acessos')}${t.fortes ? `; só com vínculos fortes: ${n(t.fortes.grupos_sem_asn)} ${palavra(t.fortes.grupos_sem_asn, 'grupo', 'grupos')}` : ''}`}
            explicacao="Grupos para os quais o sistema não encontra ASN. Sem ASN, não há sessão nem prefixos para observar nos PTTs." />
          <Kpi rotulo="PTTs do IX.br" valor={n(Object.keys(d.ptts).length)} selo="inferido" fonte={FONTE_ADESAO} dataRef={mesSici} />
        </div>
        <ResumoEmTexto frases={frases} regras="adesao-1" snapshot={d.snapshot_date} notaComoLer="Os números são contagens medidas na data do snapshot, por grupo econômico inferido; o site não estima quem vai abrir sessão." />
      </GrupoFontes>
      <TabelaAdesao ptts={d.ptts} />
    </section>
  )
}

function TabelaAdesao({ ptts }: { ptts: Dados['ptts'] }) {
  const linhas = useMemo(() => linhasAdesaoPtts(ptts), [ptts])
  const { ordenados, props } = useOrdenacao(linhas, {
    nome: (l) => l.nome, cdns: (l) => l.cdns, membros: (l) => l.membros, asns: (l) => l.asns, grupos: (l) => l.grupos, fortes: (l) => l.fortes,
    p50: (l) => l.p50, p80: (l) => l.p80, medianaP50: (l) => l.medianaP50, medianaP80: (l) => l.medianaP80,
  })
  const [todos, setTodos] = useState(false)
  const visiveis = todos ? ordenados : ordenados.slice(0, LINHAS_INICIAIS)
  const temFortes = linhas.some((l) => l.fortes != null)
  const th = 'px-2 py-1 font-medium'
  return (
    <div className="space-y-2" data-testid="tabela-adesao">
      <div className="overflow-x-auto">
        <table className="min-w-full text-sm">
          <caption className="mb-1 text-left text-sm font-semibold text-gray-800">Grupos com sessão própria por PTT</caption>
          <thead className="text-xs text-gray-600"><tr>
            <ThOrdenavel {...props('nome')} className={`${th} text-left`}>PTT</ThOrdenavel>
            <ThOrdenavel {...props('cdns')} className={th} alinhar="right">CDNs</ThOrdenavel>
            <ThOrdenavel {...props('membros')} className={th} alinhar="right">Membros</ThOrdenavel>
            <ThOrdenavel {...props('asns')} className={th} alinhar="right">ASNs com sessão</ThOrdenavel>
            <ThOrdenavel {...props('grupos')} className={th} alinhar="right">Grupos com sessão</ThOrdenavel>
            {temFortes && <ThOrdenavel {...props('fortes')} className={th} alinhar="right">Só com vínculos fortes</ThOrdenavel>}
            <ThOrdenavel {...props('p50')} className={th} alinhar="right">P50, município atendido mais próximo</ThOrdenavel>
            <ThOrdenavel {...props('p80')} className={th} alinhar="right">P80, município atendido mais próximo</ThOrdenavel>
            <ThOrdenavel {...props('medianaP50')} className={th} alinhar="right">P50, mediana dos acessos</ThOrdenavel>
            <ThOrdenavel {...props('medianaP80')} className={th} alinhar="right">P80, mediana dos acessos</ThOrdenavel>
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {visiveis.map((l) => (
              <tr key={l.codigo}>
                <th scope="row" className="px-2 py-1 text-left font-normal"><Link to={`/ixp/${l.codigo}`} className="text-primario-700 hover:underline">{l.nome}</Link></th>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.cdns)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.membros)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.asns)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(l.grupos)}</td>
                {temFortes && <td className="px-2 py-1 text-right tabular-nums">{l.fortes == null ? '—' : n(l.fortes)}</td>}
                <td className="px-2 py-1 text-right tabular-nums">{km(l.p50)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{km(l.p80)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{km(l.medianaP50)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{km(l.medianaP80)}</td>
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
        Grupos com sessão: grupos econômicos com acessos de banda larga fixa em que algum ASN é vizinho direto do route server do PTT. ASNs com sessão incluem os de redes sem acessos declarados.
        As distâncias são em linha reta e valem para os grupos com sessão: P50 e P80 são as distâncias até as quais estão metade e 80% deles. Valor ausente aparece como um traço.
      </p>
    </div>
  )
}
