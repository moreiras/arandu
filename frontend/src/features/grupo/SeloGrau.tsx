// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { DESCRICAO_GRAU, ROTULO_GRAU, type GrauExibido } from './graus'

/**
 * Selo do grau de uma empresa ou de um ASN no grupo: fato, forte ou provável. A forma diz o grau e o nome vem sempre por extenso ao lado, então a leitura
 * não depende da cor: círculo cheio (fato), losango cheio (forte) e losango vazado (provável). A cor é a do selo do vocabulário (fato ou inferido), que
 * indica a natureza do dado e não ordena nem julga: o que ordena é a forma. Sem estado no hover (o `title` é do navegador).
 */
export function SeloGrau({ grau, className = '' }: { grau: GrauExibido; className?: string }) {
  const cor = grau === 'fato' ? 'text-fato-700' : 'text-inferido-700'
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap text-xs text-gray-800 ${className}`} data-grau={grau} title={`Grau ${ROTULO_GRAU[grau]}: ${DESCRICAO_GRAU[grau]}`}>
      <svg viewBox="0 0 10 10" width={12} height={12} aria-hidden="true" focusable="false" className={`flex-shrink-0 ${cor}`} data-forma={grau === 'fato' ? 'circulo' : grau === 'forte' ? 'losango' : 'losango-vazado'}>
        {grau === 'fato'
          ? <circle cx="5" cy="5" r="4.2" fill="currentColor" />
          : <polygon points="5,0.8 9.2,5 5,9.2 0.8,5" fill={grau === 'forte' ? 'currentColor' : 'none'} stroke="currentColor" strokeWidth={1.4} />}
      </svg>
      <span><span className="sr-only">Grau: </span>{ROTULO_GRAU[grau]}</span>
    </span>
  )
}
