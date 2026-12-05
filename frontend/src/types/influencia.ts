// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html

// Influência estimada dos PTTs (`/ixps/influencia`, `/ixps/{code}/influencia`): os acessos do SICI de cada município repartidos entre os PTTs.
// A leitura da forma compacta (listas por posição) fica em `lib/influencia.ts`; os componentes não indexam as listas diretamente.

/** Os quatro motivos de um acesso ficar fora do IX.br, na ordem de `campos_fora`. */
export type MotivoFora = 'sem_asn' | 'sem_espaco_anunciado' | 'prefixo_fora_dos_ptts' | 'conteudo_sem_ptt_viavel'

export interface InfluenciaTotais {
  acessos: number
  atribuidos: number
  sem_asn: number
  sem_espaco_anunciado: number
  prefixo_fora_dos_ptts: number
  conteudo_sem_ptt_viavel: number
  sem_centroide: number
  pares_modelados: number
  operadoras_modeladas: number
  /** As mesmas somas só com vínculos de fato e fortes do grupo econômico (regra de `somas_fortes`). */
  somas_fortes?: Partial<Record<'atribuidos' | MotivoFora, number>>
}

/** Ajuste entre a carga atribuída e o tráfego medido; `null` em dataset pequeno. */
export interface InfluenciaCalibracao {
  kappa_bps_por_acesso: number | null
  ptts_usados: number | null
  dispersao_log10: number | null
  r2: number | null
  inclinacao: number | null
}

export interface InfluenciaTrafego {
  medio_bps: number | null
  explicado_bps: number | null
  medido_sobre_explicado: number | null
}

/** Um PTT no modelo. Distâncias e origem são `null` quando o PTT não recebe acesso. */
export interface InfluenciaPttResumo {
  nome: string
  uf: string
  ponto: [number, number] | null
  /** Só no resumo nacional (`/ixps/influencia`); a rota por PTT traz `pix` completo. */
  pix_aproximado?: boolean
  pix_total?: number | null
  membros: number
  cdns: number
  acessos_atribuidos: number
  acessos_atribuidos_fortes?: number | null
  operadoras: number
  municipios: number
  /** Menor número de municípios que soma 80% dos acessos atribuídos. */
  municipios_80: number
  p50_km: number | null
  p80_km: number | null
  p90_km: number | null
  origem: { sessao_propria: number; terceiros: number } | null
  /** Curva de alcance: [distância em km, fração acumulada dos acessos atribuídos até ela]. */
  perfil_km: Array<[number, number]> | null
  trafego: InfluenciaTrafego | null
}

export interface InfluenciaMeta {
  snapshot_date: string
  natureza: string
  metodo_versao: number
  limites: string
  metodo: Record<string, string>
  parametros: { vinculo?: string; lambda_km?: number; tau?: number; omega?: number; pesos_cdn?: Record<string, string[]> } & Record<string, unknown>
  /** Mês do SICI, data da leitura do tráfego e nomes dos insumos (`grupos`, `prefixos`...). */
  fontes: Record<string, string | null>
  insumos: Record<string, boolean | number>
  campos_fora: string[]
  totais: InfluenciaTotais
  calibracao: InfluenciaCalibracao
}

/** Município na forma compacta: valores na ordem de `campos_municipio` (acessos, atribuídos, n_efetivo, fora, ptts). */
export type InfluenciaMunicipioBruto = [number, number, number | null, number[], Array<[string, number]>]

export interface InfluenciaNacional extends InfluenciaMeta {
  ptts: Record<string, InfluenciaPttResumo>
  campos_municipio: string[]
  municipios: Record<string, InfluenciaMunicipioBruto>
}

export interface InfluenciaPix {
  total: number
  aproximado: boolean
  pontos: Array<[number, number, 'coordenada' | 'endereco' | 'sede']>
}

export interface InfluenciaPttDetalhe extends InfluenciaPttResumo {
  pix: InfluenciaPix
  /** IBGE → [acessos atribuídos ao PTT, parcela dos acessos do município que vai ao PTT]. */
  municipios_parcela: Record<string, [number, number]>
}

export interface InfluenciaPtt extends InfluenciaMeta {
  ixp: string
  ptt: InfluenciaPttDetalhe
  /** IBGE → "Nome/UF". */
  municipios_nomes: Record<string, string>
}
