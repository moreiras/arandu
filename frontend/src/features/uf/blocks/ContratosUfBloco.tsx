// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useState } from 'react'
import { Link } from '../../../components/layout/LinkDatado'
import { EstadoDados } from '../../../components/ui/EstadoDados'
import { GrupoFontes } from '../../../components/ui/FontesEDatas'
import { Kpi } from '../../../components/ui/Kpi'
import { ResumoEmTexto } from '../../../components/ui/ResumoEmTexto'
import { useContratosPncpUf } from '../../../hooks/entidades/entidades'
import { useActiveDate } from '../../../hooks/useSnapshot'
import { palavra } from '../../../lib/sintese'
import { fetchContratosUf } from '../../../services/api'
import type { ContratosUf, ContratosUfFornecedor, ContratosUfGrupo } from '../../../types/api'
import { ClasseInferida, ESFERA, rotuloClasse } from '../../contratos/classes'
import type { BlocoProps } from '../../entidade/registry'
import { ComoLerContratosUf } from '../ContratosUfComoLer'
import type { UfCtx } from '../contexto'
import { FONTE_CONTRATOS_UF, frasesContratosUf, REGRAS_CONTRATOS_UF } from '../sinteseContratosUf'

const n = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))
const dataBr = (d?: string | null) => (d ? d.slice(0, 10).split('-').reverse().join('/') : '—')
/** Quantos fornecedores a tabela pede por vez: o que a API entrega sem login. */
export const FORNECEDORES_POR_PEDIDO = 100
const ASNS_VISIVEIS = 3
const GRUPOS_VISIVEIS = 10

const Provavel = () => (
  <span className="ml-1.5 inline-block rounded border border-gray-300 bg-gray-50 px-1 text-xs text-gray-700" title="O grupo inclui pelo menos uma ligação de grau provável.">vínculo provável</span>
)

function Asns({ asns }: { asns: number[] }) {
  if (asns.length === 0) return <>—</>
  const visiveis = asns.slice(0, ASNS_VISIVEIS)
  const resto = asns.length - visiveis.length
  return (
    <>
      {visiveis.map((a, i) => <span key={a}>{i > 0 && ', '}<Link to={`/asn/${a}`} className="text-primario-700 hover:underline">AS{a}</Link></span>)}
      {resto > 0 && <span className="text-gray-600"> e mais {n(resto)}</span>}
    </>
  )
}

function Ptts({ ptts }: { ptts: string[] }) {
  if (ptts.length === 0) return <>—</>
  return <>{ptts.map((p, i) => <span key={p}>{i > 0 && ', '}<Link to={`/ixp/${p}`} className="font-mono text-primario-700 hover:underline">{p.toUpperCase()}</Link></span>)}</>
}

/** O grupo não traz nome na resposta: usa a empresa fornecedora já carregada que pertence a ele e diz quantas outras o grupo tem. */
function nomeGrupo(g: ContratosUfGrupo, fornecedores: ContratosUfFornecedor[]): string {
  const f = fornecedores.find((x) => x.grupo_id === g.grupo_id)
  if (!f) return 'Grupo econômico'
  const outras = g.empresas - 1
  return `Grupo de ${f.empresa}${outras > 0 ? ` e mais ${n(outras)} ${palavra(outras, 'empresa', 'empresas')}` : ''}`
}

function TabelaGrupos({ d, fornecedores }: { d: ContratosUf; fornecedores: ContratosUfFornecedor[] }) {
  const [todos, setTodos] = useState(false)
  if (d.grupos.length === 0) return null
  const grupos = todos ? d.grupos : d.grupos.slice(0, GRUPOS_VISIVEIS)
  return (
    <section className="space-y-2" aria-labelledby="contratos-uf-grupos-titulo" data-testid="contratos-uf-grupos">
      <h3 id="contratos-uf-grupos-titulo" className="text-sm font-semibold text-gray-800">Grupos econômicos entre os fornecedores</h3>
      <p className="max-w-[80ch] text-sm text-gray-700">
        Grupos com mais de uma empresa, ou com membros que não aparecem como fornecedores na UF. Cada grupo é inferido e as colunas "só vínculos fortes" refazem a conta
        sem as ligações de grau provável.
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-full text-xs">
          <caption className="sr-only">Grupos econômicos com fornecedores de telecomunicações nos órgãos da UF</caption>
          <thead className="text-gray-600"><tr>
            <th scope="col" className="px-2 py-1 text-left">Grupo</th>
            <th scope="col" className="px-2 py-1 text-right">Empresas fornecedoras</th>
            <th scope="col" className="px-2 py-1 text-right">Contratações de conectividade</th>
            <th scope="col" className="px-2 py-1 text-right">Contratações de telecomunicações</th>
            <th scope="col" className="px-2 py-1 text-right">Órgãos</th>
            <th scope="col" className="px-2 py-1 text-right">Empresas, só vínculos fortes</th>
            <th scope="col" className="px-2 py-1 text-right">Conectividade, só vínculos fortes</th>
            <th scope="col" className="px-2 py-1 text-right">Telecomunicações, só vínculos fortes</th>
            <th scope="col" className="px-2 py-1 text-right">Órgãos, só vínculos fortes</th>
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {grupos.map((g) => (
              <tr key={g.grupo_id}>
                <th scope="row" className="px-2 py-1 text-left font-normal">
                  <Link to={`/grupo/${g.grupo_id}`} className="text-primario-700 hover:underline">{nomeGrupo(g, fornecedores)}</Link>
                  {g.vinculo_provavel && <Provavel />}
                </th>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.empresas)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.contratacoes_conectividade)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.contratacoes_telecom)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.orgaos)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.fortes.empresas)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.fortes.contratacoes_conectividade)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.fortes.contratacoes_telecom)}</td>
                <td className="px-2 py-1 text-right tabular-nums">{n(g.fortes.orgaos)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {d.grupos.length > GRUPOS_VISIVEIS && (
        <button type="button" onClick={() => setTodos(!todos)} aria-expanded={todos} className="text-xs font-medium text-primario-700 hover:underline">
          {todos ? 'Mostrar só os primeiros grupos' : `Mostrar os ${n(d.grupos.length)} grupos`}
        </button>
      )}
    </section>
  )
}

/**
 * Contagens do PNCP (todas as plataformas) para a UF, numa linha no fim do bloco. Só o resumo: contratações homologadas de telecomunicações e de conectividade e empresas.
 * Sem leitura (204) ou com erro, a linha não aparece e o resto do bloco não muda.
 */
function LinhaPncp({ uf }: { uf: string }) {
  const q = useContratosPncpUf(uf)
  const r = q.data?.resumo
  if (!r) return null
  const t = r.contratacoes_telecom
  const c = r.contratacoes_conectividade
  const e = r.fornecedores_conectividade
  return (
    <p className="max-w-[80ch] border-t border-gray-100 pt-3 text-sm text-gray-700" data-testid="contratos-uf-pncp">
      No PNCP, em todas as plataformas, {n(t)} {palavra(t, 'contratação homologada de telecomunicações', 'contratações homologadas de telecomunicações')} de órgãos de {uf}, {n(c)} de conectividade, com {n(e)} {palavra(e, 'empresa fornecedora', 'empresas fornecedoras')} de conectividade.
      Leitura parcial, com histórico em construção; não some com os números do Compras.gov.br acima, que em parte estão contidos nestes.{' '}
      <Link to="/compras-publicas?aba=fornecedores&origem=pncp" className="font-medium text-primario-700 hover:underline">ver no PNCP, todas as plataformas</Link>
    </p>
  )
}

/**
 * Quem vende telecomunicações a órgãos públicos de uma UF (Compras.gov.br): cartões, resumo em texto, "Como ler" recolhido, quebra por classe e por esfera,
 * fornecedores em ordem alfabética (100 por vez; a partir do segundo pedido a API exige login e o modal abre pelo mecanismo padrão) e grupos econômicos.
 * Sem valor por fornecedor, sem posição e sem destaque de "maior".
 */
export function ContratosUfBloco({ dados }: BlocoProps<UfCtx>) {
  const d = dados.contratos
  const date = useActiveDate()
  const [extras, setExtras] = useState<ContratosUfFornecedor[]>([])
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState<unknown>(null)
  if (!d) return dados.contratosErro ? <EstadoDados erro={dados.contratosErro} oQue="as contratações públicas de telecomunicações da UF" /> : null
  const r = d.resumo
  const fornecedores = [...d.fornecedores, ...extras]
  const resto = Math.max(0, d.total_fornecedores - fornecedores.length)
  const classes = r.por_classe.filter((c) => rotuloClasse(d.classificacao, c.classe))
  const dataRef = d.fonte.consultado_em

  async function maisFornecedores() {
    setCarregando(true)
    setErro(null)
    try {
      const p = await fetchContratosUf(d!.uf, { date: date ?? undefined, limit: FORNECEDORES_POR_PEDIDO, offset: fornecedores.length })
      setExtras((e) => [...e, ...p.fornecedores])
    } catch (e) {
      setErro(e)   // 401: o modal de login já abriu; a tabela continua com o que tinha
    } finally {
      setCarregando(false)
    }
  }

  return (
    <div className="space-y-4 text-sm" data-testid="contratos-uf">
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerContratosUf d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="contratos-uf-kpis">
          <Kpi rotulo="Contratações de conectividade lidas" valor={n(r.contratacoes_conectividade)} selo="inferido" fonte={FONTE_CONTRATOS_UF} dataRef={dataRef}
            referencia={`${n(r.contratacoes_telecom)} em telecomunicações`}
            explicacao="Contratações realizadas no Compras.gov.br por órgãos da UF em que o objeto foi lido como Internet dedicada ou banda larga. A classe vem de regras automáticas sobre o texto do objeto." />
          <Kpi rotulo="Órgãos atendidos" valor={n(r.orgaos_conectividade)} selo="inferido" fonte={FONTE_CONTRATOS_UF} dataRef={dataRef}
            explicacao="Órgãos compradores da UF com pelo menos uma contratação de conectividade lida." />
          <Kpi rotulo="Empresas fornecedoras" valor={n(r.fornecedores_conectividade)} selo="inferido" fonte={FONTE_CONTRATOS_UF} dataRef={dataRef}
            referencia="de conectividade"
            explicacao="Empresas, contadas pelo CNPJ de matriz, com pelo menos uma contratação de conectividade de órgão da UF. A tabela abaixo lista as de qualquer classe de telecomunicações." />
          <Kpi rotulo="Grupos econômicos" valor={n(r.grupos_conectividade)} selo="inferido" fonte={FONTE_CONTRATOS_UF} dataRef={dataRef}
            referencia={`só com vínculos fortes: ${n(r.grupos_conectividade_fortes)}`}
            explicacao="Empresas fornecedoras de conectividade reunidas por grupo econômico inferido. A contagem só com vínculos fortes mostra quanto depende das ligações prováveis." />
        </div>
        <ResumoEmTexto frases={frasesContratosUf(d)} regras={REGRAS_CONTRATOS_UF} snapshot={d.snapshot_date}
          notaComoLer="Os números são contagens do que foi lido no Compras.gov.br, com a classe de serviço inferida por regra." />
      </GrupoFontes>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="space-y-1" aria-labelledby="contratos-uf-classes-titulo">
          <div className="flex flex-wrap items-baseline gap-x-3">
            <h3 id="contratos-uf-classes-titulo" className="text-sm font-semibold text-gray-800">Por classe de serviço</h3>
            <ClasseInferida />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-xs" data-testid="contratos-uf-por-classe">
              <caption className="sr-only">Contratações de telecomunicações dos órgãos da UF por classe de serviço</caption>
              <thead><tr className="text-gray-500">
                <th scope="col" className="py-1 pr-3 text-left">Classe</th>
                <th scope="col" className="pr-3 text-right">Contratações</th>
                <th scope="col" className="pr-3 text-right">Órgãos</th>
                <th scope="col" className="text-right">Empresas</th>
              </tr></thead>
              <tbody>
                {classes.map((c) => (
                  <tr key={c.classe} className="border-t border-gray-100">
                    <th scope="row" className="py-1 pr-3 text-left font-normal">{rotuloClasse(d.classificacao, c.classe)}</th>
                    <td className="pr-3 text-right tabular-nums">{n(c.contratacoes)}</td><td className="pr-3 text-right tabular-nums">{n(c.orgaos)}</td><td className="text-right tabular-nums">{n(c.fornecedores)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="space-y-1" aria-labelledby="contratos-uf-esferas-titulo">
          <h3 id="contratos-uf-esferas-titulo" className="text-sm font-semibold text-gray-800">Por esfera do órgão</h3>
          <div className="overflow-x-auto">
            <table className="w-full text-xs" data-testid="contratos-uf-por-esfera">
              <caption className="sr-only">Contratações dos órgãos da UF por esfera, como informada na fonte</caption>
              <thead><tr className="text-gray-500">
                <th scope="col" className="py-1 pr-3 text-left">Esfera</th>
                <th scope="col" className="pr-3 text-right">Telecomunicações</th>
                <th scope="col" className="pr-3 text-right">Conectividade</th>
                <th scope="col" className="pr-3 text-right">Órgãos</th>
                <th scope="col" className="text-right">Empresas</th>
              </tr></thead>
              <tbody>
                {r.por_esfera.map((e) => (
                  <tr key={e.esfera} className="border-t border-gray-100">
                    <th scope="row" className="py-1 pr-3 text-left font-normal">{ESFERA[e.esfera] ?? e.esfera}</th>
                    <td className="pr-3 text-right tabular-nums">{n(e.contratacoes_telecom)}</td><td className="pr-3 text-right tabular-nums">{n(e.contratacoes_conectividade)}</td>
                    <td className="pr-3 text-right tabular-nums">{n(e.orgaos_conectividade)}</td><td className="text-right tabular-nums">{n(e.fornecedores_conectividade)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-gray-600">Contratações em telecomunicações e em conectividade; órgãos e empresas contados na conectividade.</p>
        </section>
      </div>

      <section className="space-y-2" aria-labelledby="contratos-uf-fornecedores-titulo" data-testid="contratos-uf-fornecedores">
        <h3 id="contratos-uf-fornecedores-titulo" className="text-sm font-semibold text-gray-800">Empresas fornecedoras de telecomunicações</h3>
        <p className="max-w-[80ch] text-sm text-gray-700" data-testid="contratos-uf-ordem">
          Em ordem alfabética pelo nome da empresa. São {n(d.total_fornecedores)} {palavra(d.total_fornecedores, 'empresa', 'empresas')} com ao menos uma contratação de telecomunicações de órgão
          de {d.uf}. Os primeiros {n(FORNECEDORES_POR_PEDIDO)} abrem sem login; para ver os seguintes é preciso entrar. A tabela não traz valor por empresa.
        </p>
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs">
            <caption className="sr-only">Empresas fornecedoras de telecomunicações dos órgãos da UF, em ordem alfabética</caption>
            <thead className="text-gray-600"><tr>
              <th scope="col" className="px-2 py-1 text-left">Empresa</th>
              <th scope="col" className="px-2 py-1 text-left">ASNs</th>
              <th scope="col" className="px-2 py-1 text-left">PTTs com sessão própria</th>
              <th scope="col" className="px-2 py-1 text-right">Acessos de banda larga fixa na UF</th>
              <th scope="col" className="px-2 py-1 text-right">Contratações de conectividade</th>
              <th scope="col" className="px-2 py-1 text-right">Contratações de telecomunicações</th>
              <th scope="col" className="px-2 py-1 text-right">Órgãos</th>
              <th scope="col" className="px-2 py-1 text-right">Última contratação</th>
            </tr></thead>
            <tbody className="divide-y divide-gray-100">
              {fornecedores.map((f) => (
                <tr key={f.raiz}>
                  <th scope="row" className="px-2 py-1 text-left font-normal">
                    {f.cnpj ? <Link to={`/operadora/${f.cnpj}`} className="text-primario-700 hover:underline">{f.empresa}</Link> : f.empresa}
                    {f.vinculo_provavel && <Provavel />}
                  </th>
                  <td className="px-2 py-1"><Asns asns={f.asns} /></td>
                  <td className="px-2 py-1"><Ptts ptts={f.ptts} /></td>
                  <td className="px-2 py-1 text-right tabular-nums">{n(f.acessos_uf)}</td>
                  <td className="px-2 py-1 text-right tabular-nums">{n(f.contratacoes_conectividade)}</td>
                  <td className="px-2 py-1 text-right tabular-nums">{n(f.contratacoes_telecom)}</td>
                  <td className="px-2 py-1 text-right tabular-nums">{n(f.orgaos)}</td>
                  <td className="px-2 py-1 text-right tabular-nums">{dataBr(f.ultimo_resultado)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-gray-600" data-testid="contratos-uf-contagem">
          {n(fornecedores.length)} {palavra(fornecedores.length, 'empresa mostrada', 'empresas mostradas')} de {n(d.total_fornecedores)}. Os acessos são os declarados ao SICI (Anatel) na UF; "—" quer dizer sem declaração de banda larga fixa na UF.
        </p>
        {erro != null && <EstadoDados erro={erro} oQue="mais empresas" />}
        {resto > 0 && (
          <button type="button" onClick={() => { void maisFornecedores() }} disabled={carregando} className="text-xs font-medium text-primario-700 hover:underline disabled:opacity-50">
            {carregando ? 'Carregando…' : `Mostrar mais ${n(Math.min(FORNECEDORES_POR_PEDIDO, resto))} (${n(resto)} ${palavra(resto, 'restante', 'restantes')})`}
          </button>
        )}
      </section>

      <TabelaGrupos d={d} fornecedores={fornecedores} />

      <LinhaPncp uf={d.uf} />
    </div>
  )
}
