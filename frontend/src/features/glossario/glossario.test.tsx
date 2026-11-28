// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen, within } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { CATEGORIAS_GLOSSARIO, VERBETES } from './verbetes'
import { filtrar, normalizar, ordenados } from './busca'
import { Termo } from './Termo'
import { Glossario } from '../../pages/Glossario'
import { GRUPOS_MENU } from '../../components/layout/menu'

const textos = (v: (typeof VERBETES)[number]) => [v.termo, v.expansao, v.definicao, v.noSite, v.link?.rotulo].filter(Boolean) as string[]

// Os mesmos padrões de `test/semFormulasDeIA.test.ts`, aplicados ao texto dos verbetes.
const VICIOS: Array<[string, RegExp]> = [
  ['contraste "não é X, é Y"', /(?<![\wÀ-ÿ])não (é|são|foi|foram) [^.;:`]{1,60}, (mas )?(é|são|foi|foram)(?![\wÀ-ÿ])/i],
  ['contraste "é X, não Y"', /(?<![\wÀ-ÿ])(é|são) [^.;:`]{1,60}, não (é|são|um|uma|o|a|os|as)(?![\wÀ-ÿ])/i],
  ['fórmula de transição ou de efeito', /\b(vale|cabe) (notar|destacar|ressaltar|lembrar|mencionar)|\bem suma\b|\bem resumo,|\bnão por acaso\b|\bna prática,|\bde fato,|\bsem dúvida\b|\bimportante (notar|destacar|ressaltar)|\bé bom lembrar\b/i],
  ['plural entre parênteses', /\w\(s\)/],
  ['ênfase e adjetivo de efeito', /\b(simplesmente|literalmente|verdadeiramente|realmente|extremamente|incrivelmente|robust[oa]s?|crucial|crucialmente|poderos[oa]s?|impressionante)\b/i],
]

describe('verbetes do glossário', () => {
  it('ids únicos, no formato de âncora (sem acento, minúsculas e hífens)', () => {
    const ids = VERBETES.map((v) => v.id)
    expect(new Set(ids).size).toBe(ids.length)
    for (const id of ids) expect(id, id).toMatch(/^[a-z0-9]+(-[a-z0-9]+)*$/)
  })

  it('termos sem duplicata', () => {
    const termos = VERBETES.map((v) => normalizar(v.termo))
    expect(termos.filter((t, i) => termos.indexOf(t) !== i)).toEqual([])
  })

  it('todo "Veja também" aponta para um verbete que existe, e nunca para o próprio', () => {
    const ids = new Set(VERBETES.map((v) => v.id))
    const quebrados = VERBETES.flatMap((v) => v.veja.filter((r) => !ids.has(r) || r === v.id).map((r) => `${v.id} → ${r}`))
    expect(quebrados).toEqual([])
  })

  it('toda categoria tem verbetes e todo verbete tem categoria conhecida', () => {
    const cats = new Set(CATEGORIAS_GLOSSARIO.map((c) => c.id))
    for (const v of VERBETES) expect(cats.has(v.categoria), v.id).toBe(true)
    for (const c of cats) expect(VERBETES.some((v) => v.categoria === c), c).toBe(true)
  })

  it('nenhum verbete usa travessão', () => {
    expect(VERBETES.filter((v) => textos(v).some((t) => /[—–]/.test(t))).map((v) => v.id)).toEqual([])
  })

  it('nenhum verbete usa as fórmulas de linguagem vetadas', () => {
    const falhas = VERBETES.flatMap((v) => textos(v).flatMap((t) => VICIOS.filter(([, re]) => re.test(t)).map(([n]) => `${v.id}: ${n}`)))
    expect(falhas).toEqual([])
  })

  it('links internos do "No site" apontam para caminhos do site', () => {
    for (const v of VERBETES) if (v.link) expect(v.link.to, v.id).toMatch(/^\/[a-z0-9-/]*([?#].*)?$/)
  })

  it('IPv6 vem antes de IPv4 na ordem do glossário e nos exemplos', () => {
    const ip = VERBETES.find((v) => v.id === 'ip')!
    expect(ip.definicao.indexOf('IPv6')).toBeLessThan(ip.definicao.indexOf('IPv4'))
  })
})

describe('busca e filtro', () => {
  it('casa sem acento e sem diferenciar maiúsculas, pelo termo, pela sigla expandida e pela definição', () => {
    expect(filtrar(VERBETES, 'prontidao').map((v) => v.id)).toContain('prontidao')
    expect(filtrar(VERBETES, 'route origin validation').map((v) => v.id)).toContain('rov')
    expect(filtrar(VERBETES, 'BANDA LARGA').length).toBeGreaterThan(0)
    expect(filtrar(VERBETES, 'xyzzy')).toEqual([])
  })

  it('a categoria restringe o resultado', () => {
    const seg = filtrar(VERBETES, '', 'seguranca')
    expect(seg.length).toBeGreaterThan(0)
    expect(seg.every((v) => v.categoria === 'seguranca')).toBe(true)
    expect(filtrar(VERBETES, 'outorga', 'seguranca')).toEqual([])
  })

  it('ordena pelo português', () => {
    const t = ordenados().map((v) => v.termo)
    expect(t).toEqual([...t].sort((a, b) => a.localeCompare(b, 'pt-BR', { sensitivity: 'base' })))
  })
})

describe('página /glossario', () => {
  const pagina = (url = '/glossario') => render(<MemoryRouter initialEntries={[url]}><Glossario /></MemoryRouter>)

  it('mostra todos os verbetes, com âncora estável, e o índice de letras', () => {
    pagina()
    expect(screen.getByRole('heading', { level: 1, name: 'Glossário' })).toBeInTheDocument()
    expect(screen.getAllByTestId('verbete')).toHaveLength(VERBETES.length)
    expect(document.getElementById('rov')).not.toBeNull()
    const indice = screen.getByRole('navigation', { name: 'Índice alfabético' })
    expect(within(indice).getByRole('link', { name: 'R' })).toHaveAttribute('href', '#letra-R')
  })

  it('a busca filtra e anuncia a contagem', () => {
    pagina()
    fireEvent.change(screen.getByLabelText('Buscar termo'), { target: { value: 'ASPA' } })
    expect(screen.getByTestId('glossario-contagem').textContent).toMatch(/de \d+/)
    expect(document.getElementById('aspa')).not.toBeNull()
    expect(document.getElementById('hhi')).toBeNull()
  })

  it('o botão de categoria filtra e marca o estado', () => {
    pagina()
    const botao = screen.getByRole('button', { name: 'Mercado e regulação' })
    fireEvent.click(botao)
    expect(botao).toHaveAttribute('aria-pressed', 'true')
    expect(document.getElementById('hhi')).not.toBeNull()
    expect(document.getElementById('rov')).toBeNull()
  })

  it('"Veja também" para um verbete escondido pelo filtro limpa o filtro', () => {
    pagina()
    fireEvent.click(screen.getByRole('button', { name: 'Mercado e regulação' }))
    expect(document.getElementById('cone-de-clientes')).toBeNull()
    fireEvent.click(within(document.getElementById('hhi')!).getByRole('link', { name: 'Cone de clientes (customer cone)' }))
    expect(document.getElementById('cone-de-clientes')).not.toBeNull()
    expect(screen.getByRole('button', { name: 'Todas' })).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getAllByTestId('verbete')).toHaveLength(VERBETES.length)
  })

  it('está no grupo Dados do menu, logo depois do Mapa do site', () => {
    const dados = GRUPOS_MENU.find((g) => g.id === 'dados')!.itens.map((i) => i.to)
    expect(dados[dados.indexOf('/mapa-do-site') + 1]).toBe('/glossario')
  })
})

describe('<Termo>', () => {
  it('liga para a âncora do verbete, com a definição no title', () => {
    render(<MemoryRouter><Termo id="rov">ROV</Termo></MemoryRouter>)
    const a = screen.getByRole('link', { name: 'ROV' })
    expect(a).toHaveAttribute('href', '/glossario#rov')
    expect(a.getAttribute('title')).toMatch(/ROAs/)
  })

  it('id desconhecido rende só o texto', () => {
    render(<MemoryRouter><Termo id="nao-existe">texto</Termo></MemoryRouter>)
    expect(screen.queryByRole('link')).toBeNull()
    expect(screen.getByText('texto')).toBeInTheDocument()
  })
})
