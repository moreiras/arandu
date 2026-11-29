# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tráfego agregado semanal de um PTT do IX.br, lido do gráfico PNG do RRDtool publicado em old.ix.br.

O PNG não traz texto embutido. Os valores saem por duas leituras determinísticas, sem OCR estatístico:

* **legenda** (Maximum, Average, Current): a fonte do RRDtool não tem suavização no texto, então cada glifo, recortado entre colunas
  vazias, tem sempre o mesmo bitmap; o bitmap é a chave exata num gabarito curado (`config/ixbr_trafego_glifos.json`). Glifo fora do
  gabarito não é adivinhado: a leitura falha (`LegendaIlegivel`).
* **série**: cada coluna de pixels da área do gráfico é um ponto da série (médias de 30 min no gráfico semanal); a altura do verde,
  mais a fração do pixel suavizado da borda, dá o valor. A escala vem do Maximum (a coluna mais alta). O p95 sai das alturas
  ordenadas. Conferência independente: a média das colunas × escala tem de bater com o Average da legenda; acima de
  `LIMITE_ERRO_MEDIA_PCT` o p95 é descartado.

Há duas variantes de imagem no IX.br (RGBA com legenda em uma linha e avanço de 6 px; RGB com legenda em duas linhas e avanço
fracionário); o recorte por colunas vazias serve às duas.
"""
from __future__ import annotations

import json
import re
import struct
import zlib
from collections import Counter
from pathlib import Path
from typing import Optional

ALTURA_GLIFO = 10                 # do topo do ascendente ("b" de "bps", presente em toda linha da legenda) ao fim do descendente
ESPACO_ENTRE_PALAVRAS = 5         # mais colunas vazias que isso separam palavras
LINHAS_LEGENDA = 35               # a área do gráfico termina antes das últimas linhas (eixo x e legenda)
LIMITE_ERRO_MEDIA_PCT = 3.0       # média reconstruída × Average da legenda; acima disso o p95 não é publicado
UNIDADE = {"bps": 1, "kbps": 10**3, "Mbps": 10**6, "Gbps": 10**9, "Tbps": 10**12}
ROTULOS = ("Maximum:", "Average:", "Current:")
GABARITO = Path(__file__).resolve().parent.parent / "config" / "ixbr_trafego_glifos.json"
_URL_SEMANAL = r"/stats/[0-9a-f]+/{code}/images/pix/agregado_bps-weekly\.png"


class LegendaIlegivel(ValueError):
    """A legenda tem glifo fora do gabarito ou formato inesperado: a leitura não chuta."""


class Imagem:
    """PNG de 8 bits RGB ou RGBA, decodificado em linhas de bytes (sem dependência externa)."""

    def __init__(self, dados: bytes):
        if dados[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError("não é PNG")
        i, idat, self.w, self.h, self.bpp = 8, b"", 0, 0, 0
        while i < len(dados):
            n, = struct.unpack(">I", dados[i:i+4])
            tipo, corpo = dados[i+4:i+8], dados[i+8:i+8+n]
            if tipo == b"IHDR":
                self.w, self.h, prof, cor, _, _, entrelacado = struct.unpack(">IIBBBBB", corpo)
                if prof != 8 or cor not in (2, 6) or entrelacado:
                    raise ValueError(f"PNG não suportado: profundidade {prof}, tipo de cor {cor}, entrelaçado {entrelacado}")
                self.bpp = 4 if cor == 6 else 3
            elif tipo == b"IDAT":
                idat += corpo
            i += 12 + n
        bruto, passo, ant, p = zlib.decompress(idat), self.w * self.bpp, bytearray(self.w * self.bpp), 0
        self.linhas: list[bytearray] = []
        for _ in range(self.h):
            filtro, cur = bruto[p], bytearray(bruto[p+1:p+1+passo])
            p += 1 + passo
            b = self.bpp
            for x in range(passo):
                a = cur[x-b] if x >= b else 0
                c = ant[x-b] if x >= b else 0
                up = ant[x]
                if filtro == 1:
                    cur[x] = (cur[x] + a) & 255
                elif filtro == 2:
                    cur[x] = (cur[x] + up) & 255
                elif filtro == 3:
                    cur[x] = (cur[x] + (a + up) // 2) & 255
                elif filtro == 4:
                    pa, pb, pc = abs(up - c), abs(a - c), abs(a + up - 2 * c)
                    cur[x] = (cur[x] + (a if pa <= pb and pa <= pc else up if pb <= pc else c)) & 255
            self.linhas.append(cur)
            ant = cur

    def rgb(self, x: int, y: int) -> tuple[int, int, int]:
        r = self.linhas[y]
        return r[self.bpp*x], r[self.bpp*x+1], r[self.bpp*x+2]

    def escuro(self, x: int, y: int) -> bool:
        return max(self.rgb(x, y)) < 150                 # texto preto; o verde da série (G=255) não conta


def _verde(r: int, g: int, b: int) -> bool:
    return g > 200 and r < 60 and b < 60


def palavras(img: Imagem) -> list[list[str]]:
    """Palavras da legenda, cada uma como a lista dos bitmaps dos seus glifos (linhas de `#` e `.` unidas por `|`)."""
    tem = [any(img.escuro(x, y) for x in range(2, img.w - 5)) for y in range(img.h)]
    faixas, y = [], img.h - 45
    while y < img.h:
        if tem[y]:
            s = y
            while y < img.h and tem[y]:
                y += 1
            faixas.append((s, y - 1))
        y += 1
    faixas = [f for f in faixas if f[1] - f[0] >= 7]
    if not faixas:
        raise LegendaIlegivel("legenda não encontrada")
    duas = len(faixas) >= 2 and faixas[-1][0] - faixas[-2][1] <= 6          # legenda quebrada em duas linhas
    saida: list[list[str]] = []
    for y0, y1 in (faixas[-2:] if duas else faixas[-1:]):
        quad = [x for x in range(2, 30) if sum(img.escuro(x, yy) for yy in range(y0, y1 + 1)) >= 8]     # quadrado da cor da série
        fora = set(range(quad[0], quad[-1] + 1)) if quad else set()
        col = [x not in fora and any(img.escuro(x, yy) for yy in range(y0, y1 + 1)) for x in range(img.w)]
        if not any(col):
            continue
        topo = min(yy for yy in range(y0, y1 + 1) if any(img.escuro(x, yy) for x in range(img.w) if col[x]))
        corridas, x = [], 0
        while x < img.w:
            if col[x]:
                s = x
                while x < img.w and col[x]:
                    x += 1
                corridas.append((s, x))
            x += 1

        def bitmap(s: int, e: int) -> str:
            return "|".join("".join("#" if img.escuro(xx, yy) else "." for xx in range(s, e)) for yy in range(topo, min(img.h, topo + ALTURA_GLIFO)))

        grupo = [corridas[0]]
        for c in corridas[1:] + [None]:
            if c is None or c[0] - grupo[-1][1] > ESPACO_ENTRE_PALAVRAS:
                saida.append([bitmap(s, e) for s, e in grupo])
                grupo = [c] if c else []
            else:
                grupo.append(c)
    return saida


def carregar_gabarito(caminho: Path = GABARITO) -> dict[str, str]:
    return json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {}


def treinar(img: Imagem, texto: str, gabarito: dict[str, str]) -> int:
    """Acrescenta ao gabarito os glifos da legenda cujo texto exato foi conferido por uma pessoa. Devolve quantos são novos.

    Palavra com letras coladas (número de glifos diferente do de letras) não ensina nada; glifo já conhecido com outro caractere é erro."""
    pal, esperado = palavras(img), texto.split()
    if len(pal) != len(esperado):
        raise LegendaIlegivel(f"a imagem tem {len(pal)} palavras e o texto, {len(esperado)}")
    novos = 0
    for palavra, glifos in zip(esperado, pal):
        if len(palavra) != len(glifos):
            continue
        for ch, g in zip(palavra, glifos):
            if gabarito.get(g, ch) != ch:
                raise LegendaIlegivel(f"conflito: o glifo já é '{gabarito[g]}' e o texto diz '{ch}'")
            novos += g not in gabarito
            gabarito[g] = ch
    return novos


def ler_legenda(img: Imagem, gabarito: dict[str, str]) -> dict[str, int]:
    """`{"maximo_bps", "media_bps", "atual_bps"}` da legenda; `LegendaIlegivel` se algum valor tiver glifo desconhecido."""
    pal = ["".join(gabarito.get(g, "?") for g in glifos) for glifos in palavras(img)]
    # ordem fixa da legenda do RRDtool: Maximum, Average e Current, cada um seguido de número e unidade
    valores = [(pal[i], pal[i+1]) for i in range(len(pal) - 1) if re.fullmatch(r"\d+(\.\d+)?", pal[i]) and pal[i+1] in UNIDADE]
    # os rótulos não carregam valor e o desenho de algumas letras varia com a posição (avanço fracionário): basta que os legíveis venham na ordem
    rotulos = [p for p in pal if p in ROTULOS]
    fora_de_ordem = rotulos != [r for r in ROTULOS if r in rotulos]
    # palavra com dígito ou ponto e glifo desconhecido é número ilegível: nunca se completa o número com o que se conseguiu ler
    numeros_ilegiveis = [p for p in pal if "?" in p and re.search(r"[\d.]", p)]
    if len(valores) != 3 or fora_de_ordem or numeros_ilegiveis:
        raise LegendaIlegivel(f"legenda não reconhecida: {pal}")
    return {k: round(float(n) * UNIDADE[u]) for k, (n, u) in zip(("maximo_bps", "media_bps", "atual_bps"), valores)}


def alturas(img: Imagem) -> list[float]:
    """Altura do verde, em pixels, em cada coluna da área do gráfico (da esquerda para a direita)."""
    lim = img.h - LINHAS_LEGENDA
    cols = {x: ys for x in range(img.w) if (ys := [y for y in range(lim) if _verde(*img.rgb(x, y))])}
    if not cols:
        return []
    base = Counter(max(ys) for ys in cols.values()).most_common(1)[0][0]      # linha do zero: o fundo comum das colunas
    serie: list[float] = []
    for x in range(min(cols), max(cols) + 1):
        ys = [y for y in cols.get(x, []) if y <= base]
        if not ys:
            serie.append(0.0)
            continue
        topo = min(ys)
        r, g, b = img.rgb(x, topo - 1)                   # pixel acima do topo: mistura do verde com o fundo branco
        fracao = max(0.0, min(1.0, 1 - (r + b) / 2 / 255)) if (g > 150 and not _verde(r, g, b) and r == b) else 0.0
        serie.append(base - topo + 1 + fracao)
    return serie


def percentil(vals: list[float], q: float) -> float:
    v = sorted(vals)
    k = (len(v) - 1) * q
    i = int(k)
    return v[i] + (v[min(i + 1, len(v) - 1)] - v[i]) * (k - i)


def medir(png: bytes, gabarito: dict[str, str]) -> dict:
    """Legenda e p95 estimado de um gráfico semanal. Levanta `LegendaIlegivel` se a legenda não for lida."""
    img = Imagem(png)
    leg = ler_legenda(img, gabarito)
    serie = alturas(img)
    validas = [a for a in serie if a > 0]
    out = {**leg, "p95_bps": None, "colunas": len(serie), "colunas_sem_dado": len(serie) - len(validas), "erro_media_pct": None}
    if not validas or not leg["maximo_bps"]:
        out["p95_motivo"] = "gráfico sem área para medir"
        return out
    escala = leg["maximo_bps"] / max(validas)
    erro = (sum(validas) / len(validas) * escala / leg["media_bps"] - 1) * 100 if leg["media_bps"] else None
    out["erro_media_pct"] = round(erro, 2) if erro is not None else None
    if erro is None or abs(erro) > LIMITE_ERRO_MEDIA_PCT:
        out["p95_motivo"] = f"média reconstruída do gráfico difere {out['erro_media_pct']}% da legenda (limite {LIMITE_ERRO_MEDIA_PCT}%)"
        return out
    out["p95_bps"] = round(percentil(validas, 0.95) * escala)
    return out


def url_semanal(pagina: str, code: str) -> Optional[str]:
    """Caminho do gráfico semanal agregado (`agregado_bps-weekly.png`) na página `/trafego/agregado/{code}`; cada período tem um código próprio no caminho."""
    m = re.search(_URL_SEMANAL.format(code=re.escape(code)), pagina)
    return m.group(0) if m else None
