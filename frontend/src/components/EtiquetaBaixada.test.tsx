// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import { EtiquetaBaixada, textoBaixada } from './EtiquetaBaixada'

describe('EtiquetaBaixada', () => {
  it('mostra "Baixada" com a data e os sinais de atividade no nome acessível, em tom neutro', () => {
    render(<EtiquetaBaixada situacao="baixada" data="2025-01-02" atividade={['asn', 'sici_apos_baixa']} />)
    const e = screen.getByTestId('etiqueta-baixada')
    expect(e.textContent).toMatch(/^Baixada: Empresa baixada na Receita Federal em 2025-01-02\. Um ASN continua registrado/)
    expect(e.textContent).toMatch(/declara acessos ao SICI em mês posterior à baixa\.$/)
    expect(e.className).toMatch(/bg-gray-700/)
    expect(e.className).not.toMatch(/red|green/)
  })

  it('aceita a situação em maiúsculas (cadastro do ASN) e a nula', () => {
    const { rerender } = render(<EtiquetaBaixada situacao="BAIXADA" />)
    expect(screen.getByTestId('etiqueta-baixada').textContent).toBe('Baixada: Empresa baixada na Receita Federal.')
    rerender(<EtiquetaBaixada situacao="nula" />)
    expect(screen.getByTestId('etiqueta-baixada').textContent?.startsWith('Nula')).toBe(true)
  })

  it('empresa ativa, inapta ou sem situação não mostra nada', () => {
    for (const s of [undefined, null, '', 'ATIVA', 'inapta']) {
      const { container, unmount } = render(<EtiquetaBaixada situacao={s} />)
      expect(container.textContent).toBe('')
      unmount()
    }
  })

  it('ignora sinal de atividade desconhecido', () => {
    expect(textoBaixada('baixada', null, ['outro'])).toBe('Empresa baixada na Receita Federal.')
  })
})
