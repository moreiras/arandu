// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useState } from 'react'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { useActiveDate } from '../../hooks/useSnapshot'
import { palavra } from '../../lib/sintese'
import { fetchContratosPrecosObservacoes } from '../../services/api'
import type { ContratosClassificacao, FormaCompra, OrigemCompras, PrecosObservacao } from '../../types/api'
import { ESFERA } from '../contratos/classes'
import { DispersaoPrecos } from './DispersaoPrecos'
import { cnpjFormatado, dataBr, mbps, n, nomeClasse, plataformaRotulo, reais2, ROTULO_FORMA } from './formato'
import { useContratosPrecosObservacoes } from '../../hooks/entidades/entidades'

/** Quantas observações a tabela mostra de início e a cada "mostrar mais". */
export const OBSERVACOES_VISIVEIS = 50
/** O que a API entrega por pedido sem login; a partir do segundo pedido (offset > 0) ela exige login. */
export const OBSERVACOES_POR_PEDIDO = 100
const OBJETO_MAX = 120

export interface FiltroObservacoes { uf?: string; regiao?: string; forma?: FormaCompra; ano?: number }

const resumirObjeto = (o: string | null) => (o && o.length > OBJETO_MAX ? `${o.slice(0, OBJETO_MAX).trimEnd()}…` : o)

function Empresa({ o }: { o: PrecosObservacao }) {
  if (o.empresa) return <>{o.empresa}</>
  if (o.cnpj) return <span className="tabular-nums">{cnpjFormatado(o.cnpj)}</span>
  return <>—</>
}

/**
 * Observações de preço do filtro (uma por item de compra) na ordem da API: data da compra, da mais recente para a mais antiga. Não há ordenação por preço nem por empresa.
 * O primeiro pedido traz até 100 (o que a API entrega sem login); a tabela mostra 50 e "Mostrar mais" revela as já carregadas. Passando delas, o pedido seguinte
 * (offset > 0) exige login: o 401 abre o modal e a tabela segue com o que tinha. O gráfico de dispersão usa as observações carregadas.
 */
export function PrecosObservacoes({ filtro, classificacao, origem = 'compras_gov' }: { filtro: FiltroObservacoes; classificacao: ContratosClassificacao | null | undefined; origem?: OrigemCompras }) {
  const pncp = origem === 'pncp'
  const date = useActiveDate()
  const q = useContratosPrecosObservacoes(filtro, OBSERVACOES_POR_PEDIDO, origem)
  const [extras, setExtras] = useState<PrecosObservacao[]>([])
  const [visiveis, setVisiveis] = useState(OBSERVACOES_VISIVEIS)
  const [carregando, setCarregando] = useState(false)
  const [erro, setErro] = useState<unknown>(null)
  const d = q.data
  if (!d) return q.isLoading ? <EstadoDados estado="carregando" /> : <EstadoDados erro={q.error} oQue="as observações de preço" mensagem="Este snapshot não tem este dado." />
  const carregadas = [...d.observacoes, ...extras]
  const mostradas = carregadas.slice(0, visiveis)
  const aCarregar = Math.max(0, d.total - carregadas.length)

  async function carregarMais() {
    setCarregando(true)
    setErro(null)
    try {
      const p = await fetchContratosPrecosObservacoes(filtro, { date: date ?? undefined, limit: OBSERVACOES_POR_PEDIDO, offset: carregadas.length, origem })
      setExtras((e) => [...e, ...p.observacoes])
      setVisiveis((v) => v + OBSERVACOES_VISIVEIS)
    } catch (e) {
      setErro(e)   // 401: o modal de login já abriu; a tabela continua com o que tinha
    } finally {
      setCarregando(false)
    }
  }

  return (
    <div className="space-y-3" data-testid="compras-observacoes">
      <DispersaoPrecos observacoes={carregadas} total={d.total} />
      <section className="space-y-2" aria-labelledby="compras-observacoes-titulo">
        <h3 id="compras-observacoes-titulo" className="text-sm font-semibold text-gray-800">Observações de preço</h3>
        <p className="max-w-[80ch] text-sm text-gray-700" data-testid="compras-observacoes-ordem">
          Em ordem de data da compra, da mais recente para a mais antiga, e depois pelo identificador do item. A tabela não ordena por preço nem por empresa.
          O filtro tem {n(d.total)} {palavra(d.total, 'observação', 'observações')}. Estas observações são o que a leitura extraiu do texto de cada item e podem conter erro.
        </p>
        {d.total === 0 ? <EstadoDados estado="vazio" mensagem="Nenhuma observação de preço com este filtro." /> : (
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <caption className="sr-only">Observações de preço homologado por Mbps por mês, da compra mais recente para a mais antiga</caption>
              <thead className="text-gray-600"><tr>
                <th scope="col" className="px-2 py-1 text-left">Data da compra</th>
                {pncp && <th scope="col" className="px-2 py-1 text-left">Data do resultado</th>}
                {pncp && <th scope="col" className="px-2 py-1 text-left">Plataforma</th>}
                <th scope="col" className="px-2 py-1 text-left">UF</th>
                <th scope="col" className="px-2 py-1 text-left">Esfera</th>
                <th scope="col" className="px-2 py-1 text-left">Forma</th>
                <th scope="col" className="px-2 py-1 text-left">Classe de serviço</th>
                <th scope="col" className="px-2 py-1 text-right">Capacidade</th>
                <th scope="col" className="px-2 py-1 text-right">R$ por Mbps por mês</th>
                <th scope="col" className="px-2 py-1 text-right">Mensalidade</th>
                <th scope="col" className="px-2 py-1 text-left">Empresa</th>
                <th scope="col" className="px-2 py-1 text-left">Objeto</th>
                <th scope="col" className="px-2 py-1 text-left">Número no PNCP</th>
              </tr></thead>
              <tbody className="divide-y divide-gray-100">
                {mostradas.map((o) => (
                  <tr key={o.id}>
                    <th scope="row" className="px-2 py-1 text-left font-normal tabular-nums">{dataBr(o.data_compra)}</th>
                    {pncp && <td className="px-2 py-1 tabular-nums">{dataBr(o.data_resultado)}</td>}
                    {pncp && <td className="px-2 py-1">{plataformaRotulo(o.via_compras_gov)}</td>}
                    <td className="px-2 py-1">{o.uf ?? '—'}</td>
                    <td className="px-2 py-1">{o.esfera ? (ESFERA[o.esfera] ?? o.esfera) : '—'}</td>
                    <td className="px-2 py-1">{ROTULO_FORMA[o.forma] ?? o.forma}</td>
                    <td className="px-2 py-1">{o.classe ? nomeClasse(classificacao, o.classe) : '—'}</td>
                    <td className="px-2 py-1 text-right tabular-nums">{mbps(o.capacidade_mbps)}</td>
                    <td className="px-2 py-1 text-right tabular-nums">{reais2(o.preco_mbps_mes)}</td>
                    <td className="px-2 py-1 text-right tabular-nums">{reais2(o.mensalidade)}</td>
                    <td className="px-2 py-1"><Empresa o={o} /></td>
                    <td className="max-w-xs px-2 py-1" title={o.objeto ?? undefined}>{resumirObjeto(o.objeto) ?? '—'}</td>
                    <td className="px-2 py-1 tabular-nums">{o.numero_pncp ?? '—'}{pncp && o.numero_item != null ? `, item ${o.numero_item}` : ''}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="text-xs text-gray-600" data-testid="compras-observacoes-contagem">
          {n(mostradas.length)} {palavra(mostradas.length, 'observação mostrada', 'observações mostradas')} de {n(d.total)}. A empresa aparece pelo nome informado na compra e, sem ele, pelo CNPJ.
          "Mensalidade" é o valor mensal do item que a regra dividiu pela capacidade.
          {pncp && ' "Plataforma" diz por onde a contratação chegou ao PNCP, e "Não identificada" quer dizer que isso não pôde ser lido. A data do resultado é a informada no PNCP para o resultado do item.'}
        </p>
        {erro != null && <EstadoDados erro={erro} oQue="mais observações" />}
        {mostradas.length < carregadas.length && (
          <button type="button" onClick={() => setVisiveis((v) => v + OBSERVACOES_VISIVEIS)} className="text-xs font-medium text-primario-700 hover:underline">
            Mostrar mais {n(Math.min(OBSERVACOES_VISIVEIS, carregadas.length - mostradas.length))}
          </button>
        )}
        {mostradas.length >= carregadas.length && aCarregar > 0 && (
          <button type="button" onClick={() => { void carregarMais() }} disabled={carregando} className="text-xs font-medium text-primario-700 hover:underline disabled:opacity-50">
            {carregando ? 'Carregando…' : `Carregar mais ${n(Math.min(OBSERVACOES_POR_PEDIDO, aCarregar))} (${n(aCarregar)} ${palavra(aCarregar, 'restante', 'restantes')}; exige login)`}
          </button>
        )}
      </section>
    </div>
  )
}
