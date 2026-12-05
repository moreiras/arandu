// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html

// Grupos com sessão própria nos PTTs, por distância (`/ixps/adesao`, `/ixps/{code}/adesao`, `/ixps/{code}/adesao/grupos`): a unidade é o grupo
// econômico das operadoras com acessos de banda larga fixa no SICI. As contagens são medidas na data do snapshot; nada aqui é previsão.

/** As cinco situações de um grupo diante de um PTT, na ordem em que a API as publica. */
export type SituacaoAdesao = 'com_sessao' | 'por_terceiros' | 'sessao_em_outro_ptt' | 'em_nenhum_ptt' | 'sem_asn'

export interface AdesaoPercentis { p50_km: number | null; p80_km: number | null; p90_km: number | null }
/** As duas medidas de distância por grupo: o município atendido mais próximo e a mediana dos acessos. */
export interface AdesaoDistancia { mais_proximo: AdesaoPercentis; mediana: AdesaoPercentis }

export interface AdesaoSessoes {
  asns: number
  asns_de_grupos_com_acessos: number
  asns_sem_acessos_declarados: number
  grupos: number
}

/** Uma faixa de distância (do município atendido mais próximo). `grupos` não inclui `sem_asn`. `ate_km` nulo é a última faixa, sem limite. */
export interface AdesaoFaixa {
  de_km: number
  ate_km: number | null
  grupos: number
  com_sessao: number
  por_terceiros: number
  sessao_em_outro_ptt: number
  em_nenhum_ptt: number
  sem_asn: number
}

/** Curva acumulada: vetores paralelos; as frações vão de 0 a 1. */
export interface AdesaoPerfil { km: number[]; mais_proximo: number[]; mediana: number[] }

export interface AdesaoFortesResumo { grupos: number; distancia?: AdesaoDistancia | null }
export interface AdesaoFortes extends AdesaoFortesResumo { faixas?: AdesaoFaixa[] }

export interface AdesaoPttResumo {
  nome: string
  uf: string
  membros: number
  cdns: number
  sessoes: AdesaoSessoes
  distancia?: AdesaoDistancia | null
  /** As mesmas contagens só com vínculo de fato e de grau forte. */
  fortes?: AdesaoFortesResumo | null
}

export interface AdesaoPttDetalhe extends AdesaoPttResumo {
  perfil?: AdesaoPerfil | null
  faixas?: AdesaoFaixa[]
  fortes?: AdesaoFortes | null
}

export interface AdesaoTotais {
  grupos: number
  acessos: number
  grupos_sem_asn: number
  acessos_sem_asn: number
  grupos_com_sessao_em_algum_ptt: number
  acessos_sem_centroide?: number
  fortes?: { grupos: number; grupos_sem_asn: number; grupos_com_sessao_em_algum_ptt: number }
}

export interface AdesaoMeta {
  snapshot_date: string
  natureza: string
  metodo_versao: number
  /** A API publica uma lista de frases; um texto único também é aceito. */
  limites: string[] | string
  metodo: Record<string, string>
  situacoes: SituacaoAdesao[]
  parametros: { faixas_km?: number[]; perfil_km?: number[]; lista_max?: number; parcela_minima_municipio?: number; vinculo?: string } & Record<string, unknown>
  /** Mês do SICI e nomes dos insumos. */
  fontes: Record<string, string | null>
  insumos: Record<string, boolean | number>
  totais: AdesaoTotais
}

export interface AdesaoNacional extends AdesaoMeta {
  ptts: Record<string, AdesaoPttResumo>
}

export interface AdesaoPtt extends AdesaoMeta {
  code: string
  ptt: AdesaoPttDetalhe
  /** Grupos sem sessão própria neste PTT (a lista nominal guarda só os `lista_max` mais próximos); `null` quando o snapshot não tem o arquivo da lista. */
  lista_total: number | null
}

export interface AdesaoGrupo {
  cnpj: string
  empresa: string
  /** Quantas empresas (CNPJs raiz) o grupo reúne. */
  empresas: number
  asns: number[]
  acessos: number
  km_mais_proximo: number | null
  km_mediana: number | null
  situacao: SituacaoAdesao
  vinculo_provavel: boolean
}

export interface AdesaoGrupos {
  snapshot_date: string
  code: string
  /** Grupos sem sessão do PTT, sem filtro (o arquivo guarda só os `lista_max` mais próximos). */
  total: number
  /** Quantos dos que o arquivo guarda passam pelo filtro de situação; ausente em respostas sem o campo. */
  total_na_lista?: number
  lista_max: number
  limit: number
  offset: number
  situacao: SituacaoAdesao | null
  grupos: AdesaoGrupo[]
}
