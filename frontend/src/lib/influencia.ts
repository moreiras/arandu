// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { COR_SEM_DADO, expressaoCor } from '../components/maps/coresCoropletico'
import { corPtt, formatarKm, matizesPorPtt, type Faixa } from './areaInfluencia'
import { rotulosDasClasses } from './quebras'
import { palavra } from './sintese'
import { formatarBps } from './trafego'
import type { InfluenciaNacional, InfluenciaPtt, InfluenciaPttResumo, InfluenciaTotais, MotivoFora } from '../types/influencia'

// Leitura da influência estimada dos PTTs: a resposta compacta da API é lida só aqui (campos por posição, nomes dos motivos), para uma
// mudança de formato ser corrigida num lugar.

const n = (v: number) => v.toLocaleString('pt-BR')

/** Os quatro motivos de "fora do IX.br", na ordem em que a API os publica quando `campos_fora` falta. */
export const MOTIVOS_FORA: MotivoFora[] = ['sem_asn', 'sem_espaco_anunciado', 'prefixo_fora_dos_ptts', 'conteudo_sem_ptt_viavel']
export const ROTULO_MOTIVO_FORA: Record<MotivoFora, string> = {
  sem_asn: 'Operadora sem rede própria identificada',
  sem_espaco_anunciado: 'Rede que não anuncia endereços na Internet',
  prefixo_fora_dos_ptts: 'Endereços que a operadora não anuncia em nenhum PTT',
  conteudo_sem_ptt_viavel: 'Conteúdo ausente dos PTTs em que a operadora está',
}
export const ROTULO_MOTIVO_FORA_CURTO: Record<MotivoFora, string> = {
  sem_asn: 'sem rede identificada', sem_espaco_anunciado: 'rede sem anúncio', prefixo_fora_dos_ptts: 'endereços fora dos PTTs', conteudo_sem_ptt_viavel: 'conteúdo ausente dos PTTs dela',
}
/** Forma em frase, depois de "O motivo mais comum é". */
const CAUSA_MOTIVO: Record<MotivoFora, string> = {
  sem_asn: 'a operadora não ter rede própria identificada',
  sem_espaco_anunciado: 'a rede da operadora não anunciar endereços na Internet',
  prefixo_fora_dos_ptts: 'a operadora não anunciar parte dos endereços em nenhum PTT',
  conteudo_sem_ptt_viavel: 'o conteúdo estar ausente dos PTTs em que a operadora está',
}
/** Explicação de cada motivo no "Como ler", com um exemplo. */
export const EXPLICACAO_MOTIVO_FORA: Record<MotivoFora, string> = {
  sem_asn: 'A operadora declara acessos à Anatel, mas o sistema não encontra um ASN dela nem do grupo econômico dela. Sem ASN, não há como ver por onde o tráfego dela passa. Exemplo: uma operadora pequena que contrata a Internet de um provedor maior e não tem número de sistema autônomo próprio.',
  sem_espaco_anunciado: 'A operadora tem ASN, mas ele não origina nenhum prefixo na tabela global de rotas. Exemplo: um ASN registrado em nome da operadora que, na data do snapshot, não aparece como origem de nenhum prefixo.',
  prefixo_fora_dos_ptts: 'A operadora anuncia parte dos endereços nos PTTs e parte não. Os assinantes dos endereços que não aparecem ficam fora. Exemplo: uma operadora que anuncia em um PTT só os prefixos da região dele.',
  conteudo_sem_ptt_viavel: 'O tráfego com um provedor de conteúdo só passa por um PTT em que os dois estão. Exemplo: a operadora anuncia os prefixos só em um PTT regional, e um serviço de vídeo não está nele. O tráfego entre os dois não tem como passar pelo IX.br. Vale também quando o conteúdo está no PTT e a operadora bloqueia ali a troca com ele.',
}

/** Rótulos das chaves de `metodo` (texto da API) no "Como ler"; chave nova aparece com o próprio nome. */
export const ROTULO_METODO: Record<string, string> = {
  vinculo: 'Vínculo entre operadora e ASN', fracao_visivel: 'Fração visível', afinidade: 'Afinidade', conteudo: 'Conteúdo', demais_trafego: 'Demais tráfego',
  fora: 'Fora do IX.br', distancia: 'Distância', calibracao: 'Calibração', n_efetivo: 'Número efetivo de PTTs',
}
export const rotuloMetodo = (chave: string): string => ROTULO_METODO[chave] ?? chave.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase())

const motivos = (campos: string[] | undefined): MotivoFora[] => (campos?.length ? campos : MOTIVOS_FORA).filter((c): c is MotivoFora => (MOTIVOS_FORA as string[]).includes(c))

/** Acessos fora do IX.br: a soma dos quatro motivos. */
export function foraDoIxbr(t: Partial<Record<MotivoFora, number>>): number {
  return MOTIVOS_FORA.reduce((s, k) => s + (t[k] ?? 0), 0)
}

/** Um município lido da forma compacta. As parcelas de `ptts` são sobre os acessos do município, até 6 PTTs, da maior à menor. */
export interface MunicipioInfluencia {
  acessos: number
  atribuidos: number
  nEfetivo: number | null
  fora: Record<MotivoFora, number>
  ptts: Array<[string, number]>
}

/** Lê os municípios pela ordem declarada em `campos_municipio` (com a ordem documentada como reserva). */
export function lerMunicipios(d: Pick<InfluenciaNacional, 'municipios' | 'campos_municipio' | 'campos_fora'>): Map<string, MunicipioInfluencia> {
  const campos = d.campos_municipio?.length ? d.campos_municipio : ['acessos', 'atribuidos', 'n_efetivo', 'fora', 'ptts']
  const i = (c: string, padrao: number) => { const k = campos.indexOf(c); return k >= 0 ? k : padrao }
  const [iA, iT, iN, iF, iP] = [i('acessos', 0), i('atribuidos', 1), i('n_efetivo', 2), i('fora', 3), i('ptts', 4)]
  const ordemFora = motivos(d.campos_fora)
  const out = new Map<string, MunicipioInfluencia>()
  for (const [ibge, linha] of Object.entries(d.municipios ?? {})) {
    const l = linha as unknown[]
    const foraLista = (l[iF] as number[] | null) ?? []
    const fora = Object.fromEntries(MOTIVOS_FORA.map((m) => [m, 0])) as Record<MotivoFora, number>
    ordemFora.forEach((m, k) => { fora[m] = foraLista[k] ?? 0 })
    const ptts = ((l[iP] as Array<[string, number]> | null) ?? []).filter((p) => p[1] > 0).sort((a, b) => b[1] - a[1])
    out.set(ibge, { acessos: (l[iA] as number) ?? 0, atribuidos: (l[iT] as number) ?? 0, nEfetivo: (l[iN] as number | null) ?? null, fora, ptts })
  }
  return out
}

/** Parcela dos acessos do município que fica fora do IX.br (0 a 1); `null` sem acessos. */
export const parcelaFora = (m: MunicipioInfluencia): number | null => (m.acessos > 0 ? Math.min(1, foraDoIxbr(m.fora) / m.acessos) : null)

/** Concentração: a parcela do PTT principal entre os acessos atribuídos do município (0 a 1); `null` sem atribuição. */
export function concentracao(m: MunicipioInfluencia): number | null {
  if (!m.ptts.length || m.atribuidos <= 0 || m.acessos <= 0) return null
  return Math.min(1, (m.ptts[0][1] * m.acessos) / m.atribuidos)
}

/** Nível de concentração no tom do mapa "PTT principal": 1 (75% ou mais no principal), 2 (de 50% a 75%), 3 (menos de 50%). */
export const nivelConcentracao = (c: number): Faixa => (c >= 0.75 ? 1 : c >= 0.5 ? 2 : 3)
export const ROTULO_CONCENTRACAO: Record<Faixa, string> = {
  1: '75% ou mais dos acessos atribuídos vão ao PTT principal',
  2: 'De 50% a 75% vão ao PTT principal',
  3: 'Menos de 50% vão ao PTT principal',
}

/** Matizes de identidade dos PTTs na influência estimada: sem vermelho (alerta) e sem verde (melhora), afastados entre si. */
export const MATIZES_INFLUENCIA = [212, 32, 280, 188, 48, 325, 245, 62, 300] as const

/** Matiz de cada PTT, com vizinhos de matizes diferentes sempre que a paleta permite (mesma regra de `matizesPorPtt`). */
export function matizesInfluencia(ptts: Record<string, InfluenciaPttResumo>): Record<string, number> {
  return matizesPorPtt(Object.fromEntries(Object.entries(ptts).map(([c, p]) => [c, { ponto: p.ponto, municipios: p.municipios }])), MATIZES_INFLUENCIA)
}

type Grupos = Map<string, { cor: string; ids: string[] }>
function emMatch(grupos: Grupos): unknown {
  const ramos: unknown[] = []
  for (const { cor, ids } of grupos.values()) ramos.push(ids, cor)
  return ramos.length ? ['match', ['get', 'ibge'], ...ramos, COR_SEM_DADO] : COR_SEM_DADO
}

/** Expressão de cor "PTT principal": matiz do PTT de maior parcela, tom pela concentração; município sem atribuição fica cinza. */
export function expressaoPrincipalInfluencia(municipios: Map<string, MunicipioInfluencia>, matizes: Record<string, number>): unknown {
  const grupos: Grupos = new Map()
  for (const [ibge, m] of municipios) {
    const c = concentracao(m)
    const principal = m.ptts[0]?.[0]
    if (c === null || principal === undefined || matizes[principal] === undefined) continue
    const f = nivelConcentracao(c)
    const k = `${principal}|${f}`
    const g = grupos.get(k) ?? { cor: corPtt(matizes[principal], f), ids: [] }
    g.ids.push(ibge); grupos.set(k, g)
  }
  return emMatch(grupos)
}

/** Classes absolutas da parcela de um PTT (iguais para todos os PTTs, para comparar mapas): menos de 5%, 5 a 15%, 15 a 30%, 30 a 60%, 60% ou mais. */
export const QUEBRAS_PARCELA = [0.05, 0.15, 0.3, 0.6]
/** Um só tom (azul), do claro ao escuro; o mais claro fica afastado do cinza de "sem parcela". */
export const TONS_PARCELA = ['#cddff2', '#93b7e0', '#5a8cc6', '#2f619d', '#173a63']
/** Classes da parcela fora do IX.br, de 20 em 20 pontos. */
export const QUEBRAS_FORA = [0.2, 0.4, 0.6, 0.8]
/** Um só tom (violeta acinzentado), do claro ao escuro: a cor ordena e não julga. */
export const TONS_FORA = ['#ddd6ee', '#b7a9d9', '#8f7bbf', '#66539c', '#3f2f6e']

/** Rótulos das classes ("menos de 5%", "5% a 15%", ..., "60% ou mais"). */
export const rotulosClasses = (quebras: number[]): string[] => rotulosDasClasses(quebras, (v) => `${Math.round(v * 100)}%`)

/** Expressão de cor da parcela de um PTT em cada município; quem não manda acesso a ele fica cinza. */
export function expressaoParcela(parcelas: Record<string, number>): unknown {
  const valores = Object.fromEntries(Object.entries(parcelas).filter(([, v]) => v > 0))
  return expressaoCor(valores, QUEBRAS_PARCELA, TONS_PARCELA)
}

/** Parcela de um PTT em cada município, a partir dos municípios do país. */
export function parcelasDoPtt(municipios: Map<string, MunicipioInfluencia>, ptt: string): Record<string, number> {
  const out: Record<string, number> = {}
  for (const [ibge, m] of municipios) { const p = m.ptts.find(([c]) => c === ptt); if (p && p[1] > 0) out[ibge] = p[1] }
  return out
}

/** Expressão de cor da parcela fora do IX.br; município sem acessos no SICI fica cinza. */
export function expressaoFora(municipios: Map<string, MunicipioInfluencia>): unknown {
  const valores: Record<string, number> = {}
  for (const [ibge, m] of municipios) { const f = parcelaFora(m); if (f !== null) valores[ibge] = f }
  return expressaoCor(valores, QUEBRAS_FORA, TONS_FORA)
}

/** Percentual de uma fração (0 a 1) com uma casa; fração positiva abaixo de 0,1% aparece como "menos de 0,1%". */
export function pctFracao(f: number | null | undefined): string {
  if (f == null || !Number.isFinite(f)) return '—'
  if (f > 0 && f < 0.001) return 'menos de 0,1%'
  return `${(f * 100).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}%`
}
/** Percentual de `parte` em `total`. */
export const pctDe = (parte: number, total: number): string => (total > 0 ? pctFracao(parte / total) : '—')

/** Razão medido ÷ explicado com dois algarismos significativos ("1,6", "0,10", "13"). */
export function formatarRazao(r: number | null | undefined): string {
  if (r == null || !Number.isFinite(r)) return '—'
  if (r >= 10) return Math.round(r).toLocaleString('pt-BR')
  return r.toLocaleString('pt-BR', { maximumSignificantDigits: 2 })
}
const vezes = (r: number) => (r < 2 ? 'vez' : 'vezes')

/** Mediana e quartis da razão medido ÷ explicado entre os PTTs com tráfego lido; `null` com menos de 4 PTTs (faixa pouco informativa). */
export function faixaRazao(ptts: Record<string, InfluenciaPttResumo>): { mediana: number; q1: number; q3: number; n: number } | null {
  const v = Object.values(ptts).map((p) => p.trafego?.medido_sobre_explicado).filter((x): x is number => typeof x === 'number' && Number.isFinite(x) && x > 0).sort((a, b) => a - b)
  if (v.length < 4) return null
  const q = (p: number) => { const x = (v.length - 1) * p, i = Math.floor(x); return v[i] + (v[Math.min(i + 1, v.length - 1)] - v[i]) * (x - i) }
  return { mediana: q(0.5), q1: q(0.25), q3: q(0.75), n: v.length }
}

/** PTT sem carga no modelo: nenhum acesso atribuído ou distâncias ausentes. */
export const semCarga = (p: Pick<InfluenciaPttResumo, 'acessos_atribuidos' | 'p50_km'>): boolean => !(p.acessos_atribuidos > 0) || p.p50_km == null

/** Distância formatada, ou "—" quando o PTT não tem carga. */
export const km = (v: number | null | undefined): string => (v == null ? '—' : formatarKm(v))

/** Texto do tooltip de um município no mapa nacional: acessos, parcela atribuída, PTTs com parcela e motivos de "fora". */
export function rotuloMunicipio(nome: string, uf: string, m: MunicipioInfluencia | undefined, ptts: Record<string, Pick<InfluenciaPttResumo, 'nome'>>): string {
  if (!m || m.acessos <= 0) return `${nome}/${uf}: sem acessos de banda larga fixa no SICI`
  const partes = [`${nome}/${uf}: ${n(m.acessos)} ${palavra(m.acessos, 'acesso', 'acessos')}, ${pctDe(m.atribuidos, m.acessos)} ${palavra(m.atribuidos, 'atribuído', 'atribuídos')} a PTTs`]
  if (m.ptts.length) partes.push(`PTTs: ${m.ptts.map(([c, p]) => `${ptts[c]?.nome ?? c.toUpperCase()} ${pctFracao(p)}`).join(', ')}`)
  const fora = MOTIVOS_FORA.filter((k) => m.fora[k] > 0).sort((a, b) => m.fora[b] - m.fora[a])
  if (fora.length) partes.push(`fora do IX.br: ${fora.map((k) => `${ROTULO_MOTIVO_FORA_CURTO[k]} ${pctDe(m.fora[k], m.acessos)}`).join(', ')}`)
  return partes.join('; ')
}

/** Curva de alcance pronta para o gráfico: distância e percentual acumulado. */
export const pontosPerfil = (perfil: Array<[number, number]> | null | undefined): Array<{ km: number; pct: number }> =>
  (perfil ?? []).map(([d, f]) => ({ km: d, pct: Math.round(f * 1000) / 10 }))

/** Município principal de cada PTT: quantos municípios têm o PTT como o de maior parcela. */
export function principaisPorPtt(municipios: Map<string, MunicipioInfluencia>): Record<string, number> {
  const out: Record<string, number> = {}
  for (const m of municipios.values()) { const p = m.ptts[0]?.[0]; if (p) out[p] = (out[p] ?? 0) + 1 }
  return out
}

export interface Frase { id: string; texto: string }

/** Frases do resumo da página /ixps, a partir dos totais, dos PTTs e dos municípios. Sem nome de operadora e sem juízo. */
export function frasesInfluenciaNacional(d: InfluenciaNacional, municipios: Map<string, MunicipioInfluencia>): Frase[] {
  const t = d.totais
  const fora = foraDoIxbr(t)
  const frases: Frase[] = []
  const mes = d.fontes?.sici ? ` (mês ${d.fontes.sici})` : ''
  frases.push({ id: 'atribuidos', texto: `Dos ${n(t.acessos)} acessos de banda larga fixa declarados ao SICI${mes}, o modelo atribui ${n(t.atribuidos)} (${pctDe(t.atribuidos, t.acessos)}) a algum PTT do IX.br.` })
  const maior = MOTIVOS_FORA.filter((k) => (t[k] ?? 0) > 0).sort((a, b) => t[b] - t[a])[0]
  if (fora > 0 && maior) frases.push({ id: 'fora', texto: `Ficam fora do IX.br ${pctDe(fora, t.acessos)} dos acessos. O motivo mais comum é ${CAUSA_MOTIVO[maior]} (${pctDe(t[maior], t.acessos)} de todos os acessos).` })
  const lista = Object.entries(d.ptts).filter(([, p]) => p.acessos_atribuidos > 0).sort((a, b) => b[1].acessos_atribuidos - a[1].acessos_atribuidos)
  const total = Object.keys(d.ptts).length
  if (lista.length) {
    const [codigo, p] = lista[0]
    const principais = principaisPorPtt(municipios)[codigo] ?? 0
    const comAtribuicao = [...municipios.values()].filter((m) => m.ptts.length > 0).length
    frases.push({ id: 'maior', texto: `O PTT com mais acessos atribuídos é o de ${p.nome}/${p.uf}, com ${n(p.acessos_atribuidos)} (${pctDe(p.acessos_atribuidos, t.atribuidos)} dos atribuídos). Ele é o PTT principal de ${n(principais)} dos ${n(comAtribuicao)} ${palavra(comAtribuicao, 'município', 'municípios')} com acessos atribuídos${p.p50_km != null ? `, e metade dos acessos atribuídos a ele está a até ${formatarKm(p.p50_km)} do PTT` : ''}.` })
    frases.push({ id: 'ptts', texto: `${n(lista.length)} dos ${n(total)} ${palavra(total, 'PTT recebe', 'PTTs recebem')} algum acesso no modelo.` })
  } else {
    frases.push({ id: 'ptts', texto: 'Nenhum PTT recebe acesso no modelo neste snapshot.' })
  }
  const faixa = faixaRazao(d.ptts)
  if (faixa) frases.push({ id: 'trafego', texto: `Em metade dos ${n(faixa.n)} PTTs com tráfego lido, o tráfego médio medido fica entre ${formatarRazao(faixa.q1)} e ${formatarRazao(faixa.q3)} ${vezes(faixa.q3)} o tráfego que o modelo explica.` })
  return frases
}

/** Frases do resumo da visão "Influência estimada" na página do PTT. PTT sem carga recebe uma frase só, sem distância inventada. */
export function frasesInfluenciaPtt(d: InfluenciaPtt): Frase[] {
  const p = d.ptt
  if (semCarga(p)) return [{ id: 'vazio', texto: `O modelo não atribui nenhum acesso de banda larga fixa ao PTT ${p.nome}.` }]
  const frases: Frase[] = [
    { id: 'atribuidos', texto: `O modelo atribui ao PTT ${p.nome} ${n(p.acessos_atribuidos)} ${palavra(p.acessos_atribuidos, 'acesso', 'acessos')} de banda larga fixa (${pctDe(p.acessos_atribuidos, d.totais.atribuidos)} dos atribuídos no país), de ${n(p.operadoras)} ${palavra(p.operadoras, 'operadora', 'operadoras')} em ${n(p.municipios)} ${palavra(p.municipios, 'município', 'municípios')}.` },
    { id: 'distancia', texto: `Metade desses acessos está a até ${km(p.p50_km)} do PTT, e 80% a até ${km(p.p80_km)}; ${n(p.municipios_80)} ${palavra(p.municipios_80, 'município soma', 'municípios somam')} 80% deles.` },
  ]
  if (p.origem) frases.push({ id: 'origem', texto: `${pctFracao(p.origem.sessao_propria)} vêm de prefixos que a operadora anuncia por sessão própria no PTT, e ${pctFracao(p.origem.terceiros)} de prefixos levados por terceiros.` })
  const tr = p.trafego
  if (tr?.medio_bps != null && tr.explicado_bps != null && tr.medido_sobre_explicado != null)
    frases.push({ id: 'trafego', texto: `O tráfego médio medido no PTT é de ${formatarBps(tr.medio_bps)}, e o modelo explica ${formatarBps(tr.explicado_bps)}: o medido equivale a ${formatarRazao(tr.medido_sobre_explicado)} ${vezes(tr.medido_sobre_explicado)} o explicado.` })
  return frases
}

/** Totais "fora do IX.br" por motivo, com a versão só de vínculos fortes ao lado, para a tabela da decomposição. */
export function linhasFora(t: InfluenciaTotais): Array<{ motivo: MotivoFora; acessos: number; fortes: number | null }> {
  return MOTIVOS_FORA.map((k) => ({ motivo: k, acessos: t[k] ?? 0, fortes: t.somas_fortes?.[k] ?? null }))
}

/** Fonte dos números do modelo, nos cartões e frases. */
export const FONTE_INFLUENCIA = 'SICI (Anatel) e roteamento observado nos PTTs do IX.br'
/** Rótulos das datas de `fontes` no "Como ler"; chave nova aparece com o próprio nome. */
const ROTULO_FONTE: Record<string, string> = { sici: 'SICI (mês dos acessos)', trafego_lido_em: 'tráfego dos PTTs lido em' }
export const rotuloFonte = (chave: string): string => ROTULO_FONTE[chave] ?? chave.replace(/_/g, ' ')
