// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { describe, expect, it } from 'vitest'
import { listaDeTipos, resumoDoGrau, ROTULO_GRAU, ROTULO_TIPO_LIGACAO } from './graus'

const grupo = (extra: object) => ({ assinantes: 1500, usuarios_apnic: 900, asns: [1, 2, 3], municipios: [{}, {}, {}, {}], ...extra }) as Parameters<typeof resumoDoGrau>[0]

describe('rótulos e lista de tipos', () => {
  it('os rótulos dos tipos são os da API (core/vinculos.py) e o grau provável leva acento', () => {
    expect(ROTULO_TIPO_LIGACAO.societaria).toBe('participação societária')
    expect(ROTULO_TIPO_LIGACAO.contato).toBe('contato em comum')
    expect(ROTULO_GRAU.provavel).toBe('provável')
  })
  it('junta os tipos com vírgula e "e", sem travessão', () => {
    expect(listaDeTipos(['societaria'])).toBe('participação societária')
    expect(listaDeTipos(['societaria', 'contato'])).toBe('participação societária e contato em comum')
    expect(listaDeTipos(['societaria', 'gestao', 'contato'])).toBe('participação societária, mesma administração e contato em comum')
    expect(listaDeTipos([])).toBe('tipo não informado')
    expect(listaDeTipos(['novo_tipo'])).toBe('novo_tipo')
  })
})

describe('resumoDoGrau', () => {
  it('API anterior ao plano de vínculos (sem graus): nada a dizer', () => {
    expect(resumoDoGrau(grupo({}))).toBeNull()
  })
  it('empresa sozinha: nada a dizer', () => {
    expect(resumoDoGrau(grupo({ graus: { forte: 1, provavel: 0 }, somas_fortes: { assinantes: 1500, usuarios_apnic: 900, asns: 3, municipios: 4, empresas: 1 } }))).toBeNull()
  })
  it('todas fortes: diz só isso', () => {
    expect(resumoDoGrau(grupo({ graus: { forte: 3, provavel: 0 }, somas_fortes: { assinantes: 1500, usuarios_apnic: 900, asns: 3, municipios: 4, empresas: 3 } }))).toBe('Todas as 3 empresas do grupo entram por vínculo forte.')
  })
  it('com prováveis: quantas são e quanto das somas depende delas, com o recorte só com as fortes', () => {
    const t = resumoDoGrau(grupo({ graus: { forte: 2, provavel: 1 }, somas_fortes: { assinantes: 1000, usuarios_apnic: 600, asns: 2, municipios: 3, empresas: 2 } }))
    expect(t).toBe('1 de 3 empresas entra no grupo por vínculo provável. Dependem delas 500 de 1.500 acessos fixos, 300 de 900 usuários estimados, 1 de 3 ASNs, 1 de 4 municípios; sem elas, o grupo teria 1.000 acessos fixos, 600 usuários estimados, 2 ASNs e 3 municípios.')
  })
  it('plural pelo número e nenhum travessão ou "(s)"', () => {
    const t = resumoDoGrau(grupo({ asns: [1], municipios: [{}], graus: { forte: 1, provavel: 2 }, somas_fortes: { assinantes: 0, usuarios_apnic: 0, asns: 0, municipios: 0, empresas: 1 } }))!
    expect(t).toContain('2 de 3 empresas entram')
    expect(t).toContain('1 de 1 ASN,')
    expect(t).toContain('1 de 1 município;')
    expect(t).toContain('0 ASNs e 0 municípios')
    expect(t).not.toMatch(/[—–]|\(s\)/)
  })
})
