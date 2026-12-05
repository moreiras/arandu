// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { Link } from '../../components/layout/LinkDatado'
import { EXPLICACAO_MOTIVO_FORA, formatarRazao, MOTIVOS_FORA, ROTULO_MOTIVO_FORA, rotuloFonte, rotuloMetodo } from '../../lib/influencia'
import { formatarBps } from '../../lib/trafego'
import type { InfluenciaMeta } from '../../types/influencia'

const num = (v: number | null | undefined, casas = 2) => (v == null ? '—' : v.toLocaleString('pt-BR', { maximumFractionDigits: casas }))

/**
 * Conteúdo do "Como ler" da influência estimada (página /ixps e página do PTT): os limites e o método vêm como texto da API, que é a fonte
 * única da explicação; aqui só entram rótulos, parâmetros e a calibração publicados no mesmo documento.
 */
export function ComoLerInfluencia({ d }: { d: InfluenciaMeta }) {
  const p = d.parametros ?? {}
  const c = d.calibracao
  const pesos = Object.entries(p.pesos_cdn ?? {}).sort((a, b) => Number(b[0]) - Number(a[0]))
  // Só as datas: as demais chaves de `fontes` nomeiam insumos (artefatos do snapshot), que não são datas.
  const fontes = Object.entries(d.fontes ?? {}).filter(([, v]) => typeof v === 'string' && /^\d{4}-\d{2}/.test(v))
  return (
    <div className="space-y-2" data-testid="como-ler-influencia">
      {d.limites && <p><strong>Limites.</strong> {d.limites}</p>}
      {Object.keys(d.metodo ?? {}).length > 0 && (
        <dl className="space-y-1.5">
          {Object.entries(d.metodo).map(([k, v]) => (
            <div key={k}>
              <dt className="font-medium text-gray-800">{rotuloMetodo(k)}</dt>
              <dd>{v}</dd>
            </div>
          ))}
        </dl>
      )}
      <div data-testid="como-ler-motivos-fora">
        <p><strong>Por que parte dos acessos fica fora do IX.br.</strong> É uma descrição do caminho que o modelo consegue observar, não uma avaliação da operadora. Há quatro motivos.</p>
        <dl className="mt-1 space-y-1.5">
          {MOTIVOS_FORA.map((k) => (
            <div key={k}>
              <dt className="font-medium text-gray-800">{ROTULO_MOTIVO_FORA[k]}</dt>
              <dd>{EXPLICACAO_MOTIVO_FORA[k]}</dd>
            </div>
          ))}
        </dl>
      </div>
      <p>
        Parâmetros globais do modelo (versão {d.metodo_versao}):
        {p.vinculo ? ` vínculo por ${p.vinculo};` : ''}
        {p.lambda_km != null ? ` λ de ${num(p.lambda_km)} km;` : ''}
        {p.tau != null ? ` τ de ${num(p.tau)};` : ''}
        {p.omega != null ? ` ω de ${num(p.omega)}.` : ''}
      </p>
      {pesos.length > 0 && (
        <p>
          Peso das CDNs na repartição: {pesos.map(([peso, nomes]) => `${peso} para ${nomes.join(', ')}`).join('; ')}; as demais, 1. A lista é curada e é uma hipótese do modelo.
        </p>
      )}
      {c?.kappa_bps_por_acesso != null && (
        <p>
          O tráfego explicado de um PTT é o número de acessos atribuídos a ele vezes {formatarBps(c.kappa_bps_por_acesso)} por acesso, uma constante única ajustada
          {c.ptts_usados != null ? ` com os ${num(c.ptts_usados, 0)} PTTs que têm tráfego lido` : ''}.
          {c.r2 != null ? ` O ajuste tem R² de ${num(c.r2)}` : ''}{c.r2 != null && c.inclinacao != null ? ` e inclinação de ${num(c.inclinacao)}` : ''}{c.r2 != null ? '.' : ''}
          {c.dispersao_log10 != null ? ` A distância típica entre medido e explicado é de um fator de ${formatarRazao(10 ** c.dispersao_log10)}, para mais ou para menos.` : ''}
          {' '}A razão medido ÷ explicado de cada PTT é publicada como está, inclusive quando é alta ou baixa.
        </p>
      )}
      {fontes.length > 0 && <p>Datas das fontes: {fontes.map(([k, v]) => `${rotuloFonte(k)} ${v}`).join('; ')}. O snapshot é de {d.snapshot_date}.</p>}
      <p>
        O selo é <strong>inferido</strong>: os acessos são repartidos por um modelo, e o resultado não mede a rede nem o tráfego de cada município.
        Termos no <Link to="/glossario#acesso-atribuido" className="text-primario-700 hover:underline">glossário</Link>.
      </p>
    </div>
  )
}
