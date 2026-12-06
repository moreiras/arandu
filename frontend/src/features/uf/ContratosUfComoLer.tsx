// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { ContratosUf } from '../../types/api'

const pct = (v: number) => `${(v * 100).toLocaleString('pt-BR', { maximumFractionDigits: 0 })}%`
const n = (v: number) => v.toLocaleString('pt-BR')

/**
 * Conteúdo do "Como ler" das contratações de telecomunicações de uma UF. O alcance (Compras.gov.br, matriz, universo de telecom, UF do comprador) e o que os
 * números não são ficam em texto fixo; a medida da classificação sai dos números publicados com os dados (`classificacao.avaliacao`).
 */
export function ComoLerContratosUf({ d }: { d: ContratosUf }) {
  const a = d.classificacao.avaliacao
  const k = d.cobertura
  const semMedida = (a?.sem_medida ?? []).map((c) => d.classificacao.classes[c]).filter((r): r is string => !!r)
  return (
    <div className="space-y-2" data-testid="como-ler-contratos-uf">
      <p>
        <strong>O que entra.</strong> Só contratações da Lei 14.133 realizadas no sistema Compras.gov.br, ou seja, as de órgãos federais e as dos órgãos estaduais e
        municipais que usam esse sistema. O que um órgão publicou no PNCP por outra plataforma não aparece aqui.
      </p>
      <p>
        <strong>Quem entra.</strong> Só o CNPJ de matriz de cada empresa, e só as empresas do universo de telecom consultado.
        {k.raizes_no_universo != null && k.raizes_com_leitura != null && ` Até este snapshot, ${n(k.raizes_com_leitura)} de ${n(k.raizes_no_universo)} empresas do universo foram lidas.`}{' '}
        Contrato em nome de filial não aparece.
      </p>
      <p>
        <strong>Qual UF.</strong> A UF é a do órgão comprador. Ela pode ser diferente do local onde o serviço é prestado. Órgãos federais sediados na UF pesam muito no que foi lido.
      </p>
      <p data-testid="como-ler-contratos-contagem">
        <strong>O que os números são.</strong> São contagens do que foi lido. Não indicam participação de mercado nem valor pago, e a empresa que não aparece pode ter vendido
        sem que a leitura tenha chegado a ela: ausência não é zero. Um resultado de item não é contrato assinado nem pagamento. A tabela traz as empresas em ordem alfabética e sem valor por empresa.
      </p>
      <p>
        <strong>Grupo econômico.</strong> O grupo é inferido pelo quadro societário e por outras ligações, cada uma com um grau, forte ou provável. Os números de grupo aparecem
        ao lado da versão só com vínculos fortes, que mostra quanto da contagem depende dos vínculos prováveis.
      </p>
      <div data-testid="como-ler-classe">
        <p>
          <strong>Classe de serviço.</strong> A classe de cada contratação vem de regras automáticas aplicadas ao texto do objeto da contratação. As regras erram, e o
          selo de inferido marca isso. Conectividade reúne as classes {d.classificacao.conectividade.map((c) => d.classificacao.classes[c]).filter(Boolean).join(' e ')}; telecomunicações inclui também as demais classes de serviço de telecom.
        </p>
        {a ? (
          <>
            <p>
              <strong>Quanto as regras acertam.</strong> A medida foi feita em {a.medida_em}, sobre {n(a.n)} objetos. {a.amostra}.
            </p>
            <ul className="list-disc space-y-0.5 pl-5">
              <li>Separar telecom de fora de telecom: precisão de {pct(a.telecom.precisao)} e revocação de {pct(a.telecom.revocacao)}.</li>
              <li>Marcar conectividade: precisão de {pct(a.conectividade.precisao)} e revocação de {pct(a.conectividade.revocacao)}.</li>
              {a.acuracia_classe != null && <li>Acertar a classe fina: acurácia de {pct(a.acuracia_classe)}.</li>}
            </ul>
            <p>Precisão é a parte das contratações marcadas que de fato pertencem ao recorte. Revocação é a parte das contratações do recorte que a regra encontrou.</p>
            {semMedida.length > 0 && <p>Sem medida, por falta de exemplos na amostra: {semMedida.join('; ')}.</p>}
            <p>{a.leitura}</p>
          </>
        ) : (
          <p>Este snapshot não traz a medida das regras.</p>
        )}
      </div>
      <p>
        Fonte: {d.fonte.nome}, consultada em {d.fonte.consultado_em.split('-').reverse().join('/')}; licença dos dados: {d.licenca}. O snapshot é de {d.snapshot_date}.
      </p>
    </div>
  )
}
