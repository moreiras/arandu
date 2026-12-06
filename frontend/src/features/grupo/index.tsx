// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { Link } from '../../components/layout/LinkDatado'
import { Kpi } from '../../components/ui'
import { AccessMunicipioMap } from '../../components/acessos/AccessMunicipioMap'
import { AsnBadge, OutorgaBadges } from '../../components/OutorgaBadge'
import { EtiquetaBaixada } from '../../components/EtiquetaBaixada'
import { registrarAbas, registrarBloco, type BlocoDef, type BlocoProps } from '../entidade/registry'
import { ConcorrentesBloco, SeriePosicaoBloco, UfsBloco } from './blocks/MercadoBlocos'
import { OndeAtuaGrupoBloco } from './blocks/OndeAtuaGrupoBloco'
import { RelacoesGrupoBloco } from './blocks/RelacoesGrupoBloco'
import { AsesTecnicoBloco, OutorgasMultasBloco, PttsTransitoBloco, QualidadeReclamacoesBloco } from './blocks/RegulatorioTecnicoBlocos'
import type { GrupoCtx } from './contexto'
import { SeloSA } from './SemInferenciaSA'
import { useOrdenacao } from '../../lib/ordenacao'
import { ThOrdenavel } from '../../components/ui/ThOrdenavel'
import { ComoLer } from '../../components/ui/ComoLer'
import { palavra } from '../../lib/sintese'
import { QuebraPorClasse, temQuebra } from '../contratos/classes'
import { useContratosClassificacao } from '../../hooks/entidades'
import { DESCRICAO_GRAU, listaDeTipos, resumoDoGrau, ROTULO_TIPO_LIGACAO } from './graus'
import { SeloGrau } from './SeloGrau'

const n = (v: number) => v.toLocaleString('pt-BR')
const reais = (v: number) => v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL', maximumFractionDigits: 0 })
const fmtCnpj = (c: string) => { const d = c.replace(/\D/g, ''); return d.length === 14 ? `${d.slice(0, 2)}.${d.slice(2, 5)}.${d.slice(5, 8)}/${d.slice(8, 12)}-${d.slice(12)}` : c }

const CLASSES: Record<string, string> = {
  total: 'Correspondência total: toda relação entre as empresas é de quadro de sócios idêntico ou controle exclusivo.',
  misto: 'Misto: há relações de quadro idêntico ou controle exclusivo e também de sócio em comum.',
  parcial: 'Correspondência parcial: as relações são de sócio em comum ou controle não exclusivo.',
  individual: 'Empresa individual: sem relação societária com outra empresa da base (grupo de uma empresa só).',
}

/** Quando cada tipo de ligação liga duas empresas, em uma frase. */
const DESCRICAO_TIPO: Record<keyof typeof ROTULO_TIPO_LIGACAO, string> = {
  societaria: 'sócio com participação em comum, quadro de sócios idêntico ou participação de uma empresa na outra, pelo quadro da Receita Federal.',
  gestao: 'a mesma pessoa administra as duas empresas (qualquer qualificação de administração, inclusive a diretoria e o conselho de sociedade anônima).',
  titular: 'a mesma pessoa é titular de empresário individual ou de MEI e de outra empresa, pelo documento mascarado da Receita.',
  curada: 'vínculo de controle ou participação conferido em fonte pública (fato relevante, notícia, declaração), registrado com a base e a data.',
  contato: 'e-mail, telefone ou endereço que poucas empresas usam aparece nas duas; é indício e por isso costuma ser provável.',
  dominio: 'o mesmo domínio na rede (RDAP ou PeeringDB) ou o mesmo titular do domínio.',
  site: 'o site de uma empresa publica o CNPJ da outra.',
}

const PAPEL: Record<string, string> = { titular_asn: 'titular de ASN no Registro.br', holding: 'holding sócia' }

function Composicao({ dados }: BlocoProps<GrupoCtx>) {
  const g = dados.grupo
  const membros = new Map((g.membros ?? []).map((m) => [m.cnpj_basico, m]))
  const comGrau = membros.size > 0
  const linhas = g.cnpjs.map((c) => ({ ...c, membro: membros.get(c.cnpj.slice(0, 8)) }))
  const { ordenados, props } = useOrdenacao(linhas, {
    empresa: (c) => c.empresa || c.membro?.empresa || fmtCnpj(c.cnpj), cnpj: { valor: (c) => c.cnpj, primeiro: 'asc' }, assinantes: (c) => c.assinantes, asns: (c) => c.asns?.length || null,
    ligacao: (c) => (c.membro ? listaDeTipos(c.membro.tipos.map((t) => t.tipo)) : ''), grau: (c) => (c.membro ? (c.membro.grau === 'forte' ? 0 : 1) : null),
  })
  const resumo = resumoDoGrau(g)
  const semOutorga = (g.membros ?? []).filter((m) => m.sem_outorga).length
  const extintas = (g.membros ?? []).filter((m) => m.situacao_cadastral).length
  return (
    <div className="space-y-3">
      <p className="text-sm text-gray-600">{CLASSES[g.classificacao]} O grupo reúne empresas ligadas por participação societária (quadro da Receita Federal), administração em comum, titular, contato, domínio, site ou vínculo curado, e cada empresa mostra o tipo da ligação e o grau (forte ou provável). Cada ligação entre duas empresas é direta, e o grupo reúne as empresas ligadas em cadeia, então duas empresas podem estar nele sem ligação direta entre si; <strong>só a estrutura entre empresas é mostrada</strong>.</p>
      {resumo && <p className="text-sm text-gray-800" data-testid="grupo-resumo-graus">{resumo}</p>}
      {semOutorga > 0 && <p className="text-xs text-gray-600" data-testid="grupo-sem-outorga">{n(semOutorga)} {palavra(semOutorga, 'empresa está', 'empresas estão')} no grupo sem outorga da Anatel (titular de ASN no Registro.br ou holding), por isso sem acessos declarados.</p>}
      {extintas > 0 && <p className="text-xs text-gray-600" data-testid="grupo-extintas">{n(extintas)} {palavra(extintas, 'empresa do grupo está baixada ou nula', 'empresas do grupo estão baixadas ou nulas')} na Receita Federal. Uma empresa extinta fica no grupo quando ainda tem ASN no Registro.br ou declara acessos ao SICI depois da baixa, ou quando o grupo tem pelo menos duas empresas ativas.</p>}
      <table className="w-full text-sm" aria-label="Empresas do grupo">
        <thead><tr className="text-left text-xs text-gray-500 border-b border-gray-200">
          <ThOrdenavel {...props('empresa')} className="py-1 pr-3">Empresa</ThOrdenavel>
          <ThOrdenavel {...props('cnpj')} className="pr-3">CNPJ</ThOrdenavel>
          {comGrau && <ThOrdenavel {...props('ligacao')} className="pr-3">Ligação com o grupo</ThOrdenavel>}
          {comGrau && <ThOrdenavel {...props('grau')} className="pr-3">Grau</ThOrdenavel>}
          <th scope="col" className="pr-3">Serviços</th>
          <ThOrdenavel {...props('assinantes')} alinhar="right" className="pr-3 text-right">Acessos fixos</ThOrdenavel>
          <ThOrdenavel {...props('asns')}>ASNs</ThOrdenavel>
        </tr></thead>
        <tbody>
          {ordenados.map((c) => {
            const m = c.membro
            const nome = c.empresa && c.empresa !== c.cnpj ? c.empresa : m?.empresa || fmtCnpj(c.cnpj)
            return (
              <tr key={c.cnpj} className="border-b border-gray-100 align-top" data-sem-outorga={m?.sem_outorga || undefined}>
                <td className="py-1 pr-3"><Link to={`/operadora/${c.cnpj}`} className="text-primario-600 hover:underline">{nome}</Link><EtiquetaBaixada className="ml-2" situacao={c.situacao_cadastral ?? m?.situacao_cadastral} data={c.data_situacao ?? m?.data_situacao} atividade={c.atividade_apos_baixa ?? m?.atividade_apos_baixa} />{c.grupo_inferivel === false && <SeloSA className="ml-2" />}</td>
                <td className="pr-3 font-mono text-xs text-gray-500">{fmtCnpj(c.cnpj)}</td>
                {comGrau && <td className="pr-3 text-gray-700">{m ? listaDeTipos(m.tipos.map((t) => t.tipo)) : <span className="text-gray-500">—</span>}{m?.papel && <span className="block text-xs text-gray-500">{PAPEL[m.papel] ?? m.papel}</span>}</td>}
                {comGrau && <td className="pr-3">{m ? <SeloGrau grau={m.grau} /> : <span className="text-gray-500">—</span>}</td>}
                <td className="pr-3">{m?.sem_outorga ? <span className="text-xs text-gray-500">sem outorga da Anatel</span> : <OutorgaBadges flags={c} />}</td>
                <td className="pr-3 text-right tabular-nums">{m?.sem_outorga ? <span className="text-gray-500">—</span> : n(c.assinantes)}</td>
                <td><AsnBadge asns={c.asns} /></td>
              </tr>
            )
          })}
        </tbody>
      </table>
      {comGrau && (
        <ComoLer>
          <p>Cada empresa do grupo mostra o tipo da ligação e o grau. O grau da empresa vale o da sua ligação mais fraca no melhor caminho até o núcleo do grupo: quem só se liga por vínculo provável é provável, mesmo que a ligação seguinte seja societária.</p>
          <dl className="space-y-1">
            {(Object.keys(ROTULO_TIPO_LIGACAO) as Array<keyof typeof ROTULO_TIPO_LIGACAO>).map((t) => <div key={t}><dt className="inline font-medium">{ROTULO_TIPO_LIGACAO[t]}: </dt><dd className="inline">{DESCRICAO_TIPO[t]}</dd></div>)}
          </dl>
          <ul className="space-y-1">
            {(['forte', 'provavel'] as const).map((gr) => <li key={gr} className="flex items-start gap-2"><SeloGrau grau={gr} className="mt-0.5" /><span>{DESCRICAO_GRAU[gr]}</span></li>)}
          </ul>
          <p>O que aparece aqui é só o tipo da evidência. Nome de pessoa, e-mail, telefone, endereço e documento não são mostrados.</p>
        </ComoLer>
      )}
    </div>
  )
}

function Mercado({ dados }: BlocoProps<GrupoCtx>) {
  const g = dados.grupo
  // com empresas por vínculo provável, cada soma traz ao lado o recorte só com as de vínculo forte
  const f = g.graus && g.graus.provavel > 0 ? g.somas_fortes : undefined
  const so = (v: number | undefined) => (f && v != null ? `só com vínculo forte: ${n(v)}` : undefined)
  return (
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi rotulo="Acessos fixos declarados (SICI)" valor={n(g.assinantes)} referencia={so(f?.assinantes)} selo="inferido" fonte="Anatel (SICI), soma das empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Usuários estimados (APNIC)" valor={n(g.usuarios_apnic)} referencia={so(f?.usuarios_apnic)} selo="estimado" fonte="APNIC Labs, soma dos ASNs do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Municípios com acessos" valor={n(g.municipios.length)} referencia={so(f?.municipios)} selo="inferido" fonte="Anatel (SICI), soma das empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Empresas no grupo" valor={n(g.empresas)} referencia={so(f?.empresas)} selo="inferido" fonte="Receita Federal e outros vínculos (grupo inferido)" dataRef={dados.grupo.snapshot_date} />
      </div>
      {g.municipios.length > 0 && <AccessMunicipioMap municipios={g.municipios.map((m) => ({ ...m }))} height={380} />}
      <p className="text-xs text-gray-500">Soma dos acessos declarados por todas as empresas do grupo inferido (cada acesso é fato declarado; o agrupamento é inferência); não inclui móvel. Uma empresa pode declarar em mais de um CNPJ: os acessos são por CNPJ, sem dupla contagem entre empresas do grupo.</p>
    </div>
  )
}

function Rede({ dados }: BlocoProps<GrupoCtx>) {
  const g = dados.grupo
  const porRaiz = new Set((g.asns_vinculados ?? []).filter((v) => v.vinculo === 'raiz').map((v) => v.asn))
  const provaveis = new Set((g.asns_vinculados ?? []).filter((v) => v.grau === 'provavel').map((v) => v.asn))
  return (
    <div className="space-y-2 text-sm">
      {g.asns.length ? (
        <>
          <p className="text-gray-600">{n(g.asns.length)} {g.asns.length === 1 ? 'ASN' : 'ASNs'} das empresas do grupo; {g.visibilidade_bgp ? 'ao menos um origina blocos na tabela BGP global.' : 'nenhum origina blocos na tabela BGP global neste snapshot.'}</p>
          <div className="flex flex-wrap gap-2">
            {g.asns.map((a) => <Link key={a} to={`/asn/${a}`} className="px-2.5 py-1 rounded border border-primario-200 bg-primario-50 text-primario-700 text-xs hover:bg-primario-100">AS{a}{porRaiz.has(a) && <span className="text-gray-500"> (mesma raiz, inferido)</span>}{provaveis.has(a) && <span className="text-gray-500"> (empresa de vínculo provável)</span>}</Link>)}
          </div>
          {porRaiz.size > 0 && <p className="text-xs text-gray-500">{n(porRaiz.size)} {porRaiz.size === 1 ? 'ASN está registrado' : 'ASNs estão registrados'} em outro CNPJ da mesma raiz de uma empresa do grupo (filial que não está na lista): vínculo inferido. Usuários e visibilidade contam cada ASN uma vez.</p>}
          {provaveis.size > 0 && <p className="text-xs text-gray-500">{n(provaveis.size)} {palavra(provaveis.size, 'ASN é registrado', 'ASNs são registrados')} por {palavra(provaveis.size, 'uma empresa que entra', 'empresas que entram')} no grupo por vínculo provável.</p>}
        </>
      ) : <p className="text-gray-600">Nenhuma empresa do grupo tem ASN no Registro.br, nem pelo CNPJ nem pela raiz do CNPJ.</p>}
    </div>
  )
}

function Credito({ dados }: BlocoProps<GrupoCtx>) {
  const c = dados.grupo.credito_publico
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi rotulo="Operações diretas do BNDES" valor={n(c.operacoes)} selo="inferido" fonte="BNDES, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Valor contratado" valor={reais(c.contratado)} selo="inferido" fonte="BNDES, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Valor desembolsado" valor={reais(c.desembolsado)} selo="inferido" fonte="BNDES, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Empresas com registro" valor={`${n(c.empresas_com_registro)} de ${n(dados.grupo.empresas)}`} selo="inferido" fonte="BNDES, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
      </div>
      <p className="text-xs text-gray-500">{c.natureza}.</p>
    </div>
  )
}

function Sancoes({ dados }: BlocoProps<GrupoCtx>) {
  const s = dados.grupo.sancoes
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi rotulo="Vigentes" valor={n(s.vigentes)} selo="inferido" fonte="CEIS e CNEP (CGU), empresas do grupo" dataRef={dados.grupo.snapshot_date} /><Kpi rotulo="Futuras" valor={n(s.futuras)} selo="inferido" fonte="CEIS e CNEP (CGU), empresas do grupo" dataRef={dados.grupo.snapshot_date} /><Kpi rotulo="Encerradas" valor={n(s.encerradas)} selo="inferido" fonte="CEIS e CNEP (CGU), empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Empresas com registro" valor={`${n(s.empresas_com_registro)} de ${n(dados.grupo.empresas)}`} selo="inferido" fonte="CEIS e CNEP (CGU), empresas do grupo" dataRef={dados.grupo.snapshot_date} />
      </div>
      <p className="text-xs text-gray-500">{s.natureza}. O detalhe de cada sanção está na página da empresa.</p>
    </div>
  )
}

export function GrupoContratosBloco({ dados }: BlocoProps<GrupoCtx>) {
  const c = dados.grupo.contratos
  // os rótulos das classes vêm da classificação publicada com os dados (a resposta do grupo traz só os totais)
  const { data: classificacao } = useContratosClassificacao(temQuebra(c))
  return (
    <div className="space-y-2">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Kpi rotulo="Itens publicados" valor={n(c.itens)} selo="inferido" fonte="Compras.gov.br, empresas do grupo" dataRef={dados.grupo.snapshot_date} /><Kpi rotulo="Contratações" valor={n(c.contratacoes)} selo="inferido" fonte="Compras.gov.br, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Valor homologado" valor={reais(c.valor_homologado)} selo="inferido" fonte="Compras.gov.br, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
        <Kpi rotulo="Empresas lidas no rodízio" valor={`${n(c.empresas_lidas)} de ${n(dados.grupo.empresas)}`} selo="inferido" fonte="Compras.gov.br, empresas do grupo" dataRef={dados.grupo.snapshot_date} />
      </div>
      {temQuebra(c) && <QuebraPorClasse soma={c} fortes={c.somas_fortes} classificacao={classificacao} testId="grupo-contratos-quebra" />}
      <p className="text-xs text-gray-500">{c.natureza}. Empresa ainda não lida pelo rodízio não é empresa sem contratos.</p>
    </div>
  )
}

/** Lentes da página do grupo; aba sem bloco aplicável some. */
registrarAbas('grupo', [
  { id: 'geral', rotulo: 'Visão geral', descricao: 'Composição do grupo e números-chave do mercado.' },
  { id: 'mercado', rotulo: 'Mercado', descricao: 'Posição e série de acessos, UFs onde atua, concentração e empresas presentes nos mesmos municípios.' },
  { id: 'regulatorio', rotulo: 'Regulatório', descricao: 'Outorgas, multas, qualidade, reclamações, crédito público, sanções e contratos das empresas do grupo.' },
  { id: 'tecnico', rotulo: 'Técnico', descricao: 'ASes do grupo, IPv6, validação RPKI, trânsito e presença nos PTTs.' },
  { id: 'relacoes', rotulo: 'Relações', descricao: 'Com que evidência as empresas estão ligadas: tipo da ligação e quantos sócios a sustentam (sem nome de pessoa física).' },
])

const def = (b: Omit<BlocoDef<GrupoCtx>, 'entidade'>) => registrarBloco<GrupoCtx>({ entidade: 'grupo', ...b })
def({ id: 'composicao', aba: 'geral', titulo: 'Composição do grupo', ordem: 10, depende: ['useGrupoDetalhe'], fontes: ['receita_socios', 'socios_grupos', 'registro_br', 'anatel_outorgas'], selo: 'inferido',
  nota: 'a composição é inferida (societário, gestão, titular, contato, domínio, site e vínculos curados), com o grau de cada empresa; só o tipo da evidência é mostrado, nunca nome, contato ou documento', Componente: Composicao })
def({ id: 'mercado', aba: 'geral', titulo: 'Mercado consolidado', ordem: 20, depende: ['useGrupoDetalhe'], fontes: ['anatel_sici', 'apnic_pop'], selo: 'inferido',
  nota: 'acessos declarados à Anatel (fato) somados por um agrupamento inferido do quadro societário; usuários APNIC são estimativa', Componente: Mercado })
def({ id: 'rede', aba: 'tecnico', titulo: 'Rede consolidada', ordem: 30, depende: ['useGrupoDetalhe'], fontes: ['registro_br', 'fulltable_routeviews'], selo: 'fato', Componente: Rede })
def({ id: 'credito-publico', aba: 'regulatorio', titulo: 'Crédito público (BNDES) somado', ordem: 40, depende: ['useGrupoDetalhe'], fontes: ['bndes_operacoes'], selo: 'fato',
  nota: 'soma das empresas do grupo que têm registro; ausência não é prova de que nunca houve crédito', Componente: Credito })
def({ id: 'sancoes', aba: 'regulatorio', titulo: 'Sanções (CEIS e CNEP) somadas', ordem: 50, depende: ['useGrupoDetalhe'], fontes: ['cgu_ceis_cnep'], selo: 'fato',
  nota: 'registro do órgão sancionador na data do arquivo da CGU; não é julgamento', Componente: Sancoes })
def({ id: 'contratos', aba: 'regulatorio', titulo: 'Contratos públicos (Compras.gov.br) somados', ordem: 60, depende: ['useGrupoDetalhe'], fontes: ['siasg_contratos'], selo: 'fato',
  nota: 'resultados de itens do Compras.gov.br, em rodízio de leitura; não são contratos assinados nem pagamentos', Componente: GrupoContratosBloco })

def({ id: 'serie-posicao', aba: 'mercado', titulo: 'Posição e evolução no mercado fixo', ordem: 22, depende: ['useGrupoMercado'], fontes: ['anatel_sici', 'receita_socios'], selo: 'inferido',
  nota: 'acessos declarados à Anatel (fato) somados por um agrupamento inferido do quadro societário', Componente: SeriePosicaoBloco })
def({ id: 'ufs', aba: 'mercado', titulo: 'UFs onde atua e concentração do mercado', ordem: 24, depende: ['useGrupoMercado'], fontes: ['anatel_sici', 'receita_socios'], selo: 'inferido',
  nota: 'HHI do mercado da UF com os CNPJs do mesmo grupo contados como um (inferência societária)', Componente: UfsBloco })
def({ id: 'onde-atua', aba: 'mercado', titulo: 'Onde o conjunto atua, município a município', ordem: 25, depende: ['useGrupoDetalhe'], fontes: ['anatel_sici', 'receita_socios'], selo: 'inferido',
  nota: 'acessos declarados à Anatel (fato) somados por um agrupamento inferido; parcela e HHI locais são cálculo do projeto sobre acessos declarados, não domicílios nem receita', Componente: OndeAtuaGrupoBloco })
def({ id: 'concorrentes', aba: 'mercado', titulo: 'Empresas presentes nos mesmos municípios', ordem: 26, depende: ['useGrupoMercado'], fontes: ['anatel_sici'], selo: 'fato',
  nota: 'presença conjunta nos municípios, não rivalidade', Componente: ConcorrentesBloco })
def({ id: 'outorgas-multas', aba: 'regulatorio', titulo: 'Outorgas e multas', ordem: 34, depende: ['useGrupoBloco'], fontes: ['anatel_outorgas', 'anatel_multas'], selo: 'inferido',
  nota: 'registros da Anatel somados por agrupamento inferido; multa constituída não é condenação definitiva', Componente: OutorgasMultasBloco })
def({ id: 'qualidade-reclamacoes', aba: 'regulatorio', titulo: 'Qualidade e reclamações', ordem: 36, depende: ['useGrupoBloco'], fontes: ['anatel_rqual', 'anatel_reclamacoes', 'consumidor_gov'], selo: 'inferido',
  nota: 'a ligação marca → CNPJ é curada ou por nome fantasia único; sem ranking', Componente: QualidadeReclamacoesBloco })
def({ id: 'ases-tecnico', aba: 'tecnico', titulo: 'ASes do grupo: IPv6, prefixos e RPKI', ordem: 31, depende: ['useGrupoBloco'], fontes: ['registro_br', 'fulltable_routeviews', 'rpki_collector', 'apnic_pop'], selo: 'estimado',
  nota: 'observações do looking glass e estimativa de usuários APNIC, somadas por agrupamento inferido', Componente: AsesTecnicoBloco })
def({ id: 'ptts-transito', aba: 'tecnico', titulo: 'Trânsito e presença nos PTTs', ordem: 32, depende: ['useGrupoBloco'], fontes: ['lg_ixbr', 'fulltable_routeviews'], selo: 'fato',
  nota: 'sessões diretas observadas; não mede tráfego', Componente: PttsTransitoBloco })
def({ id: 'relacoes-grupo', aba: 'relacoes', titulo: 'Ligações entre as empresas do grupo', ordem: 70, depende: ['useGrupoBloco'], fontes: ['receita_socios', 'socios_grupos'], selo: 'inferido',
  nota: 'indício societário (Receita Federal): só estrutura entre empresas e a contagem de sócios, sem nome nem CPF', Componente: RelacoesGrupoBloco })
