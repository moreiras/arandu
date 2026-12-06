// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import type { ReactNode } from 'react'
import { Link } from '../../components/layout/LinkDatado'
import { EstadoDados } from '../../components/ui/EstadoDados'
import { GrupoFontes } from '../../components/ui/FontesEDatas'
import { Kpi } from '../../components/ui/Kpi'
import { ResumoEmTexto } from '../../components/ui/ResumoEmTexto'
import { useContratosPncpServicos } from '../../hooks/entidades/entidades'
import type { ContratosPncpServicos, PncpContagem } from '../../types/api'
import { ClasseInferida, ESFERA } from '../contratos/classes'
import { ComoLerFornecedoresPncp } from './ComoLerCompras'
import { FONTE_COMPRAS_PNCP, n, nomeClasse } from './formato'
import { dataMaisAntigaLida, FraseOrigem } from './origem'
import { frasesFornecedoresPncp, REGRAS_COMPRAS_FORNECEDORES_PNCP } from './sinteseCompras'

interface Linha { chave: string; rotulo: ReactNode; t: PncpContagem }

/**
 * Tabela de um recorte do PNCP. No modo "território" (região, UF, esfera, modalidade, ano) as contratações são de telecomunicações e de conectividade e órgãos, empresas e grupos
 * são contados na conectividade, como na origem Compras.gov.br; no modo "classe" tudo é de telecomunicações da classe. As duas últimas colunas dizem por qual plataforma a
 * contratação chegou ao PNCP.
 */
function TabelaPncp({ id, legenda, primeira, linhas, modo = 'territorio' }: { id: string; legenda: string; primeira: string; linhas: Linha[]; modo?: 'territorio' | 'classe' }) {
  const classe = modo === 'classe'
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs" data-testid={id}>
        <caption className="sr-only">{legenda}</caption>
        <thead>
          <tr className="text-gray-500">
            <th scope="col" className="py-1 pr-3 text-left">{primeira}</th>
            <th scope="col" className="pr-3 text-right">Contratações homologadas de telecomunicações</th>
            {!classe && <th scope="col" className="pr-3 text-right">Contratações homologadas de conectividade</th>}
            <th scope="col" className="pr-3 text-right">Órgãos</th>
            <th scope="col" className="pr-3 text-right">Empresas fornecedoras</th>
            {!classe && <th scope="col" className="pr-3 text-right">Grupos econômicos</th>}
            <th scope="col" className="pr-3 text-right">Pelo Compras.gov.br</th>
            <th scope="col" className="text-right">Por outras plataformas</th>
          </tr>
        </thead>
        <tbody>
          {linhas.map((l) => {
            const t = l.t.telecom
            const c = l.t.conectividade
            const g = classe ? t : c
            return (
              <tr key={l.chave} className="border-t border-gray-100">
                <th scope="row" className="py-1 pr-3 text-left font-normal">{l.rotulo}</th>
                <td className="pr-3 text-right tabular-nums">{n(t.contratacoes)}</td>
                {!classe && <td className="pr-3 text-right tabular-nums">{n(c.contratacoes)}</td>}
                <td className="pr-3 text-right tabular-nums">{n(g.orgaos)}</td>
                <td className="pr-3 text-right tabular-nums">{n(g.fornecedores)}</td>
                {!classe && <td className="pr-3 text-right tabular-nums">{n(c.grupos)} <span className="text-gray-500">({n(c.grupos_fortes)} só fortes)</span></td>}
                <td className="pr-3 text-right tabular-nums">{n(t.via_compras_gov)}</td>
                <td className="text-right tabular-nums">{n(t.outras_plataformas)}</td>
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}

function Plataformas({ d }: { d: ContratosPncpServicos }) {
  const p = d.cobertura.por_plataforma
  const linhas: Array<{ id: string; rotulo: string; v: typeof p.via_compras_gov }> = [
    { id: 'via', rotulo: 'Pelo Compras.gov.br', v: p.via_compras_gov },
    { id: 'outras', rotulo: 'Por outras plataformas', v: p.outras_plataformas },
    { id: 'desconhecida', rotulo: 'Plataforma não identificada', v: p.desconhecida },
  ]
  return (
    <section className="space-y-1" aria-labelledby="compras-pncp-plataformas-titulo">
      <h3 id="compras-pncp-plataformas-titulo" className="text-sm font-semibold text-gray-800">Por plataforma que enviou a contratação ao PNCP</h3>
      <div className="overflow-x-auto">
        <table className="w-full max-w-2xl text-xs" data-testid="compras-pncp-por-plataforma">
          <caption className="sr-only">Contratações de telecomunicações lidas no PNCP, por plataforma de origem</caption>
          <thead><tr className="text-gray-500">
            <th scope="col" className="py-1 pr-3 text-left">Plataforma</th>
            <th scope="col" className="pr-3 text-right">Contratações de telecomunicações lidas</th>
            <th scope="col" className="pr-3 text-right">Com itens lidos</th>
            <th scope="col" className="text-right">Homologadas</th>
          </tr></thead>
          <tbody>
            {linhas.map((l) => (
              <tr key={l.id} className="border-t border-gray-100">
                <th scope="row" className="py-1 pr-3 text-left font-normal">{l.rotulo}</th>
                <td className="pr-3 text-right tabular-nums">{n(l.v.telecom)}</td><td className="pr-3 text-right tabular-nums">{n(l.v.com_itens)}</td><td className="text-right tabular-nums">{n(l.v.homologadas)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-gray-600">
        O que veio pelo Compras.gov.br também aparece na origem Compras.gov.br, que lê por fornecedor: as duas origens não devem ser somadas. Contratação sem itens lidos ainda não pode ser dada como homologada.
      </p>
    </section>
  )
}

/**
 * Aba "Quem fornece" com origem PNCP (`/contratos/pncp/servicos`): cartões, resumo em texto, "Como ler" recolhido (com a cobertura da leitura e a medida das regras), quebras por classe,
 * região, UF (cada UF leva ao bloco da sua página), esfera, modalidade e ano, e a quebra por plataforma. Só contagens de contratações homologadas: sem valor por empresa e sem ordenar por valor.
 */
export function AbaFornecedoresPncp() {
  const q = useContratosPncpServicos()
  const d = q.data
  if (!d) {
    return (
      <div className="space-y-5 text-sm" data-testid="compras-fornecedores-pncp">
        <FraseOrigem origem="pncp" />
        {q.isLoading ? <EstadoDados estado="carregando" /> : <EstadoDados erro={q.error} oQue="as contratações de telecomunicações do PNCP" mensagem="Este snapshot ainda não tem a leitura do PNCP de todas as plataformas." />}
      </div>
    )
  }
  const c = d.nacional.conectividade
  const t = d.nacional.telecom
  const cl = d.classificacao
  const dataRef = d.fonte.consultado_em
  const regioes = [...d.por_regiao].sort((a, b) => (d.regioes.indexOf(a.regiao) + 1 || 99) - (d.regioes.indexOf(b.regiao) + 1 || 99))
  const ufs = [...d.por_uf].sort((a, b) => a.uf.localeCompare(b.uf, 'pt-BR'))
  return (
    <div className="space-y-5 text-sm" data-testid="compras-fornecedores-pncp">
      <FraseOrigem origem="pncp" desde={dataMaisAntigaLida(d.cobertura)} />
      <GrupoFontes snapshot={d.snapshot_date} comoLer={<ComoLerFornecedoresPncp d={d} />}>
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4" data-testid="compras-fornecedores-pncp-kpis">
          <Kpi rotulo="Contratações de telecomunicações homologadas" valor={n(t.contratacoes)} selo="inferido" fonte={FONTE_COMPRAS_PNCP} dataRef={dataRef}
            referencia={`${n(c.contratacoes)} de conectividade`}
            explicacao="Contratações publicadas no PNCP, de qualquer plataforma, cujo objeto foi lido como telecomunicações e que têm ao menos um resultado de fornecedor pessoa jurídica (contratação homologada). A classe vem de regras automáticas sobre o texto do objeto. Conectividade é Internet dedicada ou banda larga." />
          <Kpi rotulo="Órgãos" valor={n(c.orgaos)} selo="inferido" fonte={FONTE_COMPRAS_PNCP} dataRef={dataRef}
            referencia="de conectividade"
            explicacao="Órgãos compradores com pelo menos uma contratação de conectividade homologada." />
          <Kpi rotulo="Empresas fornecedoras" valor={n(c.fornecedores)} selo="inferido" fonte={FONTE_COMPRAS_PNCP} dataRef={dataRef}
            referencia="de conectividade"
            explicacao="Empresas, contadas pela raiz do CNPJ do resultado, com pelo menos uma contratação de conectividade homologada." />
          <Kpi rotulo="Grupos econômicos" valor={n(c.grupos)} selo="inferido" fonte={FONTE_COMPRAS_PNCP} dataRef={dataRef}
            referencia={`só com vínculos fortes: ${n(c.grupos_fortes)}`}
            explicacao="Empresas fornecedoras de conectividade reunidas por grupo econômico inferido. A contagem só com vínculos fortes mostra quanto depende das ligações prováveis." />
        </div>
        <ResumoEmTexto frases={frasesFornecedoresPncp(d)} regras={REGRAS_COMPRAS_FORNECEDORES_PNCP} snapshot={d.snapshot_date}
          notaComoLer="Os números são contagens de contratações homologadas lidas no PNCP, com a classe de serviço inferida por regra. Homologada é a contratação com ao menos um resultado de fornecedor pessoa jurídica." />
      </GrupoFontes>

      <section className="space-y-1" aria-labelledby="compras-pncp-classes-titulo">
        <div className="flex flex-wrap items-baseline gap-x-3">
          <h3 id="compras-pncp-classes-titulo" className="text-sm font-semibold text-gray-800">Por classe de serviço</h3>
          <ClasseInferida />
        </div>
        <TabelaPncp id="compras-pncp-por-classe" legenda="Contratações homologadas de telecomunicações por classe de serviço, no país" primeira="Classe" modo="classe"
          linhas={d.por_classe.map((x) => ({ chave: x.classe, rotulo: x.rotulo ?? nomeClasse(cl, x.classe), t: x }))} />
        <p className="text-xs text-gray-600">As classes seguem a ordem publicada com os dados, não uma ordem de tamanho.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-pncp-regioes-titulo">
        <h3 id="compras-pncp-regioes-titulo" className="text-sm font-semibold text-gray-800">Por região do órgão comprador</h3>
        <TabelaPncp id="compras-pncp-por-regiao" legenda="Contratações homologadas por região do órgão comprador" primeira="Região"
          linhas={regioes.map((r) => ({ chave: r.regiao, rotulo: r.regiao, t: r }))} />
        <p className="text-xs text-gray-600">Órgãos, empresas e grupos são contados na conectividade. A região é a do órgão comprador, não a do local onde o serviço é prestado.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-pncp-ufs-titulo">
        <h3 id="compras-pncp-ufs-titulo" className="text-sm font-semibold text-gray-800">Por UF do órgão comprador</h3>
        <TabelaPncp id="compras-pncp-por-uf" legenda="Contratações homologadas por UF do órgão comprador, em ordem alfabética da sigla" primeira="UF"
          linhas={ufs.map((u) => ({ chave: u.uf, t: u, rotulo: <Link to={`/uf/${u.uf}?aba=qualidade#bloco-contratos-uf`} className="text-primario-700 hover:underline">{u.uf}</Link> }))} />
        <p className="text-xs text-gray-600">Em ordem alfabética da sigla. Cada UF abre a sua página, onde o bloco de contratações traz também a linha do PNCP. Zero quer dizer nenhuma contratação homologada nas leituras, não ausência de fornecimento.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-pncp-esferas-titulo">
        <h3 id="compras-pncp-esferas-titulo" className="text-sm font-semibold text-gray-800">Por esfera do órgão</h3>
        <TabelaPncp id="compras-pncp-por-esfera" legenda="Contratações homologadas por esfera do órgão comprador" primeira="Esfera"
          linhas={d.por_esfera.map((e) => ({ chave: e.esfera, rotulo: ESFERA[e.esfera] ?? e.esfera, t: e }))} />
      </section>

      <section className="space-y-1" aria-labelledby="compras-pncp-modalidades-titulo">
        <h3 id="compras-pncp-modalidades-titulo" className="text-sm font-semibold text-gray-800">Por modalidade da contratação</h3>
        <TabelaPncp id="compras-pncp-por-modalidade" legenda="Contratações homologadas por modalidade" primeira="Modalidade"
          linhas={d.por_modalidade.map((m) => ({ chave: String(m.modalidade_id ?? m.modalidade), rotulo: m.modalidade ?? 'Modalidade não informada', t: m }))} />
        <p className="text-xs text-gray-600">As modalidades seguem a ordem publicada com os dados, não uma ordem de tamanho.</p>
      </section>

      <section className="space-y-1" aria-labelledby="compras-pncp-anos-titulo">
        <h3 id="compras-pncp-anos-titulo" className="text-sm font-semibold text-gray-800">Por ano da compra</h3>
        <TabelaPncp id="compras-pncp-por-ano" legenda="Contratações homologadas por ano da compra" primeira="Ano"
          linhas={d.por_ano.map((a) => ({ chave: String(a.ano), rotulo: a.ano ?? 'Ano não informado', t: a }))} />
        <p className="text-xs text-gray-600">O ano é o da compra, não o da publicação nem o do resultado. Como o histórico está em construção, anos antigos aparecem incompletos.</p>
      </section>

      <Plataformas d={d} />
    </div>
  )
}
