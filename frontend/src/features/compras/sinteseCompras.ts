// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { FraseResumo } from '../../components/ui/ResumoEmTexto'
import { n0, palavra } from '../../lib/sintese'
import type { ContratosPncpServicos, ContratosPrecos, ContratosServicos, OrigemCompras } from '../../types/api'
import { pct0, FONTE_COMPRAS, FONTE_COMPRAS_PNCP, FONTE_PRECOS, FONTE_PRECOS_PNCP, iniciaisMaiusculas } from './formato'

export const REGRAS_COMPRAS_FORNECEDORES = 'compras-fornecedores-1'
export const REGRAS_COMPRAS_PRECOS = 'compras-precos-1'
export const REGRAS_COMPRAS_FORNECEDORES_PNCP = 'compras-fornecedores-pncp-1'
export const REGRAS_COMPRAS_PRECOS_PNCP = 'compras-precos-pncp-1'

/**
 * Resumo da aba "Quem fornece": só contagens do que foi lido, sem valor por empresa, sem comparação entre empresas e sem causa. A frase da cobertura vem da
 * `cobertura` publicada; sem os campos, a frase não é gerada (ausência não vira zero).
 */
export function frasesFornecedores(d: ContratosServicos): FraseResumo[] {
  const c = d.nacional.conectividade
  const t = d.nacional.telecom
  const k = d.cobertura
  const base = { selo: 'inferido' as const, fonte: FONTE_COMPRAS, dataRef: d.fonte.consultado_em }
  const ufs = d.por_uf.filter((u) => u.contratacoes_conectividade > 0).length
  const frases: FraseResumo[] = [{
    id: 'conectividade', paragrafo: 'a', ...base,
    texto: `Nas leituras do Compras.gov.br, ${n0(c.contratacoes)} ${palavra(c.contratacoes, 'contratação', 'contratações')} de conectividade (Internet dedicada ou banda larga) envolvem ${n0(c.orgaos)} ${palavra(c.orgaos, 'órgão', 'órgãos')} e ${n0(c.fornecedores)} ${palavra(c.fornecedores, 'empresa fornecedora', 'empresas fornecedoras')}. Somando todas as classes de telecomunicações, são ${n0(t.contratacoes)} ${palavra(t.contratacoes, 'contratação', 'contratações')}.`,
  }]
  if (ufs > 0) {
    frases.push({
      id: 'ufs', paragrafo: 'a', ...base,
      texto: `Os órgãos compradores das contratações de conectividade estão em ${n0(ufs)} ${palavra(ufs, 'UF', 'UFs')}.`,
    })
  }
  if (c.grupos > 0) {
    frases.push({
      id: 'grupos', paragrafo: 'b', ...base,
      texto: `Por grupo econômico inferido, as empresas de conectividade somam ${n0(c.grupos)} ${palavra(c.grupos, 'grupo', 'grupos')}; contando só vínculos de grau forte, ${n0(c.grupos_fortes)}.`,
    })
  }
  if (k.raizes_no_universo != null && k.raizes_com_leitura != null) {
    frases.push({
      id: 'cobertura', paragrafo: 'c', ...base,
      texto: `A leitura é parcial: até este snapshot, ${n0(k.raizes_com_leitura)} de ${n0(k.raizes_no_universo)} ${palavra(k.raizes_no_universo, 'empresa', 'empresas')} do universo de telecomunicações foram lidas${k.raizes_com_contratacao != null ? `, e ${n0(k.raizes_com_contratacao)} ${palavra(k.raizes_com_contratacao, 'tem', 'têm')} contratação nessas leituras` : ''}.`,
    })
  }
  return frases
}

/**
 * Resumo da aba "Quem fornece" com origem PNCP: contratações homologadas (com a definição), conectividade, órgãos, empresas, quebra por plataforma, grupos e a cobertura da leitura.
 * Só contagens, sem valor, sem comparação entre empresas e sem causa. Campo ausente na cobertura: a frase não é gerada.
 */
export function frasesFornecedoresPncp(d: ContratosPncpServicos): FraseResumo[] {
  const c = d.nacional.conectividade
  const t = d.nacional.telecom
  const k = d.cobertura
  const base = { selo: 'inferido' as const, fonte: FONTE_COMPRAS_PNCP, dataRef: d.fonte.consultado_em }
  const semPlataforma = t.contratacoes - t.via_compras_gov - t.outras_plataformas
  const frases: FraseResumo[] = [{
    id: 'homologadas', paragrafo: 'a', ...base,
    texto: `Nas leituras do PNCP, ${n0(t.contratacoes)} ${palavra(t.contratacoes, 'contratação de telecomunicações homologada', 'contratações de telecomunicações homologadas')} (contratação com ao menos um resultado de fornecedor pessoa jurídica). Desse total, ${n0(c.contratacoes)} ${palavra(c.contratacoes, 'é de conectividade', 'são de conectividade')} (Internet dedicada ou banda larga), com ${n0(c.orgaos)} ${palavra(c.orgaos, 'órgão', 'órgãos')} e ${n0(c.fornecedores)} ${palavra(c.fornecedores, 'empresa fornecedora', 'empresas fornecedoras')}.`,
  }, {
    id: 'plataforma', paragrafo: 'a', ...base,
    texto: `Das contratações de telecomunicações homologadas, ${n0(t.via_compras_gov)} ${palavra(t.via_compras_gov, 'chegou', 'chegaram')} ao PNCP pelo Compras.gov.br e ${n0(t.outras_plataformas)} por outras plataformas${semPlataforma > 0 ? `; ${n0(semPlataforma)} ${palavra(semPlataforma, 'não tem plataforma identificada', 'não têm plataforma identificada')}` : ''}.`,
  }]
  if (c.grupos > 0) {
    frases.push({
      id: 'grupos', paragrafo: 'b', ...base,
      texto: `Por grupo econômico inferido, as empresas de conectividade somam ${n0(c.grupos)} ${palavra(c.grupos, 'grupo', 'grupos')}; contando só vínculos de grau forte, ${n0(c.grupos_fortes)}.`,
    })
  }
  if (k.contratacoes_telecom != null && k.homologadas != null) {
    frases.push({
      id: 'cobertura', paragrafo: 'c', ...base,
      texto: `A leitura é parcial e o histórico está em construção: das ${n0(k.contratacoes_telecom)} ${palavra(k.contratacoes_telecom, 'contratação de telecomunicações encontrada', 'contratações de telecomunicações encontradas')} nas leituras${k.com_itens_lidos != null ? `, ${n0(k.com_itens_lidos)} ${palavra(k.com_itens_lidos, 'teve', 'tiveram')} os itens lidos` : ''} e ${n0(k.homologadas)} ${palavra(k.homologadas, 'está homologada', 'estão homologadas')}. O resultado leva semanas para aparecer.`,
    })
  }
  return frases
}

/**
 * Resumo da aba "Preços": o que é o número, de onde vem, quanto da leitura foi aproveitada e a precisão medida em amostra. Os números da precisão são os publicados em
 * `metodo.avaliacao`; sem a medida, a frase não é gerada.
 */
export function frasesPrecos(d: ContratosPrecos, origem: OrigemCompras = 'compras_gov'): FraseResumo[] {
  const pncp = origem === 'pncp'
  const base = { selo: 'inferido' as const, fonte: pncp ? FONTE_PRECOS_PNCP : FONTE_PRECOS, dataRef: d.fonte.consultado_em }
  const f = d.funil
  const a = d.metodo.avaliacao
  const frases: FraseResumo[] = [{
    id: 'o-que-e', paragrafo: 'a', ...base,
    texto: `O número desta aba é o preço homologado em contratações públicas ${pncp ? 'publicadas no PNCP, de todas as esferas e plataformas' : 'realizadas no Compras.gov.br'}, em reais por Mbps por mês. A fonte não informa esse valor: ele é extraído por regra do texto do item (capacidade em Mbps, prazo em meses e papel da quantidade), a partir do preço unitário homologado, sem correção monetária.`,
  }, {
    id: 'funil', paragrafo: 'b', ...base,
    texto: `Dos ${n0(f.lidos)} ${palavra(f.lidos, 'item lido', 'itens lidos')}, ${n0(f.utilizaveis)} ${palavra(f.utilizaveis, 'virou', 'viraram')} ${palavra(f.utilizaveis, 'observação de preço utilizável', 'observações de preço utilizáveis')}${f.lidos > 0 ? ` (${pct0(f.utilizaveis / f.lidos)} do que foi lido)` : ''}. Os demais foram descartados e contados, nunca estimados.`,
  }]
  if (pncp) {
    frases.push({
      id: 'precisao', paragrafo: 'c', ...base,
      texto: `${iniciaisMaiusculas(d.metodo.avaliacao_universo ?? 'medição feita só sobre registros do Compras.gov.br')}. Os percentuais medidos no Compras.gov.br não valem para os itens desta origem, e não há medida para itens de outras plataformas.`,
    })
  } else if (a) {
    frases.push({
      id: 'precisao', paragrafo: 'c', ...base,
      texto: `Na amostra de teste, de ${n0(a.n)} registros, a regra publicou ${n0(a.geral.utilizaveis)} ${palavra(a.geral.utilizaveis, 'preço', 'preços')} como utilizáveis. Em ${pct0(a.geral.precisao_preco)} deles o preço conferiu com a leitura feita à parte, com tolerância de ${pct0(a.tolerancia_preco)}, e ${pct0(a.geral.falso_utilizavel)} eram casos que essa leitura considera não calculáveis. A amostra é pequena e a margem é larga.`,
    })
  }
  return frases
}
