// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { Link } from '../../components/layout/LinkDatado'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto } from '../../components/ui/ResumoEmTexto'
import { useContratosServicos } from '../../hooks/entidades/entidades'
import { palavra } from '../../lib/sintese'
import type { ContratosServicos, ContratosServicosTerritorio } from '../../types/api'
import { ClasseInferida, rotuloClasse } from '../contratos/classes'
import { AbaFornecedoresPncp } from './AbaFornecedoresPncp'
import { ComoLerFornecedores } from './ComoLerCompras'
import { FONTE_COMPRAS, n } from './formato'
import { FraseOrigem, SeletorOrigem, useOrigemCompras } from './origem'
import { frasesFornecedores, REGRAS_COMPRAS_FORNECEDORES } from './sinteseCompras'

const CABECALHO_TERRITORIO = (
  <>
    <th scope="col" className="pr-3 text-right">Contratações de telecomunicações</th>
    <th scope="col" className="pr-3 text-right">Contratações de conectividade</th>
    <th scope="col" className="pr-3 text-right">Órgãos</th>
    <th scope="col" className="pr-3 text-right">Empresas fornecedoras</th>
    <th scope="col" className="text-right">Grupos econômicos</th>
  </>
)

function CelulasTerritorio({ t }: { t: ContratosServicosTerritorio }) {
  return (
    <>
      <td className="pr-3 text-right tabular-nums">{n(t.contratacoes_telecom)}</td>
      <td className="pr-3 text-right tabular-nums">{n(t.contratacoes_conectividade)}</td>
      <td className="pr-3 text-right tabular-nums">{n(t.orgaos_conectividade)}</td>
      <td className="pr-3 text-right tabular-nums">{n(t.fornecedores_conectividade)}</td>
      <td className="text-right tabular-nums">{n(t.grupos_conectividade)} <span className="text-gray-500">({n(t.grupos_conectividade_fortes)} só fortes)</span></td>
    </>
  )
}

/** Cabeçalho de cada tabela de território: a primeira coluna muda, as demais são as mesmas. */
function TabelaTerritorio({ id, legenda, primeira, linhas }: { id: string; legenda: string; primeira: string; linhas: Array<{ chave: string; rotulo: React.ReactNode; t: ContratosServicosTerritorio }> }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs" data-testid={id}>
        <caption className="sr-only">{legenda}</caption>
        <thead>
          <tr className="text-gray-500">
            <th scope="col" className="py-1 pr-3 text-left">{primeira}</th>
            {CABECALHO_TERRITORIO}
          </tr>
        </thead>
        <tbody>
          {linhas.map((l) => (
            <tr key={l.chave} className="border-t border-gray-100">
              <th scope="row" className="py-1 pr-3 text-left font-normal">{l.rotulo}</th>
              <CelulasTerritorio t={l.t} />
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function Cobertura({ d }: { d: ContratosServicos }) {
  const k = d.cobertura
  return (
    <p className="max-w-[80ch] rounded border border-gray-200 bg-gray-50 px-3 py-2 text-sm text-gray-800" data-testid="compras-cobertura">
      Só entram contratações da Lei 14.133 realizadas no sistema Compras.gov.br, do CNPJ de matriz de empresas do universo de telecomunicações, lidas em rodízio
      {k.raizes_com_leitura != null && k.raizes_no_universo != null ? ` (até este snapshot, ${n(k.raizes_com_leitura)} de ${n(k.raizes_no_universo)} empresas do universo)` : ''}.
      Quem não aparece pode ter vendido sem que a leitura tenha chegado a ela: ausência não é zero. Os números são contagens de contratações, não participação de mercado.
    </p>
  )
}

/**
 * Aba "Quem fornece" de Compras públicas: o seletor de origem (Compras.gov.br por fornecedor de telecom, o padrão, ou PNCP de todas as plataformas) e, abaixo, o conteúdo da origem.
 * O seletor fica aqui, que não é remontado ao trocar de origem, para o foco do teclado não se perder; a frase da origem PNCP fica no conteúdo, porque cita a data mais antiga lida.
 */
export function AbaFornecedores() {
  const [origem, escolher] = useOrigemCompras()
  return (
    <div className="space-y-5" data-testid="compras-fornecedores-aba">
      <SeletorOrigem origem={origem} aoEscolher={escolher} />
      {origem === 'pncp' ? <AbaFornecedoresPncp /> : <><FraseOrigem origem="compras_gov" /><AbaFornecedoresComprasGov /></>}
    </div>
  )
}

/**
 * Origem Compras.gov.br (`/contratos/servicos`): cartões, resumo em texto, "Como ler" recolhido, quebra por classe de serviço, por região e por UF (cada UF leva ao
 * bloco de contratações da página da UF) e marcadores no objeto. Sem valor por empresa, sem ordenar por valor e sem posição. UFs em ordem alfabética e regiões na ordem publicada.
 */
function AbaFornecedoresComprasGov() {
  const q = useContratosServicos()
  const d = q.data
  if (!d) return q.isLoading ? <EstadoDados estado="carregando" /> : <EstadoDados erro={q.error} oQue="as contratações públicas de telecomunicações" mensagem="Este snapshot não tem este dado." />
  const c = d.nacional.conectividade
  const t = d.nacional.telecom
  const cl = d.classificacao
  const dataRef = d.fonte.consultado_em
  const classes = d.por_classe.filter((x) => rotuloClasse(cl, x.classe))
  const regioes = [...d.por_regiao].sort((a, b) => (d.regioes.indexOf(a.regiao) + 1 || 99) - (d.regioes.indexOf(b.regiao) + 1 || 99))
  const ufs = [...d.por_uf].sort((a, b) => a.uf.localeCompare(b.uf, 'pt-BR'))
  const marcadores = Object.entries(d.marcadores).filter(([id]) => cl.marcadores[id])
  return (
    <div className="space-y-5 text-sm" data-testid="compras-fornecedores">
      <Cobertura d={d} />
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerFornecedores d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="compras-fornecedores-kpis">
          <Kpi rotulo="Contratações de conectividade lidas" valor={n(c.contratacoes)} selo="inferido" fonte={FONTE_COMPRAS} dataRef={dataRef}
            referencia={`${n(t.contratacoes)} em telecomunicações`}
            explicacao="Contratações realizadas no Compras.gov.br em que o objeto foi lido como Internet dedicada ou banda larga. A classe vem de regras automáticas sobre o texto do objeto." />
          <Kpi rotulo="Órgãos" valor={n(c.orgaos)} selo="inferido" fonte={FONTE_COMPRAS} dataRef={dataRef}
            explicacao="Órgãos compradores com pelo menos uma contratação de conectividade lida." />
          <Kpi rotulo="Empresas fornecedoras" valor={n(c.fornecedores)} selo="inferido" fonte={FONTE_COMPRAS} dataRef={dataRef}
            referencia="de conectividade"
            explicacao="Empresas, contadas pelo CNPJ de matriz, com pelo menos uma contratação de conectividade lida." />
          <Kpi rotulo="Grupos econômicos" valor={n(c.grupos)} selo="inferido" fonte={FONTE_COMPRAS} dataRef={dataRef}
            referencia={`só com vínculos fortes: ${n(c.grupos_fortes)}`}
            explicacao="Empresas fornecedoras de conectividade reunidas por grupo econômico inferido. A contagem só com vínculos fortes mostra quanto depende das ligações prováveis." />
        </div>
        <ResumoEmTexto frases={frasesFornecedores(d)} regras={REGRAS_COMPRAS_FORNECEDORES} snapshot={d.snapshot_date}
          notaComoLer="Os números são contagens do que foi lido no Compras.gov.br, com a classe de serviço inferida por regra." />
      </GrupoFontes>

      <section className="space-y-1" aria-labelledby="compras-classes-titulo">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h3 id="compras-classes-titulo" className="text-sm font-semibold text-gray-800">Por classe de serviço</h3>
          <ClasseInferida />
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-xs" data-testid="compras-por-classe">
            <caption className="sr-only">Contratações de telecomunicações por classe de serviço, no país</caption>
            <thead><tr className="text-gray-500">
              <th scope="col" className="py-1 pr-3 text-left">Classe</th>
              <th scope="col" className="pr-3 text-right">Contratações</th>
              <th scope="col" className="pr-3 text-right">Órgãos</th>
              <th scope="col" className="text-right">Empresas</th>
            </tr></thead>
            <tbody>
              {classes.map((x) => (
                <tr key={x.classe} className="border-t border-gray-100">
                  <th scope="row" className="py-1 pr-3 text-left font-normal">{rotuloClasse(cl, x.classe)}</th>
                  <td className="pr-3 text-right tabular-nums">{n(x.contratacoes)}</td><td className="pr-3 text-right tabular-nums">{n(x.orgaos)}</td><td className="text-right tabular-nums">{n(x.fornecedores)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="text-xs text-gray-600">As classes seguem a ordem publicada com os dados, não uma ordem de tamanho.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-regioes-titulo">
        <h3 id="compras-regioes-titulo" className="text-sm font-semibold text-gray-800">Por região do órgão comprador</h3>
        <TabelaTerritorio id="compras-por-regiao" legenda="Contratações por região do órgão comprador" primeira="Região"
          linhas={regioes.map((r) => ({ chave: r.regiao, rotulo: r.regiao, t: r }))} />
        <p className="text-xs text-gray-600">Órgãos, empresas e grupos são contados na conectividade. A região é a do órgão comprador, não a do local onde o serviço é prestado.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-ufs-titulo">
        <h3 id="compras-ufs-titulo" className="text-sm font-semibold text-gray-800">Por UF do órgão comprador</h3>
        <TabelaTerritorio id="compras-por-uf" legenda="Contratações por UF do órgão comprador, em ordem alfabética da sigla" primeira="UF"
          linhas={ufs.map((u) => ({ chave: u.uf, t: u, rotulo: <Link to={`/uf/${u.uf}?aba=qualidade#bloco-contratos-uf`} className="text-primario-700 hover:underline">{u.uf}</Link> }))} />
        <p className="text-xs text-gray-600">Em ordem alfabética da sigla. Cada UF abre o bloco de contratações da sua página, com as empresas fornecedoras. Zero quer dizer nenhuma contratação nas leituras, não ausência de fornecimento.</p>
      </section>

      {marcadores.length > 0 && (
        <section className="space-y-1" aria-labelledby="compras-marcadores-titulo" data-testid="compras-marcadores">
          <h3 id="compras-marcadores-titulo" className="text-sm font-semibold text-gray-800">O que o objeto da contratação menciona</h3>
          <div className="overflow-x-auto">
            <table className="w-full max-w-xl text-xs">
              <caption className="sr-only">Contratações cujo objeto traz cada marcador</caption>
              <thead><tr className="text-gray-500"><th scope="col" className="py-1 pr-3 text-left">Marcador no texto do objeto</th><th scope="col" className="text-right">Contratações</th></tr></thead>
              <tbody>
                {marcadores.map(([id, m]) => (
                  <tr key={id} className="border-t border-gray-100">
                    <th scope="row" className="py-1 pr-3 text-left font-normal">{cl.marcadores[id]}</th>
                    <td className="text-right tabular-nums">{n(m.contratacoes)} {palavra(m.contratacoes, 'contratação', 'contratações')}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="text-xs text-gray-600">O marcador é lido por regra no texto do objeto. A contratação pode mencionar o serviço sem que ele conste do contrato.</p>
        </section>
      )}
    </div>
  )
}
