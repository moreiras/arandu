// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { SeloMarca } from '../../components/ui/SeloMarca'
import type { ContratosClassificacao, ContratosQuebraClasse, ContratosTotais } from '../../types/api'

const n = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))
const reais = (v?: number | null) => (v == null ? '—' : `R$ ${v.toLocaleString('pt-BR', { maximumFractionDigits: 0 })}`)

/** Esfera do órgão como informada na fonte. */
export const ESFERA: Record<string, string> = { federal: 'Federal', estadual: 'Estadual', municipal: 'Municipal', distrital: 'Distrital', nao_detalhada: 'Ainda não detalhada' }

/** Rótulo de uma classe de serviço: vem da `classificacao` publicada com os dados; sem ela, `null` (o id da regra não é texto para o leitor). */
export const rotuloClasse = (c: ContratosClassificacao | null | undefined, id: string | null | undefined): string | null => (id ? (c?.classes[id] ?? null) : null)

/** Rótulos dos marcadores de uma contratação ("Com BGP ou sistema autônomo"), na ordem recebida; marcador sem rótulo publicado não aparece. */
export const rotulosMarcadores = (c: ContratosClassificacao | null | undefined, ids: string[] | null | undefined): string[] =>
  (ids ?? []).map((m) => c?.marcadores[m]).filter((r): r is string => !!r)

/** Há quebra por classe nesta soma? Snapshot anterior à classificação não traz os campos e o bloco fica como era. */
export const temQuebra = (q: ContratosQuebraClasse | null | undefined): boolean => !!q && (q.telecom != null || q.conectividade != null || (q.por_classe?.length ?? 0) > 0)

/** Selo de inferido com o texto que diz de onde vem a classe. O nome acessível do selo traz o significado. */
export function ClasseInferida() {
  return (
    <span className="inline-flex flex-wrap items-center gap-x-2 text-xs text-gray-700" data-testid="classe-inferida">
      <SeloMarca selo="inferido" legivel />
      <span>classe de serviço inferida por regra sobre o texto do objeto da contratação</span>
    </span>
  )
}

const LINHAS: Array<{ campo: 'telecom' | 'conectividade' | 'fora_telecom' | 'nao_classificada'; rotulo: string; classe?: string; nota?: string }> = [
  { campo: 'telecom', rotulo: 'Telecomunicações', nota: 'soma de todas as classes de telecomunicações' },
  { campo: 'conectividade', rotulo: 'Conectividade (Internet dedicada e banda larga)', nota: 'já está contada em telecomunicações' },
  { campo: 'fora_telecom', rotulo: 'Fora de telecomunicações', classe: 'fora_telecom' },
  { campo: 'nao_classificada', rotulo: 'Sem objeto lido', classe: 'nao_classificada' },
]

function Celulas({ t }: { t: ContratosTotais | null | undefined }) {
  return (
    <>
      <td className="pr-3 text-right tabular-nums">{n(t?.contratacoes)}</td>
      <td className="pr-3 text-right tabular-nums">{reais(t?.valor)}</td>
    </>
  )
}

/**
 * Contratações por classe de serviço: telecomunicações, conectividade e fora de telecomunicações lado a lado (contratações e valor homologado) e, abaixo,
 * a lista por classe. Com `fortes` (grupo econômico), cada linha ganha as colunas da soma só com vínculos fortes. A classe é inferida por regra: o selo diz isso.
 * Sem os campos (snapshot antigo) não desenha nada.
 */
export function QuebraPorClasse({ soma, fortes, classificacao, testId = 'contratos-quebra-classe' }: {
  soma: ContratosQuebraClasse
  fortes?: ContratosQuebraClasse | null
  classificacao?: ContratosClassificacao | null
  testId?: string
}) {
  if (!temQuebra(soma)) return null
  const classes = (soma.por_classe ?? []).filter((c) => rotuloClasse(classificacao, c.classe))
  const porClasseFortes = new Map((fortes?.por_classe ?? []).map((c) => [c.classe, c]))
  const comFortes = !!fortes && temQuebra(fortes)
  const cabFortes = comFortes && (
    <>
      <th scope="col" className="pr-3 text-right">Contratações, só vínculos fortes</th>
      <th scope="col" className="text-right">Valor, só vínculos fortes</th>
    </>
  )
  return (
    <div className="space-y-2" data-testid={testId}>
      <div className="flex flex-wrap items-baseline gap-x-3">
        <h3 className="text-sm font-semibold text-gray-800">Contratações por classe de serviço</h3>
        <ClasseInferida />
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs" data-testid="contratos-quebra-telecom">
          <caption className="sr-only">Contratações e valor homologado em telecomunicações, em conectividade e fora de telecomunicações</caption>
          <thead><tr className="text-left text-gray-500">
            <th scope="col" className="py-1 pr-3">Recorte</th>
            <th scope="col" className="pr-3 text-right">Contratações</th>
            <th scope="col" className={comFortes ? 'pr-3 text-right' : 'text-right'}>Valor homologado</th>
            {cabFortes}
          </tr></thead>
          <tbody>
            {LINHAS.filter((l) => soma[l.campo] != null).map((l) => (
              <tr key={l.campo} className="border-t border-gray-100" data-testid={`quebra-${l.campo}`}>
                <th scope="row" className="py-1 pr-3 text-left font-normal">
                  {rotuloClasse(classificacao, l.classe) ?? l.rotulo}
                  {l.nota && <span className="block text-gray-500">{l.nota}</span>}
                </th>
                <td className="pr-3 text-right tabular-nums">{n(soma[l.campo]?.contratacoes)}</td>
                <td className={`${comFortes ? 'pr-3 ' : ''}text-right tabular-nums`}>{reais(soma[l.campo]?.valor)}</td>
                {comFortes && <Celulas t={fortes?.[l.campo]} />}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {classes.length > 0 && (
        <details>
          <summary className="cursor-pointer text-xs text-primario-700">Lista por classe de serviço ({n(classes.length)} {classes.length === 1 ? 'classe' : 'classes'})</summary>
          <div className="mt-2 overflow-x-auto">
            <table className="w-full text-xs" data-testid="contratos-por-classe">
              <caption className="sr-only">Contratações e valor homologado por classe de serviço</caption>
              <thead><tr className="text-left text-gray-500">
                <th scope="col" className="py-1 pr-3">Classe de serviço</th>
                <th scope="col" className="pr-3 text-right">Contratações</th>
                <th scope="col" className={comFortes ? 'pr-3 text-right' : 'text-right'}>Valor homologado</th>
                {cabFortes}
              </tr></thead>
              <tbody>
                {classes.map((c) => (
                  <tr key={c.classe} className="border-t border-gray-100">
                    <th scope="row" className="py-1 pr-3 text-left font-normal">{rotuloClasse(classificacao, c.classe)}</th>
                    <td className="pr-3 text-right tabular-nums">{n(c.contratacoes)}</td>
                    <td className={`${comFortes ? 'pr-3 ' : ''}text-right tabular-nums`}>{reais(c.valor)}</td>
                    {comFortes && <Celulas t={porClasseFortes.get(c.classe)} />}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </div>
  )
}
