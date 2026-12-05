// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { COR_SEM_DADO } from '../components/maps/coresCoropletico'
import { INFLUENCIA_NACIONAL, INFLUENCIA_PTT, INFLUENCIA_PTT_VAZIO } from '../features/ptt/influencia.fixture'
import {
  concentracao, EXPLICACAO_MOTIVO_FORA, expressaoFora, expressaoParcela, expressaoPrincipalInfluencia, faixaRazao, foraDoIxbr, formatarRazao, frasesInfluenciaNacional, frasesInfluenciaPtt,
  lerMunicipios, MATIZES_INFLUENCIA, MOTIVOS_FORA, ROTULO_MOTIVO_FORA, ROTULO_MOTIVO_FORA_CURTO, matizesInfluencia, nivelConcentracao, parcelaFora, parcelasDoPtt, pctFracao, principaisPorPtt, rotuloMunicipio, rotulosClasses,
  semCarga, TONS_FORA, TONS_PARCELA,
} from './influencia'

const muns = lerMunicipios(INFLUENCIA_NACIONAL)

describe('leitura da forma compacta', () => {
  it('lê os campos pela ordem de campos_municipio e nomeia os motivos de fora', () => {
    const m = muns.get('9900001')!
    expect(m).toEqual({ acessos: 5000, atribuidos: 3500, nEfetivo: 1.4, fora: { sem_asn: 200, sem_espaco_anunciado: 50, prefixo_fora_dos_ptts: 1100, conteudo_sem_ptt_viavel: 150 }, ptts: [['za', 0.6], ['zb', 0.1]] })
    expect(muns.get('9900004')!.nEfetivo).toBeNull()
  })

  it('respeita outra ordem declarada de colunas', () => {
    const d = { campos_municipio: ['ptts', 'acessos', 'atribuidos', 'fora', 'n_efetivo'], campos_fora: ['conteudo_sem_ptt_viavel', 'sem_asn'], municipios: { '1': [[['za', 0.5]], 100, 50, [30, 20], 1] } } as never
    const m = lerMunicipios(d).get('1')!
    expect(m.acessos).toBe(100)
    expect(m.fora.conteudo_sem_ptt_viavel).toBe(30)
    expect(m.fora.sem_asn).toBe(20)
    expect(m.ptts).toEqual([['za', 0.5]])
  })

  it('fora, concentração e parcela fora do município', () => {
    expect(foraDoIxbr(INFLUENCIA_NACIONAL.totais)).toBe(4000)
    const m = muns.get('9900001')!
    expect(parcelaFora(m)).toBeCloseTo(0.3)
    expect(concentracao(m)).toBeCloseTo(0.6 * 5000 / 3500)
    expect(concentracao(muns.get('9900004')!)).toBeNull()
    expect(nivelConcentracao(0.86)).toBe(1)
    expect(nivelConcentracao(0.6)).toBe(2)
    expect(nivelConcentracao(0.3)).toBe(3)
  })
})

describe('cores', () => {
  it('matizes sem verde nem vermelho, um por PTT', () => {
    for (const h of MATIZES_INFLUENCIA) expect(h < 20 || h > 345 || (h > 80 && h < 165)).toBe(false)
    const m = matizesInfluencia(INFLUENCIA_NACIONAL.ptts)
    expect(Object.keys(m).sort()).toEqual(['za', 'zb', 'zc', 'zd'])
    expect(new Set(Object.values(m)).size).toBe(4)
  })

  it('PTT principal: município sem atribuição fica cinza (fora da expressão)', () => {
    const e = JSON.stringify(expressaoPrincipalInfluencia(muns, matizesInfluencia(INFLUENCIA_NACIONAL.ptts)))
    expect(e).toContain('9900001')
    expect(e).not.toContain('9900004')
    expect(e).toContain(COR_SEM_DADO)
  })

  it('parcela de um PTT em escala absoluta de um só tom; fora em outra escala de um só tom', () => {
    const p = parcelasDoPtt(muns, 'za')
    expect(p).toEqual({ '9900001': 0.6, '9900002': 0.2667 })
    const e = expressaoParcela(p) as unknown[]
    expect(e).toContain(TONS_PARCELA[4])                                          // 60% ou mais
    expect(e).toContain(TONS_PARCELA[2])                                          // 15% a 30%
    const f = JSON.stringify(expressaoFora(muns))
    expect(f).toContain(TONS_FORA[4])                                             // 9900004: tudo fora
    expect(rotulosClasses([0.05, 0.15, 0.3, 0.6])).toEqual(['menos de 5%', '5% a 15%', '15% a 30%', '30% a 60%', '60% ou mais'])
  })
})

describe('formatação e frases', () => {
  it('percentual, razão e faixa da razão', () => {
    expect(pctFracao(0.1756)).toBe('17,6%')
    expect(pctFracao(0.0004)).toBe('menos de 0,1%')
    expect(pctFracao(null)).toBe('—')
    expect(formatarRazao(1.634)).toBe('1,6')
    expect(formatarRazao(0.1)).toBe('0,1')
    expect(formatarRazao(76.2)).toBe('76')
    expect(formatarRazao(null)).toBe('—')
    const f = faixaRazao(INFLUENCIA_NACIONAL.ptts)                                 // só 3 PTTs com razão: pouco para uma faixa
    expect(f).toBeNull()
    const mais = { ...INFLUENCIA_NACIONAL.ptts, ze: { ...INFLUENCIA_NACIONAL.ptts.za, trafego: { medio_bps: 1, explicado_bps: 1, medido_sobre_explicado: 3 } } }
    expect(faixaRazao(mais)).toMatchObject({ n: 4, mediana: (1 + 1.634) / 2 })
  })

  it('tooltip do município com PTTs e motivos', () => {
    const t = rotuloMunicipio('Arandurápolis', 'SP', muns.get('9900001'), INFLUENCIA_NACIONAL.ptts)
    expect(t).toBe('Arandurápolis/SP: 5.000 acessos, 70% atribuídos a PTTs; PTTs: Arandurápolis 60%, Tupãnópolis 10%; fora do IX.br: endereços fora dos PTTs 22%, sem rede identificada 4%, conteúdo ausente dos PTTs dela 3%, rede sem anúncio 1%')
    expect(rotuloMunicipio('X', 'AC', undefined, {})).toBe('X/AC: sem acessos de banda larga fixa no SICI')
  })

  it('frases nacionais em linguagem simples, sem travessão', () => {
    const f = frasesInfluenciaNacional(INFLUENCIA_NACIONAL, muns)
    const t = f.map((x) => x.texto).join(' ')
    expect(t).toContain('Dos 10.000 acessos de banda larga fixa declarados ao SICI (mês 2026-09), o modelo atribui 6.000 (60%) a algum PTT do IX.br.')
    expect(t).toContain('Ficam fora do IX.br 40% dos acessos. O motivo mais comum é a operadora não anunciar parte dos endereços em nenhum PTT (30% de todos os acessos).')
    expect(t).toContain('O PTT com mais acessos atribuídos é o de Arandurápolis/SP, com 4.000 (66,7% dos atribuídos). Ele é o PTT principal de 1 dos 3 municípios')
    expect(t).toContain('3 dos 4 PTTs recebem algum acesso no modelo.')
    expect(t).not.toMatch(/[—–]|\(s\)/)
    expect(principaisPorPtt(muns)).toEqual({ za: 1, zb: 1, zc: 1 })
  })

  it('frases do PTT e PTT sem carga', () => {
    const t = frasesInfluenciaPtt(INFLUENCIA_PTT).map((x) => x.texto).join(' ')
    expect(t).toContain('O modelo atribui ao PTT Arandurápolis 4.000 acessos de banda larga fixa (66,7% dos atribuídos no país), de 9 operadoras em 3 municípios.')
    expect(t).toContain('Metade desses acessos está a até 120 km do PTT, e 80% a até 480 km; 2 municípios somam 80% deles.')
    expect(t).toContain('63,5% vêm de prefixos que a operadora anuncia por sessão própria no PTT, e 36,5% de prefixos levados por terceiros.')
    expect(t).toContain('o medido equivale a 1,6 vez o explicado')
    expect(semCarga(INFLUENCIA_PTT_VAZIO.ptt)).toBe(true)
    expect(frasesInfluenciaPtt(INFLUENCIA_PTT_VAZIO)).toEqual([{ id: 'vazio', texto: 'O modelo não atribui nenhum acesso de banda larga fixa ao PTT Curumim.' }])
  })
})

describe('rótulos dos motivos de fora do IX.br', () => {
  it('os dicionários cobrem as quatro chaves, com texto não vazio', () => {
    const chaves = ['sem_asn', 'sem_espaco_anunciado', 'prefixo_fora_dos_ptts', 'conteudo_sem_ptt_viavel']
    expect([...MOTIVOS_FORA].sort()).toEqual([...chaves].sort())
    for (const dic of [ROTULO_MOTIVO_FORA, ROTULO_MOTIVO_FORA_CURTO, EXPLICACAO_MOTIVO_FORA]) {
      expect(Object.keys(dic).sort()).toEqual([...chaves].sort())
      for (const k of chaves) expect((dic as Record<string, string>)[k].length).toBeGreaterThan(0)
    }
  })
})
