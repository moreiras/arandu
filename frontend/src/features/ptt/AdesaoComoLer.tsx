// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { Link } from '../../components/layout/LinkDatado'
import { EXPLICACAO_SITUACAO, limitesAdesao, ROTULO_SITUACAO, rotuloMetodoAdesao, SITUACOES } from '../../lib/adesao'
import { rotuloFonte } from '../../lib/influencia'
import type { AdesaoMeta } from '../../types/adesao'

/**
 * Conteúdo do "Como ler" dos grupos com sessão própria, por distância (página /ixps e página do PTT). O método e os limites vêm como texto da
 * API, a fonte única da explicação; aqui entram as duas distâncias, as situações com exemplo e o que o site não faz.
 */
export function ComoLerAdesao({ d }: { d: AdesaoMeta }) {
  const limites = limitesAdesao(d.limites)
  const fontes = Object.entries(d.fontes ?? {}).filter(([, v]) => typeof v === 'string' && /^\d{4}-\d{2}/.test(v))
  const lista = d.parametros?.lista_max
  return (
    <div className="space-y-2" data-testid="como-ler-adesao">
      <p>
        <strong>Unidade.</strong> A contagem é por grupo econômico das operadoras com acessos de banda larga fixa declarados ao SICI. Cada grupo conta uma vez,
        não importa quantas empresas ou ASNs ele reúna. O grupo é inferido e cada ligação tem um grau, forte ou provável. Ao lado dos números de grupo, a versão
        só com vínculos de fato e de grau forte mostra quanto da contagem depende dos vínculos prováveis.
      </p>
      <p>
        <strong>Duas distâncias.</strong> A distância é em linha reta, do centroide do município ao PIX mais próximo do PTT. Cada grupo recebe duas medidas: a do
        município atendido mais próximo (entre os municípios onde o grupo tem uma parcela mínima dos acessos) e a mediana dos acessos do grupo. As faixas e a
        curva usam a primeira. P50 e P80 são as distâncias até as quais estão metade e 80% dos grupos com sessão própria.
      </p>
      <div data-testid="como-ler-situacoes">
        <p><strong>Situações.</strong> Cada grupo está em uma de cinco situações diante do PTT.</p>
        <dl className="mt-1 space-y-1.5">
          {SITUACOES.map((s) => (
            <div key={s}>
              <dt className="font-medium text-gray-800">{ROTULO_SITUACAO[s]}</dt>
              <dd>{EXPLICACAO_SITUACAO[s]}</dd>
            </div>
          ))}
        </dl>
      </div>
      <p>
        <strong>Vínculo provável.</strong> A marca aparece quando o grupo inclui pelo menos uma ligação de grau provável. O grupo entra na contagem, rotulado, e a
        versão só com vínculos fortes sai ao lado.
      </p>
      <p data-testid="como-ler-sem-previsao">
        <strong>Sem número esperado e sem probabilidade.</strong> O site mostra só contagens medidas na data do snapshot. Não estima quantos grupos vão abrir sessão, nem quando,
        e não supõe que a distância ou o porte de um grupo o leve a isso. A lista nominal segue a ordem de distância e, depois, de acessos; não é um ranking de
        interesse nem de prioridade.
      </p>
      {lista != null && <p>A lista nominal dos grupos sem sessão guarda só os {lista.toLocaleString('pt-BR')} mais próximos de cada PTT. O total de grupos sem sessão vem ao lado dela.</p>}
      {limites.length > 0 && (
        <div data-testid="como-ler-limites">
          <p><strong>Limites.</strong></p>
          <ul className="list-disc space-y-0.5 pl-5">{limites.map((l) => <li key={l}>{l}</li>)}</ul>
        </div>
      )}
      {Object.keys(d.metodo ?? {}).length > 0 && (
        <details className="text-sm" data-testid="como-ler-metodo">
          <summary className="cursor-pointer select-none text-xs font-medium text-primario-700 hover:text-primario-900">Método, como publicado com os dados</summary>
          <dl className="mt-1 space-y-1.5">
            {Object.entries(d.metodo).map(([k, v]) => (
              <div key={k}>
                <dt className="font-medium text-gray-800">{rotuloMetodoAdesao(k)}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </details>
      )}
      {fontes.length > 0 && <p>Datas das fontes: {fontes.map(([k, v]) => `${rotuloFonte(k)} ${v}`).join('; ')}. O snapshot é de {d.snapshot_date}.</p>}
      <p>
        O selo é <strong>inferido</strong>: o grupo econômico é inferido e a sessão vem dos route servers. Termos no <Link to="/glossario#sessao-route-server" className="text-primario-700 hover:underline">glossário</Link>.
      </p>
    </div>
  )
}
