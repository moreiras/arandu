// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { MetGroup, MetCell, num } from '../ui'
import { ComoLer } from '../../../components/ui/ComoLer'
import { useAdesaoPtt } from '../../../hooks/entidades'
import type { BlocoProps } from '../../entidade/registry'
import type { PttCtx } from '../contexto'
import { AdesaoPttVisao } from './AdesaoPttVisao'

/**
 * Grupos com sessão própria, por distância (quando o snapshot tem o produto) e, no fim, os indicadores de ASes e prefixos próximos, com o raio
 * usado e a origem dele. Snapshot anterior ao produto (204): fica só o bloco de indicadores, como antes.
 */
export function PotencialBloco({ dados }: BlocoProps<PttCtx>) {
  return dados.code ? <ComAdesao dados={dados} /> : <Indicadores dados={dados} />
}

function ComAdesao({ dados }: { dados: PttCtx }) {
  const q = useAdesaoPtt(dados.code)
  if (!q.data) return <Indicadores dados={dados} />
  return (
    <div className="space-y-4" data-testid="potencial-com-adesao">
      <AdesaoPttVisao d={q.data} />
      <div className="space-y-2" data-testid="potencial-indicadores-raio">
        <h3 className="text-sm font-semibold text-gray-800">Redes e endereços próximos que ainda não participam</h3>
        <LinhaRaio potential={dados.potential} />
        <Indicadores dados={dados} />
      </div>
    </div>
  )
}

const ORIGEM_RAIO: Record<string, string> = {
  p80_diretos_do_ptt: 'P80 da distância dos grupos com sessão própria no próprio PTT',
  mediana_operadora_alcance_diretos: 'raio nacional, igual para todos os PTTs',
  padrao_80km: 'raio padrão, usado quando não há área de influência na data',
}

/** O raio dos indicadores abaixo e de onde ele vem, à vista (o detalhe fica no "Como ler"). */
function LinhaRaio({ potential }: { potential: PttCtx['potential'] }) {
  if (potential?.raio_km == null) return null
  const origem = ORIGEM_RAIO[potential.raio_origem ?? ''] ?? null
  return (
    <p className="text-sm text-gray-700" data-testid="potencial-raio">
      Raio usado: {Math.round(potential.raio_km).toLocaleString('pt-BR')} km{origem ? ` (${origem})` : ''}.
    </p>
  )
}

function Indicadores({ dados }: { dados: PttCtx }) {
  const { potential } = dados
  const raio = potential?.raio_km ?? 80
  const km = `${Math.round(raio).toLocaleString('pt-BR')} km`
  const origem = potential?.raio_origem
  const padrao = origem === 'padrao_80km' || (potential && !origem)
  return (
    <MetGroup title="Potencial" borderClass="border-gray-200" titleClass="text-gray-500">
      <MetCell
        label={`+ ASes op. perto (${km})`}
        value={num(potential?.nearby_asn_count)}
        tooltip={`ASes com sede ou prefixos anunciados a até ${km} de algum ponto deste PTT que ainda não participam diretamente nem originam prefixos nele`}
      />
      <MetCell
        label="Potencial de IPv6 (/48s)"
        value={num(potential?.v6_prefixes_48)}
        tooltip={`Prefixos IPv6 já anunciados neste PTT, mais todos os prefixos IPv6 geolocalizados a até ${km} de algum PIX, agregados e contados em equivalentes a /48`}
      />
      <MetCell
        label="Potencial de IPv4 (/24s)"
        value={num(potential?.v4_prefixes_24)}
        tooltip={`Prefixos IPv4 já anunciados neste PTT, mais todos os prefixos IPv4 geolocalizados a até ${km} de algum PIX, agregados e contados em equivalentes a /24`}
      />
      <MetCell
        label="Potencial de usuários finais"
        value={num(potential?.estimated_users_total)}
        tooltip="Para cada AS BR com prefixos IPv4 na união, estima usuários proporcionalmente à fração do espaço anunciado do AS coberta pela união (mesma metodologia do indicador 'Usuários visíveis')"
      />
      <ComoLer className="col-span-full">
        <p>
          {origem === 'p80_diretos_do_ptt'
            ? `O potencial considera os ASes e os prefixos a até ${km} de algum PIX do PTT. Esse raio é o P80 da distância dos grupos com sessão própria no próprio PTT, medida do município atendido mais próximo de cada grupo ao PIX mais próximo, e por isso muda de PTT para PTT: os valores de PTTs diferentes não usam o mesmo raio.`
            : padrao
            ? 'O potencial considera os ASes e os prefixos a até 80 km de algum PIX do PTT. Esse raio é o padrão: a área de influência dos PTTs não está disponível nesta data para definir um raio medido.'
            : `O potencial considera os ASes e os prefixos a até ${km} de algum PIX do PTT. O raio é o mesmo para todos os PTTs do IX.br, para que os valores sejam comparáveis: é a mediana, entre os PTTs, da distância mediana das operadoras diretamente conectadas, sem ponderar por acessos, considerando todos os municípios onde elas atuam e sem descontar PTTs mais próximos.`}
        </p>
      </ComoLer>
    </MetGroup>
  )
}
