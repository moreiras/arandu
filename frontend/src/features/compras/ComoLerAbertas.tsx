// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { LicitacoesAbertasResumo } from '../../types/api'
import { dataHoraBr, semCodigo } from './abertas'
import { dataBr, listaE, n, pct0 } from './formato'
import { foraDaLista } from './sinteseAbertas'

/**
 * "Como ler" da aba "Em aberto". O alcance, a cobertura da consulta, os limites e a medida da classificação saem do que a API publica; o texto fixo diz o que a lista é e o que ela não é.
 * Sem número inventado: a precisão é a de `classificacao.avaliacao`, com a descrição da amostra como vier.
 */
export function ComoLerAbertas({ d }: { d: LicitacoesAbertasResumo }) {
  const k = d.cobertura
  const l = k.contratacoes_em_aberto_lidas
  const a = d.classificacao.avaliacao
  // A medida de editais publica `acuracia_classe_telecom`; a de contratos, `acuracia_classe`. Mostra a que vier.
  const acuraciaFina = a ? (a.acuracia_classe_telecom ?? a.acuracia_classe ?? null) : null
  const conectividade = d.classificacao.conectividade.map((c) => d.classificacao.classes[c]).filter(Boolean)
  const fora = foraDaLista(d)
  return (
    <div className="space-y-2" data-testid="como-ler-compras-abertas">
      <p>
        <strong>O que entra.</strong> Contratações de telecomunicações publicadas no PNCP (Lei 14.133) cuja situação é "Divulgada no PNCP" e cujo recebimento de propostas termina depois da coleta.
        É o que a fonte declarava no instante da coleta: a situação muda em horas, por suspensão, revogação ou prorrogação, e o sistema de origem de cada licitação é a referência.
        Datas e horas estão no horário de Brasília.
      </p>
      <div data-testid="como-ler-abertas-cobertura">
        <p>
          <strong>Cobertura.</strong> A consulta ao PNCP é feita por fatias de modalidade e UF. Na última coleta, {n(k.fatias_proposta_lidas)} de {n(k.fatias_proposta)} fatias tinham leitura
          ({n(k.fatias_proposta_sem_leitura)} sem leitura). A leitura mais antiga é de {dataHoraBr(k.leitura_mais_antiga)} e a mais recente, de {dataHoraBr(k.leitura_mais_recente)}.
          {k.horizonte_dias != null && ` O horizonte da consulta de propostas em aberto é de ${n(k.horizonte_dias)} dias.`}
          {' '}Fatia sem leitura não quer dizer fatia sem licitação.
        </p>
        <p>
          Das {n(l.contratacoes)} contratações com propostas em aberto lidas, {n(l.telecom)} foram lidas como telecomunicações, {n(l.fora_telecom)} como fora de telecomunicações e {n(l.nao_classificada)} ficaram sem objeto lido.
        </p>
      </div>
      <p data-testid="como-ler-abertas-valor">
        <strong>Valor estimado.</strong> É o valor total estimado que o órgão informou ao PNCP. Quando ele não foi informado e os itens da licitação já foram lidos, a coluna mostra "soma dos itens"
        e o valor é a soma dos valores estimados dos itens, o que não é o valor total informado pelo órgão. Item de orçamento sigiloso não tem valor na leitura: é contado à parte e fica fora da soma. Sem nenhum dos dois, aparece
        "não informado", que não é zero.
      </p>
      {fora.length > 0 && <p data-testid="como-ler-abertas-fora"><strong>O que ficou fora da lista.</strong> {fora.join(' ')}</p>}
      <div data-testid="como-ler-abertas-classe">
        <p>
          <strong>Classe de serviço.</strong> A classe vem de regras automáticas aplicadas ao texto do objeto, e as regras erram. Por isso há licitações de telecomunicações que não estão na lista
          e licitações que não são de telecomunicações dentro dela. Conectividade reúne as classes {listaE(conectividade)}.
        </p>
        {a ? (
          <>
            <p><strong>Quanto as regras acertam.</strong> A medida foi feita em {dataBr(a.medida_em)}. Amostra: {a.amostra}.</p>
            <ul className="list-disc space-y-0.5 pl-5">
              <li>Separar telecomunicações do que está fora delas: precisão de {pct0(a.telecom.precisao)} e revocação de {pct0(a.telecom.revocacao)}.</li>
              <li>Marcar conectividade: precisão de {pct0(a.conectividade.precisao)} e revocação de {pct0(a.conectividade.revocacao)}.</li>
              {acuraciaFina != null && <li>Acertar a classe fina, entre os objetos de telecomunicações da amostra: acurácia de {pct0(acuraciaFina)}.</li>}
            </ul>
            <p>
              Precisão é a parte das licitações marcadas que de fato pertencem ao recorte; revocação é a parte das licitações do recorte que a regra encontrou. Quando a amostra não for de editais em aberto,
              a medida pode não valer para esta lista.
            </p>
            <p>{a.leitura}</p>
          </>
        ) : (
          <p>Esta cópia não traz a medida das regras.</p>
        )}
      </div>
      {d.limites.length > 0 && (
        <div>
          <p><strong>Limites publicados com os dados.</strong></p>
          <ul className="list-disc space-y-0.5 pl-5">{d.limites.map((t) => <li key={t}>{semCodigo(t)}</li>)}</ul>
        </div>
      )}
      <p>
        Fonte: {d.fonte.nome}, consultada em {dataHoraBr(d.fonte.consultado_em)}; licença dos dados: {d.licenca}.{' '}
        {d.snapshot_date ? `Esta é a cópia do snapshot de ${d.snapshot_date}.` : `Este é o estado atual, gerado em ${dataHoraBr(d.generated_at)}.`}
      </p>
    </div>
  )
}
