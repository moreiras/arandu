// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useId, useState } from 'react'
import { Link } from '../../components/layout/LinkDatado'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { GRUPOS_POR_PEDIDO, useAdesaoGrupos } from '../../hooks/entidades'
import { km, ROTULO_SITUACAO, SEM_SESSAO } from '../../lib/adesao'
import { palavra } from '../../lib/sintese'
import type { AdesaoGrupo, SituacaoAdesao } from '../../types/adesao'
import { CLASSE_SELECT } from './ui'

const n = (v: number) => v.toLocaleString('pt-BR')

function Empresa({ g }: { g: AdesaoGrupo }) {
  const outras = g.empresas - 1
  return (
    <>
      {g.empresa}
      {outras > 0 && <span className="text-gray-600"> e mais {n(outras)} {palavra(outras, 'empresa', 'empresas')}</span>}
      {g.vinculo_provavel && (
        <span className="ml-1.5 inline-block rounded border border-gray-300 bg-gray-50 px-1 text-xs text-gray-700" title="O grupo inclui pelo menos uma ligação de grau provável.">vínculo provável</span>
      )}
    </>
  )
}

/**
 * Lista nominal dos grupos sem sessão própria no PTT, na ordem em que a API entrega (distância do município atendido mais próximo e,
 * depois, acessos). Só carrega ao abrir, 100 por vez; a partir do segundo pedido a API exige login (o modal abre pelo mecanismo padrão).
 * Não reordena nem pontua os grupos: a ordem é a da distância.
 */
export function ListaGruposSemSessao({ code, listaTotal, listaMax }: { code: string; listaTotal: number; listaMax: number | null | undefined }) {
  const base = useId()
  const [aberta, setAberta] = useState(false)
  const [situacao, setSituacao] = useState<SituacaoAdesao | null>(null)
  const q = useAdesaoGrupos(code, situacao, aberta)
  const paginas = q.data?.pages ?? []
  const grupos = paginas.flatMap((p) => p.grupos)
  const ultima = paginas[paginas.length - 1]
  const teto = ultima ? (ultima.total_na_lista ?? Math.min(ultima.total, ultima.lista_max)) : 0
  const resto = Math.max(0, teto - grupos.length)
  const max = listaMax ?? ultima?.lista_max ?? null
  return (
    <section className="space-y-2" aria-labelledby={`${base}-titulo`} data-testid="lista-grupos-sem-sessao">
      <h3 id={`${base}-titulo`} className="text-sm font-semibold text-gray-800">Grupos sem sessão própria neste PTT</h3>
      <p className="max-w-[80ch] text-sm text-gray-700">
        São {n(listaTotal)} {palavra(listaTotal, 'grupo', 'grupos')} com ASN e sem sessão própria neste PTT.
        {max != null && ` A lista guarda só os ${n(max)} mais próximos.`} A ordem é a da distância do município atendido mais próximo e, depois, a dos acessos. Os primeiros {n(GRUPOS_POR_PEDIDO)} abrem sem login; para ver os seguintes é preciso entrar.
      </p>
      {!aberta ? (
        <button type="button" onClick={() => setAberta(true)} aria-expanded={false} className="rounded border border-gray-300 bg-white px-3 py-1.5 text-xs font-medium text-primario-700 hover:bg-gray-50">
          Ver a lista dos grupos
        </button>
      ) : (
        <div className="space-y-2">
          <label className="flex items-center gap-2 text-xs text-gray-700">
            Situação
            <select value={situacao ?? ''} onChange={(e) => setSituacao((e.target.value || null) as SituacaoAdesao | null)} className={CLASSE_SELECT} data-testid="filtro-situacao">
              <option value="">Todas as três sem sessão</option>
              {SEM_SESSAO.map((s) => <option key={s} value={s}>{ROTULO_SITUACAO[s]}</option>)}
            </select>
          </label>
          {q.isLoading && <EstadoDados estado="carregando" mensagem="Carregando a lista…" />}
          {q.isError && !q.data && <EstadoDados erro={q.error} oQue="a lista de grupos" aoTentarDeNovo={() => { void q.refetch() }} />}
          {grupos.length > 0 && (
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm">
                <caption className="sr-only">Grupos sem sessão própria neste PTT, do mais próximo ao mais distante</caption>
                <thead className="text-xs text-gray-600"><tr>
                  <th scope="col" className="px-2 py-1 text-left">Empresa</th>
                  <th scope="col" className="px-2 py-1 text-right">Acessos</th>
                  <th scope="col" className="px-2 py-1 text-right">Município atendido mais próximo</th>
                  <th scope="col" className="px-2 py-1 text-right">Mediana dos acessos</th>
                  <th scope="col" className="px-2 py-1 text-left">Situação</th>
                  <th scope="col" className="px-2 py-1 text-left">ASNs</th>
                </tr></thead>
                <tbody className="divide-y divide-gray-100">
                  {grupos.map((g) => (
                    <tr key={`${g.cnpj}-${g.situacao}`}>
                      <th scope="row" className="px-2 py-1 text-left font-normal"><Empresa g={g} /></th>
                      <td className="px-2 py-1 text-right tabular-nums">{n(g.acessos)}</td>
                      <td className="px-2 py-1 text-right tabular-nums">{km(g.km_mais_proximo)}</td>
                      <td className="px-2 py-1 text-right tabular-nums">{km(g.km_mediana)}</td>
                      <td className="px-2 py-1">{ROTULO_SITUACAO[g.situacao]}</td>
                      <td className="px-2 py-1">
                        {g.asns.length === 0 ? '—' : g.asns.map((a, i) => <span key={a}>{i > 0 && ', '}<Link to={`/asn/${a}`} className="text-primario-700 hover:underline">AS{a}</Link></span>)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {ultima && grupos.length === 0 && !q.isFetching && <EstadoDados estado="vazio" mensagem="Nenhum grupo nesta situação." />}
          {ultima && grupos.length > 0 && (
            <p className="text-xs text-gray-600" data-testid="lista-grupos-contagem">
              {n(grupos.length)} {palavra(grupos.length, 'grupo mostrado', 'grupos mostrados')} de {n(teto)}{ultima.total > ultima.lista_max ? `; a lista guarda só os ${n(ultima.lista_max)} mais próximos dos ${n(ultima.total)} grupos sem sessão` : ''}.
            </p>
          )}
          {q.isFetchNextPageError && <EstadoDados erro={q.error} oQue="mais grupos" />}
          {resto > 0 && q.hasNextPage && (
            <button type="button" onClick={() => { void q.fetchNextPage() }} disabled={q.isFetchingNextPage} className="text-xs font-medium text-primario-700 hover:underline disabled:opacity-50">
              {q.isFetchingNextPage ? 'Carregando…' : `Mostrar mais ${n(Math.min(GRUPOS_POR_PEDIDO, resto))} (${n(resto)} ${palavra(resto, 'restante', 'restantes')})`}
            </button>
          )}
        </div>
      )}
    </section>
  )
}
