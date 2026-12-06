// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { EstadoDados } from '../../components/ui/EstadoDados'
import { palavra } from '../../lib/sintese'
import type { BlocoProps } from '../entidade/registry'
import type { MunicipioCtx } from '../municipio/contexto'
import { dataHoraBr, fraseSituacao, linkSeguro, resumirObjeto } from '../compras/abertas'
import { nomeClasse } from '../compras/formato'
import { ClasseInferida } from './classes'

const n = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))

/**
 * Licitações de telecomunicações com propostas em aberto de órgãos sediados no município (primeiras 20, por prazo de encerramento): data limite, órgão, classe, objeto e o link
 * do sistema de origem. O município é o do órgão, não o do local de prestação. No estado atual a lista já vem sem as linhas de prazo passado (o bloco diz quantas saíram);
 * sem nenhuma linha, o bloco some, como o de contratos vizinho (sem leitura ou sem licitação não são o mesmo, mas nenhum dos dois vira zero na tela).
 */
export function LicitacoesAbertasMunicipioBloco({ dados }: BlocoProps<MunicipioCtx>) {
  const l = dados.licitacoes
  if (!l) return dados.licitacoesErro ? <EstadoDados erro={dados.licitacoesErro} oQue="as licitações com propostas em aberto do município" /> : null
  const d = l.dados
  const truncada = d.total > d.licitacoes.length
  return (
    <div className="space-y-3 text-sm" data-testid="licitacoes-abertas-municipio">
      <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="licitacoes-abertas-situacao">{fraseSituacao(d.coletado_em)}</p>
      {!l.atual && (
        <p className="max-w-[80ch] text-sm text-gray-700" data-testid="licitacoes-abertas-historico">
          Esta é a cópia do snapshot de {d.snapshot_date}, uma lista histórica: os prazos podem já ter passado.
        </p>
      )}
      <p className="max-w-[80ch] text-sm text-gray-700" data-testid="licitacoes-abertas-municipio-resumo">
        {n(l.linhas.length)} {palavra(l.linhas.length, 'licitação', 'licitações')} de telecomunicações de órgãos sediados neste município, com recebimento de propostas até data futura, em ordem de prazo.
        {truncada && ` A coleta traz ${n(d.total)}; aqui estão as ${n(d.licitacoes.length)} de prazo mais próximo.`}
        {l.ocultas > 0 && ` ${n(l.ocultas)} ${palavra(l.ocultas, 'ficou fora porque o prazo já passou', 'ficaram fora porque o prazo já passou')}, pelo relógio deste navegador.`}
      </p>
      <div className="flex flex-wrap items-baseline gap-x-3"><ClasseInferida /></div>
      <div className="overflow-x-auto">
        <table className="min-w-full text-xs">
          <caption className="sr-only">Licitações com propostas em aberto de órgãos sediados no município, da data de encerramento mais próxima para a mais distante</caption>
          <thead className="text-gray-600"><tr>
            <th scope="col" className="px-2 py-1 text-left">Propostas até</th>
            <th scope="col" className="px-2 py-1 text-left">Órgão</th>
            <th scope="col" className="px-2 py-1 text-left">Classe de serviço (inferida)</th>
            <th scope="col" className="px-2 py-1 text-left">Objeto</th>
            <th scope="col" className="px-2 py-1 text-left">Origem</th>
          </tr></thead>
          <tbody className="divide-y divide-gray-100">
            {l.linhas.map((x) => {
              const href = linkSeguro(x.link_origem)
              return (
                <tr key={x.numero_controle} data-testid="licitacoes-abertas-linha">
                  <th scope="row" className="whitespace-nowrap px-2 py-1 text-left font-normal tabular-nums">{dataHoraBr(x.encerramento_propostas)}</th>
                  <td className="px-2 py-1">{x.orgao ?? '—'}</td>
                  <td className="px-2 py-1">{x.classe ? nomeClasse(dados.licitacoesClassificacao, x.classe) : '—'}</td>
                  <td className="max-w-xs px-2 py-1" title={x.objeto ?? undefined}>{resumirObjeto(x.objeto) ?? '—'}</td>
                  <td className="px-2 py-1">
                    {href ? <a href={href} target="_blank" rel="noopener noreferrer" className="text-primario-700 hover:underline">ver no sistema de origem<span className="sr-only"> (abre em outra aba)</span></a> : <span className="text-gray-600">sem link informado</span>}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-600">Fonte: {d.fonte.nome}, coleta de {dataHoraBr(d.coletado_em)}. A classe vem de regra automática sobre o texto do objeto e erra; o município é o da unidade do órgão, não o do local do serviço.</p>
    </div>
  )
}
