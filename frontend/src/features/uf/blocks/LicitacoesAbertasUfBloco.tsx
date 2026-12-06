// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { Link } from '../../../components/layout/LinkDatado'
import { EstadoDados } from '../../../components/ui/EstadoDados'
import { GrupoFontes } from '../../../components/ui/FontesEDatas'
import { Kpi } from '../../../components/ui/Kpi'
import { palavra } from '../../../lib/sintese'
import { dataHoraBr, diaIsoBrasilia, FONTE_ABERTAS, fraseSituacao } from '../../compras/abertas'
import { ComoLerAbertas } from '../../compras/ComoLerAbertas'
import { foraDaLista } from '../../compras/sinteseAbertas'
import { ClasseInferida, rotuloClasse } from '../../contratos/classes'
import type { BlocoProps } from '../../entidade/registry'
import type { UfCtx } from '../contexto'

const n = (v?: number | null) => (v == null ? '—' : v.toLocaleString('pt-BR'))

/**
 * Licitações de telecomunicações com propostas em aberto nos órgãos da UF, a partir do resumo da API (rota aberta). Cartões pequenos, quebra por classe e o link para a lista
 * na página de compras públicas; sem tabela de linhas. Os números são os da última coleta do PNCP, com a classe inferida por regra, e a frase de situação fica à vista.
 */
export function LicitacoesAbertasUfBloco({ dados }: BlocoProps<UfCtx>) {
  const d = dados.licitacoes
  if (!d) return dados.licitacoesErro ? <EstadoDados erro={dados.licitacoesErro} oQue="as licitações com propostas em aberto da UF" /> : null
  const t = d.resumo.total
  const dia = diaIsoBrasilia(d.coletado_em)
  const classes = d.resumo.por_classe.filter((c) => c.licitacoes > 0 && rotuloClasse(d.classificacao, c.classe))
  const fora = foraDaLista(d)
  return (
    <div className="space-y-4 text-sm" data-testid="licitacoes-abertas-uf">
      <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="licitacoes-abertas-situacao">{fraseSituacao(d.coletado_em)}</p>
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerAbertas d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="licitacoes-abertas-uf-kpis">
          <Kpi rotulo="Licitações de telecomunicações com propostas até data futura" valor={n(t.licitacoes)} selo="inferido" fonte={FONTE_ABERTAS} dataRef={dia}
            referencia={`órgãos de ${dados.uf}, na coleta`}
            explicacao="Contratações do PNCP de órgãos da UF com a classe principal de telecomunicações, situação divulgada e recebimento de propostas até depois da coleta. A classe vem de regras automáticas sobre o texto do objeto." />
          <Kpi rotulo="Das quais, de conectividade" valor={n(t.conectividade)} selo="inferido" fonte={FONTE_ABERTAS} dataRef={dia}
            referencia={`órgãos de ${dados.uf}, na coleta`}
            explicacao="Licitações em que o objeto foi lido como Internet dedicada, banda larga, acesso à Internet, transporte de dados, trânsito IP ou satélite." />
        </div>
      </GrupoFontes>
      <p className="max-w-[80ch] text-sm text-gray-700" data-testid="licitacoes-abertas-uf-texto">
        Na coleta de {dataHoraBr(d.coletado_em)}, o PNCP trazia {n(t.licitacoes)} {palavra(t.licitacoes, 'licitação', 'licitações')} de telecomunicações de órgãos de {dados.uf} com recebimento de propostas até data futura.
        {t.licitacoes === 0 && ' A leitura é parcial: nenhuma licitação na coleta não quer dizer nenhuma licitação publicada.'}
        {fora.length > 0 && ` ${fora.join(' ')}`}
      </p>
      {classes.length > 0 && (
        <section className="space-y-1" aria-labelledby="licitacoes-abertas-uf-classes-titulo">
          <div className="flex flex-wrap items-baseline gap-x-3">
            <h3 id="licitacoes-abertas-uf-classes-titulo" className="text-sm font-semibold text-gray-800">Por classe de serviço</h3>
            <ClasseInferida />
          </div>
          <div className="overflow-x-auto">
            <table className="w-full max-w-xl text-xs" data-testid="licitacoes-abertas-uf-por-classe">
              <caption className="sr-only">Licitações com propostas em aberto dos órgãos da UF, por classe de serviço</caption>
              <thead><tr className="text-gray-500">
                <th scope="col" className="py-1 pr-3 text-left">Classe</th>
                <th scope="col" className="pr-3 text-right">Licitações</th>
                <th scope="col" className="text-right">Com valor estimado informado</th>
              </tr></thead>
              <tbody>
                {classes.map((c) => (
                  <tr key={c.classe} className="border-t border-gray-100">
                    <th scope="row" className="py-1 pr-3 text-left font-normal">{rotuloClasse(d.classificacao, c.classe)}</th>
                    <td className="pr-3 text-right tabular-nums">{n(c.licitacoes)}</td><td className="text-right tabular-nums">{n(c.com_valor_estimado)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-gray-600">As classes seguem a ordem publicada com os dados, não uma ordem de tamanho.</p>
        </section>
      )}
      <p><Link to={`/compras-publicas?aba=abertas&uf=${dados.uf}`} className="font-medium text-primario-700 hover:underline">Ver a lista das licitações de {dados.uf}</Link></p>
    </div>
  )
}
