// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { fetchAdesaoGrupos, fetchAdesaoNacional, fetchAdesaoPtt } from '../../services/api'
import type { SituacaoAdesao } from '../../types/adesao'
import { useActiveDate } from '../useSnapshot'
import { IMUTAVEL } from './chaves'

/** Quantos grupos a lista nominal pede por vez: o que a API entrega sem login. */
export const GRUPOS_POR_PEDIDO = 100

/** Grupos com sessão própria, por distância, todos os PTTs. `data === null`: o snapshot é anterior ao produto (204) e a página fica como estava. */
export function useAdesaoNacional(ativo = true) {
  const date = useActiveDate()
  return useQuery({ queryKey: ['adesao-nacional', date], enabled: ativo && !!date, queryFn: () => fetchAdesaoNacional(date ?? undefined), ...IMUTAVEL, retry: false })
}

/** Grupos com sessão própria, por distância de um PTT; `data === null` quando o snapshot não tem o produto. */
export function useAdesaoPtt(code: string | undefined) {
  const date = useActiveDate()
  return useQuery({ queryKey: ['adesao-ptt', code, date], enabled: !!code && !!date, queryFn: () => fetchAdesaoPtt(code!, date ?? undefined), ...IMUTAVEL, retry: false })
}

/**
 * Lista nominal dos grupos sem sessão, carregada só quando `ativo` e 100 por vez. O primeiro pedido é aberto; os seguintes (`offset` > 0)
 * exigem login e, sem ele, a API responde 401: o modal de login abre pelo mecanismo padrão e a lista continua com o que já tinha.
 */
export function useAdesaoGrupos(code: string | undefined, situacao: SituacaoAdesao | null, ativo: boolean) {
  const date = useActiveDate()
  return useInfiniteQuery({
    queryKey: ['adesao-grupos', code, date, situacao],
    enabled: ativo && !!code && !!date,
    initialPageParam: 0,
    queryFn: ({ pageParam }) => fetchAdesaoGrupos(code!, { date: date ?? undefined, situacao, limit: GRUPOS_POR_PEDIDO, offset: pageParam }),
    getNextPageParam: (ultima, todas) => {
      const lidos = todas.reduce((s, p) => s + p.grupos.length, 0)
      return ultima.grupos.length > 0 && lidos < (ultima.total_na_lista ?? Math.min(ultima.total, ultima.lista_max)) ? lidos : undefined
    },
    ...IMUTAVEL,
    retry: false,
  })
}
