// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { VERBETES, type CategoriaGlossario, type Verbete } from './verbetes'

/** Minúsculas e sem acento: "Prontidão" e "prontidao" casam. */
export function normalizar(texto: string): string {
  return texto.normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase()
}

/** Inicial do termo para o índice de letras (sem acento, maiúscula). */
export function letraDe(v: Verbete): string {
  return normalizar(v.termo).charAt(0).toUpperCase()
}

/** Verbetes em ordem alfabética do termo, pela regra do português. */
export function ordenados(lista: Verbete[] = VERBETES): Verbete[] {
  return [...lista].sort((a, b) => a.termo.localeCompare(b.termo, 'pt-BR', { sensitivity: 'base' }))
}

/** Filtro do cliente: todas as palavras da busca precisam aparecer no termo, na sigla expandida, na definição ou no "No site". */
export function filtrar(lista: Verbete[], busca: string, categoria: CategoriaGlossario | '' = ''): Verbete[] {
  const palavras = normalizar(busca).split(/\s+/).filter(Boolean)
  return lista.filter((v) => {
    if (categoria && v.categoria !== categoria) return false
    if (!palavras.length) return true
    const alvo = normalizar([v.termo, v.expansao, v.id, v.definicao, v.noSite].filter(Boolean).join(' '))
    return palavras.every((p) => alvo.includes(p))
  })
}

export const verbetePorId = (id: string): Verbete | undefined => VERBETES.find((v) => v.id === id)
