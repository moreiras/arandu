// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { GrupoFontes, Kpi, ResumoEmTexto } from '../../components/ui'
import { kpisCdn, REGRAS_FICHA_CDN, sinteseCdn, type NumerosCdn } from './numerosCdn'

/**
 * Ficha-resumo da CDN, no mesmo desenho da ficha do AS (PT-30): primeiro os cartões agregados dos ASes do grupo, depois o resumo em texto
 * por regras fixas. Selos, fontes e datas dos cartões ficam no bloco recolhido da seção.
 */
export function FichaCdn({ nome, numeros, snapshot }: { nome: string; numeros: NumerosCdn; snapshot: string | null | undefined }) {
  return (
    <section aria-label="Resumo da CDN" className="rounded-lg border border-gray-200 bg-white p-4 space-y-3" data-testid="ficha-cdn">
      <GrupoFontes snapshot={snapshot}>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-6">
          {kpisCdn(numeros).map((k) => (
            <Kpi key={k.id} rotulo={k.rotulo} valor={k.valor == null ? null : k.valor.toLocaleString('pt-BR')} selo={k.selo} fonte={k.fonte} dataRef={snapshot} />
          ))}
        </div>
        <ResumoEmTexto frases={sinteseCdn(nome, numeros, snapshot)} regras={REGRAS_FICHA_CDN}
          notaComoLer="A lista de ASes de cada CDN é uma curadoria do projeto e pode estar incompleta; os números somam os ASes dessa lista." />
      </GrupoFontes>
    </section>
  )
}
