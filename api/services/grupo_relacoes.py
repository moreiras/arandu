# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Relações do grupo econômico: com que evidência as empresas do grupo estão ligadas.

Mostra a **estrutura entre empresas (PJ)**: o tipo da ligação (quadro de sócios idêntico, sócios em comum, controle parcial entre empresas) e **quantos** sócios
sustentam cada ligação. **Nunca** devolve nome nem CPF de sócio pessoa física (eles nem chegam à leitura: `core.cpf.sem_socios_pessoa_fisica`). As controladoras externas (PJ fora do universo de telecomunicações) saem só com razão social, CNPJ básico, situação e natureza jurídica.
"""
from __future__ import annotations

from typing import Callable, Optional

from core import vinculos

#: Campos de uma evidência que a API pode mostrar: só o tipo e a origem, nunca o valor (contato, nome, documento).
CHAVES_EVIDENCIA = ("tipo", "fonte", "data", "frequencia")


def evidencias_publicas(lista) -> list[dict]:
    """Evidências de uma ligação só com os campos públicos (`CHAVES_EVIDENCIA`), sem repetição. Qualquer outro campo do documento fica de fora."""
    out: list[dict] = []
    for ev in lista or []:
        limpa = {k: ev[k] for k in CHAVES_EVIDENCIA if isinstance(ev, dict) and ev.get(k) is not None}
        if limpa.get("tipo") and limpa not in out:
            out.append(limpa)
    return out


TIPOS = {
    "quadro_identico": "Quadro de sócios idêntico",
    "controle_parcial": "Uma empresa controla parte da outra (sócio pessoa jurídica)",
    "socios_em_comum": "Sócios em comum",
    "vinculo_curado": "Vínculo curado: controle ou participação conferidos em fonte pública, fora do quadro da Receita",
    # ligações do plano de vínculos que não vêm do quadro de sócios (`tipo_ligacao` da relação)
    "gestao": vinculos.ROTULO_TIPO["gestao"].capitalize(),
    "titular": vinculos.ROTULO_TIPO["titular"].capitalize(),
    "contato": vinculos.ROTULO_TIPO["contato"].capitalize(),
    "dominio": vinculos.ROTULO_TIPO["dominio"].capitalize(),
    "site": vinculos.ROTULO_TIPO["site"].capitalize(),
}
TIPOS_DE_LIGACAO = ("gestao", "titular", "contato", "dominio", "site")
ORDEM = list(TIPOS)
CLASSES = {
    "socio": "sócio", "socio_administrador": "sócio-administrador", "acionista": "acionista", "titular": "titular de empresa individual",
}
FORCAS = {
    "forte": "quadro de sócios idêntico, participação de uma empresa na outra, ou 2 ou mais sócios em comum",
    "fraca": "um único sócio em comum: pode ser homonímia, porque a Receita mascara parte do CPF",
    "curada": "vínculo conferido em fonte pública (fato relevante, notícia, declaração ao SICI), com a base e a fonte na ligação; o quadro da Receita de S.A. não traz acionistas",
    "provavel": "ligação de grau provável (administração em comum, contato, domínio ou site com evidência menor): entra no grupo e nas somas, rotulada",
}
LIMITE_FORA = 25


def _forca(p: dict) -> str:
    """Força da evidência de uma ligação (GRUPO 5.1): forte se o quadro é idêntico, há participação de uma empresa na outra (sócio PJ, identificado pelo
    CNPJ básico) ou 2+ sócios em comum; fraca com um sócio só."""
    if p["tipo"] == "vinculo_curado":
        return "curada"
    if p["tipo"] in TIPOS_DE_LIGACAO:
        return "forte" if p.get("grau", "forte") == "forte" else "provavel"
    if p["tipo"] in ("quadro_identico", "controle_parcial"):
        return "forte"
    return "forte" if (p["socios"] or 0) >= 2 else "fraca"


def relacoes_do_grupo(g: dict, socios: Optional[dict], nome: Callable[[str], str]) -> Optional[dict]:
    if not socios:
        return None
    by = socios.get("by_cnpj", {})
    membros = [c["cnpj"] for c in g["cnpjs"]]
    dentro = set(membros)
    # GRUPO-E7: a empresa é a raiz de 8 dígitos (como `tamanho` e `empresas`); as filiais repetiam a mesma ligação. Cada raiz fala pela
    # matriz (0001) quando ela está no grupo, senão pelo menor CNPJ; ligação entre CNPJs da mesma raiz não é ligação entre empresas.
    rep_raiz: dict[str, str] = {}
    for c in sorted(membros, key=lambda c: (c[8:12] != "0001", c)):
        rep_raiz.setdefault(c[:8], c)
    representante = {c: rep_raiz[c[:8]] for c in membros}
    pares: dict[tuple, dict] = {}
    fora: dict[str, dict] = {}
    holdings: dict[str, dict] = {}
    for cnpj in membros:
        row = by.get(cnpj) or {}
        for h in row.get("holdings_externas") or []:
            holdings.setdefault(h["cnpj_basico"], {"cnpj_basico": h["cnpj_basico"], "razao_social": h.get("razao_social"), "situacao_cadastral": h.get("situacao_cadastral"),
                                                   "natureza_juridica": h.get("natureza_juridica"), "controla": []})["controla"].append(cnpj)
        for lista in ("mesmo_grupo", "relacionadas_parcial"):
            for e in row.get(lista) or []:
                outro, t = e["cnpj"], e.get("tipo_relacao") or e.get("tipo_ligacao") or ""
                tipo = "controle_parcial" if t.startswith("controle_parcial") else t
                if e.get("tipo_ligacao") in TIPOS_DE_LIGACAO:          # gestão, titular, contato, domínio e site: o tipo é o da ligação, não o do quadro de sócios
                    tipo = e["tipo_ligacao"]
                if tipo not in TIPOS:
                    continue
                if outro not in dentro:
                    f = fora.setdefault(outro, {"cnpj": outro, "tipo": tipo, "socios_em_comum": e.get("socios_em_comum"), "liga_a": []})
                    f["liga_a"].append(cnpj)
                    continue
                a, b = representante[cnpj], representante[outro]
                if a == b:
                    continue
                if t == "controle_parcial_exercido":
                    de, para = a, b
                elif t == "controle_parcial_recebido":
                    de, para = b, a
                else:
                    de, para = sorted((a, b))                              # ligação simétrica: uma linha por par
                chave = (tipo, de, para)
                p = pares.setdefault(chave, {"tipo": tipo, "de": de, "para": para, "socios": None, "classes": set(), "grau": "forte", "evidencias": []})
                if e.get("grau") == "provavel":
                    p["grau"] = "provavel"
                p["evidencias"] = evidencias_publicas(p["evidencias"] + (e.get("evidencias") or []))
                if tipo == "vinculo_curado":
                    p.update({k: e[k] for k in ("base", "fonte") if e.get(k)})
                p["classes"].update(e.get("classes_qualificacao") or [])
                n = e.get("socios_em_comum") if tipo == "socios_em_comum" else e.get("total_socios_da_controlada") if tipo == "controle_parcial" else None
                if n is not None:
                    p["socios"] = n if p["socios"] is None else max(p["socios"], n)
    ligacoes = [{**{k: v for k, v in p.items() if k != "classes"}, "forca": _forca(p), "classes_qualificacao": sorted(p["classes"]),
                 "tipo_rotulo": TIPOS[p["tipo"]], "grau_rotulo": vinculos.ROTULO_GRAU[p["grau"]], "de_nome": nome(p["de"]), "para_nome": nome(p["para"])}
                for p in pares.values()]
    ligacoes.sort(key=lambda x: (ORDEM.index(x["tipo"]), x["de_nome"].lower(), x["para_nome"].lower()))
    fora_lista = sorted(({**f, "empresa": nome(f["cnpj"]), "tipo_rotulo": TIPOS[f["tipo"]], "liga_a": sorted(set(f["liga_a"]))} for f in fora.values()), key=lambda f: f["empresa"].lower())
    return {
        "grupo_id": g["grupo_id"], "classificacao": g.get("classificacao"), "empresas": len(rep_raiz), "cnpjs": len(membros),
        "unidade": "empresa = raiz de 8 dígitos do CNPJ; as filiais estão recolhidas na matriz (ou no menor CNPJ da raiz)",
        "referencia_receita": socios.get("receita_dump_reference"),
        "ligacoes": ligacoes, "tipos": TIPOS, "classes": CLASSES, "forcas": FORCAS,
        "resumo": {"ligacoes": len(ligacoes), "fortes": sum(1 for x in ligacoes if x["forca"] == "forte"), "fracas": sum(1 for x in ligacoes if x["forca"] == "fraca"),
                   "curadas": sum(1 for x in ligacoes if x["forca"] == "curada"), "provaveis": sum(1 for x in ligacoes if x["grau"] == "provavel")},
        "regra_ligacao": "Liga empresas a participação societária (sócio em comum, quadro idêntico, participação de uma na outra), a administração em comum, o titular (empresário individual), o contato, o domínio e o site em comum e o vínculo curado. Cada ligação tem o grau (`forte` ou `provavel`) e a evidência só pelo tipo.",
        "fora_do_grupo": {"total": len(fora_lista), "itens": fora_lista[:LIMITE_FORA]},
        "controladoras_externas": sorted(({**h, "controla": sorted(set(h["controla"]))} for h in holdings.values()), key=lambda h: (h["razao_social"] or "").lower()),
        "natureza": "inferido do quadro societário da Receita Federal: relações diretas entre pares; o grupo reúne as empresas ligadas por cadeia de relações"
                    + ("; vínculos curados (fonte pública) unem empresas que o quadro de S.A. não liga" if any(x["tipo"] == "vinculo_curado" for x in ligacoes) else ""),
        "limites": "Só a estrutura entre empresas (PJ) e a contagem de sócios que sustenta cada ligação, com a classe de qualificação; nome e CPF de sócio pessoa física não são mostrados. "
                   "A ligação é um indício societário: não prova que as empresas operam juntas nem que o controle é exercido. Em sociedade anônima o quadro traz a diretoria, não os acionistas. Ordem alfabética, sem ranking.",
    }
