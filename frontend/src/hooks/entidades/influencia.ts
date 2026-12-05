// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useQuery } from '@tanstack/react-query'
import { fetchInfluenciaNacional, fetchInfluenciaPtt } from '../../services/api'
import { useActiveDate } from '../useSnapshot'
import { IMUTAVEL } from './chaves'

/**
 * Influência estimada dos PTTs no país. `data === null` quer dizer que o snapshot é anterior ao modelo (a API responde 204): quem chama
 * mostra as visões antigas em vez de um erro.
 */
export function useInfluenciaNacional(ativo = true) {
  const date = useActiveDate()
  return useQuery({ queryKey: ['influencia-nacional', date], enabled: ativo && !!date, queryFn: () => fetchInfluenciaNacional(date ?? undefined), ...IMUTAVEL, retry: false })
}

/** Influência estimada de um PTT; `data === null` quando o snapshot não tem o modelo. */
export function useInfluenciaPtt(code: string | undefined) {
  const date = useActiveDate()
  return useQuery({ queryKey: ['influencia-ptt', code, date], enabled: !!code && !!date, queryFn: () => fetchInfluenciaPtt(code!, date ?? undefined), ...IMUTAVEL, retry: false })
}
