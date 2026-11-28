import { VisaoBrasil } from '../features/cdncap/VisaoBrasil'
import { useParams, useNavigate } from 'react-router-dom'
import { Link } from '../components/layout/LinkDatado'
import { useQuery } from '@tanstack/react-query'
import { useMemo, useState, useRef, useLayoutEffect } from 'react'
import { fetchCDNPresence, fetchASNsLote, fetchIXPs } from '../services/api'
import { useActiveDate } from '../hooks/useSnapshot'
import { EstadoDados, ehErroDeAcessoOuFalha } from '../components/ui/EstadoDados'
import { cdnSlug } from '../lib/cdn'
import { CDNIXPPresenceGraph } from '../components/graphs/CDNIXPPresenceGraph'
import type { CDNAsnPresenceData } from '../components/graphs/CDNIXPPresenceGraph'
import { CDNRelationsGraph } from '../components/graphs/CDNRelationsGraph'
import type { ASNDocument, ASNPathsResponse, RoaEntry, AspaProviderEntry, AspaCustomerEntry } from '../types/api'
import { RoaTable, AspaProvidersTable, AspaCustomersTable, PrefixBox } from '../features/cdncap/componentes'
import { FichaCdn } from '../features/cdncap/FichaCdn'
import type { NumerosCdn } from '../features/cdncap/numerosCdn'
import { EntityHeader, Section } from '../components/entidade'
import { ApresentacaoRecolhida } from '../components/ui/FontesEDatas'
import { TabelaDados } from '../components/ui/TabelaDados'
import { Migalhas } from '../components/layout/Migalhas'
import { useFontes } from '../hooks/entidades'
import { plural } from '../lib/sintese'

/** Página de uma CDN/CAP (/cdncap/:slug): a página busca os ASNs do grupo e compõe os componentes de `features/cdncap/`. */

/** Linha da tabela do PeeringDB: um AS do grupo com cadastro. */
interface LinhaPdb { asn: number; tipo: string | null; trafego: string | null; politica: string | null; irr: string | null }

/**
 * Presença de um grupo de ASNs (uma CDN) no IX.br por três critérios: `membro` (cadastro de participantes, a coluna `ixbr` de
 * `cdns.json`), `sessao` (algum ASN com sessão no route server, IPv6 ou IPv4) e `terceiros` (prefixos do grupo vistos no PTT sem
 * nenhum ASN do grupo com sessão: entregues por outro participante).
 */
export function presencaIxbr(docs: Array<Pick<ASNDocument, 'ixp_presence'>>, membro: string[]): { membro: number; sessao: number; terceiros: number } {
  const sessao = new Set<string>()
  const origem = new Set<string>()
  for (const d of docs) {
    for (const [code, p] of Object.entries(d.ixp_presence ?? {})) {
      if (p?.v4?.direct || p?.v6?.direct) sessao.add(code)
      if (p?.v4?.origin || p?.v6?.origin) origem.add(code)
    }
  }
  return { membro: new Set(membro).size, sessao: sessao.size, terceiros: [...origem].filter((c) => !sessao.has(c)).length }
}

export function CDNCapPage() {
  const { slug } = useParams<{ slug: string }>()
  const date = useActiveDate()
  const navigate = useNavigate()
  const { fontes } = useFontes()

  const { data: presence, isLoading: loadingPresence, error: erroPresence, refetch: refetchPresence } = useQuery({
    queryKey: ['cdns', date],
    queryFn: () => fetchCDNPresence(date ?? undefined),
    staleTime: Infinity, gcTime: Infinity,
  })

  const { data: ixpList } = useQuery({
    queryKey: ['ixps', date],
    queryFn: () => fetchIXPs(date ?? undefined),
    staleTime: Infinity, gcTime: Infinity,
  })
  const ixpNames = useMemo(() => {
    const m: Record<string, string> = {}
    for (const e of ixpList?.ixps ?? []) m[e.code] = e.name
    return m
  }, [ixpList])

  const row = useMemo(
    () => presence?.cdns.find((c) => cdnSlug(c.name) === slug) ?? null,
    [presence, slug],
  )
  const asns = useMemo(() => row?.asns ?? [], [row])

  // Documentos e caminhos de todos os ASNs do grupo em UMA chamada (eram 2 por ASN). Lotes de até 100.
  const loteQ = useQuery({
    queryKey: ['asns-lote-paths', asns.join(','), date],
    queryFn: async () => {
      const partes: number[][] = []
      for (let i = 0; i < asns.length; i += 100) partes.push(asns.slice(i, i + 100))
      const rs = await Promise.all(partes.map((p) => fetchASNsLote(p, { date: date ?? undefined, include: 'paths' })))
      return rs.flatMap((r) => r.items)
    },
    enabled: asns.length > 0,
    staleTime: 5 * 60 * 1000,
  })
  const itens = useMemo(() => loteQ.data ?? [], [loteQ.data])
  const docs = useMemo(() => itens as unknown as ASNDocument[], [itens])
  const loadingDocs = loteQ.isLoading
  const pathsDocs = useMemo(
    () => asns.map((asn) => itens.find((d) => d.asn === asn)?.paths as ASNPathsResponse | undefined),
    [itens, asns],
  )
  const loadingPaths = loteQ.isLoading

  // Lista de CDNAsnPresenceData (um por ASN, para CDNIXPPresenceGraph)
  const asnDataList = useMemo((): CDNAsnPresenceData[] => {
    return docs.map((d, i) => {
      const pd = pathsDocs[asns.indexOf(d.asn)]
      return {
        asn: d.asn,
        ixpPresence: d.ixp_presence,
        ixpPaths: pd?.ixp_paths ?? {},
        pathNodeMeta: pd?.path_node_meta ?? {},
        ixpMemberCodes: d.ixp_member_codes ?? [],
        rirPrefixesV4: d.rir_prefixes_v4,
        rirPrefixesV6: d.rir_prefixes_v6,
      }
    })
  }, [docs, pathsDocs, asns])

  // Três critérios de presença no IX.br, cada um no seu indicador (CDN-E1): nunca a soma de sessão e origem num número só
  const presenca = useMemo(() => presencaIxbr(docs, row?.ixbr ?? []), [docs, row])

  // Agregações sobre os ASNs do grupo
  const agg = useMemo(() => {
    const rirV4 = new Set<string>(), rirV6 = new Set<string>()
    const gV4 = new Set<string>(), gV6 = new Set<string>()
    const external = new Set<string>()
    const roaMap = new Map<string, RoaEntry>()
    const rpki: Record<string, string> = {}
    // ASPA: deduplica por provider+tal e por customer+tal
    const aspaProviderMap = new Map<string, AspaProviderEntry>()
    const aspaCustomerMap = new Map<string, AspaCustomerEntry>()
    let hasIPv6 = false, isBr = false

    for (const d of docs) {
      d.rir_prefixes_v4.forEach((p) => rirV4.add(p))
      d.rir_prefixes_v6.forEach((p) => rirV6.add(p))
      d.global_prefixes_v4.forEach((p) => gV4.add(p))
      d.global_prefixes_v6.forEach((p) => gV6.add(p))
      if (d.has_ipv6) hasIPv6 = true
      if (d.is_br) isBr = true
      for (const c of d.external_ixps ?? []) external.add(c)
      for (const r of d.roa_list ?? []) roaMap.set(`${r.prefix}|${r.maxLength}|${r.ta}`, r)
      for (const [p, status] of Object.entries(d.rpki_validation ?? {})) rpki[p] = status
      for (const a of d.aspa_providers ?? []) {
        const key = `${a.providers.sort().join(',')}|${a.tal}`
        if (!aspaProviderMap.has(key)) aspaProviderMap.set(key, a)
      }
      for (const a of d.aspa_customers ?? []) {
        const key = `${a.customer}|${a.tal}`
        if (!aspaCustomerMap.has(key)) aspaCustomerMap.set(key, a)
      }
    }

    const hasAspaData = aspaProviderMap.size > 0 || aspaCustomerMap.size > 0

    return {
      rirV4: [...rirV4].sort(), rirV6: [...rirV6].sort(),
      gV4: [...gV4].sort(), gV6: [...gV6].sort(),
      external: [...external].sort(),
      hasIPv6, isBr,
      roaList: [...roaMap.values()].sort((a, b) => a.prefix.localeCompare(b.prefix)),
      rpki,
      aspaProviders: [...aspaProviderMap.values()],
      aspaCustomers: [...aspaCustomerMap.values()].sort((a, b) => a.customer - b.customer),
      hasAspaData,
    }
  }, [docs])

  // Dimensionamento responsivo — coluna de grafo de presença
  const presenceColRef = useRef<HTMLDivElement>(null)
  const [presenceColW, setPresenceColW] = useState(560)
  useLayoutEffect(() => {
    const el = presenceColRef.current
    if (!el) return
    const ro = new ResizeObserver((entries) => {
      setPresenceColW(Math.min(Math.floor(entries[0].contentRect.width), 560))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // Dimensionamento responsivo — coluna de grafo de relações
  const relColRef = useRef<HTMLDivElement>(null)
  const [relColW, setRelColW] = useState(480)
  useLayoutEffect(() => {
    const el = relColRef.current
    if (!el) return
    const ro = new ResizeObserver((entries) => {
      setRelColW(Math.min(Math.floor(entries[0].contentRect.width), 520))
    })
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  const pdbLinhas = useMemo((): LinhaPdb[] => docs.filter((d) => d.pdb).map((d) => ({
    asn: d.asn, tipo: d.pdb!.info_type ?? null, trafego: d.pdb!.info_traffic ?? null, politica: d.pdb!.policy_general ?? null, irr: d.pdb!.irr_as_set ?? null,
  })), [docs])

  if (loadingPresence) {
    return (
      <div className="space-y-4 animate-pulse">
        <div className="h-8 bg-gray-100 rounded w-1/3" />
        <div className="h-20 bg-gray-100 rounded" />
      </div>
    )
  }

  // Erro de acesso, de taxa ou de rede na lista de CDNs não é "CDN não encontrada".
  if (!presence && ehErroDeAcessoOuFalha(erroPresence)) {
    return <EstadoDados variante="pagina" erro={erroPresence} oQue="a lista de CDNs" aoTentarDeNovo={() => void refetchPresence()} className="mt-8 max-w-2xl mx-auto" />
  }

  if (!row) {
    return (
      <div className="text-center mt-16">
        <div className="text-3xl mb-3">404</div>
        <p className="text-gray-500 text-sm">
          CDN/CAP <code className="font-mono">{slug}</code> não encontrada no snapshot atual.
        </p>
        <Link to="/cdns" className="mt-4 inline-block text-sm text-primario-600 hover:underline">
          ← Voltar à lista de CDNs
        </Link>
      </div>
    )
  }

  const snapshot = presence?.snapshot_date ?? date
  const comDocs = docs.length > 0
  const numeros: NumerosCdn = {
    asns: asns.length,
    prefixosV6: comDocs ? agg.gV6.length : null,
    prefixosV4: comDocs ? agg.gV4.length : null,
    membro: presenca.membro,
    sessao: comDocs ? presenca.sessao : null,
    terceiros: comDocs ? presenca.terceiros : null,
    externos: comDocs ? agg.external.length : null,
  }
  const semDocs = (oQue: string) => loteQ.isError
    ? <EstadoDados erro={loteQ.error} oQue="os documentos dos ASNs" />
    : <p className="text-sm text-gray-500">{loadingDocs ? 'Carregando…' : `Sem ${oQue}.`}</p>
  const secao = { fontes, snapshot }

  return (
    <ApresentacaoRecolhida>
    <div className="space-y-8">
      <EntityHeader
        trilha={<Migalhas grupo="interconexao" itens={[{ rotulo: 'CDNs e conteúdo', to: '/cdns' }, { rotulo: row.name }]} />}
        nome={row.name}
        selos={[
          ...(agg.isBr ? [{ rotulo: 'Brasil', tom: 'verde' as const }] : []),
          ...(agg.hasIPv6 ? [{ rotulo: 'IPv6', tom: 'laranja' as const }] : []),
          ...(agg.gV4.length > 0 ? [{ rotulo: 'IPv4', tom: 'azul' as const }] : []),
        ]}
        descricao={`CDN ou provedor de conteúdo com ${plural(asns.length, 'AS', 'ASes')} na lista curada do projeto`}
        snapshot={snapshot}
      >
        <p className="mt-1 text-sm text-gray-500">
          <span className="text-gray-400">ASes do grupo:</span>{' '}
          {asns.map((asn, i) => {
            const d = docs.find((x) => x.asn === asn)
            return (
              <span key={asn}>
                {i > 0 && ', '}
                <Link to={`/asn/${asn}`} className="font-mono text-primario-600 underline underline-offset-2">AS{asn}</Link>
                {d?.name && <span className="text-gray-500"> ({d.name})</span>}
              </span>
            )
          })}
        </p>
      </EntityHeader>

      <FichaCdn nome={row.name} numeros={numeros} snapshot={snapshot} />

      {loadingDocs && (
        <p className="text-xs text-gray-500" role="status">Carregando os dados dos ASes do grupo…</p>
      )}

      <Section id="bloco-roa" titulo="RPKI: ROAs autorizados" semTitulo proveniencia={{ fontes: ['rpki_collector'], selo: 'fato' }} {...secao}>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <RoaTable title="RPKI: ROAs autorizados IPv6" familia="v6" roaList={agg.roaList.filter((r) => r.prefix.includes(':'))} />
          <RoaTable title="RPKI: ROAs autorizados IPv4" familia="v4" roaList={agg.roaList.filter((r) => !r.prefix.includes(':'))} />
        </div>
      </Section>

      {agg.hasAspaData && (
        <Section id="bloco-aspa" titulo="ASPA" proveniencia={{ fontes: ['rpki_collector'], selo: 'fato' }} {...secao}>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
            <AspaProvidersTable aspaProviders={agg.aspaProviders} />
            <AspaCustomersTable aspaCustomers={agg.aspaCustomers} />
          </div>
        </Section>
      )}

      <Section id="bloco-tabela-global" titulo="Tabela de rotas global" semTitulo proveniencia={{ fontes: ['fulltable_routeviews', 'rpki_collector', 'registro_br'], selo: 'fato' }} {...secao}>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <PrefixBox title="IPv6 (tabela global)" familia="v6" rirCount={agg.rirV6.length} prefixes={agg.gV6} rpkiValidation={agg.rpki} />
          <PrefixBox title="IPv4 (tabela global)" familia="v4" rirCount={agg.rirV4.length} prefixes={agg.gV4} rpkiValidation={agg.rpki} />
        </div>
      </Section>

      <Section id="bloco-brasil" titulo="No Brasil: PTTs do IX.br, prefixos anunciados e alcance" proveniencia={{ fontes: ['lg_ixbr', 'apnic_pop'], selo: 'fato', nota: 'o alcance por UF é estimativa a partir dos usuários do APNIC' }} {...secao}>
        <VisaoBrasil asns={asns} ixbr={row.ixbr ?? []} ixpNames={ixpNames} date={date} nome={row.name} />
      </Section>

      <Section id="bloco-presenca" titulo="Presença em PTTs do IX.br" subtitulo={loadingPaths ? 'carregando caminhos…' : undefined} proveniencia={{ fontes: ['lg_ixbr', 'fulltable_routeviews'], selo: 'fato' }} {...secao}>
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-8">
          <div ref={presenceColRef} className="overflow-hidden">
            <h3 className="text-sm font-semibold text-gray-800 mb-2">IPv6</h3>
            {asnDataList.length > 0 ? (
              <CDNIXPPresenceGraph
                afi="v6"
                asnDataList={asnDataList}
                onIxpClick={(code) => navigate(`/ixp/${code}`)}
                onBridgeClick={(asn) => navigate(`/asn/${asn}`)}
                width={presenceColW}
                height={Math.round(presenceColW * 420 / 560)}
              />
            ) : semDocs('dados')}
          </div>
          <div className="overflow-hidden">
            <h3 className="text-sm font-semibold text-gray-800 mb-2">IPv4</h3>
            {asnDataList.length > 0 ? (
              <CDNIXPPresenceGraph
                afi="v4"
                asnDataList={asnDataList}
                onIxpClick={(code) => navigate(`/ixp/${code}`)}
                onBridgeClick={(asn) => navigate(`/asn/${asn}`)}
                width={presenceColW}
                height={Math.round(presenceColW * 420 / 560)}
              />
            ) : semDocs('dados')}
          </div>
        </div>
      </Section>

      {agg.external.length > 0 && (
        <Section id="bloco-ixps-externos" titulo="Presença em outros IXPs" subtitulo={plural(agg.external.length, 'IXP', 'IXPs')} proveniencia={{ fontes: ['peeringdb_ixps'], selo: 'fato', nota: 'autodeclarado no PeeringDB' }} {...secao}>
          <ul className="flex flex-wrap gap-2">
            {agg.external.map((code) => (
              <li key={code}>
                <Link to={`/ixp-externo/${code}`} className="inline-block px-3 py-1.5 rounded border border-gray-200 bg-white text-primario-700 text-sm hover:bg-gray-50">
                  {code}
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      )}

      <Section id="bloco-relacoes" titulo="Relações inferidas" proveniencia={{ fontes: ['lg_ixbr', 'fulltable_routeviews'], selo: 'inferido' }} {...secao}
        comoLer="Inferido do AS_PATH nos looking glasses dos PTTs e no RouteViews; não representa acordos comerciais verificados.">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <div ref={relColRef} className="overflow-hidden">
            <h3 className="text-sm font-semibold text-gray-800 mb-2">Relações IPv6</h3>
            {docs.length > 0 ? (
              <CDNRelationsGraph cdnAsns={asns} docs={docs} afi="v6" onAsnClick={(id) => navigate(`/asn/${id}`)} width={relColW} height={Math.round(relColW * 380 / 520)} />
            ) : semDocs('dados')}
          </div>
          <div className="overflow-hidden">
            <h3 className="text-sm font-semibold text-gray-800 mb-2">Relações IPv4</h3>
            {docs.length > 0 ? (
              <CDNRelationsGraph cdnAsns={asns} docs={docs} afi="v4" onAsnClick={(id) => navigate(`/asn/${id}`)} width={relColW} height={Math.round(relColW * 380 / 520)} />
            ) : semDocs('dados')}
          </div>
        </div>
      </Section>

      {pdbLinhas.length > 0 && (
        <Section id="bloco-peeringdb" titulo="PeeringDB" proveniencia={{ fontes: ['peeringdb_networks'], selo: 'fato', nota: 'autodeclarado no PeeringDB' }} {...secao}>
          <TabelaDados<LinhaPdb> rotulo="Cadastro dos ASes do grupo no PeeringDB" dados={pdbLinhas} tamanhos={[]} tamanhoPagina={100}
            colunas={[
              { accessorKey: 'asn', header: 'AS', cell: (c) => <Link to={`/asn/${c.getValue() as number}`} className="font-mono text-primario-700 hover:underline">AS{c.getValue() as number}</Link> },
              { accessorKey: 'tipo', header: 'Tipo', cell: (c) => (c.getValue() as string | null) ?? '—' },
              { accessorKey: 'trafego', header: 'Tráfego', cell: (c) => (c.getValue() as string | null) ?? '—' },
              { accessorKey: 'politica', header: 'Política', cell: (c) => (c.getValue() as string | null) ?? '—' },
              { accessorKey: 'irr', header: 'IRR AS-SET', cell: (c) => <span className="font-mono text-xs">{(c.getValue() as string | null) ?? '—'}</span> },
            ]} />
        </Section>
      )}
    </div>
    </ApresentacaoRecolhida>
  )
}
