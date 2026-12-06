// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useSearchParams } from 'react-router-dom'
import type { OrigemCompras, PncpCobertura } from '../../types/api'
import { dataBr } from './formato'

const OPCOES: Array<{ id: OrigemCompras; rotulo: string }> = [
  { id: 'compras_gov', rotulo: 'Compras.gov.br, por fornecedor de telecom' },
  { id: 'pncp', rotulo: 'PNCP, todas as plataformas' },
]

/** A origem dos números nas abas "Quem fornece" e "Preços": `?origem=pncp`; sem o parâmetro (ou com valor desconhecido) vale o Compras.gov.br, que é o padrão e não aparece na URL. */
export function useOrigemCompras(): [OrigemCompras, (o: OrigemCompras) => void] {
  const [params, setParams] = useSearchParams()
  const origem: OrigemCompras = params.get('origem') === 'pncp' ? 'pncp' : 'compras_gov'
  const escolher = (o: OrigemCompras) => setParams((anterior) => {
    const novo = new URLSearchParams(anterior)
    if (o === 'compras_gov') novo.delete('origem'); else novo.set('origem', o)
    return novo
  })
  return [origem, escolher]
}

/** O dia de publicação mais antigo já lido, entre as modalidades (data ISO, que ordena como texto); `null` quando a cobertura não o traz. */
export function dataMaisAntigaLida(k: PncpCobertura | null | undefined): string | null {
  if (!k) return null
  const datas = [
    ...Object.values(k.dias_publicacao ?? {}).map((m) => m.de),
    ...Object.values(k.historico?.dia_mais_antigo ?? {}),
  ].filter((d): d is string => !!d)
  return datas.length > 0 ? datas.reduce((a, b) => (a < b ? a : b)) : null
}

/** Grupo de botões de rádio com as duas origens. Fica no componente de aba que não é remontado ao trocar de origem, para o foco do teclado não se perder. */
export function SeletorOrigem({ origem, aoEscolher }: { origem: OrigemCompras; aoEscolher: (o: OrigemCompras) => void }) {
  return (
    <fieldset className="space-y-1" data-testid="compras-origem">
      <legend className="text-xs font-medium text-gray-700">Origem dos dados</legend>
      <div className="flex flex-wrap gap-x-6 gap-y-1">
        {OPCOES.map((o) => (
          <label key={o.id} className="inline-flex cursor-pointer items-center gap-2 text-sm text-gray-800">
            <input type="radio" name="origem-compras" value={o.id} checked={origem === o.id} onChange={() => aoEscolher(o.id)} className="h-4 w-4" />
            {o.rotulo}
          </label>
        ))}
      </div>
    </fieldset>
  )
}

/** Frase logo abaixo do seletor: o que a origem escolhida cobre e o que não cobre, e que as duas não se somam. */
export function FraseOrigem({ origem, desde }: { origem: OrigemCompras; desde?: string | null }) {
  return (
    <p className="max-w-[80ch] text-sm text-gray-700" data-testid="compras-origem-frase">
      {origem === 'pncp'
        ? <>PNCP, todas as plataformas: contratações de todas as esferas e plataformas publicadas no PNCP, lidas por data de publicação{desde ? <> a partir de {dataBr(desde)}</> : null}. O histórico ainda está em construção e o resultado de uma contratação leva semanas para aparecer. </>
        : <>Compras.gov.br, por fornecedor de telecom: só o que foi realizado nesse sistema, lido pelo CNPJ de matriz de empresas do universo de telecomunicações, em rodízio. O que um órgão contratou por outra plataforma não aparece. </>}
      As duas origens se sobrepõem em parte, porque o que veio pelo Compras.gov.br aparece nas duas, e por isso os números não devem ser somados.
    </p>
  )
}
