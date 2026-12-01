// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
/** Síntese da operadora: regras fixas, selo por frase, nada sem dado, nada de veredito. */
import { describe, expect, it } from 'vitest'
import { kpisOperadora, REGRAS_VERSAO, sinteseOperadora } from './sintese'
import { derivarOperadora, type OperadoraCtx } from './contexto'
import { servicosDaOperadora } from './servicos'

const SCM = { servicos: [{ sigla: 'SCM', tipo: 'outorga', desde: '05/01/2021', registros: 1 }] }
const base = { cnpjFinal: '90000001000129', hasScm: true, hasSici: true, hasStfc: false, hasSeac: false, b2cPct: 71.5, ...SCM } as OperadoraCtx

describe('síntese da operadora', () => {
  it('monta as frases só com o que o snapshot tem, cada uma com selo', () => {
    const ctx = { ...base,
      data: { municipios: 12, asns: [64500, 64501] } as any,
      indicadores: { mes_referencia: '2026-08', metodologia: 'm', acessos: 12345, share_br: 0.42, posicao_br: 31, var_aa: { abs: 500, pct: 4.2 } } as any }
    const f = sinteseOperadora('Provedor 01', ctx)
    expect(f.map((x) => x.id)).toEqual(['outorgas', 'acessos', 'variacao', 'municipios', 'asns'])
    expect(f.find((x) => x.id === 'acessos')!.texto).toMatch(/Em 08\/2026, .* declarou ao SICI 12\.345 acessos .*, 0,42% dos acessos declarados no país\. Isso a coloca em 31º lugar por acessos\./)
    expect(f.every((x) => x.selo === 'fato')).toBe(true)
    expect(REGRAS_VERSAO).toBe('sintese-operadora-5')
  })

  it('sem indicadores nem municípios, não inventa frase', () => {
    const f = sinteseOperadora('X', { ...base, hasScm: false, hasSici: false, servicos: [] } as OperadoraCtx)
    expect(f.map((x) => x.id)).toEqual(['sem-outorga', 'asns'])
    expect(f[0].texto).toBe('Este snapshot não registra outorga da Anatel para a empresa.')
    expect(f[1].texto).toMatch(/nenhum ASN está registrado/)
  })

  it('empresa com outorga SCM sem declaração diz só o fato e o mês', () => {
    const f = sinteseOperadora('X', { ...base, indicadores: { mes_referencia: '2026-08', metodologia: 'm', sem_declaracao: { razao_social: 'X', uf: 'SP', n_outorgas: 1, desde: null, asns: [], usuarios_apnic: null, classe: 'sem_usuarios' } } as any } as OperadoraCtx)
    expect(f.find((x) => x.id === 'sem-declaracao')!.texto).toBe('A empresa tem outorga SCM, mas não declarou acessos ao SICI em 08/2026.')
  })

  it('vínculo ASN ↔ CNPJ (D5): mesmo CNPJ é fato; raiz, marca, rede de terceiro e AS estrangeiro são frases à parte com selo inferido', () => {
    const vinc = [
      { asn: 26615, vinculo: 'raiz', selo: 'inferido', cnpj_registro: '02421421011741' },
      { asn: 14571, vinculo: 'marca', selo: 'inferido', cnpj_registro: '76535764000143', marca: 'OI', base: 'b', data: '2026-11-07' },
      { asn: 7738, vinculo: 'rede_terceiro', selo: 'inferido', cnpj_registro: '02041460000193', marca: 'NIO', base: 'b', data: '2026-11-29' },
      { asn: 8167, vinculo: 'rede_terceiro', selo: 'inferido', cnpj_registro: '02041460000193', marca: 'NIO', base: 'b', data: '2026-11-29' },
      { asn: 14593, vinculo: 'estrangeiro', selo: 'inferido', cnpj_registro: null, marca: 'STARLINK', base: 'b', data: '2026-11-24' },
    ]
    const f = sinteseOperadora('X', { ...base, data: { asns: [], asns_vinculados: vinc } as any } as OperadoraCtx)
    const por = Object.fromEntries(f.map((x) => [x.id, x]))
    expect(por.asns).toMatchObject({ id: 'asns', selo: 'fato', texto: 'No Registro.br, nenhum ASN está registrado com este CNPJ.' })
    expect(por['asns-raiz']).toMatchObject({ id: 'asns-raiz', selo: 'inferido', texto: 'O AS26615 está registrado em outro CNPJ da mesma raiz (matriz ou filial da mesma empresa).' })
    expect(por['asns-marca'].selo).toBe('inferido')
    expect(por['asns-marca'].texto).toBe('Pela marca OI (tabela curada do projeto), a empresa se associa a AS14571, que é de outra empresa.')
    expect(por['asns-rede_terceiro']).toMatchObject({ selo: 'inferido', texto: 'Pela tabela curada do projeto, a empresa não tem AS próprio e é atendida pela rede de outra empresa: AS7738 e AS8167.' })
    expect(por['asns-estrangeiro'].texto).toBe('Pela marca STARLINK (tabela curada do projeto), a empresa é atendida por um AS estrangeiro: AS14593.')
  })

  it('vínculo grupo: uma frase por grau, dizendo de onde vem a ligação; o provável não se apresenta como certeza', () => {
    const vinc = [
      { asn: 64507, vinculo: 'grupo', selo: 'inferido', cnpj_registro: '90000012000109', grau: 'forte', tipo_ligacao: ['societaria'], evidencias: [] },
      { asn: 64508, vinculo: 'grupo', selo: 'inferido', cnpj_registro: '90000013000153', grau: 'provavel', tipo_ligacao: ['contato', 'dominio'], evidencias: [{ tipo: 'email_comum', fonte: 'anatel_scm' }] },
      { asn: 64509, vinculo: 'grupo', selo: 'inferido', cnpj_registro: '90000014000106', grau: 'provavel', tipo_ligacao: ['contato'], evidencias: [] },
    ]
    const f = sinteseOperadora('X', { ...base, data: { asns: [], asns_vinculados: vinc } as any } as OperadoraCtx)
    const por = Object.fromEntries(f.map((x) => [x.id, x]))
    expect(por['asns-grupo-forte']).toMatchObject({ selo: 'inferido', texto: 'O AS64507 está registrado por outra empresa do mesmo grupo econômico, ligada por participação societária. O vínculo é inferido, de grau forte.' })
    expect(por['asns-grupo-provavel']).toMatchObject({ selo: 'inferido', texto: 'Os AS64508 e AS64509 estão registrados por outras empresas do mesmo grupo econômico, ligadas por contato em comum e mesmo domínio. O vínculo é inferido, de grau provável (evidência menor).' })
    expect(Object.values(por).every((x) => !/[—–]/.test(x.texto))).toBe(true)
  })

  it('indicadores sem valor não viram KPI vazio na ficha', () => {
    expect(kpisOperadora({ ...base } as OperadoraCtx).filter((k) => k.valor != null).map((k) => k.id)).toEqual(['asns'])
  })
})

/** Respostas do perfil como a API devolve (`/operadoras/{cnpj}`), reduzidas ao que a regra lê. */
const smpProprio = { cnpj: '1', razao_social: 'Movel SA', data_outorga: '10/03/2008', situacao: '' }
const smpCredenciada = { cnpj: '2', razao_social: 'MVNO SA', data_outorga: '', situacao: 'Credenciada de Rede Virtual (sem outorga SMP própria)',
  rede_virtual: { papel: 'credenciada' as const, prestadora_origem_cnpj: '07870094000184', prestadora_origem_nome: 'SURF TELECOM SA' } }
const scmRec = { cnpj: '2', razao_social: 'X', data_outorga: '05/01/2021' }
const frases = (f: Parameters<typeof derivarOperadora>[0], extra: Partial<OperadoraCtx> = {}) =>
  sinteseOperadora('Empresa', { cnpjFinal: '1', ...f, ...derivarOperadora(f), ...extra } as OperadoraCtx)

describe('servicosDaOperadora e sintese-operadora-2 (OPERADORA-E8, OPERADORA-E9, REL-E1, REL-E2, REL-E3)', () => {
  it('CNPJ só com ASN (documento móvel sem outorga): sem SMP na frase, no selo e no bloco (caso Vogel)', () => {
    const f = { data: { outorgas_scm: [scmRec] as any, acessos: 100, pf: 90 }, dataMovel: { asns: [64500, 64501, 64502], outorgas_smp: [] } }
    const d = derivarOperadora(f)
    expect(d.hasSmp).toBe(false)
    expect(d.servicos.map((s) => s.sigla)).toEqual(['SCM'])
    const out = frases(f).find((x) => x.id === 'outorgas')!.texto
    expect(out).toBe('Empresa tem outorga da Anatel para SCM.')
    expect(out).not.toMatch(/SMP/)
  })

  it('credenciada de rede virtual não tem outorga SMP: rótulo próprio com a prestadora de origem (casos Oi e Ampernet)', () => {
    const f = { data: { outorgas_scm: [scmRec] as any, acessos: 131209, pf: 121697 }, dataMovel: { asns: [], outorgas_smp: [smpCredenciada] as any }, dataStfc: { outorgas: [{ cnpj: '2' }] as any } }
    const d = derivarOperadora(f)
    expect(d.hasSmp).toBe(false)
    expect(d.servicos.find((s) => s.sigla === 'SMP')).toMatchObject({ tipo: 'credenciada', registros: 0, origem: { nome: 'SURF TELECOM SA' } })
    const fs = frases(f)
    expect(fs.find((x) => x.id === 'outorgas')!.texto).toBe('Empresa tem outorga da Anatel para SCM e STFC.')
    expect(fs.find((x) => x.id === 'rede-virtual')!.texto).toBe('No SMP, a empresa é credenciada de rede virtual de SURF TELECOM SA, sem outorga SMP própria.')
  })

  it('outorga SMP própria continua SMP, mesmo quando a empresa também é credenciada de outra (caso Algar)', () => {
    const s = servicosDaOperadora({ dataMovel: { outorgas_smp: [{ ...smpProprio, rede_virtual: smpCredenciada.rede_virtual }, { ...smpProprio, data_outorga: '01/02/1999' }] as any } })
    expect(s).toEqual([{ sigla: 'SMP', tipo: 'outorga', desde: '01/02/1999', registros: 2, origem: { cnpj: '07870094000184', nome: 'SURF TELECOM SA' } }])
  })

  it('objeto SCM presente sem registro de outorga não afirma outorga (caso Unilink)', () => {
    const f = { data: { outorgas_scm: [], acessos: 50, pf: 50 }, dataMovel: { asns: [64500], outorgas_smp: [] } }
    expect(derivarOperadora(f).hasScm).toBe(false)
    const fs = frases(f)
    expect(fs.find((x) => x.id === 'outorgas')).toBeUndefined()
    expect(fs.find((x) => x.id === 'sem-outorga')!.texto).toBe('Este snapshot não registra outorga da Anatel para a empresa.')
  })

  it('bordas: só SMP e só STFC', () => {
    expect(frases({ dataMovel: { outorgas_smp: [smpProprio] as any } }).find((x) => x.id === 'outorgas')!.texto).toBe('Empresa tem outorga da Anatel para SMP.')
    expect(frases({ dataStfc: { outorgas: [{ cnpj: '1' }] as any } }).find((x) => x.id === 'outorgas')!.texto).toBe('Empresa tem outorga da Anatel para STFC.')
  })

  it('B2C do relatório sai dos acessos declarados, não fixo em 0 (caso Ampernet: 121.697 de 131.209 = 92,75%, arredondado a uma casa)', () => {
    const f = { data: { outorgas_scm: [scmRec] as any, acessos: 131209, pf: 121697, municipios: 3 } }
    expect(derivarOperadora(f).b2cPct).toBeCloseTo(92.75, 2)
    expect(frases(f, { data: f.data as any }).find((x) => x.id === 'municipios')!.texto).toMatch(/92,8% dos acessos são de pessoa física/)
    expect(derivarOperadora({ data: { outorgas_scm: [], acessos: null } }).b2cPct).toBe(0)
  })
})
