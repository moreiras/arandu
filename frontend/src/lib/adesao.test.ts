// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { ADESAO_NACIONAL, ADESAO_PTT, ADESAO_PTT_VAZIO, ADESAO_PTT_ZC, FAIXAS_ZA } from '../features/ptt/adesao.fixture'
import {
  COR_SITUACAO, EXPLICACAO_SITUACAO, frasesAdesaoNacional, frasesAdesaoPtt, limitesAdesao, linhasAdesaoPtts, linhasFaixas, pontosCurva, pttsPorNome, rotuloFaixa, ROTULO_SITUACAO,
  SEM_SESSAO, SITUACOES, situacoesVisiveis, somaFaixas, taxaComSessao,
} from './adesao'
import { PALAVRAS_PROIBIDAS } from './sintese'

describe('rótulos das faixas', () => {
  it('primeira faixa, faixa do meio e última faixa sem limite', () => {
    expect(rotuloFaixa({ de_km: 0, ate_km: 25 })).toBe('até 25 km')
    expect(rotuloFaixa({ de_km: 25, ate_km: 50 })).toBe('de 25 a 50 km')
    expect(rotuloFaixa({ de_km: 1600, ate_km: null })).toBe('mais de 1.600 km')
  })
})

describe('taxa de grupos com sessão', () => {
  it('é com_sessao sobre grupos, e os grupos sem ASN não entram no denominador', () => {
    const [f] = FAIXAS_ZA
    expect(f.sem_asn).toBe(20)
    expect(f.grupos).toBe(44)
    expect(taxaComSessao(f)).toBeCloseTo(30 / 44)
  })
  it('faixa sem grupos não tem taxa (nunca zero nem NaN)', () => {
    expect(taxaComSessao({ grupos: 0, com_sessao: 0 })).toBeNull()
  })
  it('a taxa não muda com o recorte do gráfico: vem sempre da contagem completa', () => {
    expect(linhasFaixas(FAIXAS_ZA).map((l) => l.taxa)).toEqual(FAIXAS_ZA.map(taxaComSessao))
  })
})

describe('situações mostradas no gráfico', () => {
  it('padrão: as cinco', () => {
    expect(situacoesVisiveis({ somenteSemSessao: false, incluirSemAsn: true })).toEqual(SITUACOES)
  })
  it('só as sem sessão: as três do meio; com sem_asn, mais a última', () => {
    expect(situacoesVisiveis({ somenteSemSessao: true, incluirSemAsn: false })).toEqual(SEM_SESSAO)
    expect(situacoesVisiveis({ somenteSemSessao: true, incluirSemAsn: true })).toEqual([...SEM_SESSAO, 'sem_asn'])
  })
  it('sem os sem ASN e com as que têm sessão: quatro', () => {
    expect(situacoesVisiveis({ somenteSemSessao: false, incluirSemAsn: false })).toEqual(['com_sessao', ...SEM_SESSAO])
  })
  it('toda situação tem rótulo, explicação com exemplo e cor própria', () => {
    for (const s of SITUACOES) { expect(ROTULO_SITUACAO[s]).toBeTruthy(); expect(EXPLICACAO_SITUACAO[s]).toMatch(/Exemplo:/) }
    expect(new Set(Object.values(COR_SITUACAO)).size).toBe(5)
  })
})

describe('soma das faixas', () => {
  it('soma cada situação', () => {
    expect(somaFaixas(FAIXAS_ZA)).toEqual({ com_sessao: 50, por_terceiros: 60, sessao_em_outro_ptt: 8, em_nenhum_ptt: 7, sem_asn: 76 })
    expect(somaFaixas(null).com_sessao).toBe(0)
  })
})

describe('curva acumulada', () => {
  it('converte as frações em percentual com uma casa e usa o menor vetor', () => {
    expect(pontosCurva({ km: [0, 10, 25], mais_proximo: [0.1543, 0.5, 1], mediana: [0.1029, 0.4] })).toEqual([{ km: 0, principal: 15.4, mediana: 10.3 }, { km: 10, principal: 50, mediana: 40 }])
    expect(pontosCurva(null)).toEqual([])
  })
})

describe('ordem alfabética dos PTTs', () => {
  it('ordena pelo nome em pt-BR, com acento e caixa tratados como letra base', () => {
    const ordem = pttsPorNome({ b: { nome: 'Brasília' }, a: { nome: 'Água Branca' }, c: { nome: 'campinas' }, d: { nome: 'Aracaju' } }).map(([c]) => c)
    expect(ordem).toEqual(['a', 'd', 'b', 'c'])
  })
})

describe('limites da API', () => {
  it('aceita lista ou texto único', () => {
    expect(limitesAdesao(['a', 'b'])).toEqual(['a', 'b'])
    expect(limitesAdesao('um só')).toEqual(['um só'])
    expect(limitesAdesao(undefined)).toEqual([])
  })
})

describe('frases do PTT', () => {
  it('trazem as contagens, as duas distâncias e a soma dos ASNs, sem juízo', () => {
    const t = frasesAdesaoPtt(ADESAO_PTT).map((f) => f.texto).join(' ')
    expect(t).toContain('No PTT Arandurápolis, 50 grupos econômicos de operadoras com acessos de banda larga fixa declarados ao SICI (mês 2026-09) têm sessão própria; só com vínculos fortes, 51.')
    expect(t).toContain('Metade desses grupos tem o município atendido mais próximo a até 20 km do PTT, e 80% a até 150 km.')
    expect(t).toContain('Pela mediana dos acessos, as distâncias são de 35 km e de 210 km.')
    expect(t).toContain('70 ASNs com sessão: 45 pertencem a grupos com acessos declarados e 25 não têm acessos de banda larga declarados.')
    expect(t).toContain('60 grupos com prefixos levados por terceiros; 8 grupos com sessão em outro PTT; 7 grupos com ASN e sem sessão em nenhum PTT; 76 grupos sem ASN identificado.')
    expect(t).not.toMatch(PALAVRAS_PROIBIDAS)
    expect(t).not.toMatch(/probabilidade|esperad|previs|vão aderir/i)
  })
  it('os ASNs fecham: com acessos mais sem acessos dá o total', () => {
    for (const d of [ADESAO_PTT, ADESAO_PTT_ZC]) { const s = d.ptt.sessoes; expect(s.asns_de_grupos_com_acessos + s.asns_sem_acessos_declarados).toBe(s.asns) }
  })
  it('P50 e P80 iguais viram uma frase só, e grupo único usa o singular', () => {
    const t = frasesAdesaoPtt(ADESAO_PTT_ZC).map((f) => f.texto).join(' ')
    expect(t).toContain('1 grupo econômico de operadoras com acessos de banda larga fixa declarados ao SICI (mês 2026-09) tem sessão própria')
    expect(t).toContain('Metade desses grupos e 80% deles têm o município atendido mais próximo a até 36 km do PTT.')
  })
  it('PTT sem grupo com sessão diz isso, sem distância inventada', () => {
    const t = frasesAdesaoPtt(ADESAO_PTT_VAZIO).map((f) => f.texto)
    expect(t[0]).toBe('Nenhum grupo econômico com acessos de banda larga fixa declarados ao SICI (mês 2026-09) tem sessão própria no PTT Curumim.')
    expect(t.join(' ')).not.toContain('Metade')
  })
})

describe('frases e linhas nacionais', () => {
  it('resumo com os totais e o PTT com mais grupos com sessão', () => {
    const t = frasesAdesaoNacional(ADESAO_NACIONAL).map((f) => f.texto).join(' ')
    expect(t).toContain('1.000 grupos econômicos com acessos de banda larga fixa, que somam 5.000.000 acessos')
    expect(t).toContain('Sem ASN identificado ficam 700 grupos econômicos, com 400.000 acessos.')
    expect(t).toContain('Dos 300 grupos com ASN, 180 têm sessão própria em pelo menos um dos 4 PTTs do IX.br; só com vínculos fortes, 181.')
    expect(t).toContain('O PTT com mais grupos com sessão própria é o de Arandurápolis/SP, com 50.')
    expect(t).not.toMatch(PALAVRAS_PROIBIDAS)
  })
  it('linhas por PTT em ordem alfabética, com distância ausente como null', () => {
    const l = linhasAdesaoPtts(ADESAO_NACIONAL.ptts)
    expect(l.map((x) => x.nome)).toEqual(['Água Branca/PR', 'Arandurápolis/SP', 'Curumim/RS', 'Tupãnópolis/RJ'])
    expect(l.find((x) => x.codigo === 'zd')).toMatchObject({ p50: null, p80: null, grupos: 0 })
    expect(l.find((x) => x.codigo === 'za')).toMatchObject({ p50: 20, p80: 150, medianaP50: 35, medianaP80: 210, fortes: 51 })
  })
})
