// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { ContratosAvaliacao, ContratosPrecos, ContratosPncpServicos, ContratosServicos, OrigemCompras, PncpCobertura } from '../../types/api'
import { dataBr, iniciaisMaiusculas, listaE, n, pct0 } from './formato'

/**
 * "Como ler" da aba "Quem fornece". O alcance (Compras.gov.br, matriz, universo de telecom, UF do comprador) e o que os números não são ficam em texto fixo; a medida da
 * classificação sai dos números publicados com os dados (`classificacao.avaliacao`).
 */
export function ComoLerFornecedores({ d }: { d: ContratosServicos }) {
  const a = d.classificacao.avaliacao
  const k = d.cobertura
  const semMedida = (a?.sem_medida ?? []).map((c) => d.classificacao.classes[c]).filter((r): r is string => !!r)
  const limites = Array.isArray(d.limites) ? d.limites : [d.limites]
  return (
    <div className="space-y-2" data-testid="como-ler-compras-fornecedores">
      <p>
        <strong>O que entra.</strong> Só contratações da Lei 14.133 realizadas no sistema Compras.gov.br, ou seja, as de órgãos federais e as dos órgãos estaduais e municipais
        que usam esse sistema. O que um órgão publicou no PNCP por outra plataforma não aparece.
      </p>
      <p>
        <strong>Quem entra.</strong> Só o CNPJ de matriz de cada empresa, e só as empresas do universo de telecomunicações consultado, lidas em rodízio.
        {k.raizes_no_universo != null && k.raizes_com_leitura != null && ` Até este snapshot, ${n(k.raizes_com_leitura)} de ${n(k.raizes_no_universo)} empresas do universo foram lidas.`}{' '}
        Contrato em nome de filial não aparece.
      </p>
      <p>
        <strong>O que os números são.</strong> São contagens do que foi lido. Não indicam participação de mercado nem valor pago, e a empresa que não aparece pode ter vendido sem que a
        leitura tenha chegado a ela: ausência não é zero. Um resultado de item não é contrato assinado nem pagamento. Esta aba não traz valor por empresa nem ordena por valor.
      </p>
      <p><strong>UF e região.</strong> São as do órgão comprador, que podem ser diferentes do local onde o serviço é prestado. Órgãos federais sediados na UF pesam muito no que foi lido.</p>
      <p>
        <strong>Grupo econômico.</strong> O grupo é inferido pelo quadro societário e por outras ligações, cada uma com um grau, forte ou provável. Os números de grupo aparecem ao lado da
        versão só com vínculos fortes, que mostra quanto da contagem depende dos vínculos prováveis.
      </p>
      <div data-testid="como-ler-compras-classe">
        <p>
          <strong>Classe de serviço.</strong> A classe de cada contratação vem de regras automáticas aplicadas ao texto do objeto. As regras erram, e o selo de inferido marca isso.
          Conectividade reúne as classes {listaE(d.classificacao.conectividade.map((c) => d.classificacao.classes[c]).filter(Boolean))}; telecomunicações inclui também as demais classes de serviço de telecomunicações.
        </p>
        {a ? (
          <>
            <p><strong>Quanto as regras acertam.</strong> A medida foi feita em {dataBr(a.medida_em)}. Amostra: {a.amostra}.</p>
            <ul className="list-disc space-y-0.5 pl-5">
              <li>Separar telecomunicações do que está fora delas: precisão de {pct0(a.telecom.precisao)} e revocação de {pct0(a.telecom.revocacao)}.</li>
              <li>Marcar conectividade: precisão de {pct0(a.conectividade.precisao)} e revocação de {pct0(a.conectividade.revocacao)}.</li>
              {a.acuracia_classe != null && <li>Acertar a classe fina: acurácia de {pct0(a.acuracia_classe)}.</li>}
            </ul>
            <p>Precisão é a parte das contratações marcadas que de fato pertencem ao recorte. Revocação é a parte das contratações do recorte que a regra encontrou.</p>
            {semMedida.length > 0 && <p>Sem medida, por falta de exemplos na amostra: {semMedida.join('; ')}.</p>}
            <p>{a.leitura}</p>
          </>
        ) : (
          <p>Este snapshot não traz a medida das regras.</p>
        )}
      </div>
      {limites.length > 0 && (
        <div>
          <p><strong>Limites publicados com os dados.</strong></p>
          <ul className="list-disc space-y-0.5 pl-5">{limites.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
      <p>Fonte: {d.fonte.nome}, consultada em {dataBr(d.fonte.consultado_em)}; licença dos dados: {d.licenca}. O snapshot é de {d.snapshot_date}.</p>
    </div>
  )
}

/** Cobertura da leitura do PNCP: dias de publicação lidos por modalidade, o que o histórico ainda não alcançou, itens e resultados lidos e o que foi descartado. */
export function CoberturaPncp({ k }: { k: PncpCobertura }) {
  const modalidades = Object.entries(k.dias_publicacao ?? {})
  const d = k.resultados_descartados
  return (
    <div className="space-y-2" data-testid="como-ler-pncp-cobertura">
      <p>
        <strong>Cobertura.</strong> A leitura é feita por data de publicação, uma modalidade de cada vez, e anda para trás um dia por vez.
        {k.historico?.completo === false ? ' O histórico ainda está em construção: o que foi publicado antes do primeiro dia lido de cada modalidade não aparece.' : k.historico?.completo === true ? ' O histórico está completo.' : ''}
      </p>
      {modalidades.length > 0 && (
        <div className="overflow-x-auto">
          <table className="w-full max-w-xl text-xs" data-testid="pncp-dias-publicacao">
            <caption className="sr-only">Dias de publicação lidos, por modalidade</caption>
            <thead><tr className="text-gray-500">
              <th scope="col" className="py-1 pr-3 text-left">Modalidade</th><th scope="col" className="pr-3 text-right">Dias lidos</th>
              <th scope="col" className="pr-3 text-right">Do dia</th><th scope="col" className="text-right">Ao dia</th>
            </tr></thead>
            <tbody>
              {modalidades.map(([id, m]) => (
                <tr key={id} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal">{m.modalidade ?? `Modalidade ${id}`}</th>
                  <td className="pr-3 text-right tabular-nums">{n(m.dias)}</td><td className="pr-3 text-right tabular-nums">{dataBr(m.de)}</td><td className="text-right tabular-nums">{dataBr(m.ate)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <ul className="list-disc space-y-0.5 pl-5">
        <li>Contratações de telecomunicações encontradas nas leituras: {n(k.contratacoes_telecom)}; com os itens lidos: {n(k.com_itens_lidos)}; homologadas: {n(k.homologadas)}{k.homologadas_sem_uf ? `, das quais ${n(k.homologadas_sem_uf)} sem UF, que não entram nos recortes territoriais` : ''}.</li>
        <li>Itens lidos: {n(k.itens_lidos)}; itens com resultado: {n(k.itens_com_resultado)}; resultados de fornecedor pessoa jurídica: {n(k.resultados_pessoa_juridica)}.</li>
        <li>Resultados descartados: {n(d?.pessoa_fisica)} de pessoa física e {n(d?.sem_cnpj)} sem CNPJ.</li>
      </ul>
    </div>
  )
}

/** Medida das regras de classe publicada com os dados do PNCP: o universo medido (editais de todo tipo), a amostra e os números como vieram. */
function PrecisaoClassificadorPncp({ a, semMedida }: { a: ContratosAvaliacao | null | undefined; semMedida: string[] }) {
  if (!a) return <p>Este snapshot não traz a medida das regras.</p>
  return (
    <>
      <p><strong>Quanto as regras acertam.</strong> A medida foi feita em {dataBr(a.medida_em)}{a.universo ? `, sobre ${a.universo}` : ''}. Amostra: {a.amostra}.</p>
      <ul className="list-disc space-y-0.5 pl-5">
        <li>Separar telecomunicações do que está fora delas: precisão de {pct0(a.telecom.precisao)} e revocação de {pct0(a.telecom.revocacao)}.</li>
        <li>Marcar conectividade: precisão de {pct0(a.conectividade.precisao)} e revocação de {pct0(a.conectividade.revocacao)}.</li>
        {a.acuracia_classe_telecom != null && <li>Acertar a classe fina, entre os objetos de telecomunicações da amostra: acurácia de {pct0(a.acuracia_classe_telecom)}.</li>}
      </ul>
      <p>
        Precisão é a parte das contratações marcadas que de fato pertencem ao recorte. Revocação é a parte das contratações do recorte que a regra encontrou.
        A medida foi feita em editais, não nas contratações homologadas desta aba, e pode não valer para elas.
      </p>
      {semMedida.length > 0 && <p>Sem medida, por falta de exemplos na amostra: {semMedida.join('; ')}.</p>}
      <p>{a.leitura}</p>
    </>
  )
}

/**
 * "Como ler" da aba "Quem fornece" com origem PNCP. O que entra, o que é "homologada" e o que os números não são ficam em texto fixo; a cobertura e a medida do classificador
 * saem do que a API publica.
 */
export function ComoLerFornecedoresPncp({ d }: { d: ContratosPncpServicos }) {
  const a = d.classificacao?.avaliacao
  const cl = d.classificacao
  const semMedida = (a?.sem_medida ?? []).map((c) => cl?.classes[c]).filter((r): r is string => !!r)
  const limites = Array.isArray(d.limites) ? d.limites : [d.limites]
  return (
    <div className="space-y-2" data-testid="como-ler-compras-fornecedores-pncp">
      <p>
        <strong>O que entra.</strong> Contratações da Lei 14.133 publicadas no PNCP por órgãos de todas as esferas, por qualquer plataforma de compras, lidas por data de publicação.
        A contratação entra pela classe do objeto, lida por regra.
      </p>
      <p data-testid="como-ler-homologada">
        <strong>Homologada.</strong> Aqui, contratação homologada é a que tem ao menos um resultado de fornecedor pessoa jurídica publicado no PNCP. Ela conta uma vez, ainda que os itens sejam de empresas diferentes.
        A contratação recente, sem resultado publicado, não conta: o resultado leva semanas para aparecer e só aparece quando o órgão o publica.
      </p>
      <p>
        <strong>O que os números são.</strong> São contagens do que foi lido. Não indicam participação de mercado nem valor pago, e a empresa que não aparece pode ter vendido sem que a leitura tenha chegado a ela: ausência não é zero.
        Esta origem não traz valor por empresa nem ordena por valor.
      </p>
      <p><strong>Empresa fornecedora.</strong> É contada pela raiz do CNPJ do resultado. Resultado de pessoa física e resultado sem CNPJ são descartados e contados na cobertura.</p>
      <p><strong>UF e região.</strong> São as do órgão comprador, que podem ser diferentes do local onde o serviço é prestado.</p>
      <p>
        <strong>Plataforma.</strong> A contratação é "pelo Compras.gov.br" quando a plataforma que a enviou ao PNCP é o Compras.gov.br, pelo nome da plataforma ou pelo endereço do link de origem.
        As demais são de "outras plataformas"; quando a plataforma não foi identificada, a contratação fica à parte. O que veio pelo Compras.gov.br também aparece na origem Compras.gov.br,
        por isso as duas origens não devem ser somadas.
      </p>
      <p>
        <strong>Grupo econômico.</strong> O grupo é inferido pelo quadro societário e por outras ligações, cada uma com um grau, forte ou provável. Os números de grupo aparecem ao lado da
        versão só com vínculos fortes, que mostra quanto da contagem depende dos vínculos prováveis.
      </p>
      <CoberturaPncp k={d.cobertura} />
      <div data-testid="como-ler-compras-classe-pncp">
        <p>
          <strong>Classe de serviço.</strong> A classe de cada contratação vem de regras automáticas aplicadas ao texto do objeto. As regras erram, e o selo de inferido marca isso.
          {cl ? ` Conectividade reúne as classes ${listaE(cl.conectividade.map((c) => cl.classes[c]).filter(Boolean))}; telecomunicações inclui também as demais classes de serviço de telecomunicações.` : ''}
        </p>
        <PrecisaoClassificadorPncp a={a} semMedida={semMedida} />
      </div>
      {limites.length > 0 && (
        <div>
          <p><strong>Limites publicados com os dados.</strong></p>
          <ul className="list-disc space-y-0.5 pl-5">{limites.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
      <p>Fonte: {d.fonte.nome}, consultada em {dataBr(d.fonte.consultado_em)}; licença dos dados: {d.licenca}. O snapshot é de {d.snapshot_date}.</p>
    </div>
  )
}

/** "Como ler" da aba "Preços": o que entra, como o preço é extraído, o que a estatística exige e a precisão medida (`metodo.avaliacao`). */
export function ComoLerPrecos({ d, origem = 'compras_gov' }: { d: ContratosPrecos; origem?: OrigemCompras }) {
  const pncp = origem === 'pncp'
  const a = d.metodo.avaliacao
  const semMedida = a?.sem_medida ?? []
  return (
    <div className="space-y-2" data-testid="como-ler-compras-precos">
      <p>
        <strong>O que é o número.</strong> {pncp
          ? 'É o preço homologado em contratações públicas publicadas no PNCP, de todas as esferas e plataformas, em R$ por Mbps por mês, sem correção monetária.'
          : 'Preço unitário homologado em contratações públicas realizadas no Compras.gov.br, em R$ por Mbps por mês, sem correção monetária.'}{' '}
        Unidade publicada: {d.unidade}.
      </p>
      <p>
        <strong>Como o preço é extraído.</strong> Uma regra lê o texto do item para achar a capacidade em Mbps e decide se a quantidade do item é de meses. Com isso divide o preço
        mensal pela capacidade. O item que a regra não sabe ler é descartado e contado, nunca estimado.
      </p>
      <p>
        <strong>Quando há estatística.</strong> Só quando a célula tem ao menos {n(d.n_minimo)} observações e ao menos {n(d.compras_minimo)} compras distintas. Antes disso a tabela mostra só as contagens.
        A estatística é mínimo, quartis, mediana e máximo. Não há média.
      </p>
      <p>
        <strong>Compra firme e registro de preço.</strong> Compra firme é a contratação realizada. Registro de preço é o preço registrado em ata, que não é despesa e pode nunca ser contratado. As duas formas não se misturam.
      </p>
      <p><strong>Faixas de capacidade.</strong> {d.faixas_capacidade.map((f) => f.rotulo).join('; ')}.</p>
      {pncp && d.cobertura && <CoberturaPncp k={d.cobertura} />}
      {pncp ? (
        <div data-testid="como-ler-compras-precisao">
          <p>
            <strong>Quanto a extração acerta.</strong> {iniciaisMaiusculas(d.metodo.avaliacao_universo ?? 'medição feita só sobre registros do Compras.gov.br')}.
            Os percentuais medidos no Compras.gov.br não valem para os itens desta origem, e não há medida para itens de outras plataformas.
          </p>
        </div>
      ) : a ? (
        <div data-testid="como-ler-compras-precisao">
          <p><strong>Quanto a extração acerta.</strong> A medida foi feita em {dataBr(a.medida_em)}. Amostra: {a.amostra}.</p>
          <ul className="list-disc space-y-0.5 pl-5">
            <li>Entre os {n(a.geral.utilizaveis)} preços que a regra declarou utilizáveis na amostra, {pct0(a.geral.precisao_preco)} conferem com a leitura feita à parte (tolerância de {pct0(a.tolerancia_preco)}) e {pct0(a.geral.falso_utilizavel)} são casos que essa leitura considera não calculáveis.</li>
            <li>Dos preços que a leitura considera calculáveis, a regra aproveitou {pct0(a.geral.cobertura)} com o preço certo.</li>
            {a.capacidade_certa != null && <li>Capacidade: conferiu em {pct0(a.capacidade_certa)} dos registros em que a leitura e a regra encontraram capacidade.</li>}
            {a.classe_concorda != null && <li>Classe de serviço: coincidiu com a leitura em {pct0(a.classe_concorda)} dos registros.</li>}
          </ul>
          {semMedida.length > 0 && <p>Sem medida, por falta de exemplos na amostra: {semMedida.map((s) => s.replace(/_/g, ' ')).join('; ')}.</p>}
          <p>{a.leitura}</p>
        </div>
      ) : (
        <p>Este snapshot não traz a medida da extração.</p>
      )}
      <p>Fonte: {d.fonte.nome}, consultada em {dataBr(d.fonte.consultado_em)}; licença dos dados: {d.licenca}. O snapshot é de {d.snapshot_date}.</p>
    </div>
  )
}
