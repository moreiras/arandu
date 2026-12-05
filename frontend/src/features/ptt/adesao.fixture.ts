// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { AdesaoFaixa, AdesaoGrupo, AdesaoGrupos, AdesaoNacional, AdesaoPtt, AdesaoPttDetalhe, AdesaoPttResumo } from '../../types/adesao'

/** Respostas de exemplo dos grupos com sessão própria, por distância (PTTs, empresas e CNPJs fictícios), no formato de `/ixps/adesao` e `/ixps/{code}/adesao`. */
const meta = {
  snapshot_date: '2026-12-01', natureza: 'inferido', metodo_versao: 1,
  limites: ['Só entram como grupo as operadoras com acessos de banda larga fixa declarados ao SICI.', 'Sessão própria é a vista no route server: acordo bilateral sem sessão com o route server não aparece.', 'As contagens descrevem a data do snapshot. O produto não estima quantos grupos vão abrir sessão.'],
  metodo: { unidade: 'Grupo econômico das operadoras com acessos de banda larga fixa no SICI.', sessao: 'O grupo tem sessão própria quando algum dos seus ASNs é vizinho direto do route server.', distancia: 'Duas medidas por grupo: o município atendido mais próximo e a mediana dos acessos.' },
  situacoes: ['com_sessao', 'por_terceiros', 'sessao_em_outro_ptt', 'em_nenhum_ptt', 'sem_asn'] as AdesaoNacional['situacoes'],
  parametros: { vinculo: 'grupo', parcela_minima_municipio: 0.01, faixas_km: [25, 50, 100, 200], perfil_km: [0, 25, 100, 400], lista_max: 300 },
  fontes: { sici: '2026-09', grupos: 'grupos_societarios', sessoes: 'route servers do IX.br' },
  insumos: { grupos_societarios: true, cdns: true, ptts_com_sessoes: 3 },
  totais: { grupos: 1000, acessos: 5_000_000, grupos_sem_asn: 700, acessos_sem_asn: 400_000, grupos_com_sessao_em_algum_ptt: 180, acessos_sem_centroide: 0, fortes: { grupos: 1010, grupos_sem_asn: 715, grupos_com_sessao_em_algum_ptt: 181 } },
}

const faixa = (de_km: number, ate_km: number | null, com_sessao: number, por_terceiros: number, sessao_em_outro_ptt: number, em_nenhum_ptt: number, sem_asn: number): AdesaoFaixa =>
  ({ de_km, ate_km, grupos: com_sessao + por_terceiros + sessao_em_outro_ptt + em_nenhum_ptt, com_sessao, por_terceiros, sessao_em_outro_ptt, em_nenhum_ptt, sem_asn })

export const FAIXAS_ZA: AdesaoFaixa[] = [faixa(0, 25, 30, 12, 0, 2, 20), faixa(25, 100, 10, 8, 1, 1, 9), faixa(100, 200, 4, 10, 2, 0, 7), faixa(200, null, 6, 30, 5, 4, 40)]

const dist = (a: [number, number, number], b: [number, number, number]) => ({
  mais_proximo: { p50_km: a[0], p80_km: a[1], p90_km: a[2] }, mediana: { p50_km: b[0], p80_km: b[1], p90_km: b[2] },
})

const ptt = (x: Partial<AdesaoPttResumo> & Pick<AdesaoPttResumo, 'nome' | 'uf'>): AdesaoPttResumo => ({
  membros: 20, cdns: 0, sessoes: { asns: 0, asns_de_grupos_com_acessos: 0, asns_sem_acessos_declarados: 0, grupos: 0 }, distancia: null, fortes: { grupos: 0, distancia: null }, ...x,
})

export const PTT_ADESAO_ZA = ptt({
  nome: 'Arandurápolis', uf: 'SP', membros: 120, cdns: 8,
  sessoes: { asns: 70, asns_de_grupos_com_acessos: 45, asns_sem_acessos_declarados: 25, grupos: 50 },
  distancia: dist([20, 150, 400], [35, 210, 500]), fortes: { grupos: 51, distancia: dist([20, 140, 400], [35, 200, 500]) },
})
export const PTT_ADESAO_ZB = ptt({
  nome: 'Tupãnópolis', uf: 'RJ', membros: 40, cdns: 2,
  sessoes: { asns: 11, asns_de_grupos_com_acessos: 5, asns_sem_acessos_declarados: 6, grupos: 5 },
  distancia: dist([30, 30, 30], [30, 261, 296]), fortes: { grupos: 5, distancia: dist([30, 30, 30], [30, 261, 296]) },
})
export const PTT_ADESAO_ZC = ptt({
  nome: 'Água Branca', uf: 'PR', membros: 12, cdns: 0,
  sessoes: { asns: 3, asns_de_grupos_com_acessos: 1, asns_sem_acessos_declarados: 2, grupos: 1 },
  distancia: dist([36, 36, 36], [90, 90, 90]), fortes: { grupos: 1, distancia: dist([36, 36, 36], [90, 90, 90]) },
})
export const PTT_ADESAO_ZD = ptt({ nome: 'Curumim', uf: 'RS', membros: 4 })

export const ADESAO_NACIONAL: AdesaoNacional = {
  ...meta,
  ptts: { za: PTT_ADESAO_ZA, zb: PTT_ADESAO_ZB, zc: PTT_ADESAO_ZC, zd: PTT_ADESAO_ZD },
}

const detalhe = (p: AdesaoPttResumo, extra: Partial<AdesaoPttDetalhe>): AdesaoPttDetalhe => ({ ...p, ...extra, fortes: { ...(p.fortes ?? { grupos: 0 }), ...(extra.fortes ?? {}) } })

export const ADESAO_PTT: AdesaoPtt = {
  ...meta, code: 'za', lista_total: 80,
  ptt: detalhe(PTT_ADESAO_ZA, {
    perfil: { km: [0, 25, 100, 400], mais_proximo: [0.1, 0.5, 0.8, 1], mediana: [0.05, 0.4, 0.7, 1] },
    faixas: FAIXAS_ZA,
  }),
}

/** PTT de um grupo só: P50 e P80 iguais, uma marca só na curva. */
export const ADESAO_PTT_ZC: AdesaoPtt = {
  ...meta, code: 'zc', lista_total: 3,
  ptt: detalhe(PTT_ADESAO_ZC, { perfil: { km: [0, 25, 100, 400], mais_proximo: [0, 1, 1, 1], mediana: [0, 0, 1, 1] }, faixas: [faixa(0, 25, 0, 1, 0, 0, 0), faixa(25, null, 1, 0, 0, 0, 1)] }),
}

export const ADESAO_PTT_VAZIO: AdesaoPtt = { ...meta, code: 'zd', lista_total: 0, ptt: detalhe(PTT_ADESAO_ZD, { perfil: null, faixas: [] }) }

export const grupo = (i: number, extra: Partial<AdesaoGrupo> = {}): AdesaoGrupo => ({
  cnpj: String(10000000000000 + i), empresa: `Provedora Fictícia ${i}`, empresas: 1, asns: [64500 + i], acessos: 1000 - i,
  km_mais_proximo: 10 + i, km_mediana: 50 + i, situacao: 'por_terceiros', vinculo_provavel: false, ...extra,
})

export const paginaGrupos = (de: number, qtd: number, extra: Partial<AdesaoGrupos> = {}, g: (i: number) => AdesaoGrupo = (i) => grupo(i)): AdesaoGrupos => ({
  snapshot_date: '2026-12-01', code: 'za', total: 80, lista_max: 300, limit: 100, offset: de, situacao: null,
  grupos: Array.from({ length: qtd }, (_, k) => g(de + k)), ...extra,
})
