// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { FraseResumo } from '../../components/ui/ResumoEmTexto'
import { n0, palavra } from '../../lib/sintese'
import { nomeUf } from '../../lib/ufs'
import type { ContratosUf } from '../../types/api'
import { ESFERA } from '../contratos/classes'

export const REGRAS_CONTRATOS_UF = 'contratos-uf-1'
export const FONTE_CONTRATOS_UF = 'Compras.gov.br, com a classe de serviço inferida por regra'

/**
 * Frases do resumo do bloco de contratações da UF. Só contagens do que foi lido, sem valor por empresa, sem comparação entre empresas e sem causa.
 * Conectividade é Internet dedicada e banda larga; telecomunicações inclui também telefonia, satélite, TV e as demais classes.
 */
export function frasesContratosUf(d: ContratosUf): FraseResumo[] {
  const r = d.resumo
  const dataRef = d.fonte.consultado_em
  const base = { selo: 'inferido' as const, fonte: FONTE_CONTRATOS_UF, dataRef }
  const nome = nomeUf(d.uf)
  const esferas = r.por_esfera.filter((e) => e.contratacoes_conectividade > 0)
  const frases: FraseResumo[] = [{
    id: 'conectividade', paragrafo: 'a', ...base,
    texto: `Nas leituras do Compras.gov.br, órgãos de ${nome} aparecem em ${n0(r.contratacoes_conectividade)} ${palavra(r.contratacoes_conectividade, 'contratação', 'contratações')} de conectividade (Internet dedicada ou banda larga), feitas com ${n0(r.fornecedores_conectividade)} ${palavra(r.fornecedores_conectividade, 'empresa fornecedora', 'empresas fornecedoras')}. Somando todas as classes de telecomunicações, são ${n0(r.contratacoes_telecom)} ${palavra(r.contratacoes_telecom, 'contratação', 'contratações')}.`,
  }, {
    id: 'orgaos', paragrafo: 'a', ...base,
    texto: `As contratações de conectividade envolvem ${n0(r.orgaos_conectividade)} ${palavra(r.orgaos_conectividade, 'órgão', 'órgãos')}${esferas.length > 0 ? `, assim distribuídos por esfera: ${esferas.map((e) => `${(ESFERA[e.esfera] ?? e.esfera).toLowerCase()}, ${n0(e.contratacoes_conectividade)} ${palavra(e.contratacoes_conectividade, 'contratação', 'contratações')}`).join('; ')}` : ''}.`,
  }]
  if (r.grupos_conectividade > 0) {
    frases.push({
      id: 'grupos', paragrafo: 'b', ...base,
      texto: `Por grupo econômico inferido, as empresas de conectividade somam ${n0(r.grupos_conectividade)} ${palavra(r.grupos_conectividade, 'grupo', 'grupos')}; contando só vínculos de grau forte, ${n0(r.grupos_conectividade_fortes)}.`,
    })
  }
  return frases
}
