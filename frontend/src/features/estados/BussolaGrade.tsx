// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useState } from 'react'
import { lembrarOrientacao, orientacaoPreferida, ORIENTACAO_NORTE, ORIENTACAO_SUL } from '../../lib/orientacaoMapa'

/** Posição (coluna, linha) de uma célula da grade na orientação escolhida: sul para cima inverte colunas e linhas (giro de 180° das posições, sem girar o texto das células). */
export function posicaoNaOrientacao([col, lin]: [number, number], sulParaCima: boolean, colunas = 7, linhas = 8): [number, number] {
  return sulParaCima ? [colunas - 1 - col, linhas - 1 - lin] : [col, lin]
}

/** Orientação da grade: começa na preferência lembrada pelos mapas e, ao alternar, grava a nova escolha. */
export function useOrientacaoGrade(): [boolean, () => void] {
  const [sul, setSul] = useState(() => orientacaoPreferida() === ORIENTACAO_SUL)
  const alternar = () => {
    const novo = !sul
    lembrarOrientacao(novo ? ORIENTACAO_SUL : ORIENTACAO_NORTE)
    setSul(novo)
  }
  return [sul, alternar]
}

/** A mesma bússola dos mapas (alterna norte e sul para cima), para a grade das UFs. */
export function BussolaGrade({ sulParaCima, aoAlternar, pequeno = false }: { sulParaCima: boolean; aoAlternar: () => void; pequeno?: boolean }) {
  const nome = 'Girar o cartograma (norte/sul)'
  return (
    <div className={`mb-2 mx-auto flex justify-end ${pequeno ? 'max-w-[17rem]' : 'max-w-md'}`}>
      <button type="button" onClick={aoAlternar} aria-label={nome} title={`${nome}: ${sulParaCima ? 'sul para cima' : 'norte para cima'}`} data-testid="bussola-grade"
        className="inline-flex h-[29px] w-[29px] items-center justify-center rounded border border-gray-300 bg-white hover:bg-gray-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-primario-600">
        <svg viewBox="0 0 20 20" width="20" height="20" aria-hidden="true" style={{ transform: `rotate(${sulParaCima ? 180 : 0}deg)`, transition: 'transform 300ms' }}>
          <path d="M10 2 L14 10 L6 10 Z" fill="#111827" />
          <path d="M10 18 L14 10 L6 10 Z" fill="#9ca3af" />
        </svg>
      </button>
    </div>
  )
}
