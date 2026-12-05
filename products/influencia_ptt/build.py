# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Influência estimada de cada PTT do IX.br: os acessos de banda larga fixa do SICI repartidos entre os PTTs por conteúdo.

O produto `area_influencia_ptt` entregava os acessos de cada par (município, operadora) a um PTT só, o mais próximo. Este reparte
os acessos entre os PTTs, guiado pelo roteamento observado. Para cada par e cada PTT:

  * **vínculo**: os ASNs que respondem pelos acessos de um CNPJ do SICI são os do grupo econômico (`grupos_societarios`), e não só
    os registrados naquele CNPJ. A soma só com CNPJ, raiz e membros de grau forte sai ao lado (`somas_fortes`);
  * **fração visível** (`Fv`): parte do espaço de endereços desses ASNs que aparece no PTT (`prefixos_ptt`), com peso maior para os
    prefixos geolocalizados perto do município (núcleo `1 / (1 + (d / r0)²)`; prefixo sem coordenada entra com peso neutro). `Fd` é a
    parte anunciada em sessão própria. A afinidade do par com o PTT é `(Fd + τ (Fv − Fd)) · exp(−distância / λ)`;
  * **conteúdo**: o tráfego de uma CDN só passa por um PTT em que ela está (`cdns.json`) e que a operadora não bloqueia para ela
    ("no export to" do `rs_policy`; num grupo, o bloqueio de um ASN vale só para a parte do espaço visível que é dele). Entre os PTTs viáveis, a parcela de cada um é proporcional à afinidade, e a soma é limitada
    pela maior fração visível entre eles: usuário cujo prefixo não aparece em PTT viável não conta;
  * **demais tráfego** (`ω`): rateado pela afinidade vezes o número de membros do PTT, limitado pela fração visível em algum PTT.

O que não se atribui a PTT nenhum é publicado como tal (sem ASN, sem espaço anunciado, prefixo fora dos PTTs, conteúdo sem PTT
viável). O tráfego médio medido de cada PTT entra só para conferir: o produto publica a constante de bps por acesso e a razão
entre o medido e o explicado de cada PTT. Os parâmetros são fixos, em `config/area_influencia.yaml`.

INFERIDO: não mede tráfego por município nem cobertura de rede. Nenhum nome de operadora, CNPJ ou grupo é publicado.

Entradas, todas de `published/{date}/`: `sici_municipios.json.gz`, `grupos_societarios.json.gz`, os documentos de ASN (`cnpj`,
`geo_prefixes_v4/v6`), `prefixos_ptt/asns/*.json.gz`, `rs_policy/asns.json.gz`, `cdns.json`, `ixps/index.json` e
`maps/global_prefixes.col` (ou o GeoJSON). Saída: `territorio/influencia_ptt.json.gz`. Snapshot sem `prefixos_ptt` não gera o
arquivo; sem os outros insumos opcionais (grupos, política, CDNs, tráfego), calcula com o que há e diz o que faltou em `insumos`.

Uso:
    python -m products.influencia_ptt.build --date 2026-12-01
    python -m products.influencia_ptt.build --retropreencher        # todas as datas publicadas que têm os insumos e não têm o arquivo
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Iterator, Optional

import numpy as np
import yaml

from core import colunar, compose
from core.common import configure_logging, data_dir, now_iso, published_path, today_str
from core.geoip import normaliza
from core.jsonio import carregar_json_gz
from products.area_influencia_ptt.build import RAIO_TERRA_KM, _gravar_atomico, carregar_centroides, carregar_pix, carregar_referencia, posicionar_pix

_CONFIG = Path(__file__).resolve().parent.parent.parent / "config"
ARQUIVO = "territorio/influencia_ptt.json.gz"
VISIVEL = ("direto", "direto_e_terceiros", "so_terceiros", "coberto_por_agregado")
PROPRIO = ("direto", "direto_e_terceiros")
NIVEIS = ("cnpj", "raiz", "forte", "grupo")
FORA = ("sem_asn", "sem_espaco_anunciado", "prefixo_fora_dos_ptts", "conteudo_sem_ptt_viavel")
UNIDADE = {"v4": 24, "v6": 48}
LIMITES = (
    "Inferência, não medida de tráfego por município nem cobertura de rede. Os acessos de banda larga fixa declarados ao SICI (mês de referência diferente da data do snapshot) são repartidos entre os PTTs "
    "pelo que se observa do roteamento: os prefixos que o grupo econômico da operadora anuncia em cada PTT, as CDNs presentes em cada um e os bloqueios por community. "
    "O grupo econômico é inferido e tem grau; a soma só com vínculo de fato e de grau forte vem ao lado. A lista de CDNs e os pesos são curados. "
    "A geolocalização dos prefixos erra de cidade com frequência, e por isso entra com um raio largo. Peering privado, cache dentro da rede da operadora e trânsito não aparecem. "
    "Só banda larga fixa: a rede móvel não entra. Distância em linha reta, do centroide do município ao PIX mais próximo. "
    "O tráfego medido de cada PTT serve de conferência: a razão entre o medido e o explicado é publicada por PTT e passa de 2 em vários deles."
)
METODO = {
    "vinculo": "Os ASNs que respondem pelos acessos de um CNPJ do SICI são os do titular com o mesmo CNPJ, com a mesma raiz de CNPJ ou de outro membro do grupo econômico (graus forte e provável). `somas_fortes` repete as somas só com CNPJ, raiz e membros de grau forte.",
    "fracao_visivel": "Parte do espaço de endereços desses ASNs (em /24 de IPv4; em /48 de IPv6 quando não há IPv4 anunciado) que aparece no PTT, com peso 1 / (1 + (d / r0)²) pela distância do prefixo geolocalizado ao município; prefixo sem coordenada entra com o peso médio dos localizados.",
    "afinidade": "(fração em sessão própria + τ × fração só por terceiros) × exp(−distância ao PTT / λ).",
    "conteudo": "Para cada CDN, os PTTs viáveis são aqueles em que ela está, em que a operadora tem prefixo visível e em que não há bloqueio a ela (num grupo, o bloqueio de um ASN desconta só a parte do espaço visível que é dele). A parcela de cada PTT viável é proporcional à afinidade; a soma é limitada pela maior fração visível entre os viáveis. Cada CDN pesa conforme a lista curada.",
    "demais_trafego": "A parcela ω do tráfego, que não é das CDNs da lista, é rateada pela afinidade vezes o número de membros do PTT elevado a α, limitada pela fração visível em algum PTT.",
    "fora": "Não se atribui a PTT: operadora sem ASN (nem no grupo), ASN sem espaço anunciado, a parte do espaço que não aparece em PTT nenhum e o conteúdo sem PTT viável.",
    "distancia": "Linha reta (geodésica) do centroide do município ao PIX mais próximo do PTT. P50, P80 e P90 pesam pelos acessos atribuídos.",
    "calibracao": "κ é a média geométrica, entre os PTTs com tráfego lido, de tráfego médio ÷ acessos atribuídos. Tráfego explicado = acessos atribuídos × κ. Os parâmetros não são reajustados a cada snapshot.",
    "n_efetivo": "Número efetivo de PTTs de um município: 1 ÷ soma dos quadrados das parcelas de cada PTT entre os acessos atribuídos.",
}


# --- entradas -------------------------------------------------------------------------------------------------------------------------------

def carregar_parametros(caminho: Optional[Path] = None) -> dict:
    """Parâmetros de `config/area_influencia.yaml`, com `pesos_cdn` invertido para {nome: peso}."""
    cfg = yaml.safe_load((caminho or _CONFIG / "area_influencia.yaml").read_text(encoding="utf-8")) or {}
    cfg["pesos_por_nome"] = {str(n): float(peso) for peso, nomes in (cfg.get("pesos_cdn") or {}).items() for n in nomes or []}
    if cfg.get("vinculo") not in NIVEIS:
        raise ValueError(f"config/area_influencia.yaml: vinculo inválido ({cfg.get('vinculo')!r})")
    return cfg


def _documentos_asn(base: Path, date_str: str, tambem: set[int]) -> Iterator[tuple[int, dict]]:
    """(asn, documento) dos ASNs brasileiros e dos pedidos em `tambem`: do fragmento `base` no fluxo de fragmentos; senão, dos `asns/{asn}.json` publicados."""
    if compose.ativo() and compose.fluxo_novo(base, date_str):
        yield from compose.iterar_documentos(base, date_str, ("base",))
        return
    pub = published_path(base, date_str)
    idx_p = pub / "asns" / "index.json"
    for e in (json.loads(idx_p.read_text(encoding="utf-8")) if idx_p.exists() else []):
        if not e.get("is_br") and e.get("asn") not in tambem:
            continue
        p = pub / "asns" / f"{e['asn']}.json"
        if p.exists():
            yield e["asn"], json.loads(p.read_text(encoding="utf-8"))


def ler_asns(documentos: Iterator[tuple[int, dict]]) -> tuple[dict[int, str], dict[int, dict[str, tuple[float, float, Optional[str]]]]]:
    """({asn: cnpj do titular}, {asn: {prefixo: (lat, lon, uf)}}) dos documentos de ASN."""
    cnpj_de: dict[int, str] = {}
    geo: dict[int, dict[str, tuple[float, float, Optional[str]]]] = {}
    for asn, doc in documentos:
        if doc.get("cnpj"):
            cnpj_de[int(asn)] = str(doc["cnpj"])
        g = {}
        for k in ("geo_prefixes_v4", "geo_prefixes_v6"):
            for px, v in (doc.get(k) or {}).items():
                if isinstance(v, dict) and v.get("lat") is not None and v.get("lon") is not None:
                    g[px] = (round(v["lat"], 2), round(v["lon"], 2), v.get("uf"))
        if g:
            geo[int(asn)] = g
    return cnpj_de, geo


def ler_geo_global(pub: Path) -> dict[str, tuple[float, float, None]]:
    """{prefixo: (lat, lon, None)} dos prefixos da tabela global geolocalizados no Brasil: da tabela colunar; sem ela, do GeoJSON."""
    out: dict[str, tuple[float, float, None]] = {}
    t = colunar.aberta_ou_none(pub / "maps" / "global_prefixes.col")
    if t is not None:
        try:
            c = t.colunas
            if all(k in c for k in ("prefix", "country", "lat", "lon")):
                pais = [v == "BR" for v in c["country"].vocab()]
                lat, lon = c["lat"].vocab(), c["lon"].vocab()
                cod_pais, cod_lat, cod_lon, px = c["country"].codigos, c["lat"].codigos, c["lon"].codigos, c["prefix"]
                for i in range(t.n):
                    if pais[cod_pais[i]]:
                        a, b = lat[cod_lat[i]], lon[cod_lon[i]]
                        if a is not None and b is not None:
                            out[px.valor(i)] = (round(a, 2), round(b, 2), None)
                return out
        finally:
            t.fechar()
    p = pub / "maps" / "global_prefixes.geojson"
    if p.exists():
        for f in json.loads(p.read_text(encoding="utf-8")).get("features") or []:
            pr, co = f.get("properties") or {}, (f.get("geometry") or {}).get("coordinates")
            if co and len(co) > 1 and pr.get("country") == "BR" and pr.get("prefix"):
                out[pr["prefix"]] = (round(co[1], 2), round(co[0], 2), None)
    return out


def vinculos(cnpjs: set[str], cnpj_de: dict[int, str], grupos_doc: Optional[dict]) -> dict[str, dict[str, set[int]]]:
    """{cnpj: {nível: ASNs}} para os níveis `cnpj`, `raiz`, `forte` e `grupo`, cada um contendo o anterior.

    `forte`: os membros de grau forte do grupo, quando o próprio CNPJ é membro forte; `grupo`: todos os membros (fortes e prováveis)."""
    por_cnpj: dict[str, set[int]] = defaultdict(set)
    por_raiz: dict[str, set[int]] = defaultdict(set)
    for a, c in cnpj_de.items():
        por_cnpj[c].add(a)
        por_raiz[c[:8]].add(a)
    grupo_de: dict[str, tuple[str, list[dict]]] = {}
    for g in (grupos_doc or {}).get("grupos") or []:
        for m in g.get("membros") or []:
            if m.get("cnpj_basico"):
                grupo_de[m["cnpj_basico"]] = (m.get("grau") or "", g["membros"])
    out: dict[str, dict[str, set[int]]] = {}
    for cnpj in cnpjs:
        r = cnpj[:8]
        v = {"cnpj": set(por_cnpj.get(cnpj, ())), "raiz": set(por_raiz.get(r, ()))}
        v["raiz"] |= v["cnpj"]
        v["forte"], v["grupo"] = set(v["raiz"]), set(v["raiz"])
        if r in grupo_de:
            grau, membros = grupo_de[r]
            for m in membros:
                asns = por_raiz.get(m.get("cnpj_basico") or "", set())
                v["grupo"] |= asns
                if grau == "forte" and m.get("grau") == "forte":
                    v["forte"] |= asns
        out[cnpj] = v
    return out


def celulas_do_asn(doc_prefixos: dict, localizar) -> tuple[dict[tuple, dict], dict[str, float]]:
    """Espaço de um ASN por célula geográfica, a partir do seu `prefixos_ptt`.

    Devolve `({(família, lat, lon, uf) ou (família, None, None, None): {"u": unidades, "ptt": {ptt: [visível, próprio]}}}, {família: unidades})`.
    Unidade: /24 (IPv4) ou /48 (IPv6). O prefixo mais específico desconta do mais geral do mesmo AS, para não contar duas vezes."""
    familia: dict[str, str] = {}
    estado: dict[str, dict[str, str]] = {}
    for pt in doc_prefixos.get("ptts") or []:
        e = estado.setdefault(pt["ixp"], {})
        for q in pt.get("prefixos") or []:
            familia[q["p"]] = q["f"]
            e[q["p"]] = q["e"]
    peso: dict[str, list] = {}
    for fam, unidade in UNIDADE.items():
        redes = sorted((ipaddress.ip_network(p) for p, f in familia.items() if f == fam), key=lambda n: n.prefixlen)
        por_len: dict[int, set[int]] = defaultdict(set)
        for n in redes:
            por_len[n.prefixlen].add(int(n.network_address))
            peso[str(n)] = [fam, 2.0 ** (unidade - n.prefixlen)]
        comprimentos = sorted(por_len)
        for n in redes:                                           # tira de cada prefixo o espaço do mais específico cujo pai mais próximo é ele
            for L in reversed([x for x in comprimentos if x < n.prefixlen]):
                sup = n.supernet(new_prefix=L)
                if int(sup.network_address) in por_len[L]:
                    peso[str(sup)][1] -= 2.0 ** (unidade - n.prefixlen)
                    break
    cel: dict[tuple, dict] = {}
    tot = {"v4": 0.0, "v6": 0.0}
    for px, (fam, u) in peso.items():
        if u <= 0:
            continue
        l = localizar(px)
        r = cel.setdefault((fam, *l) if l else (fam, None, None, None), {"u": 0.0, "ptt": {}})
        r["u"] += u
        tot[fam] += u
        for ptt, e in estado.items():
            s = e.get(px)
            if s in VISIVEL:
                t = r["ptt"].setdefault(ptt, [0.0, 0.0])
                t[0] += u
                if s in PROPRIO:
                    t[1] += u
    return cel, tot


def localizador(geo_global: dict, geo_asn: dict):
    """Função prefixo → (lat, lon, uf) ou None: a tabela global, depois o documento do ASN (o próprio prefixo ou o bloco mais específico que o contém)."""
    redes = [(ipaddress.ip_network(k), v) for k, v in geo_asn.items()]

    def localizar(px: str):
        if px in geo_global:
            return geo_global[px]
        if px in geo_asn:
            return geo_asn[px]
        n = ipaddress.ip_network(px)
        melhor = None
        for m, v in redes:
            if m.version == n.version and m.prefixlen <= n.prefixlen and n.subnet_of(m) and (melhor is None or m.prefixlen > melhor[0]):
                melhor = (m.prefixlen, v)
        return melhor[1] if melhor else None
    return localizar


def bloqueios_do_asn(politica: dict, fracao_min: float) -> dict[str, set[int]]:
    """{ptt: ASNs alvo de "no export to" em pelo menos `fracao_min` das rotas} de um ASN no `rs_policy`."""
    out: dict[str, set[int]] = {}
    for ptt, v in (politica.get("ixps") or {}).items():
        alvos = ((((v.get("politica") or {}).get("acoes") or {}).get("nao_exportar_para") or {}).get("alvos")) or []
        s = {int(t["alvo"]) for t in alvos if isinstance(t.get("alvo"), int) and (t.get("fracao") or 0) >= fracao_min}
        if s:
            out[ptt] = s
    return out


# --- cálculo --------------------------------------------------------------------------------------------------------------------------------

def _haversine(lat1: np.ndarray, lon1: np.ndarray, lat2: np.ndarray, lon2: np.ndarray) -> np.ndarray:
    """Distâncias em km entre cada ponto de (lat1, lon1) e cada ponto de (lat2, lon2)."""
    p1, p2 = np.radians(lat1)[:, None], np.radians(lat2)[None, :]
    x = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin((np.radians(lon2)[None, :] - np.radians(lon1)[:, None]) / 2) ** 2
    return 2 * RAIO_TERRA_KM * np.arcsin(np.sqrt(x))


def _percentil(valores: np.ndarray, pesos: np.ndarray, q: float) -> Optional[float]:
    """Menor valor cujo peso acumulado atinge `q` do total; `None` sem peso."""
    if not len(valores) or pesos.sum() <= 0:
        return None
    o = np.argsort(valores, kind="stable")
    c = np.cumsum(pesos[o])
    return float(valores[o][min(int(np.searchsorted(c, q * c[-1])), len(valores) - 1)])


def montar_matrizes(pares: list[tuple[str, str, int]], asns_de: dict[str, set[int]], celulas: dict[int, dict], totais_asn: dict[int, dict], bloqueios_asn: dict[int, dict[str, set[int]]],
                    centroides: dict[str, tuple[float, float]], pix: dict[str, list[tuple[float, float, str]]], codes: list[str], cdns: list[dict], par: dict) -> dict:
    """Matrizes por par (município, CNPJ) × PTT: acessos, distância, fração visível, em sessão própria e em algum PTT; e os bloqueios por CNPJ.

    `pares` = [(ibge, cnpj, acessos)]. Par sem ASN, sem centroide ou sem espaço anunciado fica fora das matrizes e é contado à parte."""
    P = len(codes)
    ci = {c: i for i, c in enumerate(codes)}
    fora = {k: Counter() for k in ("sem_asn", "sem_espaco_anunciado", "sem_centroide")}
    total: Counter = Counter()
    por_cnpj: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for ibge, cnpj, ac in pares:
        total[ibge] += ac
        if not asns_de.get(cnpj):
            fora["sem_asn"][ibge] += ac
        elif ibge not in centroides:
            fora["sem_centroide"][ibge] += ac
        else:
            por_cnpj[cnpj].append((ibge, ac))

    pix_lat = [np.array([x[0] for x in pix[c]]) for c in codes]
    pix_lon = [np.array([x[1] for x in pix[c]]) for c in codes]
    dist_mun: dict[str, np.ndarray] = {}

    def distancias(ibge: str) -> np.ndarray:
        if ibge not in dist_mun:
            lon, lat = centroides[ibge]
            dist_mun[ibge] = np.array([_haversine(np.array([lat]), np.array([lon]), pix_lat[j], pix_lon[j]).min() for j in range(P)])
        return dist_mun[ibge]

    def celulas_do_cnpj(cnpj: str, fam: str) -> tuple[dict, dict[int, np.ndarray]]:
        """As células do CNPJ (somando os ASNs dele) e, por ASN, o espaço visível em cada PTT (para repartir os bloqueios)."""
        cel: dict = {}
        visivel: dict[int, np.ndarray] = {}
        for a in asns_de[cnpj]:
            for (f, la, lo, _uf), l in (celulas.get(a) or {}).items():
                if f != fam:
                    continue
                for p, x in l["ptt"].items():
                    if p in ci:
                        visivel.setdefault(a, np.zeros(P))[ci[p]] += x[0]
                c = cel.setdefault((la, lo) if la is not None else None, [0.0, np.zeros((P, 2)), 0.0])
                c[0] += l["u"]
                if l["ptt"]:
                    c[2] += max(x[0] for x in l["ptt"].values())          # aproximação da união entre PTTs: o maior visível
                for p, x in l["ptt"].items():
                    if p in ci:
                        c[1][ci[p]] += x
        return cel, visivel

    r0 = float(par["r0_km"])
    asn_cdn: dict[int, list[int]] = defaultdict(list)
    for k, c in enumerate(cdns):
        for a in c.get("asns") or []:
            asn_cdn[int(a)].append(k)

    def bloqueio_do_cnpj(cnpj: str, visivel: dict[int, np.ndarray]) -> Optional[np.ndarray]:
        """Matriz CDN × PTT com a fração do espaço visível do CNPJ no PTT que pertence a ASN que bloqueia a CDN ali.

        Com um ASN só, é 0 ou 1. Num grupo, o bloqueio de um ASN vale só para a parte do espaço que é dele."""
        b = None
        for a in asns_de[cnpj]:
            va = visivel.get(a)
            if va is None:
                continue
            for ptt, alvos in (bloqueios_asn.get(a) or {}).items():
                if ptt not in ci or va[ci[ptt]] <= 0:
                    continue
                for k in {k for alvo in alvos for k in asn_cdn.get(alvo, ())}:
                    if b is None:
                        b = np.zeros((len(cdns), P))
                    b[k, ci[ptt]] += va[ci[ptt]]
        if b is None:
            return None
        tot = sum(visivel.values())
        return np.clip(np.divide(b, tot[None, :], out=np.zeros_like(b), where=tot[None, :] > 0), 0.0, 1.0)

    A, D, Fv, Fd, Fany, meta = [], [], [], [], [], []
    bloqueio_de: dict[str, np.ndarray] = {}
    for cnpj in sorted(por_cnpj):
        muns = por_cnpj[cnpj]
        cel = None
        for fam in ("v4", "v6"):                                      # IPv4; operadora sem IPv4 anunciado usa IPv6
            if sum((totais_asn.get(a) or {}).get(fam, 0.0) for a in asns_de[cnpj]) > 0:
                cel, visivel = celulas_do_cnpj(cnpj, fam)
                if (b := bloqueio_do_cnpj(cnpj, visivel)) is not None:
                    bloqueio_de[cnpj] = b
                break
        if not cel:
            for ibge, ac in muns:
                fora["sem_espaco_anunciado"][ibge] += ac
            continue
        chaves = list(cel)
        u = np.array([cel[k][0] for k in chaves])
        V = np.array([cel[k][1] for k in chaves])
        U = np.array([cel[k][2] for k in chaves])
        loc = np.array([k is not None for k in chaves])
        lat = np.array([centroides[i][1] for i, _ in muns])
        lon = np.array([centroides[i][0] for i, _ in muns])
        if loc.any():
            d = _haversine(lat, lon, np.array([k[0] if k else 0.0 for k in chaves]), np.array([k[1] if k else 0.0 for k in chaves]))
            w = 1.0 / (1.0 + (d / r0) ** 2)
            w[:, ~loc] = w[:, loc].mean(1, keepdims=True)             # prefixo sem coordenada: peso neutro, a média dos localizados
        else:
            w = np.ones((len(muns), len(chaves)))
        den = (w * u[None, :]).sum(1)
        v = np.einsum("mc,cpk->mpk", w, V) / den[:, None, None]
        un = (w * U[None, :]).sum(1) / den
        for j, (ibge, ac) in enumerate(muns):
            A.append(ac); D.append(distancias(ibge)); Fv.append(v[j, :, 0]); Fd.append(v[j, :, 1]); Fany.append(un[j]); meta.append((ibge, cnpj))

    linhas: dict[str, list[int]] = defaultdict(list)
    for i, (_, cnpj) in enumerate(meta):
        linhas[cnpj].append(i)
    bloqueios = [(np.array(idx), bloqueio_de[cnpj]) for cnpj, idx in linhas.items() if cnpj in bloqueio_de]
    forma = (len(A), P)
    return {"A": np.array(A, float), "D": np.array(D, float).reshape(forma), "Fv": np.array(Fv, float).reshape(forma), "Fd": np.array(Fd, float).reshape(forma), "Fany": np.array(Fany, float),
            "meta": meta, "bloqueios": bloqueios, "total": total, "fora": fora}


def repartir(M: dict, presenca: np.ndarray, pesos: np.ndarray, membros: np.ndarray, par: dict) -> tuple[np.ndarray, np.ndarray]:
    """(S, Sd): fração dos acessos de cada par atribuída a cada PTT, e a parte dela que vem de prefixo anunciado em sessão própria.

    As linhas de S somam no máximo 1: o que falta é espaço fora dos PTTs ou conteúdo sem PTT viável."""
    tau, lam, omega, alpha = float(par["tau"]), float(par["lambda_km"]), float(par["omega"]), float(par["alpha"])
    G = (M["Fd"] + tau * (M["Fv"] - M["Fd"])) * np.exp(-M["D"] / lam)
    S = np.zeros_like(G)
    w = pesos / pesos.sum() if len(pesos) and pesos.sum() > 0 else pesos
    for k in range(len(pesos)):
        K = G * presenca[k][None, :]
        for linhas, b in M["bloqueios"]:
            if b[k].any():
                cols = np.where(b[k] > 0)[0]
                K[np.ix_(linhas, cols)] *= (1.0 - b[k][cols])[None, :]
        teto = np.where(K > 0, M["Fv"], 0).max(1, keepdims=True) if K.size else K
        s = K.sum(1, keepdims=True)
        S += (1 - omega) * w[k] * teto * np.divide(K, s, out=np.zeros_like(K), where=s > 0)
    if omega > 0 and G.size:
        K = G * np.power(membros, alpha)[None, :]
        s = K.sum(1, keepdims=True)
        S += omega * M["Fany"][:, None] * np.divide(K, s, out=np.zeros_like(K), where=s > 0)
    base = M["Fd"] + tau * (M["Fv"] - M["Fd"])
    Sd = S * np.divide(M["Fd"], base, out=np.zeros_like(S), where=base > 0)
    return S, Sd


def calibrar(carga: np.ndarray, trafego: np.ndarray) -> dict:
    """κ (bps por acesso atribuído, média geométrica entre os PTTs com tráfego e carga) e as medidas de ajuste em log-log."""
    ok = ~np.isnan(trafego) & (trafego > 0) & (carga > 0)
    n = int(ok.sum())
    if n == 0:
        return {"kappa_bps_por_acesso": None, "ptts_usados": 0, "dispersao_log10": None, "r2": None, "inclinacao": None, "ok": ok}
    x, y = np.log10(carga[ok]), np.log10(trafego[ok])
    r: dict = {"kappa_bps_por_acesso": round(float(10 ** np.mean(y - x))), "ptts_usados": n, "dispersao_log10": round(float(np.std(y - x)), 3), "r2": None, "inclinacao": None, "ok": ok}
    if n >= 3 and np.std(x) > 0 and np.std(y) > 0:
        r["r2"] = round(float(np.corrcoef(x, y)[0, 1] ** 2), 3)
        r["inclinacao"] = round(float(np.polyfit(x, y, 1)[0]), 3)
    return r


def calcular(pares: list[tuple[str, str, int]], asns_de: dict[str, set[int]], celulas: dict, totais_asn: dict, bloqueios_asn: dict, centroides: dict, pix: dict, ptts: dict[str, dict],
             cdns: list[dict], par: dict) -> dict:
    """Reparte e resume: por PTT, por município e os totais. `ptts` = {code: entrada do índice de PTTs}; só os PTTs com PIX posicionado entram."""
    codes = sorted(c for c in ptts if pix.get(c))
    cdns = [c for c in cdns if any(p in codes for p in c.get("ixbr") or [])]
    M = montar_matrizes(pares, asns_de, celulas, totais_asn, bloqueios_asn, centroides, pix, codes, cdns, par)
    presenca = np.array([[1.0 if p in (c.get("ixbr") or []) else 0.0 for p in codes] for c in cdns]).reshape(len(cdns), len(codes))
    pesos = np.array([par["pesos_por_nome"].get(c.get("name"), float(par.get("peso_cdn_padrao", 1))) for c in cdns], float)
    membros = np.array([float(ptts[c].get("ixbr_members_count") or 1) for c in codes])
    trafego = np.array([float(((ptts[c].get("trafego") or {}).get("media_bps")) or np.nan) for c in codes])
    S, Sd = repartir(M, presenca, pesos, membros, par)
    A, D = M["A"], M["D"]
    X, Xd = S * A[:, None], Sd * A[:, None]
    carga = X.sum(0)
    cal = calibrar(carga, trafego)
    kappa, ok = cal["kappa_bps_por_acesso"], cal.pop("ok")

    ibges = sorted({i for i, _ in M["meta"]})
    ii = {x: n for n, x in enumerate(ibges)}
    idx = np.array([ii[i] for i, _ in M["meta"]], int)
    MUN = np.zeros((len(ibges), len(codes)))
    np.add.at(MUN, idx, X)
    visivel_mun = np.zeros(len(ibges))
    np.add.at(visivel_mun, idx, A * M["Fany"])
    modelado_mun = np.zeros(len(ibges))
    np.add.at(modelado_mun, idx, A)
    cnpjs = sorted({c for _, c in M["meta"]})
    jj = {c: n for n, c in enumerate(cnpjs)}
    OP = np.zeros((len(cnpjs), len(codes)))
    np.add.at(OP, np.array([jj[c] for _, c in M["meta"]], int), X)
    total = M["total"]
    eixo = [float(x) for x in par.get("perfil_km") or []]

    saida_ptts: dict[str, dict] = {}
    for j, c in enumerate(codes):
        col = MUN[:, j]
        m = X[:, j] > 0
        r: dict = {"acessos_atribuidos": round(float(carga[j])), "operadoras": int((OP[:, j] >= 0.5).sum()), "municipios": int((col >= 0.5).sum()), "municipios_80": 0,
                   "p50_km": None, "p80_km": None, "p90_km": None, "origem": None, "perfil_km": [], "cdns": int(presenca[:, j].sum()) if len(cdns) else 0,
                   "trafego": {"medio_bps": None if np.isnan(trafego[j]) else float(trafego[j]), "explicado_bps": None, "medido_sobre_explicado": None}, "municipios_parcela": {}}
        if carga[j] > 0:
            o = np.argsort(-col, kind="stable")
            r["municipios_80"] = int(np.searchsorted(np.cumsum(col[o]), 0.8 * col.sum()) + 1)
            for nome, q in (("p50_km", 0.5), ("p80_km", 0.8), ("p90_km", 0.9)):
                r[nome] = round(_percentil(D[m, j], X[m, j], q), 1)
            proprio = float(Xd[:, j].sum() / carga[j])
            proprio = min(1.0, max(0.0, proprio))
            r["origem"] = {"sessao_propria": round(proprio, 4), "terceiros": round(1.0 - proprio, 4) + 0.0}
            r["perfil_km"] = [[d, round(float(X[D[:, j] <= d, j].sum() / carga[j]), 4)] for d in eixo]
            r["municipios_parcela"] = {ibges[n]: [round(float(col[n])), round(float(col[n] / total[ibges[n]]), 4)] for n in np.where(col >= 0.5)[0]}
            if kappa:
                r["trafego"]["explicado_bps"] = round(float(carga[j] * kappa))
                if ok[j]:
                    r["trafego"]["medido_sobre_explicado"] = round(float(trafego[j] / (carga[j] * kappa)), 3)
        saida_ptts[c] = r

    n_top = int(par.get("ptts_por_municipio") or 6)
    fora = M["fora"]
    municipios: dict[str, dict] = {}
    tot_fora = dict.fromkeys(FORA, 0.0)
    for ibge in sorted(total):
        n = ii.get(ibge)
        linha = MUN[n] if n is not None else np.zeros(len(codes))
        atribuido = float(linha.sum())
        f = [float(fora["sem_asn"][ibge]), float(fora["sem_espaco_anunciado"][ibge]),
             float(modelado_mun[n] - visivel_mun[n]) if n is not None else 0.0, float(visivel_mun[n] - atribuido) if n is not None else 0.0]
        for k, v in zip(FORA, f):
            tot_fora[k] += v
        o = [int(k) for k in np.argsort(-linha, kind="stable")[:n_top] if linha[k] >= 0.5]
        municipios[ibge] = {"acessos": int(total[ibge]), "atribuidos": round(atribuido), "n_efetivo": round(float(atribuido ** 2 / (linha ** 2).sum()), 2) if atribuido > 0 else None,
                            "fora": [round(v) for v in f], "ptts": [[codes[k], round(float(linha[k] / total[ibge]), 4)] for k in o]}
    totais = {"acessos": int(sum(total.values())), "atribuidos": round(float(carga.sum())), **{k: round(v) for k, v in tot_fora.items()}, "sem_centroide": int(sum(fora["sem_centroide"].values())),
              "pares_modelados": len(A), "operadoras_modeladas": len(cnpjs)}
    return {"codes": codes, "ptts": saida_ptts, "municipios": municipios, "totais": totais, "calibracao": cal, "cdns_usadas": len(cdns)}


# --- documento ------------------------------------------------------------------------------------------------------------------------------

def publicar_influencia(base: Path, date_str: str, log, par: Optional[dict] = None) -> dict:
    par = par or carregar_parametros()
    pub = published_path(base, date_str)
    sici = carregar_json_gz(pub / "sici_municipios.json.gz") or {}
    idx_p = pub / "ixps" / "index.json"
    dir_prefixos = pub / "prefixos_ptt" / "asns"
    if not sici.get("municipios") or not idx_p.exists() or not dir_prefixos.is_dir():
        log.info("sici_municipios, índice de PTTs ou prefixos_ptt ausentes: influencia_ptt não gerada", date=date_str)
        return {}
    municipios = sici["municipios"]
    ptts = {e["code"]: e for e in json.loads(idx_p.read_text(encoding="utf-8")) if e.get("code")}
    pares = [(ibge, str(op["cnpj"]), int(op.get("acessos") or 0)) for ibge, m in municipios.items() for op in m.get("operadores") or [] if int(op.get("acessos") or 0) > 0 and op.get("cnpj")]
    do_sici = {int(a): str(op["cnpj"]) for m in municipios.values() for op in m.get("operadores") or [] for a in op.get("asns") or []}
    cnpj_de, geo_asn = ler_asns(_documentos_asn(base, date_str, set(do_sici)))
    for a, c in do_sici.items():                                       # o vínculo por CNPJ do SICI vale mesmo se o documento do ASN não trouxer o CNPJ
        cnpj_de.setdefault(a, c)
    grupos_doc = carregar_json_gz(pub / "grupos_societarios.json.gz")
    vinc = vinculos({c for _, c, _ in pares}, cnpj_de, grupos_doc)
    nivel = par["vinculo"]
    usados = {a for v in vinc.values() for a in v[nivel] | v["forte"]}

    geo_global = ler_geo_global(pub)
    celulas, totais_asn = {}, {}
    for a in sorted(usados):
        doc = carregar_json_gz(dir_prefixos / f"{a}.json.gz")
        if doc:
            celulas[a], totais_asn[a] = celulas_do_asn(doc, localizador(geo_global, geo_asn.get(a) or {}))
    politica = (carregar_json_gz(pub / "rs_policy" / "asns.json.gz") or {}).get("asns") or {}
    bloqueios_asn = {a: b for a in usados if (b := bloqueios_do_asn(politica.get(str(a)) or {}, float(par["fracao_bloqueio"])))}
    cdns_p = pub / "cdns.json"
    cdns = (json.loads(cdns_p.read_text(encoding="utf-8")) if cdns_p.exists() else {}).get("cdns") or []

    centroides, referencia = carregar_centroides(), carregar_referencia()
    por_nome: dict[tuple[str, str], str] = {(normaliza(n), uf): i for i, (n, uf) in referencia.items()}
    for ibge, m in municipios.items():
        por_nome[(normaliza(m.get("nome") or ""), m.get("uf") or "")] = ibge
    pix = posicionar_pix(carregar_pix(), ptts, centroides, por_nome)

    r = calcular(pares, {c: v[nivel] for c, v in vinc.items()}, celulas, totais_asn, bloqueios_asn, centroides, pix, ptts, cdns, par)
    forte = r if nivel == "forte" else calcular(pares, {c: v["forte"] for c, v in vinc.items()}, celulas, totais_asn, bloqueios_asn, centroides, pix, ptts, cdns, par)
    saida_ptts = {}
    for code in r["codes"]:
        p = r["ptts"][code]
        pontos = pix[code]
        saida_ptts[code] = {"nome": ptts[code].get("name") or code, "uf": ptts[code].get("uf"), "ponto": [round(sum(x[0] for x in pontos) / len(pontos), 3), round(sum(x[1] for x in pontos) / len(pontos), 3)],
                            "pix": {"total": len(pontos), "aproximado": any(x[2] != "coordenada" for x in pontos), "pontos": [[round(x[0], 4), round(x[1], 4), x[2]] for x in pontos]}, "membros": int(ptts[code].get("ixbr_members_count") or 0), **{k: v for k, v in p.items() if k != "municipios_parcela"},
                            "acessos_atribuidos_fortes": forte["ptts"][code]["acessos_atribuidos"], "municipios_parcela": p["municipios_parcela"]}
    insumos = {"grupos_societarios": bool((grupos_doc or {}).get("grupos")), "rs_policy": bool(politica), "cdns": r["cdns_usadas"], "geo_global": len(geo_global),
               "trafego": sum(1 for p in saida_ptts.values() if p["trafego"]["medio_bps"]), "asns_com_prefixos": len(celulas)}
    parametros = {k: par[k] for k in ("vinculo", "combinacao", "lambda_km", "tau", "omega", "alpha", "r0_km", "fracao_bloqueio", "peso_cdn_padrao") if k in par}
    parametros["pesos_cdn"] = {str(k): list(v) for k, v in (par.get("pesos_cdn") or {}).items()}
    lidos = [((ptts[c].get("trafego") or {}).get("lido_em") or "")[:10] for c in r["codes"]]
    doc = {
        "snapshot_date": date_str, "generated_at": now_iso(), "natureza": "inferido", "metodo_versao": par.get("metodo_versao"), "limites": LIMITES, "metodo": METODO, "parametros": parametros,
        "fontes": {"sici": sici.get("mes_referencia"), "trafego_lido_em": max(lidos, default="") or None, "grupos": "grupos_societarios", "prefixos": "prefixos_ptt", "politica": "rs_policy", "cdns": "cdns",
                   "geo": "geolocalização dos prefixos (tabela global e documentos de ASN)", "pix": "cadastro de PIX do IX.br (config/pix.yaml)", "centroides": "IBGE"},
        "insumos": insumos,
        "campos_fora": list(FORA),
        "totais": {**r["totais"], "somas_fortes": {k: forte["totais"][k] for k in ("atribuidos", *FORA)}},
        "calibracao": r["calibracao"],
        "ptts": saida_ptts,
        "municipios": r["municipios"],
        "municipios_nomes": {i: f"{municipios[i].get('nome', '')}/{municipios[i].get('uf', '')}" for i in sorted(r["municipios"])},
    }
    _gravar_atomico(pub / ARQUIVO, doc)
    log.info("influencia_ptt written", date=date_str, ptts=len(saida_ptts), municipios=len(doc["municipios"]), acessos=doc["totais"]["acessos"], atribuidos=doc["totais"]["atribuidos"],
             kappa=doc["calibracao"]["kappa_bps_por_acesso"], dispersao=doc["calibracao"]["dispersao_log10"], **{f"insumo_{k}": v for k, v in insumos.items()})
    return {"ptts": len(saida_ptts), "municipios": len(doc["municipios"]), "atribuidos": doc["totais"]["atribuidos"]}


def datas_para_retropreencher(base: Path) -> list[str]:
    """Datas publicadas que têm `prefixos_ptt` e `sici_municipios` e ainda não têm o arquivo. Aditivo: nada do que já existe é tocado."""
    raiz = base / "published"
    return sorted(d.name for d in raiz.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "prefixos_ptt" / "asns").is_dir()
                  and (d / "sici_municipios.json.gz").exists() and not (d / ARQUIVO).exists()) if raiz.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Influência estimada dos PTTs do IX.br (repartição por conteúdo)")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produto é sempre recalculado")
    p.add_argument("--retropreencher", action="store_true", help="gera o arquivo nas datas já publicadas que têm os insumos e ainda não o têm (aditivo)")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    datas = datas_para_retropreencher(base) if a.retropreencher and not a.date else [a.date or today_str()]
    falhou = False
    for d in datas:
        try:
            publicar_influencia(base, d, log)
        except Exception:
            log.exception("falha no cálculo da influência estimada dos PTTs", date=d)
            falhou = True
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
