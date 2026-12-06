<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# PNCP — contratações de telecom publicadas e com recebimento de propostas em aberto (trilha contínua)

`pncp_contratacoes` · tipo **bruta** · ativa

Contratações publicadas no PNCP (Portal Nacional de Contratações Públicas, Lei 14.133), lidas pela API pública de consulta em rodadas diárias da trilha contínua, com orçamento de tempo (150 minutos) e de requisições. Duas frentes: (1) leitura incremental por data de publicação, dia a dia, por modalidade (pregão eletrônico e presencial, dispensa, concorrência eletrônica e presencial, credenciamento e inexigibilidade), consulta nacional com queda para UF a UF quando a nacional falha; (2) reconciliação pela consulta de contratações com recebimento de propostas em aberto, em rodízio de fatias (modalidade × UF, ou modalidade nacional), a de leitura mais antiga primeiro, que faz a carga das que já estavam em aberto e vê suspensão, revogação e prorrogação. O objeto de cada contratação lida é classificado por regra (`core.contratos_classes`); só as de telecomunicações são guardadas, com os campos de uma lista branca (órgão, unidade, modalidade, objeto, valores, datas, situação, link do sistema de origem), e das demais ficam só contagens. A rota não traz fornecedor. Ao fim de cada rodada, o estado atual vai para `cache/licitacoes/abertas_atual.json.gz` (`core.licitacoes_abertas`).

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.pncp_contratacoes.collect` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | continua |
| Coleta hoje → alvo | diaria → diaria |
| Frescor máximo | 3d |
| Chaves | `cnpj`, `ibge`, `uf` |
| Entradas | `curada_contratos_classes` |
| Amostra de teste | `tests/fixtures/raw/pncp_contratacoes/` |

## Origem e licença

- **URL:** https://pncp.gov.br/api/consulta/v1/contratacoes/proposta
- **Formato:** JSON (`data[]`, `totalRegistros`, `totalPaginas`, `numeroPagina`, `paginasRestantes`, `empty`; sem registros, HTTP 204 sem corpo); sem chave. `/contratacoes/proposta`: `dataFinal` (AAAAMMDD, limita o encerramento das propostas) e `pagina` obrigatórios, filtros `codigoModalidadeContratacao`, `uf`, `codigoMunicipioIbge`, `cnpj`; `/contratacoes/publicacao`: `dataInicial`, `dataFinal` e `codigoModalidadeContratacao` obrigatórios. `tamanhoPagina` de 10 a 50 (100 dá HTTP 400). Sem filtro por texto. Datas sem fuso, do horário de Brasília.
- **Licença:** Dados abertos pela Lei 12.527/2011 (LAI) e pela Lei 14.133/2021 (art. 174, PNCP); sem licença nominal publicada. Decisão do mantenedor (2026-11-10, Compras.gov.br), estendida ao PNCP em 2026-12-05
- **Uso comercial:** `permitido`
- **Termos:** https://www.gov.br/pncp/pt-br
- **Evidência / ressalvas:** Decisão do mantenedor (2026-12-05): estende-se ao PNCP a decisão de 2026-11-10 registrada em `siasg_contratos`: dados abertos pela LAI e pelo art. 174 da Lei 14.133, sem licença nominal publicada, tratados como abertos com crédito à fonte; não é parecer jurídico. Medição de 2026-12-06 (118 GET e mais 4 sondas, uma por vez, pausa de 3 s): sem chave, sem `robots.txt` (404), sem cabeçalho de limite de taxa, só IPv4 observado; latência de 5 a 43 s por página (média 22 s), HTTP 500/504 esporádicos, uma resposta que demorou 400 s e reset de conexão ocasional. Sem filtro de UF, a consulta de propostas em aberto falhou para pregão eletrônico (500), dispensa (500) e inexigibilidade (504) com horizonte de 60 dias; a de pregão eletrônico respondeu (6.401 registros, 129 páginas, 21 s) com horizonte de 4 dias. Por data de publicação, nacional, 2026-12-04: pregão eletrônico 1.569 registros em 32 páginas (8,6 s), dispensa 2.516 em 51 páginas (5,1 s). Por data de atualização (`/contratacoes/atualizacao`), pregão eletrônico em 2026-12-04: 5.262 registros em 106 páginas, a maioria de compras já encerradas; não é usada. Coletor com User-Agent identificado, uma requisição por vez (lock do host no executor), pausa de 2 s, prazo TOTAL de 120 s por requisição; HTTP 403 ou 429, ou resposta que não é JSON, encerram a rodada na hora (código 3), sem contornar.

## Saídas

- **Normalizado (normalized/):** `summary/pncp_contratacoes.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `contratacoes[numero_controle]` | dict | Contratação de telecomunicações (classe principal de telecom pelo classificador por regras): número de controle do PNCP, ano e sequencial da compra, CNPJ e razão social do órgão, esfera e poder, UF, município e código IBGE da unidade, nome da unidade, modalidade (código e nome), modo de disputa, SRP, objeto inteiro (só com os espaços normalizados), valor total estimado e homologado (zero vira ausente), datas de abertura e de encerramento do recebimento de propostas, de publicação e de atualização (horário de Brasília, como na fonte), situação (código e nome), link do sistema de origem (só URL http ou https sem credencial), classe, classes e marcadores, `lida_em` (instante UTC da última leitura), `vista_em_aberto_em` (última vez em que apareceu na consulta de propostas em aberto), `ausente_da_consulta_em` (deixou de constar numa leitura completa da sua fatia) e `itens` (nulo: reservado para a etapa de itens e resultados). | Lista branca (`core.pncp.registro_compacto`): `informacaoComplementar`, `usuarioNome`, `processo`, fontes orçamentárias, sub-rogação e qualquer campo novo da fonte não são gravados. Registro que deixa de aparecer não é apagado: fica com a última situação conhecida e a data. Retenção: publicada nos últimos 400 dias, ou com encerramento das propostas ainda por vir. | licitacoes_abertas → licitacoes/abertas.json.gz#licitacoes; licitacoes_abertas → licitacoes/abertas.json.gz#suspensas |
| `fatias[chave]` | dict | Cada fatia de leitura (`publicacao:<modalidade>:<dia>:<UF ou BR>` e `proposta:<modalidade>:<UF ou BR>`): instante da última leitura completa (`lida_em`), da última tentativa, registros e páginas na fonte, progresso de uma leitura em curso, erro da última tentativa e as contagens do que foi lido (por modalidade, UF, esfera e classe, de telecom ou não). | A reconciliação lê primeiro a fatia sem leitura e depois a de leitura mais antiga; a fatia de publicação do dia corrente nunca fica completa e é retomada da última página. | licitacoes_abertas → licitacoes/abertas.json.gz#cobertura |
| `publicacao_inicio / modalidades_por_uf / parametros` | dict | Primeiro dia de publicação lido de cada modalidade, as modalidades cuja consulta nacional de propostas em aberto falhou e que estão sendo lidas UF a UF (desde quando) e os parâmetros da coleta (modalidades, horizonte, retenção, pausa, versão do classificador). | — | — |
| `ultima_execucao` | dict | Medição da rodada: início e fim, requisições, segundos, falhas por tipo, fatias completas por frente, fatias de propostas sem leitura e em curso, dias de publicação completos e pendentes, registros lidos e de telecom, novos, marcados como ausentes da consulta, retirados pela retenção, contagens por modalidade, UF, esfera e classe, e o motivo da parada. | — | licitacoes_abertas → licitacoes/abertas.json.gz#cobertura |

## Limites

Só o que foi publicado no PNCP; sem filtro por texto na fonte, então toda contratação das modalidades lidas é consultada e a seleção de telecom é feita por regra (erra; precisão do classificador medida em contratos do Compras.gov.br, não em editais em aberto). A consulta de propostas em aberto só devolve o que encerra até o horizonte (90 dias); uma varredura nacional completa leva cerca de 600 requisições (~4 h), então a reconciliação cobre o país em mais de uma rodada e cada fatia tem a própria idade. Valor estimado zero na fonte quer dizer não informado. O município é o da unidade do órgão comprador.

## Retenção

- **normalizado:** 2 versões (o estado da coleta vive no mais recente; as contratações guardadas têm retenção própria de 400 dias)

## Quem usa

- **Produtos:** `licitacoes_abertas`

## Pendências (nao_verificado)

- Medir a rodada real (requisições, minutos, pico de memória) nas primeiras execuções da trilha contínua e ajustar `tempo_max_min`, `requisicoes_max` e `memoria_mb`.
- Link do PNCP por contratação: o padrão do endereço da página do edital a partir do número de controle não foi confirmado nos dados (um único caso, que apontava para outra compra); por isso não é montado.
