// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useMemo, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { Link } from '../../components/layout/LinkDatado'
import { EstadoDados, ehNaoEncontrado } from '../../components/ui/EstadoDados'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto } from '../../components/ui/ResumoEmTexto'
import { useLicitacoesAbertas, useLicitacoesAbertasResumo, useModoLicitacoesAbertas } from '../../hooks/entidades/entidades'
import { palavra } from '../../lib/sintese'
import { UFS } from '../../lib/ufs'
import { fetchLicitacoesAbertas } from '../../services/api'
import type { ContratosClassificacao, FiltroLicitacoesAbertas, LicitacaoAberta, LicitacoesAbertasResumo } from '../../types/api'
import { ClasseInferida, ESFERA, rotuloClasse } from '../contratos/classes'
import { dataHoraBr, diaIsoBrasilia, FONTE_ABERTAS, fraseSituacao, linkSeguro, prazoFuturo, resumirObjeto } from './abertas'
import { ComoLerAbertas } from './ComoLerAbertas'
import { n, nomeClasse, reais2 } from './formato'
import { frasesAbertas, REGRAS_COMPRAS_ABERTAS, rotuloEsfera } from './sinteseAbertas'

/** O que a API entrega por pedido sem login; a tabela mostra 50 de início e a cada "mostrar mais". */
export const ABERTAS_POR_PEDIDO = 100
export const ABERTAS_VISIVEIS = 50
const CLASSES_FORA = new Set(['fora_telecom', 'nao_classificada'])
const ESFERAS_FILTRO = ['federal', 'estadual', 'municipal', 'distrital']
const campo = 'rounded border border-gray-300 bg-white px-2 py-1 text-sm'

/** Os filtros vêm da URL (link compartilhável); valor que não é de nenhuma opção conhecida é ignorado. */
function lerFiltro(p: URLSearchParams): FiltroLicitacoesAbertas {
  const uf = (p.get('uf') ?? '').toUpperCase()
  const grupo = p.get('grupo')
  const classe = p.get('classe') ?? ''
  const esfera = p.get('esfera') ?? ''
  return {
    uf: uf in UFS ? uf : undefined,
    grupo: grupo === 'conectividade' ? 'conectividade' : undefined,
    classe: /^[a-z0-9_]+$/.test(classe) ? classe : undefined,
    esfera: ESFERAS_FILTRO.includes(esfera) ? esfera : undefined,
  }
}

function Filtros({ filtro, classificacao, aoMudar }: { filtro: FiltroLicitacoesAbertas; classificacao: ContratosClassificacao; aoMudar: (k: string, v: string) => void }) {
  const classes = Object.entries(classificacao.classes).filter(([id]) => !CLASSES_FORA.has(id))
  return (
    <form className="flex flex-wrap items-end gap-3" aria-label="Filtros das licitações com propostas em aberto" onSubmit={(e) => e.preventDefault()} data-testid="abertas-filtros">
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">UF do órgão</span>
        <select className={campo} value={filtro.uf ?? ''} onChange={(e) => aoMudar('uf', e.target.value)}>
          <option value="">Todas as UFs</option>
          {Object.entries(UFS).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')).map(([sigla, nome]) => <option key={sigla} value={sigla}>{nome}</option>)}
        </select>
      </label>
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Grupo de serviços</span>
        <select className={campo} value={filtro.grupo ?? ''} onChange={(e) => aoMudar('grupo', e.target.value)}>
          <option value="">Todas as de telecomunicações</option>
          <option value="conectividade">Só conectividade</option>
        </select>
      </label>
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Classe de serviço (inferida)</span>
        <select className={campo} value={filtro.classe ?? ''} onChange={(e) => aoMudar('classe', e.target.value)}>
          <option value="">Todas as classes</option>
          {classes.map(([id, rotulo]) => <option key={id} value={id}>{rotulo}</option>)}
        </select>
      </label>
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Esfera do órgão</span>
        <select className={campo} value={filtro.esfera ?? ''} onChange={(e) => aoMudar('esfera', e.target.value)}>
          <option value="">Todas as esferas</option>
          {ESFERAS_FILTRO.map((e) => <option key={e} value={e}>{rotuloEsfera(e)}</option>)}
        </select>
      </label>
    </form>
  )
}

/**
 * Valor estimado da linha. O valor total que o órgão informou vale sempre; sem ele, e com os itens já lidos, a soma dos valores estimados dos itens aparece rotulada como tal
 * (não é o valor total informado). Sem nenhum dos dois, "não informado", que não é zero. A nota diz quantos itens são sigilosos, quando houver.
 */
function ValorEstimado({ l }: { l: LicitacaoAberta }) {
  const sig = l.itens_sigilosos ?? 0
  const nota = sig > 0
    ? <span className="block text-gray-600" data-testid="abertas-itens-sigilosos">{n(sig)} {palavra(sig, 'item sigiloso', 'itens sigilosos')}{l.itens_total != null ? ` de ${n(l.itens_total)}` : ''}</span>
    : null
  if (l.valor_estimado != null) return <>{reais2(l.valor_estimado)}{nota}</>
  if (l.valor_estimado_itens != null) return <><span data-testid="abertas-soma-itens">soma dos itens: {reais2(l.valor_estimado_itens)}</span>{nota}</>
  return <><span className="text-gray-600">não informado</span>{nota}</>
}

function Origem({ l }: { l: LicitacaoAberta }) {
  const href = linkSeguro(l.link_origem)
  if (!href) return <span className="text-gray-600">sem link informado</span>
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className="text-primario-700 hover:underline">
      ver no sistema de origem<span className="sr-only"> (abre em outra aba)</span>
    </a>
  )
}

/**
 * A tabela de licitações do filtro, na ordem da API (encerramento das propostas, do mais próximo para o mais distante). O primeiro pedido traz até 100 (o que a API entrega sem login) e
 * a tabela mostra 50; "Mostrar mais" revela as já carregadas e, passando delas, o pedido seguinte (offset > 0) exige login: o 401 abre o modal e a tabela segue como estava.
 * No estado atual, a tela esconde pelo relógio do navegador as linhas cujo prazo já passou e diz quantas escondeu; na cópia datada mostra como estava e avisa que é histórico.
 */
function ListaAbertas({ filtro, classificacao, data }: { filtro: FiltroLicitacoesAbertas; classificacao: ContratosClassificacao; data: string | null }) {
  const modo = useModoLicitacoesAbertas()
  const q = useLicitacoesAbertas(filtro, ABERTAS_POR_PEDIDO)
  const [extras, setExtras] = useState<LicitacaoAberta[]>([])
  const [visiveis, setVisiveis] = useState(ABERTAS_VISIVEIS)
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState<unknown>(null)
  const d = q.data
  const agora = useMemo(() => Date.now(), [d])
  if (!d) return q.isLoading ? <EstadoDados estado="carregando" /> : <EstadoDados erro={q.error} oQue="a lista de licitações com propostas em aberto" mensagem="Ainda não há leitura das licitações com propostas em aberto." />
  const carregadas = [...d.licitacoes, ...extras]
  const vigentes = modo.atual ? carregadas.filter((l) => prazoFuturo(l, agora)) : carregadas
  const ocultas = carregadas.length - vigentes.length
  const mostradas = vigentes.slice(0, visiveis)
  const aCarregar = Math.max(0, d.total - carregadas.length)

  async function carregarMais() {
    setCarregando(true)
    setErro(null)
    try {
      const p = await fetchLicitacoesAbertas(filtro, { date: modo.date, limit: ABERTAS_POR_PEDIDO, offset: carregadas.length })
      setExtras((e) => [...e, ...p.licitacoes])
      setVisiveis((v) => v + ABERTAS_VISIVEIS)
    } catch (e) {
      setErro(e)   // 401: o modal de login já abriu; a tabela continua com o que tinha
    } finally {
      setCarregando(false)
    }
  }

  return (
    <section className="space-y-2" aria-labelledby="abertas-lista-titulo" data-testid="abertas-lista">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h3 id="abertas-lista-titulo" className="text-sm font-semibold text-gray-800">Licitações com propostas em aberto</h3>
        <ClasseInferida />
      </div>
      <p className="max-w-[80ch] text-sm text-gray-700" data-testid="abertas-ordem">
        Em ordem da data e hora em que termina o recebimento de propostas, da mais próxima para a mais distante, e depois pelo número de controle do PNCP. A tabela não ordena por valor.
        Na coleta, {n(d.total)} {palavra(d.total, 'licitação atende', 'licitações atendem')} a estes filtros.
      </p>
      {!modo.atual && (
        <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="abertas-historico">
          Esta é a cópia do snapshot de {data}, uma lista histórica: mostra as licitações como estavam na coleta daquela data, e os prazos da tabela podem já ter passado.
          Para a coleta mais recente, escolha o snapshot mais recente.
        </p>
      )}
      {ocultas > 0 && (
        <p className="max-w-[80ch] text-sm text-gray-700" data-testid="abertas-ocultas">
          {n(ocultas)} {palavra(ocultas, 'licitação da última coleta ficou', 'licitações da última coleta ficaram')} fora da tabela porque o prazo de propostas já passou, pelo relógio deste navegador.
          A situação delas pode ter mudado desde a coleta.
        </p>
      )}
      {mostradas.length === 0 ? <EstadoDados estado="vazio" mensagem="Nenhuma licitação com recebimento de propostas até data futura com estes filtros, na última coleta." /> : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs">
            <caption className="sr-only">Licitações de telecomunicações com recebimento de propostas até data futura, da data de encerramento mais próxima para a mais distante</caption>
            <thead className="text-gray-600"><tr>
              <th scope="col" className="px-2 py-1 text-left">Propostas até</th>
              <th scope="col" className="px-2 py-1 text-left">Órgão</th>
              <th scope="col" className="px-2 py-1 text-left">Município e UF</th>
              <th scope="col" className="px-2 py-1 text-left">Esfera</th>
              <th scope="col" className="px-2 py-1 text-left">Modalidade</th>
              <th scope="col" className="px-2 py-1 text-left">Classe de serviço (inferida)</th>
              <th scope="col" className="px-2 py-1 text-left">Objeto</th>
              <th scope="col" className="px-2 py-1 text-right">Valor estimado</th>
              <th scope="col" className="px-2 py-1 text-left">Origem</th>
              <th scope="col" className="px-2 py-1 text-left">Número de controle no PNCP</th>
            </tr></thead>
            <tbody className="divide-y divide-gray-100">
              {mostradas.map((l) => (
                <tr key={l.numero_controle} data-testid="abertas-linha">
                  <th scope="row" className="whitespace-nowrap px-2 py-1 text-left font-normal tabular-nums">{dataHoraBr(l.encerramento_propostas)}</th>
                  <td className="px-2 py-1">{l.orgao ?? '—'}</td>
                  <td className="px-2 py-1">{l.municipio ? `${l.municipio}${l.uf ? `/${l.uf}` : ''}` : (l.uf ?? '—')}</td>
                  <td className="px-2 py-1">{l.esfera ? rotuloEsfera(l.esfera) : '—'}</td>
                  <td className="px-2 py-1">{l.modalidade ?? '—'}{l.srp === true && <span className="block text-gray-600">registro de preço</span>}</td>
                  <td className="px-2 py-1">{l.classe ? nomeClasse(classificacao, l.classe) : '—'}</td>
                  <td className="max-w-xs px-2 py-1" title={l.objeto ?? undefined}>{resumirObjeto(l.objeto) ?? '—'}</td>
                  <td className="whitespace-nowrap px-2 py-1 text-right tabular-nums"><ValorEstimado l={l} /></td>
                  <td className="px-2 py-1"><Origem l={l} /></td>
                  <td className="px-2 py-1 tabular-nums">{l.numero_controle}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <p className="text-xs text-gray-600" data-testid="abertas-contagem">
        {n(mostradas.length)} {palavra(mostradas.length, 'licitação mostrada', 'licitações mostradas')} de {n(d.total)}. "Não informado" quer dizer que o órgão não informou valor estimado à fonte, não que o valor seja zero.
        Município e UF são os da unidade do órgão, não os do local de prestação do serviço.
      </p>
      {erro != null && <EstadoDados erro={erro} oQue="mais licitações" />}
      {mostradas.length < vigentes.length && (
        <button type="button" onClick={() => setVisiveis((v) => v + ABERTAS_VISIVEIS)} className="text-xs font-medium text-primario-700 hover:underline">
          Mostrar mais {n(Math.min(ABERTAS_VISIVEIS, vigentes.length - mostradas.length))}
        </button>
      )}
      {mostradas.length >= vigentes.length && aCarregar > 0 && (
        <button type="button" onClick={() => { void carregarMais() }} disabled={carregando} className="text-xs font-medium text-primario-700 hover:underline disabled:opacity-50">
          {carregando ? 'Carregando…' : `Carregar mais ${n(Math.min(ABERTAS_POR_PEDIDO, aCarregar))} (${n(aCarregar)} ${palavra(aCarregar, 'restante', 'restantes')}; exige login)`}
        </button>
      )}
    </section>
  )
}

function Quebras({ d }: { d: LicitacoesAbertasResumo }) {
  const cl = d.classificacao
  const classes = d.resumo.por_classe.filter((c) => rotuloClasse(cl, c.classe))
  const ufs = [...d.resumo.por_uf].sort((a, b) => a.uf.localeCompare(b.uf, 'pt-BR'))
  return (
    <div className="grid gap-5 lg:grid-cols-2">
      <section className="space-y-1" aria-labelledby="abertas-uf-titulo">
        <h3 id="abertas-uf-titulo" className="text-sm font-semibold text-gray-800">Por UF do órgão</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs" data-testid="abertas-por-uf">
            <caption className="sr-only">Licitações com propostas em aberto por UF do órgão, em ordem alfabética da sigla</caption>
            <thead><tr className="text-gray-500">
              <th scope="col" className="py-1 pr-3 text-left">UF</th>
              <th scope="col" className="pr-3 text-right">Licitações</th>
              <th scope="col" className="pr-3 text-right">De conectividade</th>
              <th scope="col" className="text-right">Com valor estimado informado</th>
            </tr></thead>
            <tbody>
              {ufs.map((u) => (
                <tr key={u.uf} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal"><Link to={`/uf/${u.uf}?aba=qualidade#bloco-licitacoes-abertas-uf`} className="text-primario-700 hover:underline">{u.uf}</Link></th>
                  <td className="pr-3 text-right tabular-nums">{n(u.licitacoes)}</td><td className="pr-3 text-right tabular-nums">{n(u.conectividade)}</td><td className="text-right tabular-nums">{n(u.com_valor_estimado)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-gray-600">Em ordem alfabética da sigla. Cada UF abre o bloco da sua página.</p>
      </section>
      <section className="space-y-1" aria-labelledby="abertas-classe-titulo">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h3 id="abertas-classe-titulo" className="text-sm font-semibold text-gray-800">Por classe de serviço</h3>
          <ClasseInferida />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs" data-testid="abertas-por-classe">
            <caption className="sr-only">Licitações com propostas em aberto por classe de serviço</caption>
            <thead><tr className="text-gray-500">
              <th scope="col" className="py-1 pr-3 text-left">Classe</th>
              <th scope="col" className="pr-3 text-right">Licitações</th>
              <th scope="col" className="text-right">Com valor estimado informado</th>
            </tr></thead>
            <tbody>
              {classes.map((c) => (
                <tr key={c.classe} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal">{rotuloClasse(cl, c.classe)}</th>
                  <td className="pr-3 text-right tabular-nums">{n(c.licitacoes)}</td><td className="text-right tabular-nums">{n(c.com_valor_estimado)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-gray-600">As classes seguem a ordem publicada com os dados, não uma ordem de tamanho.</p>
      </section>
    </div>
  )
}

/**
 * Aba "Em aberto" de Compras públicas (`/licitacoes/abertas`): licitações de telecomunicações com recebimento de propostas até data futura, segundo a última coleta do PNCP.
 * A frase de situação fica sempre no topo. Cartões, resumo em texto e "Como ler" recolhido, filtros na URL (UF, grupo, classe, esfera), a tabela por prazo de encerramento
 * e as quebras por UF e por classe. Os cartões, o resumo e as quebras seguem só o filtro de UF (é o que o resumo da API aceita); a tabela segue todos.
 * Sem ordenação por valor, sem destaque de oportunidade e sem mapa.
 */
export function AbaAbertas() {
  const [params, setParams] = useSearchParams()
  const filtro = lerFiltro(params)
  const modo = useModoLicitacoesAbertas()
  const q = useLicitacoesAbertasResumo(filtro.uf, true, true)
  const d = q.data
  const mudar = (k: string, v: string) => setParams((anterior) => {
    const novo = new URLSearchParams(anterior)
    if (v) novo.set(k, v); else novo.delete(k)
    return novo
  }, { replace: true })
  if (!d) {
    if (q.isLoading) return <EstadoDados estado="carregando" />
    return ehNaoEncontrado(q.error)
      ? <EstadoDados estado="sem-dado" mensagem="Ainda não há leitura das licitações com propostas em aberto." />
      : <EstadoDados erro={q.error} oQue="as licitações com propostas em aberto" />
  }
  const t = d.resumo.total
  const dia = diaIsoBrasilia(d.coletado_em)
  const escopo = filtro.uf ? `UF ${filtro.uf}` : 'Brasil'
  return (
    <div className="space-y-5 text-sm" data-testid="compras-abertas">
      <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="abertas-situacao">
        {fraseSituacao(d.coletado_em)}
      </p>
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerAbertas d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="abertas-kpis">
          <Kpi rotulo="Licitações de telecomunicações com propostas até data futura" valor={n(t.licitacoes)} selo="inferido" fonte={FONTE_ABERTAS} dataRef={dia}
            referencia={`${escopo}, na coleta`}
            explicacao="Contratações do PNCP com a classe principal de telecomunicações, situação divulgada e recebimento de propostas até depois da coleta. A classe vem de regras automáticas sobre o texto do objeto." />
          <Kpi rotulo="Das quais, de conectividade" valor={n(t.conectividade)} selo="inferido" fonte={FONTE_ABERTAS} dataRef={dia}
            referencia={`${escopo}, na coleta`}
            explicacao="Licitações em que o objeto foi lido como uma das classes de conectividade: Internet dedicada, banda larga, acesso à Internet, transporte de dados, trânsito IP ou satélite." />
          <Kpi rotulo="Com valor estimado informado" valor={n(t.com_valor_estimado)} selo="fato" fonte="PNCP, valor total estimado informado pelo órgão" dataRef={dia}
            referencia={`${n(t.sem_valor_estimado)} sem valor informado`}
            explicacao="Licitações cujo órgão informou o valor total estimado. Valor não informado não é valor zero, e a soma só poderia ser feita sobre as que informam." />
          <Kpi rotulo="UFs com ao menos uma licitação" valor={n(d.resumo.por_uf.length)} selo="inferido" fonte={FONTE_ABERTAS} dataRef={dia}
            referencia="UF do órgão, não do local do serviço"
            explicacao="UFs do órgão que publicou a licitação, entre as licitações do recorte de telecomunicações." />
        </div>
        <ResumoEmTexto frases={frasesAbertas(d, filtro.uf)} regras={REGRAS_COMPRAS_ABERTAS} snapshot={d.snapshot_date}
          notaComoLer="Os números são contagens do que o PNCP trazia na coleta, com a classe de serviço inferida por regra." />
      </GrupoFontes>

      <div className="space-y-2">
        <Filtros filtro={filtro} classificacao={d.classificacao} aoMudar={mudar} />
        <p className="text-xs text-gray-600">Os cartões, o resumo e as quebras seguem o filtro de UF; a tabela segue todos os filtros. O endereço da página guarda os filtros, para compartilhar.</p>
      </div>

      <ListaAbertas key={`${JSON.stringify(filtro)}|${modo.atual ? 'atual' : modo.date}`} filtro={filtro} classificacao={d.classificacao} data={d.snapshot_date ?? null} />

      <Quebras d={d} />
    </div>
  )
}
