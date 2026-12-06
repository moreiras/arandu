# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Preço homologado em contratações públicas realizadas no Compras.gov.br: preço por Mbps por mês de links, por classe de serviço, faixa de capacidade, território e ano.

Entrada: `normalized/{date}/summary/siasg_precos.json.gz` (itens com preço unitário homologado, fonte `siasg_precos`) e, de `published/{date}/`, só o nome das empresas já publicado
(`contratos/operadoras.json.gz` e `sici_municipios.json.gz`), sem abrir o cadastro da Receita. O preço por Mbps sai de `core.precos_servicos.extrair` (regras em
`config/precos_servicos.yaml`), que descarta o que não sabe ler e diz por quê.

Saídas em `published/{date}/contratos/`:
- `precos.json.gz`: metadados, método e avaliação medida, o que não dá para afirmar, o funil (registros lidos até utilizáveis, descartes por motivo) e os agregados por classe
  de serviço × faixa de capacidade × recorte (Brasil, região, UF) × ano da compra × forma (compra firme ou registro de preço), com n, mínimo, quartis, mediana e máximo do preço
  por Mbps por mês só quando n alcança o mínimo e as compras distintas alcançam o mínimo de compras (senão, só o n e `sem_estatistica_por`). Nunca média; sem ranking e sem nome de fornecedor.
- `precos_observacoes.json.gz`: uma linha por observação utilizável, em ordem de data da compra (decrescente) e id do item; nada ordenado por preço. Traz o CNPJ do fornecedor e
  o nome já publicado pelo projeto (ou nenhum), e passa pela regra de pessoa natural na publicação.

Uso:
    python -m products.precos_servicos.build --date 2026-12-06
    python -m products.precos_servicos.build --retropreencher        # datas publicadas que têm o normalizado e ainda não têm o arquivo
"""
from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

from core import autocontido, pessoa_natural, precos_servicos, siasg, siasg_precos
from core.cetic_microdados import REGIOES_UF
from core.common import configure_logging, data_dir, normalized_path, now_iso, published_path, today_str
from core.jsonio import carregar_json_gz, gravar_json_gz

ARQUIVO = "contratos/precos.json.gz"
ARQUIVO_OBS = "contratos/precos_observacoes.json.gz"
REGIOES = ("Norte", "Nordeste", "Centro-Oeste", "Sudeste", "Sul")
NOME = "preço homologado em contratações públicas realizadas no Compras.gov.br"
FORMAS = ("compra_firme", "registro_de_preco")
TRECHO_MAX = 160
NAO_AFIRMA = (
    "Prazo, nível de serviço (SLA), última milha, instalação e equipamento podem estar embutidos no preço mensal: o registro não separa.",
    "Impostos e ICMS variam por UF e não são separados do preço.",
    "Um item pode ser parte de um lote com vários serviços, e o preço do lote pode ter sido distribuído entre os itens de forma que não reflete cada um.",
    "Registro de preço (forma `registro_de_preco`) é preço registrado em ata, não despesa: pode nunca ser contratado. Compra firme e registro de preço saem separados.",
    "O município e a UF são os do órgão comprador, não os do local de entrega do serviço.",
    "Só compras realizadas no sistema Compras.gov.br, e só os códigos do catálogo de serviços listados: contratação feita em outra plataforma, ou com outro código, não aparece.",
    "Capacidade, papel da quantidade e classe de serviço são inferidos por regra sobre o texto e erram; registro que a regra não sabe ler é descartado e contado, não estimado.",
    "Não diz o que empresas privadas pagam pelo mesmo serviço, nem se o preço foi adequado: é o preço homologado nessas compras.",
)


def _r4(v: float) -> float:
    return round(v, 4)


def _estatistica(valores: list[float]) -> dict:
    """Mínimo, quartis (método inclusivo, com interpolação linear), mediana e máximo."""
    v = sorted(valores)
    q1, q2, q3 = statistics.quantiles(v, n=4, method="inclusive")
    return {"minimo": _r4(v[0]), "p25": _r4(q1), "mediana": _r4(q2), "p75": _r4(q3), "maximo": _r4(v[-1])}


def _esfera(v: Optional[str]) -> Optional[str]:
    return siasg_precos.ESFERAS.get((v or "").upper())


def _observacao(item: dict, e: dict, cod: dict, pncp: dict, nomes: dict[str, str]) -> dict:
    uf = item.get("uf") if item.get("uf") in REGIOES_UF else None
    cnpj = item.get("cnpj")
    data = item.get("data_compra")
    compra = item.get("compra")
    return {"id": item["id"], "id_compra": compra, "numero_pncp": (pncp.get(compra) or {}).get("numero"), "ano": int(data[:4]) if data else None, "data_compra": data,
            "uf": uf, "regiao": REGIOES_UF.get(uf) if uf else None, "ibge_orgao": item.get("ibge"), "esfera": _esfera(item.get("esfera")),
            "poder": siasg_precos.PODERES.get((item.get("poder") or "").upper()), "modalidade": siasg_precos.modalidade(compra, item.get("modalidade")),
            "forma": siasg_precos.FORMAS.get(item.get("forma") or ""), "codigo_catser": item.get("codigo"), "nome_catser": cod.get("nome"), "classe": e["classe"],
            "capacidade_mbps": e["capacidade_mbps"], "faixa_capacidade": precos_servicos.faixa_capacidade(e["capacidade_mbps"]), "fonte_capacidade": e["fonte_capacidade"],
            "papel_quantidade": e["papel_quantidade"], "meses": e["meses"], "mensalidade": e["mensalidade"], "preco_mbps_mes": e["preco_mbps_mes"], "regra": e["regra"],
            "quantidade": item.get("quantidade"), "unidade": item.get("unidade"), "preco_unitario": item.get("preco_unitario"),
            "objeto": siasg.objeto_resumido(item.get("objeto")), "trecho_capacidade": (e["trecho"] or "")[:TRECHO_MAX] or None,
            "cnpj": cnpj, "empresa": nomes.get((cnpj or "")[:8])}


def _funil_vazio() -> dict:
    return {**{k: 0 for k in precos_servicos.ETAPAS}, "utilizaveis": 0}


def _contar(f: dict, e: dict) -> None:
    for k in precos_servicos.ETAPAS[: precos_servicos.ETAPAS.index(e["etapa"]) + 1]:
        f[k] += 1
    if e["utilizavel"]:
        f["utilizaveis"] += 1


def _agregados(obs: list[dict], n_min: int, compras_min: int) -> list[dict]:
    """Uma linha por (recorte, território, ano, forma, classe, faixa) com ao menos uma observação. Itens da mesma compra repetem texto e preço e não são
    observações independentes: `compras` e `maior_compra_parcela` (fração das observações que vem da compra com mais itens) mostram quando uma compra domina.
    A estatística só sai com n >= `n_minimo` e compras distintas >= `compras_minimo`; do contrário `sem_estatistica_por` diz qual faltou (`n` primeiro, se faltarem os dois)."""
    celulas: dict[tuple, list[dict]] = defaultdict(list)
    for o in obs:
        if o["ano"] is None or o["forma"] is None:
            continue
        terr = [("brasil", "BR")]
        if o["uf"]:
            terr += [("regiao", o["regiao"]), ("uf", o["uf"])]
        for recorte, t in terr:
            celulas[(recorte, t, o["ano"], o["forma"], o["classe"], o["faixa_capacidade"])].append(o)
    ordem_rec = {"brasil": 0, "regiao": 1, "uf": 2}
    ordem_faixa = {f["id"]: i for i, f in enumerate(precos_servicos.config()["faixas_capacidade"])}
    linhas = []
    for (recorte, t, ano, forma, classe, faixa), os_ in sorted(celulas.items(), key=lambda kv: (ordem_rec[kv[0][0]], kv[0][1], -kv[0][2], FORMAS.index(kv[0][3]), kv[0][4],
                                                                                                 ordem_faixa.get(kv[0][5], 99))):
        precos = [o["preco_mbps_mes"] for o in os_]
        esferas = Counter(o["esfera"] or "nao_informada" for o in os_)
        por_compra = Counter(o["id_compra"] for o in os_)
        linhas.append({"recorte": recorte, "territorio": t, "ano": ano, "forma": forma, "classe": classe, "faixa_capacidade": faixa, "n": len(precos),
                       "compras": len(por_compra), "maior_compra_parcela": round(max(por_compra.values()) / len(precos), 4), "esferas": dict(sorted(esferas.items())),
                       "sem_estatistica_por": "n" if len(precos) < n_min else ("compras" if len(por_compra) < compras_min else None),
                       "preco_mbps_mes": _estatistica(precos) if len(precos) >= n_min and len(por_compra) >= compras_min else None})
    return linhas


def calcular(doc: dict, nomes: dict[str, str]) -> tuple[list[dict], dict]:
    """(observações utilizáveis, resumo com funil, descartes e agregados). Função pura sobre o normalizado de `siasg_precos`."""
    cfg = precos_servicos.config()
    codigos = {int(k): v for k, v in (doc.get("codigos") or {}).items()} or siasg_precos.codigos()
    pncp = doc.get("pncp") or {}
    funil = _funil_vazio()
    por_codigo: dict[int, dict] = defaultdict(_funil_vazio)
    descartes: Counter = Counter()
    fora_por_classe: Counter = Counter()
    obs: list[dict] = []
    for _k, item in sorted((doc.get("itens") or {}).items(), key=lambda kv: kv[0]):
        e = precos_servicos.extrair(item)
        _contar(funil, e)
        _contar(por_codigo[int(item.get("codigo") or 0)], e)
        if e["descartado_por"]:
            descartes[e["descartado_por"]] += 1
            if e["descartado_por"] == "fora_da_faixa":
                fora_por_classe[e["classe"]] += 1
        if e["utilizavel"]:
            obs.append(_observacao(item, e, codigos.get(int(item.get("codigo") or 0)) or {}, pncp, nomes))
    obs.sort(key=lambda o: (_dec(o["data_compra"] or ""), o["id"]))
    resumo = {"funil": funil, "descartes": dict(sorted(descartes.items())), "fora_da_faixa_por_classe": dict(sorted(fora_por_classe.items())),
              "funil_por_codigo": [{"codigo_catser": c, "nome_catser": (codigos.get(c) or {}).get("nome"), **f} for c, f in sorted(por_codigo.items())],
              "observacoes": len(obs), "observacoes_por_forma": dict(sorted(Counter(o["forma"] or "nao_informada" for o in obs).items())),
              "observacoes_com_numero_pncp": sum(1 for o in obs if o["numero_pncp"]), "observacoes_com_nome": sum(1 for o in obs if o["empresa"]),
              "agregados": _agregados(obs, int(cfg["n_minimo"]), int(cfg["compras_minimo"]))}
    return obs, resumo


def _dec(d: str) -> str:
    """Chave de ordenação decrescente para data ISO."""
    return "".join(chr(0x7f - ord(ch)) for ch in d)


def _nomes_publicados(base: Path, date_str: str) -> dict[str, str]:
    """Nome da empresa por raiz de CNPJ, só do que o projeto já publicou: `contratos/operadoras.json.gz` (Receita, produto `contratos`) e, onde ele não traz, o SICI.
    Não abre o cadastro da Receita (perto de 2 GiB em memória, medido em 2026-12-05): fornecedor fora desses arquivos sai sem nome, com o CNPJ."""
    pub = published_path(base, date_str)
    nomes: dict[str, str] = {}
    sici = carregar_json_gz(pub / "sici_municipios.json.gz") or {}
    for m in (sici.get("municipios") or {}).values():
        for op in m.get("operadores") or []:
            c = str(op.get("cnpj") or "")
            if len(c) >= 8 and op.get("empresa"):
                nomes.setdefault(c[:8], op["empresa"])
    ops = carregar_json_gz(pub / "contratos" / "operadoras.json.gz") or {}
    nomes.update({r: o["nome"] for r, o in (ops.get("operadoras") or {}).items() if o.get("nome")})
    return nomes


def _indice_publicado(base: Path, date_str: str) -> Optional[pessoa_natural.Indice]:
    """Índice de pessoa natural já gravado em `published/<data>/interno/` (snapshot retropreenchido); no pipeline o manifesto aplica a regra a todo o publicado."""
    d = carregar_json_gz(autocontido.caminho(base, date_str, autocontido.PESSOA_NATURAL))
    return pessoa_natural.Indice.de_dict(d) if d else None


def publicar_precos_servicos(base: Path, date_str: str, log) -> dict:
    doc = carregar_json_gz(normalized_path(base, date_str, "summary") / "siasg_precos.json.gz")
    if not doc:
        log.info("siasg_precos.json.gz ausente: precos_servicos não gerado", date=date_str)
        return {}
    cfg = precos_servicos.config()
    obs, resumo = calcular(doc, _nomes_publicados(base, date_str))
    idx = _indice_publicado(base, date_str)
    if idx:
        obs = pessoa_natural.aplicar(obs, idx)
    ue = doc.get("ultima_execucao") or {}
    meta = {"snapshot_date": date_str, "generated_at": now_iso(), "nome": NOME, "coletado_em": doc.get("fetched_at"), "natureza": "inferido",
            "metodo_versao": precos_servicos.metodo_versao(),
            "fonte": {"nome": "Compras.gov.br (dados abertos), módulo de pesquisa de preço", "url": doc.get("fonte") or siasg_precos.FONTE_URL, "api": doc.get("api"),
                      "licenca": siasg.LICENCA, "consultado_em": (doc.get("fetched_at") or "")[:10] or date_str},
            "licenca": siasg.LICENCA, "metodo": precos_servicos.metadados(), "nao_afirma": list(NAO_AFIRMA),
            "unidade": "R$ por Mbps por mês (preço unitário homologado, sem correção monetária)"}
    coleta = {"inicio": doc.get("inicio"), "janela_dias": doc.get("janela_dias"), "releitura_completa_dias": doc.get("releitura_completa_dias"),
              "codigos": doc.get("codigos") or {}, "por_codigo": doc.get("por_codigo") or {},
              "ultima_execucao": {k: ue.get(k) for k in ("codigos_lidos", "codigos_relidos_inteiros", "itens", "compras", "compras_com_numero_pncp", "descartados_sem_cnpj",
                                                          "requisicoes_gastas", "parada", "bloqueio")}}
    destino = published_path(base, date_str) / "contratos"
    destino.mkdir(parents=True, exist_ok=True)
    _gravar(destino / "precos.json.gz", {**meta, "regioes": list(REGIOES), "formas": list(FORMAS), "faixas_capacidade": cfg["faixas_capacidade"], "n_minimo": cfg["n_minimo"], "compras_minimo": cfg["compras_minimo"],
                                         "coleta": coleta, **resumo})
    _gravar(destino / "precos_observacoes.json.gz", {**meta, "ordem": "data da compra decrescente, depois o id do item", "observacoes": obs})
    log.info("precos_servicos written", date=date_str, observacoes=len(obs), lidos=resumo["funil"]["lidos"], agregados=len(resumo["agregados"]))
    return {"observacoes": len(obs), "lidos": resumo["funil"]["lidos"], "agregados": len(resumo["agregados"])}


def _gravar(destino: Path, doc: dict) -> None:
    """Escrita atômica: grava ao lado e troca."""
    tmp = destino.with_name(destino.name + ".tmp")
    try:
        gravar_json_gz(tmp, doc)
        tmp.replace(destino)
    finally:
        if tmp.exists():
            tmp.unlink()


def datas_para_retropreencher(base: Path) -> list[str]:
    """Datas publicadas que têm o normalizado de `siasg_precos` e ainda não têm o arquivo. Aditivo: nada do que já existe é tocado."""
    raiz = base / "published"
    return sorted(d.name for d in raiz.iterdir() if d.is_dir() and not d.name.startswith("_") and (d / "manifest.json").exists()
                  and (normalized_path(base, d.name, "summary") / "siasg_precos.json.gz").exists() and not (d / ARQUIVO).exists()) if raiz.is_dir() else []


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Preço homologado de links em contratações públicas do Compras.gov.br, por classe, faixa de capacidade, território e ano")
    p.add_argument("--date", default=None)
    p.add_argument("--force", action="store_true", help="aceito por compatibilidade com o executor; o produto é sempre recalculado")
    p.add_argument("--retropreencher", action="store_true", help="gera os arquivos nas datas já publicadas que têm o normalizado e ainda não os têm (aditivo)")
    a = p.parse_args(argv)
    log = configure_logging()
    base = data_dir()
    datas = datas_para_retropreencher(base) if a.retropreencher and not a.date else [a.date or today_str()]
    falhou = False
    for d in datas:
        try:
            publicar_precos_servicos(base, d, log)
        except Exception:
            log.exception("falha no cálculo dos preços de serviços", date=d)
            falhou = True
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
