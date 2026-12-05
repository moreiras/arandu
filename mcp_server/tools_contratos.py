# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Tools de contratos públicos do MCP: `operadora_contratos` e `uf_contratos`.

Mesma fonte da rota `/contratos/operadoras/{cnpj}` (`api.services.contratos` sobre `contratos/operadoras.json.gz`). Resultados de itens do Compras.gov.br, não contratos assinados nem pagamentos.
`uf_contratos` lê `contratos/servicos.json.gz` e `contratos/ufs.json.gz` (`api.services.contratos_servicos`), as mesmas rotas `/contratos/servicos` e `/contratos/ufs/{uf}`.
"""
from __future__ import annotations

from typing import Optional

from api.services import contratos as ctr
from api.services import contratos_servicos as cs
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


@mcp.tool()
def uf_contratos(uf: Optional[str] = None, limit: int = 25, offset: int = 0, date: Optional[str] = None) -> dict:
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
    """
    d = _resolve(date)
    nac = _store.contratos_servicos_doc(d)
    if not nac:
        raise ValueError(f"Contratações por classe de serviço não publicadas no snapshot {d}.")
    base = {"snapshot_date": d, "natureza": nac.get("natureza"), "fonte": (nac.get("fonte") or {}).get("nome"), "consultado_em": (nac.get("fonte") or {}).get("consultado_em"),
            "nota_cobertura": _NOTA, "cobertura": nac.get("cobertura"), "classificador": cs.medida_do_classificador(nac.get("classificacao"))}
    if not uf:
        r = cs.nacional(nac)
        return {**base, **{k: r[k] for k in ("nacional", "por_classe", "marcadores", "por_regiao", "por_uf")}}
    doc = _store.contratos_ufs_doc(d)
    if not doc:
        raise ValueError(f"Fornecedores de telecom por UF não publicados no snapshot {d}.")
    try:
        r = cs.uf(doc, cs.sigla(uf), max(1, min(limit, 300)), max(0, offset))
    except EmpresasErro as e:
        raise ValueError(e.mensagem)
    return {**base, **{k: r[k] for k in ("uf", "regiao", "resumo", "fornecedores", "total_fornecedores", "limit", "offset", "grupos", "ordem", "criterio_fornecedor")}}
