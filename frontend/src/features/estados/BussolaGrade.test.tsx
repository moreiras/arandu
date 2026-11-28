// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { beforeEach, describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { GradeUfs, POSICAO_UF } from './CartogramaUfs'
import { BussolaGrade, posicaoNaOrientacao, useOrientacaoGrade } from './BussolaGrade'
import { orientacaoPreferida, ORIENTACAO_NORTE, ORIENTACAO_SUL } from '../../lib/orientacaoMapa'

function Exemplo() {
  const [sul, alternar] = useOrientacaoGrade()
  return (
    <MemoryRouter>
      <BussolaGrade sulParaCima={sul} aoAlternar={alternar} />
      <GradeUfs valores={() => 1} maximo={1} texto={(v) => String(v)} rotulo="Teste" sulParaCima={sul} />
    </MemoryRouter>
  )
}

const celula = (uf: string) => screen.getByText(uf).closest('a') as HTMLElement

describe('orientação do cartograma das UFs', () => {
  beforeEach(() => localStorage.clear())

  it('sul para cima inverte colunas e linhas da grade, sem girar as células', () => {
    expect(posicaoNaOrientacao([2, 0], false)).toEqual([2, 0])
    expect(posicaoNaOrientacao([2, 0], true)).toEqual([4, 7])
    for (const pos of Object.values(POSICAO_UF)) expect(posicaoNaOrientacao(posicaoNaOrientacao(pos, true), true)).toEqual(pos)
  })

  it('começa na preferência dos mapas (sul para cima) e alterna pelo botão, gravando a escolha', () => {
    render(<Exemplo />)
    const [c, l] = POSICAO_UF.RS
    expect(celula('RS').style.gridColumn).toMatch(new RegExp(`^${7 - c}`))
    expect(celula('RS').style.gridRow).toMatch(new RegExp(`^${8 - l}`))
    expect(celula('RS').style.transform).toBe('')
    const botao = screen.getByRole('button', { name: /Girar o cartograma/ })
    fireEvent.click(botao)
    expect(orientacaoPreferida()).toBe(ORIENTACAO_NORTE)
    expect(celula('RS').style.gridColumn).toMatch(new RegExp(`^${c + 1}`))
    expect(celula('RS').style.gridRow).toMatch(new RegExp(`^${l + 1}`))
    fireEvent.click(botao)
    expect(orientacaoPreferida()).toBe(ORIENTACAO_SUL)
  })

  it('respeita a preferência norte já gravada e o botão é acessível por teclado', () => {
    localStorage.setItem('arandurape.mapa.orientacao', 'norte')
    render(<Exemplo />)
    const [c] = POSICAO_UF.RS
    expect(celula('RS').style.gridColumn).toMatch(new RegExp(`^${c + 1}`))
    const botao = screen.getByRole('button', { name: /Girar o cartograma/ })
    expect(botao.tagName).toBe('BUTTON')
    expect(botao.getAttribute('tabindex')).toBeNull()
  })
})
