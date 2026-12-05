// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { formatarKm } from './areaInfluencia'
import { pctFracao } from './influencia'
import { palavra } from './sintese'
import type { AdesaoDistancia, AdesaoFaixa, AdesaoNacional, AdesaoPerfil, AdesaoPtt, AdesaoPttResumo, SituacaoAdesao } from '../types/adesao'

// Grupos com sessão própria nos PTTs, por distância: rótulos, leitura dos vetores da API e frases do resumo. Só contagens medidas na data do
// snapshot; nenhuma função aqui estima quantos grupos vão abrir sessão.

const n = (v: number) => v.toLocaleString('pt-BR')

/** As cinco situações na ordem em que a API as publica e em que as barras empilham. */
export const SITUACOES: SituacaoAdesao[] = ['com_sessao', 'por_terceiros', 'sessao_em_outro_ptt', 'em_nenhum_ptt', 'sem_asn']
/** As três situações do meio: o grupo tem ASN e não tem sessão própria neste PTT. A lista nominal só traz estas. */
export const SEM_SESSAO: SituacaoAdesao[] = ['por_terceiros', 'sessao_em_outro_ptt', 'em_nenhum_ptt']

export const ROTULO_SITUACAO: Record<SituacaoAdesao, string> = {
  com_sessao: 'Com sessão própria',
  por_terceiros: 'Sem sessão, com prefixos levados por terceiros',
  sessao_em_outro_ptt: 'Sem sessão neste PTT, com sessão em outro',
  em_nenhum_ptt: 'Com ASN, sem sessão em nenhum PTT',
  sem_asn: 'Sem ASN identificado',
}
export const ROTULO_SITUACAO_CURTO: Record<SituacaoAdesao, string> = {
  com_sessao: 'com sessão', por_terceiros: 'por terceiros', sessao_em_outro_ptt: 'sessão em outro PTT', em_nenhum_ptt: 'em nenhum PTT', sem_asn: 'sem ASN',
}
/** Explicação de cada situação no "Como ler", com um exemplo. */
export const EXPLICACAO_SITUACAO: Record<SituacaoAdesao, string> = {
  com_sessao: 'Algum ASN do grupo é vizinho direto do route server do PTT, em IPv6 ou em IPv4. Exemplo: uma operadora regional cujo ASN aparece como vizinho do route server do PTT.',
  por_terceiros: 'O grupo não tem sessão neste PTT, mas prefixos dele chegam ao PTT pelo ASN de outro participante. Exemplo: uma operadora cujos prefixos são anunciados no PTT por um provedor de trânsito que participa dele.',
  sessao_em_outro_ptt: 'Nada do grupo aparece neste PTT, mas ele tem sessão própria em outro PTT do IX.br. Exemplo: uma operadora com sessão no PTT de outra cidade, sem sessão nem prefixos neste.',
  em_nenhum_ptt: 'O grupo tem ASN, mas nenhum ASN dele é vizinho de um route server do IX.br e nenhum prefixo dele chega a este PTT. Exemplo: uma operadora com ASN próprio que anuncia só por provedores de trânsito fora do IX.br.',
  sem_asn: 'O sistema não encontra ASN do grupo. Sem ASN, não há como ver sessão nem prefixos. Exemplo: um provedor pequeno que contrata a Internet de outro e não tem número de sistema autônomo próprio. Não entra na taxa de grupos com sessão.',
}

/** Cores das situações: matizes neutros já usados na influência (sem verde nem vermelho), mais cinza para "sem ASN". As barras também têm legenda e tabela. */
export const COR_SITUACAO: Record<SituacaoAdesao, string> = {
  com_sessao: 'hsl(212, 55%, 38%)',
  por_terceiros: 'hsl(212, 45%, 74%)',
  sessao_em_outro_ptt: 'hsl(32, 65%, 62%)',
  em_nenhum_ptt: 'hsl(280, 32%, 58%)',
  sem_asn: 'hsl(0, 0%, 78%)',
}

/** Rótulos das chaves de `metodo` (texto da API) no "Como ler"; chave nova aparece com o próprio nome. */
const ROTULO_METODO_ADESAO: Record<string, string> = { unidade: 'Unidade de contagem', sessao: 'Sessão própria', distancia: 'Distância', situacoes: 'Situações', faixas: 'Faixas de distância' }
export const rotuloMetodoAdesao = (chave: string): string => ROTULO_METODO_ADESAO[chave] ?? chave.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())

/** Os limites da API como lista de frases, venham como lista ou como texto único. */
export const limitesAdesao = (l: string[] | string | null | undefined): string[] => (Array.isArray(l) ? l : l ? [l] : []).filter((x) => !!x)

/** Fonte dos números, nos cartões e frases. */
export const FONTE_ADESAO = 'Route servers do IX.br, SICI (Anatel) e grupos econômicos'

export const km = (v: number | null | undefined): string => (v == null ? '—' : formatarKm(v))

/** Rótulo de uma faixa: "até 25 km", "de 25 a 50 km", "mais de 1.600 km". */
export function rotuloFaixa(f: Pick<AdesaoFaixa, 'de_km' | 'ate_km'>): string {
  if (f.ate_km == null) return `mais de ${n(f.de_km)} km`
  if (f.de_km <= 0) return `até ${n(f.ate_km)} km`
  return `de ${n(f.de_km)} a ${n(f.ate_km)} km`
}

/** Taxa de grupos com sessão na faixa: `com_sessao / grupos` (`grupos` não inclui os sem ASN); `null` sem grupos. */
export const taxaComSessao = (f: Pick<AdesaoFaixa, 'grupos' | 'com_sessao'>): number | null => (f.grupos > 0 ? f.com_sessao / f.grupos : null)

export interface OpcoesFaixas { somenteSemSessao: boolean; incluirSemAsn: boolean }
export interface LinhaFaixa {
  rotulo: string
  contagens: Record<SituacaoAdesao, number>
  /** Grupos com ASN na faixa (denominador da taxa). */
  grupos: number
  taxa: number | null
}

/** As situações que o gráfico mostra: todas, só as três sem sessão, e com ou sem os grupos sem ASN. */
export function situacoesVisiveis(o: OpcoesFaixas): SituacaoAdesao[] {
  return SITUACOES.filter((s) => (s === 'sem_asn' ? o.incluirSemAsn : s === 'com_sessao' ? !o.somenteSemSessao : true))
}

/** Uma linha por faixa, na ordem da API; a taxa vem sempre da contagem completa, qualquer que seja o recorte do gráfico. */
export function linhasFaixas(faixas: AdesaoFaixa[] | null | undefined): LinhaFaixa[] {
  return (faixas ?? []).map((f) => ({
    rotulo: rotuloFaixa(f),
    contagens: { com_sessao: f.com_sessao, por_terceiros: f.por_terceiros, sessao_em_outro_ptt: f.sessao_em_outro_ptt, em_nenhum_ptt: f.em_nenhum_ptt, sem_asn: f.sem_asn },
    grupos: f.grupos,
    taxa: taxaComSessao(f),
  }))
}

/** Soma das faixas por situação. */
export function somaFaixas(faixas: AdesaoFaixa[] | null | undefined): Record<SituacaoAdesao, number> {
  const t: Record<SituacaoAdesao, number> = { com_sessao: 0, por_terceiros: 0, sessao_em_outro_ptt: 0, em_nenhum_ptt: 0, sem_asn: 0 }
  for (const f of faixas ?? []) for (const s of SITUACOES) t[s] += f[s]
  return t
}

export interface PontoCurva { km: number; principal: number; mediana: number }
/** Curva acumulada pronta para o gráfico, em percentual com uma casa; vetores de tamanhos diferentes usam o menor. */
export function pontosCurva(perfil: AdesaoPerfil | null | undefined): PontoCurva[] {
  if (!perfil) return []
  const tam = Math.min(perfil.km.length, perfil.mais_proximo.length, perfil.mediana.length)
  const pct = (f: number) => Math.round(f * 1000) / 10
  return Array.from({ length: tam }, (_, i) => ({ km: perfil.km[i], principal: pct(perfil.mais_proximo[i]), mediana: pct(perfil.mediana[i]) }))
}

/** PTTs em ordem alfabética do nome (pt-BR, sem distinguir acento nem caixa), para os seletores. */
export function pttsPorNome<T extends { nome: string; uf?: string }>(ptts: Record<string, T>): Array<[string, T]> {
  return Object.entries(ptts).sort((a, b) => a[1].nome.localeCompare(b[1].nome, 'pt-BR', { sensitivity: 'base' }) || a[0].localeCompare(b[0]))
}

const nGrupos = (q: number) => `${n(q)} ${palavra(q, 'grupo', 'grupos')}`
const nGruposEcon = (q: number) => `${n(q)} ${palavra(q, 'grupo econômico', 'grupos econômicos')}`
export interface Frase { id: string; texto: string }

/** Frase das duas distâncias de um conjunto de grupos com sessão. */
function fraseDistancia(d: AdesaoDistancia | null | undefined): string | null {
  const m = d?.mais_proximo
  if (!m || m.p50_km == null || m.p80_km == null) return null
  const med = d?.mediana
  const base = m.p50_km === m.p80_km
    ? `Metade desses grupos e 80% deles têm o município atendido mais próximo a até ${km(m.p50_km)} do PTT.`
    : `Metade desses grupos tem o município atendido mais próximo a até ${km(m.p50_km)} do PTT, e 80% a até ${km(m.p80_km)}.`
  return med && med.p50_km != null && med.p80_km != null ? `${base} Pela mediana dos acessos, as distâncias são de ${km(med.p50_km)} e de ${km(med.p80_km)}.` : base
}

/** Frases do resumo da seção na página do PTT. Só contagens; sem juízo, causa ou previsão. */
export function frasesAdesaoPtt(d: AdesaoPtt): Frase[] {
  const p = d.ptt
  const s = p.sessoes
  const mes = d.fontes?.sici ? ` (mês ${d.fontes.sici})` : ''
  const fortes = p.fortes?.grupos
  const frases: Frase[] = []
  if (s.grupos > 0) {
    frases.push({ id: 'sessao-propria', texto: `No PTT ${p.nome}, ${nGruposEcon(s.grupos)} de operadoras com acessos de banda larga fixa declarados ao SICI${mes} ${palavra(s.grupos, 'tem', 'têm')} sessão própria${fortes != null ? `; só com vínculos fortes, ${n(fortes)}` : ''}.` })
    const dist = fraseDistancia(p.distancia)
    if (dist) frases.push({ id: 'distancia', texto: dist })
  } else {
    frases.push({ id: 'sessao-propria', texto: `Nenhum grupo econômico com acessos de banda larga fixa declarados ao SICI${mes} tem sessão própria no PTT ${p.nome}.` })
  }
  frases.push({ id: 'asns', texto: `O PTT tem ${n(s.asns)} ${palavra(s.asns, 'ASN com sessão', 'ASNs com sessão')}: ${n(s.asns_de_grupos_com_acessos)} ${palavra(s.asns_de_grupos_com_acessos, 'pertence', 'pertencem')} a grupos com acessos declarados e ${n(s.asns_sem_acessos_declarados)} ${palavra(s.asns_sem_acessos_declarados, 'não tem', 'não têm')} acessos de banda larga declarados.` })
  const soma = somaFaixas(p.faixas)
  const semSessao = SEM_SESSAO.reduce((t, k) => t + soma[k], 0)
  if (p.faixas?.length && semSessao + soma.sem_asn > 0) {
    const partes = [
      `${nGrupos(soma.por_terceiros)} com prefixos levados por terceiros`,
      `${nGrupos(soma.sessao_em_outro_ptt)} com sessão em outro PTT`,
      `${nGrupos(soma.em_nenhum_ptt)} com ASN e sem sessão em nenhum PTT`,
      `${nGrupos(soma.sem_asn)} sem ASN identificado`,
    ]
    frases.push({ id: 'sem-sessao', texto: `Nas faixas de distância, os grupos sem sessão própria neste PTT são: ${partes.join('; ')}.` })
  }
  return frases
}

/** Frases do resumo da seção na página /ixps, a partir dos totais. */
export function frasesAdesaoNacional(d: AdesaoNacional): Frase[] {
  const t = d.totais
  const mes = d.fontes?.sici ? ` (mês ${d.fontes.sici})` : ''
  const comAsn = t.grupos - t.grupos_sem_asn
  const total = Object.keys(d.ptts).length
  const frases: Frase[] = [
    { id: 'grupos', texto: `O SICI${mes} traz ${nGruposEcon(t.grupos)} com acessos de banda larga fixa, que somam ${n(t.acessos)} ${palavra(t.acessos, 'acesso', 'acessos')}. Sem ASN identificado ${palavra(t.grupos_sem_asn, 'fica', 'ficam')} ${nGruposEcon(t.grupos_sem_asn)}, com ${n(t.acessos_sem_asn)} ${palavra(t.acessos_sem_asn, 'acesso', 'acessos')}.` },
    { id: 'sessao', texto: `Dos ${n(comAsn)} ${palavra(comAsn, 'grupo com ASN', 'grupos com ASN')}, ${n(t.grupos_com_sessao_em_algum_ptt)} ${palavra(t.grupos_com_sessao_em_algum_ptt, 'tem', 'têm')} sessão própria em pelo menos um dos ${n(total)} PTTs do IX.br${t.fortes ? `; só com vínculos fortes, ${n(t.fortes.grupos_com_sessao_em_algum_ptt)}` : ''}.` },
  ]
  const lista = Object.entries(d.ptts).filter(([, p]) => p.sessoes.grupos > 0).sort((a, b) => b[1].sessoes.grupos - a[1].sessoes.grupos || a[1].nome.localeCompare(b[1].nome, 'pt-BR'))
  if (lista.length) {
    const [, p] = lista[0]
    frases.push({ id: 'maior', texto: `O PTT com mais grupos com sessão própria é o de ${p.nome}/${p.uf}, com ${n(p.sessoes.grupos)}.` })
  }
  return frases
}

/** Percentual de uma fração, para a taxa de grupos com sessão. */
export const pctTaxa = (f: number | null | undefined): string => pctFracao(f)

export interface LinhaAdesaoPtt {
  codigo: string; nome: string; cdns: number; membros: number; asns: number; grupos: number; fortes: number | null
  p50: number | null; p80: number | null; medianaP50: number | null; medianaP80: number | null
}
/** Uma linha por PTT para a tabela de /ixps (ordem inicial: nome). */
export function linhasAdesaoPtts(ptts: Record<string, AdesaoPttResumo>): LinhaAdesaoPtt[] {
  return pttsPorNome(ptts).map(([codigo, p]) => ({
    codigo, nome: `${p.nome}/${p.uf}`, cdns: p.cdns, membros: p.membros, asns: p.sessoes.asns, grupos: p.sessoes.grupos, fortes: p.fortes?.grupos ?? null,
    p50: p.distancia?.mais_proximo.p50_km ?? null, p80: p.distancia?.mais_proximo.p80_km ?? null,
    medianaP50: p.distancia?.mediana.p50_km ?? null, medianaP80: p.distancia?.mediana.p80_km ?? null,
  }))
}
