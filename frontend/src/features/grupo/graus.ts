// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { palavra } from '../../lib/sintese'
import type { GrauNoGrupo, GrupoDetalhe, TipoLigacao } from '../../types/api'

/** Rótulos em texto dos tipos de ligação, os mesmos de `core/vinculos.py` (`ROTULO_TIPO`), na ordem em que a tela os explica. */
export const ROTULO_TIPO_LIGACAO: Record<TipoLigacao, string> = {
  societaria: 'participação societária',
  gestao: 'mesma administração',
  titular: 'mesmo titular (empresário individual)',
  curada: 'vínculo conferido em fonte pública (tabela curada)',
  contato: 'contato em comum',
  dominio: 'mesmo domínio',
  site: 'site de uma empresa publica o CNPJ da outra',
}

/** Grau de uma empresa no grupo, como aparece na tela. `fato` é o mesmo CNPJ ou a mesma raiz: não é grau de ligação entre empresas. */
export type GrauExibido = 'fato' | GrauNoGrupo
export const ROTULO_GRAU: Record<GrauExibido, string> = { fato: 'fato', forte: 'forte', provavel: 'provável' }
export const DESCRICAO_GRAU: Record<GrauExibido, string> = {
  fato: 'o mesmo CNPJ ou a mesma raiz de CNPJ: é a mesma pessoa jurídica.',
  forte: 'ligação com evidência direta e pouco ambígua, como participação societária ou administração em comum. Entra no grupo e nas somas.',
  provavel: 'ligação com evidência menor, como contato, domínio ou site em comum, que pode ter outra explicação. Entra no grupo e nas somas, e as somas só com as empresas de vínculo forte vêm ao lado.',
}

/** "participação societária", "participação societária e contato em comum", "a, b e c". Vazio vira o texto de quem não tem tipo informado. */
export function listaDeTipos(tipos: Array<string> | undefined, vazio = 'tipo não informado'): string {
  const rotulos = (tipos ?? []).map((t) => ROTULO_TIPO_LIGACAO[t as TipoLigacao] ?? t)
  if (!rotulos.length) return vazio
  if (rotulos.length === 1) return rotulos[0]
  return `${rotulos.slice(0, -1).join(', ')} e ${rotulos[rotulos.length - 1]}`
}

const n = (v: number) => v.toLocaleString('pt-BR')

/**
 * O resumo do grupo em texto: quantas empresas estão por vínculo provável e quanto das somas depende delas (decisão M2). Sem graus na resposta (API anterior ao
 * plano de vínculos) devolve `null`. Com todas as empresas fortes, diz só isso. Não julga: as somas incluem as prováveis e o texto mostra o recorte só com as fortes.
 */
export function resumoDoGrau(g: Pick<GrupoDetalhe, 'graus' | 'somas_fortes' | 'assinantes' | 'usuarios_apnic' | 'asns' | 'municipios'>): string | null {
  const { graus, somas_fortes: f } = g
  if (!graus || !f) return null
  const total = graus.forte + graus.provavel
  if (total <= 1) return null
  if (graus.provavel === 0) return `Todas as ${n(total)} empresas do grupo entram por vínculo forte.`
  const empresas = `${n(graus.provavel)} de ${n(total)} ${palavra(total, 'empresa', 'empresas')} ${palavra(graus.provavel, 'entra', 'entram')} no grupo por vínculo provável`
  const partes = [
    `${n(g.assinantes - f.assinantes)} de ${n(g.assinantes)} acessos fixos`,
    `${n(g.usuarios_apnic - f.usuarios_apnic)} de ${n(g.usuarios_apnic)} usuários estimados`,
    `${n(g.asns.length - f.asns)} de ${n(g.asns.length)} ${palavra(g.asns.length, 'ASN', 'ASNs')}`,
    `${n(g.municipios.length - f.municipios)} de ${n(g.municipios.length)} ${palavra(g.municipios.length, 'município', 'municípios')}`,
  ]
  return `${empresas}. Dependem delas ${partes.join(', ')}; sem elas, o grupo teria ${n(f.assinantes)} acessos fixos, ${n(f.usuarios_apnic)} usuários estimados, ${n(f.asns)} ${palavra(f.asns, 'ASN', 'ASNs')} e ${n(f.municipios)} ${palavra(f.municipios, 'município', 'municípios')}.`
}
