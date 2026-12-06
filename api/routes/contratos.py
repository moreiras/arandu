# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""
Contratos públicos de operadoras (Compras.gov.br, Lei 14.133).

  * `GET /contratos/operadoras/{cnpj}` — resultados de itens do Compras.gov.br (também publicados no PNCP) para a raiz do CNPJ: valor, órgãos, UF, ano, esfera e contratações recentes.
  * `GET /contratos/municipios/{ibge}` — operadoras com contratação de órgão sediado no município.
  * `GET /contratos/resumo?uf=` — cobertura do rodízio e totais por ano, UF, esfera e classe de serviço.
  * `GET /contratos/servicos` — contratações por classe de serviço, região e UF (nacional).
  * `GET /contratos/ufs/{uf}` — uma UF: resumo, fornecedores de telecom (página) e grupos econômicos.
  * `GET /contratos/precos` — preço homologado por Mbps por mês: método, funil e agregados (classe, faixa de capacidade, território, ano, forma).
  * `GET /contratos/precos/observacoes` — as observações (uma por item), por data da compra, sem ordenação por preço nem por fornecedor.

Registro de resultado publicado, não contrato assinado nem pagamento; sem ranking de fornecedor; ausência não é zero (rodízio: cada raiz tem a data da sua leitura).
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Request

from api.services import contratos as s
from api.services import contratos_servicos as cs
from api.services import precos_servicos as ps
from api.services.empresas import EmpresasErro

router = APIRouter()


def _doc(request: Request, date: Optional[str], qual: str) -> dict:
    store = request.app.state.store
    d = store.resolve_date(date)
    if d is None:
        raise HTTPException(404, "Nenhum snapshot disponível")
    doc = getattr(store, f"contratos_{qual}_doc")(d)
    if not doc:
        raise HTTPException(404, f"Contratos públicos não publicados no snapshot {d}.")
    return doc


@router.get(
    "/contratos/operadoras/{cnpj}",
    summary="Contratos públicos (Compras.gov.br) de uma operadora, pela raiz do CNPJ",
    description="""
Resultados de itens de contratação da Lei 14.133 realizados no sistema Compras.gov.br (cada contratação lida também está publicada no PNCP) em que a raiz do CNPJ é a fornecedora: itens, contratações, órgãos, **valor homologado** (sem os itens
cancelados, contados à parte), séries por ano, UF e esfera, órgãos principais e as 20 contratações mais recentes. Aceita a raiz (8 dígitos) ou o CNPJ completo.

Cada linha é um resultado publicado, não um contrato assinado nem um pagamento. A cobertura é só a do sistema Compras.gov.br (órgãos federais e os estaduais e municipais que o usam): contratação publicada no PNCP por outra plataforma não aparece. A coleta consulta só o CNPJ de matriz e roda em rodízio de dias: `lida_em` e `idade_dias` dizem quando a raiz foi lida e
`cobertura` quanto do universo já foi. `resultado = sem_resultado_na_consulta` quer dizer que a raiz foi lida e o Compras.gov.br não devolveu item (com a data); 404 quer dizer "ainda sem leitura", não "sem contratos".
Esfera, município e objeto só existem para as contratações já detalhadas. Dados abertos pela LAI e pela Lei 14.133, sem licença nominal publicada (`licenca`).
""",
)
def contratos_operadora(request: Request, cnpj: str, date: Optional[str] = Query(None)) -> dict:
    doc = _doc(request, date, "operadoras")
    try:
        return s.operadora(doc, s.raiz_do_cnpj(cnpj))
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


@router.get(
    "/contratos/municipios/{ibge}",
    summary="Operadoras com contratação de órgão sediado no município (Compras.gov.br)",
    description="""
Para um município (código IBGE de 7 dígitos), contratações, itens e valor homologado das operadoras cujo contratante é um órgão **sediado** no município, e as até 20 operadoras de maior valor registrado.
O município é o do órgão comprador (detalhe da contratação ou unidade de compra), **não o local de entrega** do serviço, e a ordem é por valor numa leitura parcial (rodízio): não é ranking de mercado nem
prova de que a operadora atende o município. 404 quer dizer "sem contratação nas leituras", não "sem contratação".
""",
)
def contratos_municipio(request: Request, ibge: str, date: Optional[str] = Query(None)) -> dict:
    doc = _doc(request, date, "municipios")
    try:
        return s.municipio(doc, ibge)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


@router.get(
    "/contratos/resumo",
    summary="Contratos públicos de operadoras: cobertura do rodízio e totais por ano, UF e esfera",
    description="""
Cobertura da coleta (raízes lidas e sem leitura, datas da leitura mais antiga e mais recente, contratações detalhadas) e totais do que foi lido, por ano, UF e esfera (como informada na fonte). Sem ranking de
fornecedor. A soma só inclui o que já foi lido: raiz sem leitura não entra como zero. `uf` restringe ao total da UF do órgão.
""",
)
def contratos_resumo(request: Request, uf: Optional[str] = Query(None, description="UF (sigla) do órgão"), date: Optional[str] = Query(None)) -> dict:
    doc = _doc(request, date, "resumo")
    try:
        return s.resumo(doc, uf)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


@router.get(
    "/contratos/servicos",
    summary="Contratações do poder público por classe de serviço, região e UF (Compras.gov.br)",
    description="""
Contagens de contratações realizadas no sistema Compras.gov.br por **classe de serviço** do objeto (`por_classe`), com o recorte `nacional` em `telecom`, `conectividade`, `fora_telecom` e `nao_classificada`
(contratações, itens, órgãos, fornecedores, grupos econômicos e `grupos_fortes`, valor homologado e valor mediano por contratação), os `marcadores` (proteção contra DDoS, BGP ou sistema autônomo no objeto),
`por_regiao` e `por_uf` (conectividade). Sem `linhas`; a tabela plana classe × UF × esfera sai com `linhas=1`.

**Inferido, contagem de contratações, não participação de mercado.** A classe vem de regra automática sobre o texto do objeto; `classificacao.avaliacao` traz a medição do classificador em amostra
(acurácia da classe, precisão e revocação de telecom e de conectividade). A cobertura é só a do Compras.gov.br (contratação publicada no PNCP por outra plataforma não aparece) e parcial (rodízio): `cobertura`
diz quantas raízes de CNPJ do universo de telecom já foram lidas. Só dados e comparações, sem juízo sobre fornecedor ou órgão. Snapshot sem o arquivo: 404 (204 com `?opcional=1`).
""",
)
def contratos_servicos(
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD)."),
    linhas: bool = Query(False, description="Inclui `linhas`, a tabela plana classe × UF × esfera."),
) -> dict:
    return cs.nacional(_doc(request, date, "servicos"), linhas)


@router.get(
    "/contratos/ufs/{uf}",
    summary="Fornecedores de telecom e grupos nas contratações do poder público de uma UF (Compras.gov.br)",
    description="""
Para uma UF (sigla, maiúsculas ou minúsculas), o `resumo` das contratações de telecomunicações de órgãos da UF (por classe de serviço e por esfera), os `fornecedores` (raiz de CNPJ com ao menos uma contratação de telecom
de órgão da UF; `cnpj`, `empresa`, `grupo_id`, `vinculo_provavel`, `asns`, `ptts`, `acessos_uf`, contagens, esferas, classes e marcadores) e os `grupos` econômicos com mais de um fornecedor ou membro (`fortes` repete as contagens só com
vínculo de grau forte). A ordem dos fornecedores é a publicada (`ordem`: alfabética pelo nome da empresa), **não é ranking**. `total_fornecedores` é o total da UF; `limit` e `offset` paginam.

Inferido; contagem de contratações realizadas no Compras.gov.br, não participação de mercado nem prova de que o fornecedor atende a UF. O órgão é o da UF do comprador, não o local de entrega. Titular pessoa natural
(empresário individual, MEI) sai pelo nome público. Até 100 fornecedores por página (`limit`), sem `offset`, sem login; mais que isso exige login. UF sem contratação nas leituras: 404 (204 com `?opcional=1`).
""",
)
def contratos_uf(
    request: Request,
    uf: str,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD)."),
    limit: int = Query(100, ge=1, le=500, description="Fornecedores por página (até 100 sem login)."),
    offset: int = Query(0, ge=0, description="Fornecedores a pular (qualquer valor acima de 0 exige login)."),
) -> dict:
    try:
        sig = cs.sigla(uf)
        return cs.uf(_doc(request, date, "ufs"), sig, limit, offset)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


_PRECO_AVISO = """
**Preço homologado em contratações públicas realizadas no Compras.gov.br**, extraído por regra do texto do item (capacidade, prazo e papel da quantidade); a precisão da extração, medida em amostra rotulada, está em
`metodo.avaliacao`. É o preço unitário registrado nessas compras, em R$ por Mbps por mês, sem correção monetária; prazo, nível de serviço, última milha, instalação e impostos podem estar embutidos
(`nao_afirma`). A UF é a do órgão comprador, não a da entrega. Só os códigos de serviço do catálogo listados em `coleta`; compra feita em outra plataforma não aparece.
"""


@router.get(
    "/contratos/precos",
    summary="Preço homologado por Mbps por mês em contratações públicas do Compras.gov.br: método, funil e agregados",
    description=_PRECO_AVISO + """
Devolve os metadados (`metodo`, `nao_afirma`, `unidade`, `fonte`, `coleta`, `n_minimo`, `compras_minimo`), o `funil` (registros lidos até utilizáveis), os `descartes` por motivo e os `agregados` do recorte pedido
(`recorte`: `brasil`, o padrão, `regiao` ou `uf`; `territorio`: `BR`, a região ou a sigla da UF). Cada agregado é uma célula de classe de serviço × faixa de capacidade × ano × forma (`compra_firme` ou
`registro_de_preco`, que não se misturam), com `n` observações, `compras` distintas, `maior_compra_parcela` e `esferas`; `preco_mbps_mes` (mínimo, quartis, mediana e máximo; **nunca média**) só existe com
`n` ≥ `n_minimo` e `compras` ≥ `compras_minimo`; do contrário é nulo e `sem_estatistica_por` diz qual faltou (`n` ou `compras`). Sem ranking de fornecedor nem ordenação por preço.

Inferido. Snapshot sem o arquivo: 404 (204 com `?opcional=1`).
""",
)
def contratos_precos(
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD)."),
    recorte: str = Query("brasil", pattern="^(brasil|regiao|uf)$", description="`brasil`, `regiao` ou `uf`."),
    territorio: Optional[str] = Query(None, description="`BR`, a região (ex.: `Sudeste`) ou a sigla da UF, conforme o recorte."),
    classe: Optional[str] = Query(None, description="Classe de serviço (ex.: `internet_dedicada`, `banda_larga`, `satelite`)."),
    faixa: Optional[str] = Query(None, description="Faixa de capacidade (`ate_10`, `de_10_a_50`, … ver `faixas_capacidade`)."),
    forma: Optional[str] = Query(None, description="`compra_firme` ou `registro_de_preco`."),
    ano: Optional[int] = Query(None, ge=2000, le=2100, description="Ano da compra."),
) -> dict:
    try:
        return ps.agregados(_doc(request, date, "precos"), recorte=recorte, territorio=territorio, classe=classe, faixa=faixa, forma=forma, ano=ano)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)


@router.get(
    "/contratos/precos/observacoes",
    summary="Observações de preço homologado por Mbps por mês em contratações públicas do Compras.gov.br",
    description=_PRECO_AVISO + """
Uma linha por item de compra com preço utilizável: ids da compra e do PNCP, data, UF e município do órgão, esfera, modalidade, forma, classe, capacidade (Mbps), faixa, papel da quantidade, prazo, mensalidade,
`preco_mbps_mes`, a regra aplicada, os valores da fonte, o `objeto` resumido, o `trecho_capacidade` e o `cnpj` e a `empresa` do fornecedor (titular pessoa natural sai pelo nome público). A ordem é a do arquivo,
**data da compra decrescente e depois o id**, sem opção de ordenar por preço nem por fornecedor; `total` é o do filtro. Filtros: `uf`, `regiao`, `classe`, `faixa`, `forma`, `ano`.

Inferido. Até 100 linhas por página (`limit`), sem `offset`, sem login; mais que isso exige login. Snapshot sem o arquivo: 404 (204 com `?opcional=1`).
""",
)
def contratos_precos_observacoes(
    request: Request,
    date: Optional[str] = Query(None, description="Data do snapshot (YYYY-MM-DD)."),
    uf: Optional[str] = Query(None, description="Sigla da UF do órgão comprador."),
    regiao: Optional[str] = Query(None, description="Região do órgão comprador (ex.: `Sudeste`)."),
    classe: Optional[str] = Query(None, description="Classe de serviço."),
    faixa: Optional[str] = Query(None, description="Faixa de capacidade."),
    forma: Optional[str] = Query(None, description="`compra_firme` ou `registro_de_preco`."),
    ano: Optional[int] = Query(None, ge=2000, le=2100, description="Ano da compra."),
    limit: int = Query(50, ge=1, le=500, description="Linhas por página (até 100 sem login)."),
    offset: int = Query(0, ge=0, description="Linhas a pular (qualquer valor acima de 0 exige login)."),
) -> dict:
    try:
        return ps.observacoes(_doc(request, date, "precos_observacoes"), limit, offset, uf=uf, regiao=regiao, classe=classe, faixa=faixa, forma=forma, ano=ano)
    except EmpresasErro as e:
        raise HTTPException(e.status, e.mensagem)
