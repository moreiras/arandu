// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useEffect, useMemo, useState, type MouseEvent } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { Link } from '../components/layout/LinkDatado'
import { CATEGORIAS_GLOSSARIO, VERBETES, type CategoriaGlossario, type Verbete } from '../features/glossario/verbetes'
import { filtrar, letraDe, ordenados } from '../features/glossario/busca'
import { palavra } from '../lib/sintese'

const LETRAS = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const ROTULO_CATEGORIA = Object.fromEntries(CATEGORIAS_GLOSSARIO.map((c) => [c.id, c.rotulo])) as Record<CategoriaGlossario, string>
const TERMO_POR_ID = Object.fromEntries(VERBETES.map((v) => [v.id, v.termo])) as Record<string, string>

/**
 * `/glossario`: os termos técnicos e os termos próprios do site, para leigos e jornalistas, com âncora estável por verbete (`#rov`).
 * Busca e filtro por categoria no cliente; um link de "Veja também" para um verbete escondido pelo filtro limpa o filtro antes de rolar.
 */
export function Glossario() {
  const [busca, setBusca] = useState('')
  const [categoria, setCategoria] = useState<CategoriaGlossario | ''>('')
  const location = useLocation()
  const navigate = useNavigate()

  const visiveis = useMemo(() => filtrar(ordenados(), busca, categoria), [busca, categoria])
  const porLetra = useMemo(() => {
    const m = new Map<string, Verbete[]>()
    for (const v of visiveis) m.set(letraDe(v), [...(m.get(letraDe(v)) ?? []), v])
    return m
  }, [visiveis])

  // Âncora na URL (vinda de outra página ou de "Veja também"): rola até o verbete e põe o foco nele.
  useEffect(() => {
    const id = decodeURIComponent(location.hash.replace(/^#/, ''))
    if (!id) return
    const el = document.getElementById(id)
    if (!el) return
    el.scrollIntoView?.({ block: 'start' })
    el.focus({ preventScroll: true })
  }, [location.hash, visiveis])

  const irPara = (id: string) => (e: MouseEvent) => {
    e.preventDefault()
    setBusca('')
    setCategoria('')
    navigate({ search: location.search, hash: id })
  }

  return (
    <div className="max-w-4xl space-y-6">
      <div>
        <h1 className="text-titulo-1 text-gray-900">Glossário</h1>
        <p className="mt-1 text-sm text-gray-600 leading-relaxed">
          Os termos de Internet, interconexão, segurança, mercado e regulação que aparecem no site, e o sentido que algumas expressões têm aqui.
          Quando o uso no site tem um recorte próprio, ele aparece em &ldquo;No site&rdquo;.
        </p>
      </div>

      <div className="space-y-3 rounded-lg border border-gray-200 bg-white p-4">
        <div>
          <label htmlFor="glossario-busca" className="block text-sm font-medium text-gray-800">Buscar termo</label>
          <input id="glossario-busca" type="search" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Por exemplo: ROV, outorga, sede"
            className="mt-1 w-full rounded border border-gray-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-primario-500" />
        </div>
        <div role="group" aria-label="Categoria" className="flex flex-wrap gap-2">
          {[{ id: '' as const, rotulo: 'Todas' }, ...CATEGORIAS_GLOSSARIO].map((c) => (
            <button key={c.id || 'todas'} type="button" aria-pressed={categoria === c.id} onClick={() => setCategoria(c.id)}
              className={`rounded-full border px-3 py-1 text-sm ${categoria === c.id ? 'border-primario-700 bg-primario-700 text-white' : 'border-gray-300 bg-white text-gray-800 hover:bg-gray-50'}`}>
              {c.rotulo}
            </button>
          ))}
        </div>
        <p className="text-sm text-gray-600" aria-live="polite" data-testid="glossario-contagem">
          {visiveis.length.toLocaleString('pt-BR')} {palavra(visiveis.length, 'termo', 'termos')}
          {visiveis.length < VERBETES.length ? ` de ${VERBETES.length.toLocaleString('pt-BR')}` : ''}
        </p>
      </div>

      <nav aria-label="Índice alfabético">
        <ul className="flex flex-wrap gap-1 text-sm">
          {LETRAS.map((l) => (
            <li key={l}>
              {porLetra.has(l)
                ? <a href={`#letra-${l}`} className="inline-block min-w-[2rem] rounded px-2 py-1 text-center font-medium text-primario-700 hover:bg-gray-100">{l}</a>
                : <span aria-hidden="true" className="inline-block min-w-[2rem] px-2 py-1 text-center text-gray-400">{l}</span>}
            </li>
          ))}
        </ul>
      </nav>

      {visiveis.length === 0 && <p className="text-sm text-gray-700">Nenhum termo encontrado. Tente outra palavra ou escolha &ldquo;Todas&rdquo; as categorias.</p>}

      {[...porLetra.entries()].map(([letra, lista]) => (
        <section key={letra} aria-labelledby={`letra-${letra}`} className="space-y-4">
          <h2 id={`letra-${letra}`} className="scroll-mt-28 border-b border-gray-200 pb-1 text-titulo-3 text-gray-800">{letra}</h2>
          {lista.map((v) => (
            <article key={v.id} id={v.id} tabIndex={-1} aria-labelledby={`${v.id}-termo`} className="scroll-mt-28 space-y-1.5 focus:outline-none" data-testid="verbete">
              <h3 id={`${v.id}-termo`} className="text-base font-semibold text-gray-900">
                {v.termo}
                {v.expansao && <span className="ml-1 font-normal text-gray-600">({v.expansao})</span>}
              </h3>
              <p className="text-xs text-gray-500">{ROTULO_CATEGORIA[v.categoria]}</p>
              <p className="text-sm text-gray-700 leading-relaxed">{v.definicao}</p>
              {(v.noSite || v.link) && (
                <p className="text-sm text-gray-700 leading-relaxed">
                  <strong className="font-medium text-gray-800">No site:</strong>{v.noSite ? ` ${v.noSite}` : ''}
                  {v.link && <> {' '}<Link to={v.link.to} className="text-primario-700 underline">{v.link.rotulo}</Link>.</>}
                </p>
              )}
              {v.veja.length > 0 && (
                <p className="text-sm text-gray-600">
                  Veja também:{' '}
                  {v.veja.map((id, i) => (
                    <span key={id}>{i > 0 && ', '}<a href={`#${id}`} onClick={irPara(id)} className="text-primario-700 underline">{TERMO_POR_ID[id] ?? id}</a></span>
                  ))}
                  .
                </p>
              )}
            </article>
          ))}
        </section>
      ))}
    </div>
  )
}
