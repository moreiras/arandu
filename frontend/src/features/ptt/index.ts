// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { registrarAbas, registrarBloco, type BlocoDef } from '../entidade/registry'
import type { PttCtx } from './contexto'
import { LinhaDoTempoPtt } from '../historico/blocos'
import { DestaqueBloco } from './blocks/DestaqueBloco'
import { SinteseBloco } from './blocks/SinteseBloco'
import { PosicaoPttBloco, TerritorioPttBloco } from './blocks/PosicaoTerritorioBloco'
import { HilbertV4Bloco } from './blocks/HilbertV4Bloco'
import { HilbertV6Bloco } from './blocks/HilbertV6Bloco'
import { IndicadoresAsBloco } from './blocks/IndicadoresAsBloco'
import { IndicadoresV4Bloco } from './blocks/IndicadoresV4Bloco'
import { IndicadoresV6Bloco } from './blocks/IndicadoresV6Bloco'
import { MapaGeoBloco } from './blocks/MapaGeoBloco'
import { AreaInfluenciaBloco } from './blocks/AreaInfluenciaBloco'
import { RouteServersBloco } from './blocks/RouteServersBloco'
import { RejeicoesBloco } from './blocks/RejeicoesBloco'
import { PotencialBloco } from './blocks/PotencialBloco'
import { TrafegoBloco } from './blocks/TrafegoBloco'
import { InstalacoesBloco } from './blocks/InstalacoesBloco'
import { ConteudoBloco } from './blocks/ConteudoBloco'
import { EntrouSaiuBloco } from './blocks/EntrouSaiuBloco'
import { ParticipantesTabelaBloco } from './blocks/ParticipantesTabelaBloco'

/** Blocos da página de PTT, na ordem em que aparecem (passos de 10). Corpos idênticos aos da página de antes; ver `features/asn/index.ts`. */
const base = { entidade: 'ixp' as const }

/** Lentes da página: cada bloco pertence a uma; aba sem bloco aplicável some. */
registrarAbas('ixp', [
  { id: 'resumo', rotulo: 'Resumo', descricao: 'Indicadores em destaque, o tráfego da semana e o potencial de crescimento do PTT.' },
  { id: 'participantes', rotulo: 'Participantes', descricao: 'Tabela única de participantes (cadastro, sessão direta, originador, route server, rejeição, acessos fixos do SICI e CDNs) e, em cada linha aberta, os prefixos por família de IP.' },
  { id: 'route-servers', rotulo: 'Route servers', descricao: 'Sessões, rejeições e a política dos route servers do PTT.' },
  { id: 'cobertura', rotulo: 'Cobertura', descricao: 'Prefixos e ASNs visíveis no PTT, em IPv6 e IPv4, e o espaço de endereços (Hilbert).' },
  { id: 'geografia', rotulo: 'Geografia', descricao: 'Distribuição geográfica dos prefixos, a área de influência observada e as instalações do PTT.' },
  { id: 'conteudo', rotulo: 'Conteúdo', descricao: 'CDNs e provedores de conteúdo com presença no PTT.' },
  { id: 'historico', rotulo: 'Histórico', descricao: 'O que mudou no PTT entre os snapshots.' },
])
const ABA: Record<string, string> = {
  sintese: 'resumo', destaque: 'resumo', posicao: 'resumo', territorio: 'resumo', potencial: 'resumo', 'indicadores-as': 'resumo', trafego: 'resumo',
  participantes: 'participantes', 'entrou-saiu': 'participantes', conteudo: 'conteudo',
  'route-servers': 'route-servers', rejeicoes: 'route-servers',
  'indicadores-v4': 'cobertura', 'indicadores-v6': 'cobertura', 'hilbert-v4': 'cobertura', 'hilbert-v6': 'cobertura',
  mapa: 'geografia', instalacoes: 'geografia', 'area-influencia': 'geografia',
  'linha-do-tempo': 'historico',
}
const def = (b: Omit<BlocoDef<PttCtx>, 'entidade'>) => registrarBloco<PttCtx>({ ...base, aba: ABA[b.id], ...b })

def({ id: 'sintese', titulo: 'Em resumo', ordem: 11, depende: ['useIxp', 'ixps'], fontes: ['ixbr_api', 'lg_ixbr', 'apnic_pop'], selo: 'fato', semTitulo: true, plana: true,
  nota: 'frases geradas por regra a partir dos números da página; a posição entre os PTTs é por ASNs em sessão direta e não mede relevância regional', Componente: SinteseBloco })
def({ id: 'posicao', titulo: 'Este PTT entre os PTTs do IX.br', ordem: 12, depende: ['ixps'], fontes: ['ixbr_api', 'lg_ixbr'], selo: 'fato',
  nota: 'medida de tamanho com regra visível (cadastro e ASNs em sessão direta); posição 1 é o maior valor, sem juízo; não mede relevância regional', Componente: PosicaoPttBloco })
def({ id: 'territorio', titulo: 'No território', ordem: 13, depende: ['useIxp', 'ixps'], fontes: ['ixbr_api'], selo: 'fato',
  nota: 'a UF é a do cadastro do PTT; os outros PTTs vêm da lista do IX.br no mesmo snapshot', Componente: TerritorioPttBloco })
def({ id: 'destaque', titulo: 'Indicadores em destaque', ordem: 10, depende: ['useIxp', 'ixps', 'ixp-est-users', 'snapshot-details'], fontes: ['ixbr_api', 'lg_ixbr', 'registro_br', 'apnic_pop'],
  selo: 'estimado', nota: 'participantes e originadores são medidos; usuários são estimativa APNIC Labs', Componente: DestaqueBloco })
def({ id: 'indicadores-as', titulo: 'Indicadores de AS', ordem: 20, depende: ['ixps', 'snapshot-details'], fontes: ['ixbr_api', 'lg_ixbr', 'registro_br', 'fulltable_routeviews'], selo: 'fato', Componente: IndicadoresAsBloco })
def({ id: 'trafego', titulo: 'Tráfego', ordem: 25, depende: ['useIxpPerfil'], fontes: ['ixbr_trafego'], selo: 'estimado',
  nota: 'máximo, média e atual são os da legenda do gráfico semanal do IX.br (médias de 30 minutos); o percentil 95 é estimado pela altura das colunas do gráfico', aplicavel: (c) => !!c.trafego, Componente: TrafegoBloco })
def({ id: 'indicadores-v6', titulo: 'Indicadores IPv6', ordem: 30, depende: ['useIxp', 'ixps'], fontes: ['lg_ixbr', 'fulltable_routeviews', 'registro_br'], selo: 'fato', Componente: IndicadoresV6Bloco })
def({ id: 'indicadores-v4', titulo: 'Indicadores IPv4', ordem: 40, depende: ['useIxp', 'ixps'], fontes: ['lg_ixbr', 'fulltable_routeviews', 'registro_br'], selo: 'fato', Componente: IndicadoresV4Bloco })
def({ id: 'potencial', titulo: 'Sessões próprias por distância e potencial de crescimento', ordem: 50, depende: ['adesao-ptt', 'adesao-grupos', 'ixp-potential'], fontes: ['lg_ixbr', 'anatel_sici', 'socios_grupos', 'curada_pix', 'curada_adesao_ptt', 'prefix_geo', 'global_prefix_geo', 'apnic_pop'], selo: 'inferido',
  nota: 'contagens medidas por grupo econômico inferido (sessão própria nos route servers, distância em linha reta ao PIX mais próximo); não estima quem vai abrir sessão. Os indicadores de ASes e prefixos próximos usam um raio que o bloco informa', Componente: PotencialBloco })
def({ id: 'route-servers', titulo: 'Route servers', ordem: 55, depende: ['useIxpPerfil'], fontes: ['ixbr_alice', 'ixbr_api'], selo: 'fato',
  nota: 'estado das sessões BGP no route server na data da coleta; sem causa atribuída', aplicavel: (c) => !!c.routeServers, Componente: RouteServersBloco })
def({ id: 'rejeicoes', titulo: 'Rejeições e política nos route servers', ordem: 56, depende: ['useIxpPerfil'], fontes: ['ixbr_alice_rotas', 'ixbr_alice'], selo: 'inferido',
  nota: 'rotas rejeitadas por motivo e communities declaradas, só dos vizinhos coletados; o perfil é inferido', aplicavel: (c) => !!c.rejeicoes, Componente: RejeicoesBloco })
def({ id: 'instalacoes', titulo: 'Instalações (PeeringDB)', ordem: 57, depende: ['useIxpPerfil'], fontes: ['peeringdb_fac'], selo: 'fato',
  nota: 'cadastro autodeclarado no PeeringDB; o indicador de cadastro é inferido das datas e não diz nada da operação', aplicavel: (c) => !!c.facilities || !!c.portas, Componente: InstalacoesBloco })
def({ id: 'area-influencia', titulo: 'Área de influência', ordem: 58, depende: ['area-influencia-ptt', 'influencia-ptt'], fontes: ['anatel_sici', 'lg_ixbr', 'curada_pix', 'ibge_malha_municipal', 'ixbr_trafego'], selo: 'inferido',
  nota: 'acessos do SICI repartidos entre os PTTs por um modelo (influência estimada; nos snapshots anteriores, atribuídos ao PTT mais próximo entre os que a operadora enxerga) ou sem disputa entre PTTs (alcance); distância em linha reta; não é cobertura de rede', Componente: AreaInfluenciaBloco })
def({ id: 'mapa', semTitulo: true, titulo: 'Distribuição geográfica', ordem: 60, depende: ['ixp-geo'], fontes: ['prefix_geo', 'curada_pix'], selo: 'inferido', nota: 'geolocalização por prefixo, com confiança variável', Componente: MapaGeoBloco })
def({ id: 'hilbert-v6', semTitulo: true, titulo: 'Espaço IPv6: curva de Hilbert', ordem: 70, depende: ['useIxp', 'ixp-members'], fontes: ['lg_ixbr', 'registro_br'], selo: 'fato', aplicavel: (c) => !!c.v6, Componente: HilbertV6Bloco })
def({ id: 'hilbert-v4', semTitulo: true, titulo: 'Espaço IPv4: curva de Hilbert', ordem: 80, depende: ['useIxp', 'ixp-members'], fontes: ['lg_ixbr', 'registro_br'], selo: 'fato', aplicavel: (c) => !!c.v4, Componente: HilbertV4Bloco })
def({ id: 'linha-do-tempo', titulo: 'Linha do tempo', ordem: 85, depende: ['useIxpPerfil'], fontes: ['registro_br', 'fulltable_routeviews', 'lg_ixbr', 'rpki_collector', 'apnic_pop'], selo: 'fato', nota: 'diferenças observadas entre snapshots',
  aplicavel: (c) => !!c.historico, Componente: LinhaDoTempoPtt })
def({ id: 'participantes', titulo: 'Participantes do PTT', ordem: 88, depende: ['useIxp', 'ixp-members', 'useIxpPerfil', 'ixp-participantes'], fontes: ['ixbr_api', 'lg_ixbr', 'ixbr_alice', 'ixbr_alice_rotas', 'curada_cdns', 'anatel_sici', 'apnic_pop', 'peeringdb_networks'], selo: 'estimado',
  nota: 'uma linha por ASN do cadastro, do looking glass ou dos route servers; cadastro (membro) e sessão com o route server são colunas distintas; família sem coleta aparece como "sem coleta"; os usuários APNIC por AS são estimativa e a parte via prefixos vistos no PTT é estimada pelo espaço IPv4', Componente: ParticipantesTabelaBloco })
def({ id: 'entrou-saiu', titulo: 'Quem entrou e quem saiu', ordem: 89, depende: ['useMudancas'], fontes: ['ixbr_api', 'lg_ixbr'], selo: 'fato',
  nota: 'diferenças entre snapshots com histórico; saída observada só vale depois da janela de confirmação', Componente: EntrouSaiuBloco })
def({ id: 'conteudo', titulo: 'CDNs e conteúdo no PTT', ordem: 95, depende: ['cdns-presence', 'useIxp'], fontes: ['curada_cdns', 'ixbr_api', 'lg_ixbr'], selo: 'inferido',
  nota: 'presença pela lista de membros do IX.br; a sessão com o route server vem das rotas coletadas; não mede tráfego', Componente: ConteudoBloco })
