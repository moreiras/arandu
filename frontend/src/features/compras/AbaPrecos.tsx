// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useEffect, useMemo, useState } from 'react'
import { ComoLer } from '../../components/ui/ComoLer'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto } from '../../components/ui/ResumoEmTexto'
import { useContratosClassificacao, useContratosPrecos } from '../../hooks/entidades/entidades'
import { palavra } from '../../lib/sintese'
import { UFS } from '../../lib/ufs'
import type { FiltroPrecos } from '../../services/api'
import type { ContratosPrecos, FormaCompra, OrigemCompras, PrecosAgregado, PrecosFunil } from '../../types/api'
import { SeloMarca } from '../../components/ui/SeloMarca'
import { ComoLerPrecos } from './ComoLerCompras'
import { FONTE_PRECOS, FONTE_PRECOS_PNCP, motivoSemEstatistica, n, nomeClasse, pct0, reais2, ROTULO_FORMA } from './formato'
import { dataMaisAntigaLida, FraseOrigem, SeletorOrigem, useOrigemCompras } from './origem'
import { PrecosObservacoes } from './PrecosObservacoes'
import { frasesPrecos, REGRAS_COMPRAS_PRECOS, REGRAS_COMPRAS_PRECOS_PNCP } from './sinteseCompras'

type Recorte = 'brasil' | 'regiao' | 'uf'

const ETAPAS: Record<keyof PrecosFunil, string> = {
  lidos: 'Itens lidos',
  e_link: 'Itens que são link de acesso',
  com_capacidade: 'Com uma capacidade em Mbps no texto',
  papel_decidido: 'Com prazo e papel da quantidade decididos',
  dentro_da_faixa: 'Com preço dentro da faixa admitida para a classe',
  utilizaveis: 'Observações utilizáveis',
}

const MOTIVOS: Record<string, string> = {
  codigo_sem_preco_por_mbps: 'Código de serviço sem preço por Mbps (por exemplo, pacote móvel)',
  nao_e_link: 'O item não é um link de acesso',
  classe_fora_de_conectividade: 'Classe de serviço fora de conectividade',
  sem_capacidade: 'Sem capacidade em Mbps no texto',
  varias_capacidades: 'Mais de uma capacidade no texto',
  preco_simbolico: 'Preço simbólico',
  prazo_desconhecido: 'Prazo desconhecido',
  quantidade_ambigua: 'Quantidade que a regra não sabe interpretar',
  fora_da_faixa: 'Preço fora da faixa admitida para a classe',
}
const FONTE_CODIGO: Record<string, string> = {
  catser_da_lista: 'Código da lista de serviços consultada',
  sem_catser: 'Sem código do catálogo de serviços (lido só pelo texto)',
  material: 'Item de material',
}
const fonteCodigo = (k: string) => FONTE_CODIGO[k] ?? k.replace(/_/g, ' ')
const motivo = (k: string) => MOTIVOS[k] ?? k.replace(/_/g, ' ')

function Filtros({ d, recorte, territorio, ano, forma, anos, aoMudar }: {
  d: ContratosPrecos; recorte: Recorte; territorio: string; ano: string; forma: FormaCompra; anos: number[]
  aoMudar: (p: Partial<{ recorte: Recorte; territorio: string; ano: string; forma: FormaCompra }>) => void
}) {
  const campo = 'rounded border border-gray-300 bg-white px-2 py-1 text-sm'
  return (
    <form className="flex flex-wrap items-end gap-3" aria-label="Filtros do preço homologado" onSubmit={(e) => e.preventDefault()} data-testid="compras-precos-filtros">
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Recorte</span>
        <select className={campo} value={recorte} onChange={(e) => aoMudar({ recorte: e.target.value as Recorte, territorio: '' })}>
          <option value="brasil">Brasil</option>
          <option value="regiao">Região</option>
          <option value="uf">UF</option>
        </select>
      </label>
      {recorte === 'regiao' && (
        <label className="text-xs text-gray-700">
          <span className="mb-0.5 block">Região do órgão comprador</span>
          <select className={campo} value={territorio} onChange={(e) => aoMudar({ territorio: e.target.value })}>
            <option value="">Escolha a região</option>
            {d.regioes.map((r) => <option key={r} value={r}>{r}</option>)}
          </select>
        </label>
      )}
      {recorte === 'uf' && (
        <label className="text-xs text-gray-700">
          <span className="mb-0.5 block">UF do órgão comprador</span>
          <select className={campo} value={territorio} onChange={(e) => aoMudar({ territorio: e.target.value })}>
            <option value="">Escolha a UF</option>
            {Object.entries(UFS).sort((a, b) => a[1].localeCompare(b[1], 'pt-BR')).map(([sigla, nome]) => <option key={sigla} value={sigla}>{nome}</option>)}
          </select>
        </label>
      )}
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Ano da compra</span>
        <select className={campo} value={ano} onChange={(e) => aoMudar({ ano: e.target.value })}>
          <option value="">Todos os anos</option>
          {anos.map((a) => <option key={a} value={a}>{a}</option>)}
        </select>
      </label>
      <label className="text-xs text-gray-700">
        <span className="mb-0.5 block">Forma da compra</span>
        <select className={campo} value={forma} onChange={(e) => aoMudar({ forma: e.target.value as FormaCompra })}>
          {d.formas.map((f) => <option key={f} value={f}>{ROTULO_FORMA[f]}</option>)}
        </select>
      </label>
    </form>
  )
}

function TabelaFaixas({ d, linhas, classificacao, comAno }: { d: ContratosPrecos; linhas: PrecosAgregado[]; classificacao: Parameters<typeof nomeClasse>[0]; comAno: boolean }) {
  return (
    <section className="space-y-2" aria-labelledby="compras-faixas-titulo" data-testid="compras-faixas">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h3 id="compras-faixas-titulo" className="text-sm font-semibold text-gray-800">Preço por classe de serviço e faixa de capacidade</h3>
        <span className="inline-flex flex-wrap items-center gap-x-2 text-xs text-gray-700"><SeloMarca selo="inferido" legivel /><span>classe de serviço, capacidade e preço extraídos por regra</span></span>
      </div>
      <p className="max-w-[80ch] text-sm text-gray-700">
        Em reais por Mbps por mês. A estatística só aparece com ao menos {n(d.n_minimo)} observações e {n(d.compras_minimo)} compras distintas; nas demais células ficam as contagens e o motivo.
        As linhas seguem a ordem das classes e das faixas de capacidade, não uma ordem de preço.
      </p>
      {linhas.length === 0 ? <EstadoDados estado="vazio" mensagem="Nenhuma observação de preço com este filtro." /> : (
        <div className="overflow-x-auto">
          <table className="min-w-full text-xs">
            <caption className="sr-only">Preço homologado por Mbps por mês, por classe de serviço e faixa de capacidade: observações, compras distintas, mínimo, primeiro quartil, mediana, terceiro quartil e máximo</caption>
            <thead className="text-gray-600"><tr>
              <th scope="col" className="px-2 py-1 text-left">Classe de serviço</th>
              <th scope="col" className="px-2 py-1 text-left">Faixa de capacidade</th>
              {comAno && <th scope="col" className="px-2 py-1 text-right">Ano</th>}
              <th scope="col" className="px-2 py-1 text-right">Observações</th>
              <th scope="col" className="px-2 py-1 text-right">Compras</th>
              <th scope="col" className="px-2 py-1 text-right">Mínimo</th>
              <th scope="col" className="px-2 py-1 text-right">P25</th>
              <th scope="col" className="px-2 py-1 text-right">Mediana</th>
              <th scope="col" className="px-2 py-1 text-right">P75</th>
              <th scope="col" className="px-2 py-1 text-right">Máximo</th>
            </tr></thead>
            <tbody className="divide-y divide-gray-100">
              {linhas.map((a) => {
                const p = a.preco_mbps_mes
                const faixa = d.faixas_capacidade.find((f) => f.id === a.faixa_capacidade)?.rotulo ?? a.faixa_capacidade
                return (
                  <tr key={`${a.classe}|${a.faixa_capacidade}|${a.ano}|${a.forma}`} data-testid="compras-faixa-linha">
                    <th scope="row" className="px-2 py-1 text-left font-normal">{nomeClasse(classificacao, a.classe)}</th>
                    <td className="px-2 py-1">{faixa}</td>
                    {comAno && <td className="px-2 py-1 text-right tabular-nums">{a.ano ?? '—'}</td>}
                    <td className="px-2 py-1 text-right tabular-nums">{n(a.n)}</td>
                    <td className="px-2 py-1 text-right tabular-nums">{n(a.compras)}</td>
                    {p ? (
                      <>
                        <td className="px-2 py-1 text-right tabular-nums">{reais2(p.minimo)}</td>
                        <td className="px-2 py-1 text-right tabular-nums">{reais2(p.p25)}</td>
                        <td className="px-2 py-1 text-right tabular-nums">{reais2(p.mediana)}</td>
                        <td className="px-2 py-1 text-right tabular-nums">{reais2(p.p75)}</td>
                        <td className="px-2 py-1 text-right tabular-nums">{reais2(p.maximo)}</td>
                      </>
                    ) : (
                      <td colSpan={5} className="px-2 py-1 text-left text-gray-600" data-testid="compras-sem-estatistica">
                        Sem estatística: {motivoSemEstatistica(a.sem_estatistica_por, d.n_minimo, d.compras_minimo)}
                      </td>
                    )}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}

function Funil({ d }: { d: ContratosPrecos }) {
  const etapas = [...d.metodo.etapas, 'utilizaveis' as const]
  const ordem = Object.keys(d.descartes).sort((a, b) => {
    const ia = d.metodo.etapas.indexOf((d.metodo.motivos[a] ?? '') as keyof PrecosFunil)
    const ib = d.metodo.etapas.indexOf((d.metodo.motivos[b] ?? '') as keyof PrecosFunil)
    return ia - ib || a.localeCompare(b)
  })
  const foraClasse = Object.entries(d.fora_da_faixa_por_classe ?? {})
  return (
    <ComoLer titulo="Funil e descartes: quanto do que foi lido virou observação" testId="compras-funil">
      <p>Cada etapa conta os itens que chegaram até ela. Item que a regra não sabe ler sai do funil e entra na lista de descartes com o motivo.</p>
      <div className="overflow-x-auto">
        <table className="w-full max-w-xl text-xs">
          <caption className="sr-only">Funil de aproveitamento dos itens lidos</caption>
          <thead><tr className="text-gray-500"><th scope="col" className="py-1 pr-3 text-left">Etapa</th><th scope="col" className="text-right">Itens</th></tr></thead>
          <tbody>
            {etapas.map((e) => (
              <tr key={e} className="border-t border-gray-100">
                <th scope="row" className="py-1 pr-3 text-left font-normal">{ETAPAS[e] ?? e}</th>
                <td className="text-right tabular-nums">{n(d.funil[e])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {ordem.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full max-w-xl text-xs" data-testid="compras-descartes">
            <caption className="sr-only">Itens descartados, por motivo</caption>
            <thead><tr className="text-gray-500"><th scope="col" className="py-1 pr-3 text-left">Motivo do descarte</th><th scope="col" className="text-right">Itens</th></tr></thead>
            <tbody>
              {ordem.map((k) => (
                <tr key={k} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal">{motivo(k)}</th>
                  <td className="text-right tabular-nums">{n(d.descartes[k])}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {foraClasse.length > 0 && <p>Preço fora da faixa, por classe: {foraClasse.map(([c, v]) => `${nomeClasse(null, c)}, ${n(v)}`).join('; ')}.</p>}
      {d.observacoes_por_plataforma && (
        <div className="overflow-x-auto">
          <table className="w-full max-w-xl text-xs" data-testid="compras-observacoes-por-plataforma">
            <caption className="sr-only">Observações de preço utilizáveis, por plataforma que enviou a contratação ao PNCP</caption>
            <thead><tr className="text-gray-500"><th scope="col" className="py-1 pr-3 text-left">Plataforma</th><th scope="col" className="text-right">Observações utilizáveis</th></tr></thead>
            <tbody>
              <tr className="border-t border-gray-100"><th scope="row" className="py-1 pr-3 text-left font-normal">Pelo Compras.gov.br</th><td className="text-right tabular-nums">{n(d.observacoes_por_plataforma.via_compras_gov)}</td></tr>
              <tr className="border-t border-gray-100"><th scope="row" className="py-1 pr-3 text-left font-normal">Por outras plataformas</th><td className="text-right tabular-nums">{n(d.observacoes_por_plataforma.outras_plataformas)}</td></tr>
              <tr className="border-t border-gray-100"><th scope="row" className="py-1 pr-3 text-left font-normal">Plataforma não identificada</th><td className="text-right tabular-nums">{n(d.observacoes_por_plataforma.desconhecida)}</td></tr>
            </tbody>
          </table>
        </div>
      )}
      {d.funil_por_codigo && d.funil_por_codigo.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full text-xs" data-testid="compras-funil-codigos">
            <caption className="sr-only">Funil por código do catálogo de serviços</caption>
            <thead><tr className="text-gray-500">
              <th scope="col" className="py-1 pr-3 text-left">Código do catálogo de serviços</th>
              {etapas.map((e) => <th key={e} scope="col" className="pr-3 text-right">{ETAPAS[e]}</th>)}
            </tr></thead>
            <tbody>
              {d.funil_por_codigo.map((c) => (
                <tr key={`${c.fonte_codigo ?? ''}|${c.codigo_catser ?? ''}`} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal">
                    {c.codigo_catser != null ? `${c.codigo_catser}, ${c.nome_catser ?? ''}` : (c.fonte_codigo ? fonteCodigo(c.fonte_codigo) : 'Sem código')}
                    {c.codigo_catser != null && c.fonte_codigo && <span className="block text-gray-600">{fonteCodigo(c.fonte_codigo)}</span>}
                  </th>
                  {etapas.map((e) => <td key={e} className="pr-3 text-right tabular-nums">{n(c[e])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </ComoLer>
  )
}

function NaoAfirma({ d }: { d: ContratosPrecos }) {
  return (
    <section className="space-y-2" aria-labelledby="compras-nao-afirma-titulo" data-testid="compras-nao-afirma">
      <h3 id="compras-nao-afirma-titulo" className="text-sm font-semibold text-gray-800">O que estes números não dizem</h3>
      <p className="max-w-[80ch] text-sm text-gray-700">
        Os números não dizem se o valor foi adequado nem o que empresas privadas pagam pelo mesmo serviço. Prazo, nível de serviço, última milha, instalação, equipamento e impostos podem estar
        embutidos no preço mensal, e a UF é a do órgão comprador, não a da entrega.
      </p>
      {d.nao_afirma.length > 0 && (
        <ComoLer titulo={`Tudo o que estes números não permitem afirmar (${n(d.nao_afirma.length)})`} testId="compras-nao-afirma-detalhe">
          <ul className="list-disc space-y-1 pl-5">{d.nao_afirma.map((t) => <li key={t}>{t}</li>)}</ul>
        </ComoLer>
      )}
    </section>
  )
}

const ESTADO_VAZIO_PNCP = 'Ainda há poucas observações: o histórico do PNCP está em construção.'

/**
 * Aba "Preços" de Compras públicas: o seletor de origem (Compras.gov.br, o padrão, ou PNCP de todas as plataformas) e, abaixo, o conteúdo da origem. O seletor fica aqui, que não é
 * remontado ao trocar de origem, para o foco do teclado não se perder; o conteúdo é remontado (`key`) e volta aos filtros iniciais.
 */
export function AbaPrecos() {
  const [origem, escolher] = useOrigemCompras()
  return (
    <div className="space-y-5" data-testid="compras-precos-aba">
      <SeletorOrigem origem={origem} aoEscolher={escolher} />
      <PrecosConteudo key={origem} origem={origem} />
    </div>
  )
}

/**
 * Conteúdo da aba "Preços" de uma origem: preço homologado em contratações públicas realizadas no Compras.gov.br (ou publicadas no PNCP), em R$ por Mbps por mês, extraído por regra do texto do item.
 * Filtros por recorte, ano e forma (compra firme é o padrão; registro de preço não é despesa). Tabela de faixas com estatística só acima dos mínimos publicados, funil e
 * descartes recolhidos, dispersão e observações na ordem da API. Sem média, sem ranking e sem ordenação por preço.
 */
function PrecosConteudo({ origem }: { origem: OrigemCompras }) {
  const pncp = origem === 'pncp'
  const [recorte, setRecorte] = useState<Recorte>('brasil')
  const [territorio, setTerritorio] = useState('')
  const [ano, setAno] = useState('')
  const [forma, setForma] = useState<FormaCompra>('compra_firme')
  const [anos, setAnos] = useState<number[]>([])
  const efetivo: Recorte = recorte !== 'brasil' && territorio ? recorte : 'brasil'
  const filtro = useMemo<FiltroPrecos>(() => ({ recorte: efetivo, territorio: efetivo === 'brasil' ? undefined : territorio, forma, ano: ano ? Number(ano) : undefined }), [efetivo, territorio, forma, ano])
  const q = useContratosPrecos(filtro, origem)
  const cl = useContratosClassificacao(true)
  const d = q.data
  // Os anos da lista vêm das respostas sem filtro de ano; ao filtrar por um ano a lista não encolhe.
  useEffect(() => {
    if (!d || ano) return
    const vistos = d.agregados.flatMap((a) => (a.ano != null ? [a.ano] : []))
    setAnos((atual) => [...new Set([...atual, ...vistos])].sort((a, b) => b - a))
  }, [d, ano])
  const linhas = useMemo(() => {
    if (!d) return []
    const classes = Object.keys(cl.data?.classes ?? {})
    const rank = (c: string) => (classes.indexOf(c) + 1 || 999)
    const faixas = d.faixas_capacidade.map((f) => f.id)
    return [...d.agregados].sort((a, b) => rank(a.classe) - rank(b.classe) || a.classe.localeCompare(b.classe) || faixas.indexOf(a.faixa_capacidade) - faixas.indexOf(b.faixa_capacidade) || (b.ano ?? 0) - (a.ano ?? 0))
  }, [d, cl.data])
  if (!d) {
    return (
      <div className="space-y-5 text-sm" data-testid="compras-precos">
        <FraseOrigem origem={origem} />
        {q.isLoading ? <EstadoDados estado="carregando" /> : <EstadoDados erro={q.error} oQue="o preço homologado por Mbps" mensagem={pncp ? 'Este snapshot ainda não tem a leitura de preços do PNCP de todas as plataformas.' : 'Este snapshot não tem este dado.'} />}
      </div>
    )
  }
  const f = d.funil
  const fonte = pncp ? FONTE_PRECOS_PNCP : FONTE_PRECOS
  const dataRef = d.fonte.consultado_em
  const plataformas = d.observacoes_por_plataforma
  // Com o histórico do PNCP no começo, pode não haver observação alguma: a aba mostra o funil e a frase, sem tabela vazia nem erro.
  const poucas = pncp && d.observacoes < d.n_minimo
  const nenhuma = pncp && d.observacoes === 0
  const aoMudar = (p: Partial<{ recorte: Recorte; territorio: string; ano: string; forma: FormaCompra }>) => {
    if (p.recorte !== undefined) setRecorte(p.recorte)
    if (p.territorio !== undefined) setTerritorio(p.territorio)
    if (p.ano !== undefined) setAno(p.ano)
    if (p.forma !== undefined) setForma(p.forma)
  }
  const territorioNome = efetivo === 'uf' ? (UFS[territorio] ?? territorio) : efetivo === 'regiao' ? territorio : 'Brasil'
  const comAno = !ano && new Set(d.agregados.map((a) => a.ano)).size > 1
  return (
    <div className="space-y-5 text-sm" data-testid="compras-precos">
      <FraseOrigem origem={origem} desde={pncp ? dataMaisAntigaLida(d.cobertura) : undefined} />
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerPrecos d={d} origem={origem} />}>
        <div className={`grid grid-cols-2 gap-3 ${plataformas ? 'lg:grid-cols-5' : 'lg:grid-cols-4'}`} data-testid="compras-precos-kpis">
          <Kpi rotulo="Observações de preço utilizáveis" valor={n(d.observacoes)} selo="inferido" fonte={fonte} dataRef={dataRef}
            referencia={`${n(d.observacoes_por_forma.compra_firme ?? 0)} em compra firme, ${n(d.observacoes_por_forma.registro_de_preco ?? 0)} em registro de preço`}
            explicacao="Itens de compra de que a regra extraiu um preço por Mbps por mês. É o total do snapshot, sem filtro." />
          <Kpi rotulo="Itens lidos" valor={n(f.lidos)} selo="inferido" fonte={fonte} dataRef={dataRef}
            explicacao={pncp ? 'Itens de contratações de telecomunicações publicadas no PNCP que a leitura já alcançou, antes de qualquer descarte.' : 'Itens de compra dos códigos do catálogo de serviços de comunicação de dados consultados, antes de qualquer descarte.'} />
          <Kpi rotulo="Aproveitados do que foi lido" valor={f.lidos > 0 ? pct0(f.utilizaveis / f.lidos) : '—'} selo="inferido" fonte={fonte} dataRef={dataRef}
            referencia={`${n(f.utilizaveis)} de ${n(f.lidos)} ${palavra(f.lidos, 'item', 'itens')}`}
            explicacao="Parte dos itens lidos que chegou ao fim do funil com capacidade, prazo e preço dentro da faixa admitida. Os demais foram descartados e contados." />
          <Kpi rotulo="Observações com este filtro" valor={n(d.agregados.reduce((s, a) => s + a.n, 0))} selo="inferido" fonte={fonte} dataRef={dataRef}
            referencia={`${territorioNome}, ${ano || 'todos os anos'}, ${ROTULO_FORMA[forma].toLowerCase()}`}
            explicacao="Soma das observações das células da tabela de faixas, com o recorte, o ano e a forma escolhidos." />
          {plataformas && (
            <Kpi rotulo="Observações pelo Compras.gov.br" valor={n(plataformas.via_compras_gov)} selo="inferido" fonte={fonte} dataRef={dataRef}
              referencia={`${n(plataformas.outras_plataformas)} por outras plataformas${plataformas.desconhecida > 0 ? `, ${n(plataformas.desconhecida)} sem plataforma identificada` : ''}`}
              explicacao="Observações utilizáveis de contratações que o Compras.gov.br enviou ao PNCP, ao lado das de outras plataformas. A medida de precisão da extração só existe para registros do Compras.gov.br." />
          )}
        </div>
        <ResumoEmTexto frases={frasesPrecos(d, origem)} regras={pncp ? REGRAS_COMPRAS_PRECOS_PNCP : REGRAS_COMPRAS_PRECOS} snapshot={d.snapshot_date}
          notaComoLer={pncp ? 'O preço é extraído por regra do texto do item. A medida de precisão vale só para registros do Compras.gov.br; para itens de outras plataformas não há medida.' : 'O preço é extraído por regra do texto do item e a precisão foi medida em uma amostra pequena.'} />
      </GrupoFontes>

      {poucas && <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="compras-pncp-poucas">{ESTADO_VAZIO_PNCP}</p>}

      {nenhuma ? <Funil d={d} /> : <>
      <NaoAfirma d={d} />

      <Filtros d={d} recorte={recorte} territorio={territorio} ano={ano} forma={forma} anos={anos} aoMudar={aoMudar} />
      {forma === 'registro_de_preco' && (
        <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="compras-aviso-registro">
          Registro de preço é o preço registrado em ata. Não é despesa e pode nunca ser contratado. Compra firme é a contratação realizada.
        </p>
      )}
      {forma === 'compra_firme' && <p className="text-xs text-gray-600">Compra firme é a contratação realizada. O registro de preço, que é preço registrado em ata e não despesa, fica em outro filtro e não entra nesta tabela.</p>}

      <TabelaFaixas d={d} linhas={linhas} classificacao={cl.data} comAno={comAno} />

      <PrecosObservacoes key={JSON.stringify([efetivo, territorio, forma, ano])} classificacao={cl.data} origem={origem}
        filtro={{ forma, ano: ano ? Number(ano) : undefined, uf: efetivo === 'uf' ? territorio : undefined, regiao: efetivo === 'regiao' ? territorio : undefined }} />

      <Funil d={d} />
      </>}
    </div>
  )
}
