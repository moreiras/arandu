// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html

/** Sinais de atividade depois da baixa, como a API os traz em `atividade_apos_baixa`. */
const ATIVIDADE: Record<string, string> = {
  asn: 'Um ASN continua registrado neste CNPJ no Registro.br.',
  sici_apos_baixa: 'A empresa declara acessos ao SICI em mês posterior à baixa.',
}

/** Texto completo da etiqueta (título e leitor de tela): a situação, a data e os sinais de atividade, sem causa. */
export function textoBaixada(situacao: string, data?: string | null, atividade?: string[] | null): string {
  const s = situacao.trim().toLowerCase()
  const partes = [`Empresa ${s} na Receita Federal${data ? ` em ${data.slice(0, 10)}` : ''}.`]
  for (const a of atividade ?? []) if (ATIVIDADE[a]) partes.push(ATIVIDADE[a])
  return partes.join(' ')
}

/**
 * Etiqueta "Baixada" (ou "Nula") da empresa extinta na Receita, em destaque de tom neutro: a cor chama a atenção sem expressar juízo
 * (nada de vermelho de alerta). O texto visível já dá o nome; data e sinais de atividade vão no título e, para o leitor de tela, em texto.
 * Empresa ativa (ou sem situação) não mostra nada.
 */
export function EtiquetaBaixada({ situacao, data, atividade, className = '' }: {
  situacao?: string | null
  data?: string | null
  atividade?: string[] | null
  className?: string
}) {
  const s = (situacao ?? '').trim().toLowerCase()
  if (s !== 'baixada' && s !== 'nula') return null
  const texto = textoBaixada(s, data, atividade)
  return (
    <span className={`inline-block text-xs font-semibold bg-gray-700 text-white rounded px-1.5 py-0.5 ${className}`} title={texto} data-testid="etiqueta-baixada">
      {s === 'baixada' ? 'Baixada' : 'Nula'}<span className="sr-only">: {texto}</span>
    </span>
  )
}
