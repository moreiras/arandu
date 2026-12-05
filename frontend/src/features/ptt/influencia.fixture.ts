// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { InfluenciaNacional, InfluenciaPtt, InfluenciaPttResumo } from '../../types/influencia'

/** Respostas de exemplo da influência estimada (municípios e PTTs fictícios), no formato de `api/services/influencia.py`. */
const meta = {
  snapshot_date: '2026-12-01', natureza: 'inferido', metodo_versao: 2,
  limites: 'Inferência a partir do roteamento observado; não é cobertura de rede nem tráfego por município.',
  metodo: { vinculo: 'ASNs do grupo econômico da operadora.', distancia: 'Preferência suave pelos PTTs mais próximos.', calibracao: 'Constante única de bps por acesso.' },
  parametros: { vinculo: 'grupo', lambda_km: 200, tau: 0.25, omega: 0.05, pesos_cdn: { '3': ['CDN Grande'] } },
  fontes: { sici: '2026-09', trafego_lido_em: '2026-11-29', grupos: 'grupos_societarios' },
  insumos: { grupos_societarios: true, rs_policy: true, cdns: 3, trafego: 4 },
  campos_fora: ['sem_asn', 'sem_espaco_anunciado', 'prefixo_fora_dos_ptts', 'conteudo_sem_ptt_viavel'],
  totais: {
    acessos: 10000, atribuidos: 6000, sem_asn: 500, sem_espaco_anunciado: 100, prefixo_fora_dos_ptts: 3000, conteudo_sem_ptt_viavel: 400, sem_centroide: 0,
    pares_modelados: 40, operadoras_modeladas: 12,
    somas_fortes: { atribuidos: 5900, sem_asn: 550, sem_espaco_anunciado: 100, prefixo_fora_dos_ptts: 3050, conteudo_sem_ptt_viavel: 400 },
  },
  calibracao: { kappa_bps_por_acesso: 600000, ptts_usados: 4, dispersao_log10: 0.5, r2: 0.8, inclinacao: 1.02 },
}

const ptt = (x: Partial<InfluenciaPttResumo> & Pick<InfluenciaPttResumo, 'nome' | 'uf'>): InfluenciaPttResumo => ({
  ponto: null, pix_aproximado: false, pix_total: 1, membros: 10, cdns: 1, acessos_atribuidos: 0, acessos_atribuidos_fortes: 0, operadoras: 0, municipios: 0, municipios_80: 0,
  p50_km: null, p80_km: null, p90_km: null, origem: null, perfil_km: [], trafego: { medio_bps: null, explicado_bps: null, medido_sobre_explicado: null }, ...x,
})

export const PTT_ZA = ptt({
  nome: 'Arandurápolis', uf: 'SP', ponto: [-23.6, -46.7], acessos_atribuidos: 4000, acessos_atribuidos_fortes: 3950, operadoras: 9, municipios: 3, municipios_80: 2,
  p50_km: 120, p80_km: 480, p90_km: 900, origem: { sessao_propria: 0.6352, terceiros: 0.3648 }, perfil_km: [[0, 0.1], [100, 0.45], [200, 0.6], [500, 0.82], [1000, 0.95]],
  trafego: { medio_bps: 4_000_000_000_000, explicado_bps: 2_400_000_000, medido_sobre_explicado: 1.634 },
})
export const PTT_ZB = ptt({
  nome: 'Tupãnópolis', uf: 'RJ', ponto: [-22.95, -43.25], pix_aproximado: true, acessos_atribuidos: 1500, acessos_atribuidos_fortes: 1450, operadoras: 4, municipios: 2, municipios_80: 1,
  p50_km: 30, p80_km: 90, p90_km: 140, origem: { sessao_propria: 0.5, terceiros: 0.5 }, perfil_km: [[0, 0.2], [100, 0.85], [200, 1]],
  trafego: { medio_bps: 400_000_000, explicado_bps: 900_000_000, medido_sobre_explicado: 0.444 },
})
export const PTT_ZC = ptt({
  nome: 'Guaraniópolis', uf: 'PR', ponto: [-25.45, -49.3], acessos_atribuidos: 500, acessos_atribuidos_fortes: 500, operadoras: 2, municipios: 1, municipios_80: 1,
  p50_km: 10, p80_km: 20, p90_km: 25, origem: { sessao_propria: 1, terceiros: 0 }, perfil_km: [[0, 0.5], [100, 1]],
  trafego: { medio_bps: 300_000_000, explicado_bps: 300_000_000, medido_sobre_explicado: 1 },
})
/** PTT sem carga no modelo: distâncias e origem nulas. */
export const PTT_ZD = ptt({ nome: 'Curumim', uf: 'RS', ponto: [-30, -51.2], trafego: { medio_bps: 1_000_000, explicado_bps: null, medido_sobre_explicado: null } })

export const INFLUENCIA_NACIONAL: InfluenciaNacional = {
  ...meta,
  ptts: { za: PTT_ZA, zb: PTT_ZB, zc: PTT_ZC, zd: PTT_ZD },
  campos_municipio: ['acessos', 'atribuidos', 'n_efetivo', 'fora', 'ptts'],
  municipios: {
    '9900001': [5000, 3500, 1.4, [200, 50, 1100, 150], [['za', 0.6], ['zb', 0.1]]],
    '9900002': [3000, 2000, 1.8, [200, 50, 600, 150], [['zb', 0.4], ['za', 0.2667]]],
    '9900003': [1000, 500, 1, [100, 0, 400, 0], [['zc', 0.5]]],
    '9900004': [1000, 0, null, [0, 0, 900, 100], []],
  },
}

export const INFLUENCIA_PTT: InfluenciaPtt = {
  ...meta, ixp: 'za',
  ptt: {
    ...PTT_ZA,
    pix: { total: 2, aproximado: true, pontos: [[-23.6, -46.7, 'coordenada'], [-23.5, -46.6, 'sede']] },
    municipios_parcela: { '9900001': [3000, 0.6], '9900002': [800, 0.2667], '9900005': [200, 0.04] },
  },
  municipios_nomes: { '9900001': 'Arandurápolis/SP', '9900002': 'Tupãnópolis/RJ', '9900005': 'Curumim do Sul/RS' },
}

export const INFLUENCIA_PTT_VAZIO: InfluenciaPtt = {
  ...meta, ixp: 'zd',
  ptt: { ...PTT_ZD, pix: { total: 1, aproximado: false, pontos: [[-30, -51.2, 'coordenada']] }, municipios_parcela: {} },
  municipios_nomes: {},
}
