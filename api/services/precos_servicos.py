# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Preço homologado de links em contratações públicas realizadas no Compras.gov.br, a partir de `contratos/precos.json.gz` (agregados) e `contratos/precos_observacoes.json.gz` (linhas).

Só leitura dos artefatos publicados; nada é calculado na hora. Os agregados saem na ordem publicada (recorte, território, ano decrescente, forma, classe, faixa) e as observações na do arquivo
(data da compra decrescente, depois o id): não há ordenação por preço nem por fornecedor. O nome da empresa já passou pela regra de pessoa natural na publicação e passa de novo na saída (`api.respostas`)."""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

from api.services.empresas import EmpresasErro

#: metadados do arquivo de observações (não traz as listas de valores nem os mínimos, que são do arquivo de agregados)
META_OBS = ("snapshot_date", "coletado_em", "natureza", "metodo_versao", "metodo", "fonte", "licenca", "unidade", "nao_afirma")
#: metadados do arquivo de agregados
META = ("snapshot_date", "coletado_em", "natureza", "metodo_versao", "metodo", "fonte", "licenca", "unidade", "nao_afirma", "regioes", "formas", "faixas_capacidade", "n_minimo", "compras_minimo")
#: no PNCP a cobertura (`cobertura`) toma o lugar de `coleta`, e o funil e as observações vêm também por plataforma
META_PNCP = tuple(k for k in META) + ("nome",)
META_OBS_PNCP = META_OBS + ("nome",)
_CORPO_PNCP_EXTRA = ("cobertura", "observacoes_por_plataforma", "resultados_adicionais_nao_usados")
_CORPO = ("funil", "descartes", "fora_da_faixa_por_classe", "funil_por_codigo", "observacoes", "observacoes_por_forma", "observacoes_com_numero_pncp", "observacoes_com_nome")
RECORTES = ("brasil", "regiao", "uf")
# as listas de valores vêm do arquivo de agregados; o de observações não as traz, e a validação cai nestas (as mesmas do produto)
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
FORMAS = ("compra_firme", "registro_de_preco")
#: o que a tool do MCP tira das linhas: texto livre do objeto e do trecho da descrição, que não sai em massa
TEXTO_LIVRE = ("objeto", "trecho_capacidade")


def _norm(s: Optional[str]) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (s or "").strip().casefold()) if not unicodedata.combining(c))


def sigla(uf: Optional[str]) -> Optional[str]:
    """A sigla em maiúsculas; vazio é "sem filtro"; o que não for 2 letras é pedido inválido (400)."""
    s = (uf or "").strip()
    if not s:
        return None
    if not re.fullmatch(r"[A-Za-z]{2}", s):
        raise EmpresasErro(400, "UF inválida: informe a sigla de 2 letras.")
    return s.upper()


def _regiao(doc: dict, regiao: Optional[str]) -> Optional[str]:
    """O nome da região como publicado (sem acento e sem diferença de caixa); região que não existe é pedido inválido (400)."""
    if not (regiao or "").strip():
        return None
    lista = doc.get("regioes") or REGIOES
    for r in lista:
        if _norm(r) == _norm(regiao):
            return r
    raise EmpresasErro(400, f"Região inválida: use uma de {', '.join(lista)}.")


def _forma(doc: dict, forma: Optional[str]) -> Optional[str]:
    if not (forma or "").strip():
        return None
    f = forma.strip().lower()
    lista = doc.get("formas") or FORMAS
    if f not in lista:
        raise EmpresasErro(400, f"Forma inválida: use uma de {', '.join(lista)}.")
    return f


def _faixa(doc: dict, faixa: Optional[str]) -> Optional[str]:
    if not (faixa or "").strip():
        return None
    f = faixa.strip().lower()
    ids = [x["id"] for x in doc.get("faixas_capacidade") or []]
    if ids and f not in ids:
        raise EmpresasErro(400, f"Faixa de capacidade inválida: use uma de {', '.join(ids)}.")
    return f


def _classe(classe: Optional[str]) -> Optional[str]:
    return (classe or "").strip().lower() or None


def filtros(doc: dict, *, uf=None, regiao=None, classe=None, faixa=None, forma=None, ano=None) -> dict:
    """Os filtros validados contra o documento; só os informados."""
    f = {"uf": sigla(uf), "regiao": _regiao(doc, regiao), "classe": _classe(classe), "faixa": _faixa(doc, faixa), "forma": _forma(doc, forma), "ano": ano}
    return {k: v for k, v in f.items() if v is not None}


def agregados(doc: dict, *, recorte: str = "brasil", territorio: Optional[str] = None, classe=None, faixa=None, forma=None, ano=None, pncp: bool = False) -> dict:
    """Metadados, funil, descartes e os agregados do recorte (padrão Brasil), filtrados. `territorio`: `BR`, a região ou a UF, conforme o recorte."""
    if recorte not in RECORTES:
        raise EmpresasErro(400, f"Recorte inválido: use um de {', '.join(RECORTES)}.")
    terr = None
    if (territorio or "").strip():
        if recorte == "uf":
            terr = sigla(territorio)
        elif recorte == "regiao":
            terr = _regiao(doc, territorio)
        elif _norm(territorio) in ("br", "brasil"):
            terr = "BR"
        else:
            raise EmpresasErro(400, "No recorte brasil o território é BR; use recorte=regiao ou recorte=uf para os demais.")
    f = {"recorte": recorte, "territorio": terr, "classe": _classe(classe), "faixa": _faixa(doc, faixa), "forma": _forma(doc, forma), "ano": ano}
    linhas = [a for a in doc.get("agregados") or []
              if a["recorte"] == recorte and (terr is None or a["territorio"] == terr) and (f["classe"] is None or a["classe"] == f["classe"])
              and (f["faixa"] is None or a["faixa_capacidade"] == f["faixa"]) and (f["forma"] is None or a["forma"] == f["forma"]) and (ano is None or a["ano"] == ano)]
    extra = {k: doc.get(k) for k in _CORPO_PNCP_EXTRA} if pncp else {"coleta": doc.get("coleta")}
    return {**{k: doc.get(k) for k in (META_PNCP if pncp else META)}, **{k: doc.get(k) for k in _CORPO}, **extra, "filtros": {k: v for k, v in f.items() if v is not None},
            "total_agregados": len(linhas), "agregados": linhas}


def observacoes(doc: dict, limit: int, offset: int, *, uf=None, regiao=None, classe=None, faixa=None, forma=None, ano=None, sem_texto_livre: bool = False, pncp: bool = False) -> dict:
    """Uma página das observações filtradas, na ordem do arquivo (data da compra decrescente, depois o id). `total` é o do filtro."""
    f = filtros(doc, uf=uf, regiao=regiao, classe=classe, faixa=faixa, forma=forma, ano=ano)
    chaves = (("uf", "uf"), ("regiao", "regiao"), ("classe", "classe"), ("faixa", "faixa_capacidade"), ("forma", "forma"), ("ano", "ano"))
    sel = [o for o in doc.get("observacoes") or [] if all(o.get(campo) == f[k] for k, campo in chaves if k in f)]
    pag = sel[offset:offset + limit]
    if sem_texto_livre:
        pag = [{k: v for k, v in o.items() if k not in TEXTO_LIVRE} for o in pag]
    return {**{k: doc.get(k) for k in (META_OBS_PNCP if pncp else META_OBS)}, "ordem": doc.get("ordem"), "filtros": f, "total": len(sel), "limit": limit, "offset": offset, "observacoes": pag}
