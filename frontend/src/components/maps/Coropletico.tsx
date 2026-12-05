// SPDX-License-Identifier: AGPL-3.0-or-later
// Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
// Este arquivo faz parte do Arandurape.
// Licença: GNU Affero General Public License v3 ou posterior.
// Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
import { useEffect, useRef } from 'react'
import * as maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import { addStandardControls, bearingInicial, MAP_DEFAULT_CENTER } from './mapTheme'
import { COR_PIX, COR_PIX_CONTORNO, COR_SEM_DADO } from './coresCoropletico'

/** Onde está a malha municipal do IBGE em tiles (`scripts/build-malha-municipal.py`); atribuição obrigatória: "Fonte: IBGE". */
export const URL_MALHA = '/malha-municipal.pmtiles'
/** Caixa do Brasil (oeste, sul, leste, norte) para enquadrar o mapa. */
const CAIXA_BRASIL: [[number, number], [number, number]] = [[-74.2, -34.0], [-28.6, 5.4]]

export interface PropsCoropletico {
  /** Expressão de cor do preenchimento (de `expressaoCor` ou `expressaoBivariada`); atualizada sem recriar o mapa. */
  cor: unknown
  /** `municipio` pinta os municípios (com os limites das UFs por cima); `uf` pinta as UFs. */
  nivel?: 'municipio' | 'uf'
  /** Texto de uma feição no tooltip (HTML escapado pelo chamador não é necessário: é inserido como texto). */
  rotulo?: (id: string, nome: string, uf: string) => string
  /** Clique numa feição: código IBGE do município ou sigla da UF. */
  aoClicar?: (id: string, nivel: 'municipio' | 'uf') => void
  altura?: number
  className?: string
  descricao: string
  /** Enquadramento inicial (oeste, sul, leste, norte); sem ele, o país inteiro. Usado nas páginas de UF. */
  caixa?: [[number, number], [number, number]]
  /** Pontos marcados por cima (anel branco com contorno escuro, como os PIX no bloco de área de influência); atualizados sem recriar o mapa. */
  pontos?: Array<{ lon: number; lat: number }>
  /** Anéis de distância em torno de um ponto (círculos geodésicos tracejados, como o P50 e o P80 da influência de um PTT); atualizados sem recriar o mapa. */
  aneis?: Array<{ lon: number; lat: number; raioKm: number }>
}

const geojsonPontos = (pontos: PropsCoropletico['pontos']) => ({
  type: 'FeatureCollection' as const,
  features: (pontos ?? []).map((p) => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'Point' as const, coordinates: [p.lon, p.lat] } })),
})

/** Círculo de raio `raioKm` em torno de (lat, lon), na esfera, como linha fechada de 72 vértices. */
export function circuloGeodesico(lat: number, lon: number, raioKm: number, vertices = 72): Array<[number, number]> {
  const r = (g: number) => (g * Math.PI) / 180, g = (x: number) => (x * 180) / Math.PI
  const d = raioKm / 6371, f1 = r(lat), l1 = r(lon)
  return Array.from({ length: vertices + 1 }, (_, i) => {
    const b = (2 * Math.PI * i) / vertices
    const f2 = Math.asin(Math.sin(f1) * Math.cos(d) + Math.cos(f1) * Math.sin(d) * Math.cos(b))
    const l2 = l1 + Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(f1), Math.cos(d) - Math.sin(f1) * Math.sin(f2))
    return [g(l2), g(f2)] as [number, number]
  })
}

const geojsonAneis = (aneis: PropsCoropletico['aneis']) => ({
  type: 'FeatureCollection' as const,
  features: (aneis ?? []).filter((a) => a.raioKm > 0).map((a) => ({ type: 'Feature' as const, properties: {}, geometry: { type: 'LineString' as const, coordinates: circuloGeodesico(a.lat, a.lon, a.raioKm) } })),
})

/**
 * Mapa coroplético sobre a malha municipal em tiles vetoriais (PMTiles lido por `Range`): sem GeoJSON, sem mapa-base, só os limites e a cor por feição.
 * O hover não usa estado do React (tooltip por DOM, regra do projeto). Orientação inicial: a lembrada pelo usuário (padrão sul para cima).
 */
export function Coropletico({ cor, nivel = 'municipio', rotulo, aoClicar, altura = 520, className = '', descricao, caixa, pontos, aneis }: PropsCoropletico) {
  const ref = useRef<HTMLDivElement>(null)
  const mapa = useRef<maplibregl.Map | null>(null)
  const corRef = useRef(cor)
  const rotuloRef = useRef(rotulo)
  const cliqueRef = useRef(aoClicar)
  const pontosRef = useRef(pontos)
  const aneisRef = useRef(aneis)
  corRef.current = cor; rotuloRef.current = rotulo; cliqueRef.current = aoClicar; pontosRef.current = pontos; aneisRef.current = aneis
  const camada = nivel === 'uf' ? 'ufs-fill' : 'mun-fill'

  useEffect(() => {
    const el = ref.current
    if (!el || mapa.current) return
    const base = new URL(URL_MALHA, window.location.origin).href
    const m = new maplibregl.Map({
      container: el, attributionControl: false, center: MAP_DEFAULT_CENTER, zoom: 2.6, bearing: bearingInicial(), maxZoom: 9, dragRotate: true,
      style: {
        version: 8,
        sources: {
          malha: { type: 'vector', url: `pmtiles://${base}`, attribution: 'Fonte: IBGE' },
          pontos: { type: 'geojson', data: geojsonPontos(pontosRef.current) },
          aneis: { type: 'geojson', data: geojsonAneis(aneisRef.current) },
        },
        layers: [
          { id: 'fundo', type: 'background', paint: { 'background-color': '#f8fafc' } },
          { id: 'mun-fill', type: 'fill', source: 'malha', 'source-layer': 'municipios', paint: { 'fill-color': COR_SEM_DADO, 'fill-opacity': nivel === 'municipio' ? 1 : 0 } },
          { id: 'ufs-fill', type: 'fill', source: 'malha', 'source-layer': 'ufs', paint: { 'fill-color': COR_SEM_DADO, 'fill-opacity': nivel === 'uf' ? 1 : 0 } },
          { id: 'mun-linha', type: 'line', source: 'malha', 'source-layer': 'municipios', minzoom: 5, paint: { 'line-color': '#ffffff', 'line-width': 0.4, 'line-opacity': 0.7 } },
          { id: 'ufs-linha', type: 'line', source: 'malha', 'source-layer': 'ufs', paint: { 'line-color': '#475569', 'line-width': ['interpolate', ['linear'], ['zoom'], 3, 0.5, 7, 1.5] } },
          { id: 'aneis-linha', type: 'line', source: 'aneis', paint: { 'line-color': '#1f2937', 'line-width': 1.5, 'line-dasharray': [3, 2] } },
          { id: 'pontos-anel', type: 'circle', source: 'pontos', paint: { 'circle-radius': 6, 'circle-color': COR_PIX, 'circle-stroke-color': COR_PIX_CONTORNO, 'circle-stroke-width': 2 } },
        ],
      } as maplibregl.StyleSpecification,
    })
    addStandardControls(m)
    const dica = document.createElement('div')
    dica.className = 'pointer-events-none absolute z-10 hidden rounded bg-gray-900/90 px-2 py-1 text-xs text-white'
    el.appendChild(dica)
    m.on('load', () => {
      m.fitBounds(caixa ?? CAIXA_BRASIL, { padding: 8, duration: 0, bearing: m.getBearing() })      // enquadra o país inteiro na orientação lembrada
      m.setPaintProperty(camada, 'fill-color', corRef.current as never)
    })
    m.on('mousemove', camada, (e) => {
      const f = e.features?.[0]
      if (!f) { dica.style.display = 'none'; return }
      const p = f.properties as Record<string, string>
      const id = nivel === 'uf' ? p.uf : p.ibge
      dica.textContent = rotuloRef.current ? rotuloRef.current(id, p.nome, p.uf) : `${p.nome}${nivel === 'municipio' ? `/${p.uf}` : ''}`
      dica.style.display = 'block'
      dica.style.left = `${e.point.x + 12}px`
      dica.style.top = `${e.point.y + 12}px`
    })
    m.on('mouseleave', camada, () => { dica.style.display = 'none' })
    m.on('click', camada, (e) => {
      const p = e.features?.[0]?.properties as Record<string, string> | undefined
      if (p && cliqueRef.current) cliqueRef.current(nivel === 'uf' ? p.uf : p.ibge, nivel === 'uf' ? 'uf' : 'municipio')
    })
    const ro = new ResizeObserver(() => m.resize())
    ro.observe(el)
    mapa.current = m
    return () => { ro.disconnect(); m.remove(); mapa.current = null }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const m = mapa.current
    if (!m) return
    const aplicar = () => m.setPaintProperty(camada, 'fill-color', cor as never)
    if (m.isStyleLoaded()) aplicar(); else m.once('load', aplicar)
  }, [cor, camada])

  useEffect(() => {
    const m = mapa.current
    if (!m) return
    const aplicar = () => (m.getSource('pontos') as maplibregl.GeoJSONSource | undefined)?.setData(geojsonPontos(pontos))
    if (m.isStyleLoaded()) aplicar(); else m.once('load', aplicar)
  }, [pontos])

  useEffect(() => {
    const m = mapa.current
    if (!m) return
    const aplicar = () => (m.getSource('aneis') as maplibregl.GeoJSONSource | undefined)?.setData(geojsonAneis(aneis))
    if (m.isStyleLoaded()) aplicar(); else m.once('load', aplicar)
  }, [aneis])

  return <div ref={ref} role="group" aria-label={descricao} style={{ height: altura }} className={`relative w-full overflow-hidden rounded-lg border border-gray-200 ${className}`} />
}
