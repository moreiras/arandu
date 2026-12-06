# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tools de contratos públicos do MCP: `operadora_contratos`, `uf_contratos` e `uf_precos_contratos`.

As duas últimas têm o argumento `origem`: `compras_gov` (padrão) lê os arquivos do Compras.gov.br e `pncp` os do PNCP (`contratos/pncp_*.json.gz`, as rotas `/contratos/pncp/...`).

Mesma fonte da rota `/contratos/operadoras/{cnpj}` (`api.services.contratos` sobre `contratos/operadoras.json.gz`). Resultados de itens do Compras.gov.br, não contratos assinados nem pagamentos.
`uf_contratos` lê `contratos/servicos.json.gz` e `contratos/ufs.json.gz` (`api.services.contratos_servicos`), as mesmas rotas `/contratos/servicos` e `/contratos/ufs/{uf}`.
`uf_precos_contratos` lê `contratos/precos.json.gz` e `contratos/precos_observacoes.json.gz` (`api.services.precos_servicos`), as mesmas rotas `/contratos/precos` e `/contratos/precos/observacoes`.
"""
from __future__ import annotations

from typing import Optional

from api.services import contratos as ctr
from api.services import contratos_servicos as cs
from api.services import precos_servicos as ps
from api.services.empresas import EmpresasErro
from mcp_server.contexto import _resolve, _store, mcp


@mcp.tool()
def operadora_contratos(cnpj: str, date: Optional[str] = None) -> dict:
    """Contratos públicos de uma operadora (raiz do CNPJ): resultados de itens da Lei 14.133 realizados no sistema Compras.gov.br (órgãos federais e os estaduais e municipais que o usam; contratação publicada no PNCP por outra plataforma não aparece) com valor homologado, órgãos, UF, ano, esfera, a quebra por classe de serviço (`por_classe`, `telecom`, `conectividade`; inferida) e as 20 contratações mais recentes.

    É resultado publicado, NÃO contrato assinado nem pagamento. Coleta em rodízio e só do CNPJ de matriz: leia `lida_em`/`idade_dias` e `cobertura`. `resultado=sem_resultado_na_consulta` = lida e sem item (com a data);
    `resultado=sem_leitura` = ainda sem leitura, NÃO "sem contratos". Esfera, município (do órgão, não da entrega) e objeto só nas contratações detalhadas. Sem ranking. Cite a fonte, a data da leitura e o snapshot.

    Args:
        cnpj: Raiz (8 dígitos) ou CNPJ completo, com ou sem pontuação.
        date: Data do snapshot (YYYY-MM-DD). Omita para o mais recente.
    """
    d = _resolve(date)
    doc = _store.contratos_operadoras_doc(d)
    if not doc:
        raise ValueError(f"Contratos públicos não publicados no snapshot {d}.")
    try:
        return ctr.operadora(doc, ctr.raiz_do_cnpj(cnpj))
    except EmpresasErro as e:
        if e.status == 404:          # "ainda sem leitura" é resposta, não falha da chamada
            from mcp_server.tools_financiamento import sem_registro
            return {**sem_registro(d, ctr.raiz_do_cnpj(cnpj), e.mensagem), "resultado": "sem_leitura"}
        raise ValueError(e.mensagem)


_NOTA = ("Só contratações realizadas no Compras.gov.br (não todo o PNCP), lidas em rodízio e só no CNPJ de matriz; são contagens de contratações, não participação de mercado nem valor pago; "
         "a UF é a do órgão comprador, não a da entrega; ausência não é zero.")


ORIGENS = ("compras_gov", "pncp")


def _origem(origem: str) -> bool:
    """`True` para o PNCP; valor que não seja uma das origens é erro da chamada."""
    o = (origem or "compras_gov").strip().lower()
    if o not in ORIGENS:
        raise ValueError(f"Origem inválida: use {' ou '.join(ORIGENS)}.")
    return o == "pncp"


_NOTA_PNCP = ("Contratações publicadas no PNCP, de todas as esferas e plataformas; histórico em construção (`cobertura.dias_publicacao`); homologada é a que tem ao menos um resultado de fornecedor pessoa jurídica; "
              "são contagens do que foi lido, não participação de mercado nem valor pago; a UF é a do órgão comprador, não a da entrega; ausência não é zero.")


@mcp.tool()
def uf_contratos(uf: Optional[str] = None, limit: int = 25, offset: int = 0, date: Optional[str] = None, origem: str = "compras_gov") -> dict:
    """Contratações do poder público por classe de serviço (INFERIDO por regra sobre o objeto; contagem, NÃO participação de mercado) e os fornecedores de telecom por UF, do Compras.gov.br.

    Sem `uf`: o resumo nacional (`nacional`: telecom, conectividade, fora_telecom, nao_classificada, com contratações, itens, órgãos, fornecedores, grupos, `grupos_fortes` e valor homologado),
    `por_classe`, `marcadores` (anti-DDoS, BGP ou sistema autônomo no objeto), `por_regiao` e `por_uf` (conectividade). Com `uf`: o `resumo` da UF (por classe e esfera), os `fornecedores`
    (raiz de CNPJ com contratação de telecom de órgão da UF; `cnpj`, `empresa`, `grupo_id`, `asns`, `ptts`, `acessos_uf`, contagens; ordem alfabética publicada, NÃO é ranking) em página
    (`total_fornecedores`, `limit`, `offset`) e os `grupos` econômicos com mais de um fornecedor (`fortes` = só vínculo forte). `classificador` resume a medição da regra (acurácia da classe, precisão
    e revocação de telecom e de conectividade). Titular pessoa natural sai pelo nome público; contatos não entram (operadora_contatos). Só dados e comparações, sem juízo sobre fornecedor ou órgão.

    Args:
        uf: Sigla da UF (ex.: "SP"). Omita para o resumo nacional.
        limit: Fornecedores por página (1..300; sem login ou chave, até 100).
        offset: Fornecedores a pular (acima de 0 só com login ou chave).
        date: Data do snapshot (YYYY-MM-DD). Omita para o mais recente.
        origem: "compras_gov" (padrão: contratações realizadas no Compras.gov.br, em rodízio) ou "pncp" (itens e resultados publicados no PNCP, de todas as plataformas; histórico em construção; sem `marcadores`, com `por_esfera`, `por_modalidade` e `por_ano`).
    """
    pncp = _origem(origem)
    d = _resolve(date)
    nac = (_store.contratos_pncp_servicos_doc if pncp else _store.contratos_servicos_doc)(d)
    if not nac:
        raise ValueError(f"Contratações por classe de serviço ({'PNCP' if pncp else 'Compras.gov.br'}) não publicadas no snapshot {d}.")
    base = {"snapshot_date": d, "natureza": nac.get("natureza"), "fonte": (nac.get("fonte") or {}).get("nome"), "consultado_em": (nac.get("fonte") or {}).get("consultado_em"),
            "nota_cobertura": _NOTA_PNCP if pncp else _NOTA, "cobertura": nac.get("cobertura"), "classificador": cs.medida_do_classificador(nac.get("classificacao"))}
    if pncp:
        base["origem"] = "pncp"
    if not uf:
        r = cs.nacional(nac, pncp=pncp)
        return {**base, **{k: r[k] for k in (("nacional", "por_classe", "por_regiao", "por_uf", "por_esfera", "por_modalidade", "por_ano") if pncp else ("nacional", "por_classe", "marcadores", "por_regiao", "por_uf"))}}
    doc = (_store.contratos_pncp_ufs_doc if pncp else _store.contratos_ufs_doc)(d)
    if not doc:
        raise ValueError(f"Fornecedores de telecom por UF ({'PNCP' if pncp else 'Compras.gov.br'}) não publicados no snapshot {d}.")
    try:
        r = cs.uf(doc, cs.sigla(uf), max(1, min(limit, 300)), max(0, offset), pncp=pncp)
    except EmpresasErro as e:
        raise ValueError(e.mensagem)
    return {**base, **{k: r[k] for k in ("uf", "regiao", "resumo", "fornecedores", "total_fornecedores", "limit", "offset", "grupos", "ordem", "criterio_fornecedor")}}


_NOTA_PRECOS = ("Preço homologado em contratações públicas realizadas no Compras.gov.br, extraído por regra do texto do item (precisão medida em `avaliacao`); prazo, SLA, última milha e impostos podem estar "
                "embutidos (`nao_afirma`); a UF é a do órgão comprador, não a da entrega; não é preço de mercado.")


_NOTA_PRECOS_PNCP = ("Preço homologado em itens de contratações publicadas no PNCP, de todas as esferas e plataformas (histórico em construção; `cobertura`), extraído por regra do texto do item; a medição da extração "
                     "(`avaliacao`) foi feita em registros do Compras.gov.br e não há medida para itens de outras plataformas (`avaliacao_universo`); prazo, SLA, última milha e impostos podem estar embutidos (`nao_afirma`); "
                     "a UF é a do órgão comprador, não a da entrega; não é preço de mercado.")


@mcp.tool()
def uf_precos_contratos(uf: Optional[str] = None, regiao: Optional[str] = None, classe: Optional[str] = None, faixa: Optional[str] = None, forma: Optional[str] = None, ano: Optional[int] = None,
                        observacoes: bool = False, limit: int = 25, offset: int = 0, date: Optional[str] = None, origem: str = "compras_gov") -> dict:
    """Preço homologado por Mbps por mês de links em contratações públicas do Compras.gov.br (INFERIDO por regra sobre o texto do item; NÃO é preço de mercado nem média), por classe de serviço, faixa de capacidade, território e ano.

    Sem `observacoes`: o `funil` (registros lidos até utilizáveis, `descartes` por motivo) e os `agregados` do recorte (Brasil; `regiao` ou `uf` trocam o recorte): `n`, `compras` distintas, `esferas` e
    `preco_mbps_mes` (mínimo, quartis, mediana, máximo; nunca média), que só existe com `n` ≥ `n_minimo` e `compras` ≥ `compras_minimo`; nulo, `sem_estatistica_por` diz qual faltou. Compra firme e
    registro de preço (que pode nunca ser contratado) não se misturam. Com `observacoes`: as linhas (uma por item, `cnpj` e `empresa` do fornecedor, preço por Mbps por mês, capacidade, prazo, regra), por
    data da compra decrescente, SEM o texto livre do objeto e do trecho (isso só na API); sem ordenar por preço nem por fornecedor; `total` é o do filtro. `avaliacao` é a precisão medida da extração
    (cerca de 1 observação em 10 pode não ser calculável). Titular pessoa natural sai pelo nome público. Só dados e comparações, sem juízo sobre fornecedor ou órgão.

    Args:
        uf: Sigla da UF do órgão comprador (ex.: "SP"). Não combina com `regiao`.
        regiao: Norte, Nordeste, Centro-Oeste, Sudeste ou Sul.
        classe: Classe de serviço (ex.: internet_dedicada, banda_larga, satelite).
        faixa: Faixa de capacidade (ate_10, de_10_a_50, de_50_a_100, de_100_a_300, de_300_a_1000, acima_de_1000).
        forma: compra_firme ou registro_de_preco.
        ano: Ano da compra.
        observacoes: Devolve as linhas em vez dos agregados.
        limit: Linhas ou agregados por página (1..100).
        offset: A pular (acima de 0 só com login ou chave).
        date: Data do snapshot (YYYY-MM-DD). Omita para o mais recente.
        origem: "compras_gov" (padrão) ou "pncp" (itens e resultados do PNCP, de todas as plataformas; a medição da extração foi feita só em registros do Compras.gov.br: não há medida para os de outras plataformas).
    """
    pncp = _origem(origem)
    d = _resolve(date)
    if uf and regiao:
        raise ValueError("Informe `uf` ou `regiao`, não os dois.")
    limit, offset = max(1, min(limit, 100)), max(0, offset)
    agg = (_store.contratos_pncp_precos_doc if pncp else _store.contratos_precos_doc)(d)
    if not agg:
        raise ValueError(f"Preços homologados de serviços ({'PNCP' if pncp else 'Compras.gov.br'}) não publicados no snapshot {d}.")
    base = {"snapshot_date": d, "natureza": agg.get("natureza"), "fonte": (agg.get("fonte") or {}).get("nome"), "consultado_em": (agg.get("fonte") or {}).get("consultado_em"), "nota": _NOTA_PRECOS_PNCP if pncp else _NOTA_PRECOS,
            "unidade": agg.get("unidade"), "metodo_versao": agg.get("metodo_versao"), "avaliacao": (agg.get("metodo") or {}).get("avaliacao"), "n_minimo": agg.get("n_minimo"),
            "compras_minimo": agg.get("compras_minimo"), "nao_afirma": agg.get("nao_afirma")}
    if pncp:
        base = {**base, "origem": "pncp", "avaliacao_universo": (agg.get("metodo") or {}).get("avaliacao_universo"), "cobertura": agg.get("cobertura"), "observacoes_por_plataforma": agg.get("observacoes_por_plataforma")}
    try:
        if observacoes:
            doc = (_store.contratos_pncp_precos_observacoes_doc if pncp else _store.contratos_precos_observacoes_doc)(d)
            if not doc:
                raise ValueError(f"Observações de preço não publicadas no snapshot {d}.")
            r = ps.observacoes(doc, limit, offset, uf=uf, regiao=regiao, classe=classe, faixa=faixa, forma=forma, ano=ano, sem_texto_livre=True, pncp=pncp)
            return {**base, **{k: r[k] for k in ("ordem", "filtros", "total", "limit", "offset", "observacoes")}}
        recorte, terr = ("uf", uf) if uf else (("regiao", regiao) if regiao else ("brasil", None))
        r = ps.agregados(agg, recorte=recorte, territorio=terr, classe=classe, faixa=faixa, forma=forma, ano=ano, pncp=pncp)
    except EmpresasErro as e:
        raise ValueError(e.mensagem)
    return {**base, **{k: r[k] for k in ("funil", "descartes", "filtros", "total_agregados")}, "limit": limit, "offset": offset, "agregados": r["agregados"][offset:offset + limit]}
