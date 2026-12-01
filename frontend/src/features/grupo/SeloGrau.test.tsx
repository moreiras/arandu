// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { render } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { SeloGrau } from './SeloGrau'

describe('SeloGrau', () => {
  it('cada grau tem uma forma própria e o nome por extenso, então não depende da cor', () => {
    const formas = (['fato', 'forte', 'provavel'] as const).map((g) => {
      const { container, unmount } = render(<SeloGrau grau={g} />)
      const forma = container.querySelector('svg')!.getAttribute('data-forma')
      const texto = container.textContent
      unmount()
      return [forma, texto]
    })
    expect(formas).toEqual([['circulo', 'Grau: fato'], ['losango', 'Grau: forte'], ['losango-vazado', 'Grau: provável']])
  })
  it('a forma é decorativa, o nome acessível é o texto, e a descrição vai no title sem estado de hover', () => {
    const { container } = render(<SeloGrau grau="provavel" />)
    expect(container.querySelector('svg')).toHaveAttribute('aria-hidden', 'true')
    expect(container.querySelector('[data-grau="provavel"]')!.getAttribute('title')).toMatch(/^Grau provável: ligação com evidência menor/)
  })
  it('sem cor de alerta: só o tom do selo fato ou inferido, nunca vermelho ou verde de valor', () => {
    const { container } = render(<><SeloGrau grau="forte" /><SeloGrau grau="provavel" /></>)
    for (const svg of Array.from(container.querySelectorAll('svg'))) expect(svg.getAttribute('class')).toMatch(/text-inferido-700/)
    expect(container.innerHTML).not.toMatch(/red-|green-/)
  })
})
