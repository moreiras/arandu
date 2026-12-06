// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { AbaAbertas } from '../features/compras/AbaAbertas'
import { AbaFornecedores } from '../features/compras/AbaFornecedores'
import { AbaPrecos } from '../features/compras/AbaPrecos'
import { PaginaPanorama, type AbaPanorama } from '../features/panorama/PaginaPanorama'

/** As lentes da página. Uma aba nova entra nesta lista (id, rótulo, descrição e conteúdo); a primeira é a padrão. */
export const ABAS_COMPRAS: AbaPanorama[] = [
  { id: 'abertas', rotulo: 'Em aberto', descricao: 'Licitações de telecomunicações com recebimento de propostas até data futura, segundo a última coleta do PNCP.', Conteudo: AbaAbertas },
  { id: 'fornecedores', rotulo: 'Quem fornece', descricao: 'Contratações de telecomunicações de órgãos públicos, por classe de serviço, região e UF.', Conteudo: AbaFornecedores },
  { id: 'precos', rotulo: 'Preços', descricao: 'Preço homologado por Mbps por mês em contratações públicas, por classe de serviço e faixa de capacidade.', Conteudo: AbaPrecos },
]

/**
 * `/compras-publicas`: o que órgãos públicos compram de telecomunicações. Só contagens, valores estimados informados e preços homologados lidos pelo projeto, sem juízo sobre
 * empresa, órgão ou preço. O estado da aba fica em `?aba=`.
 */
export function ComprasPublicasPage() {
  return (
    <PaginaPanorama titulo="Compras públicas de telecomunicações"
      descricao="O que órgãos públicos compram de telecomunicações (Lei 14.133): o que está com propostas em aberto no PNCP, quem forneceu no Compras.gov.br e a que preço homologado por Mbps. São contagens e valores do que foi lido, não participação de mercado."
      abas={ABAS_COMPRAS} />
  )
}
