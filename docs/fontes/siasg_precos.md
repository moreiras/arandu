<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Compras.gov.br (pesquisa de preço) — preços homologados de serviços de telecomunicações por código do catálogo

`siasg_precos` · tipo **bruta** · ativa

Itens de compra com preço unitário homologado de 21 códigos do catálogo de serviços (CATSER) de telecomunicações (links por cabo, rádio e satélite, banda larga do STFC, Internet, linha dedicada, telefonia móvel, taxa de instalação e infraestrutura; lista em `config/siasg_precos.yaml`), lidos no módulo de pesquisa de preço da API de dados abertos do Compras.gov.br. A primeira leitura de cada código vai desde 2021-01-01; as seguintes leem as compras dos últimos 120 dias e, a cada 30 dias, o código inteiro de novo, porque a API não filtra por data de atualização. Por item: compra (`idCompra` com 17 dígitos), forma (compra firme ou registro de preço), modalidade (só o código), unidade, quantidade, preço unitário, CNPJ do fornecedor, unidade de compra, órgão, município e UF do órgão, poder, esfera, datas da compra e do resultado, objeto e descrição detalhada inteiros. Em segundo plano, o número de controle do PNCP de cada compra. Só fornecedor pessoa jurídica; o nome do fornecedor não é guardado.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.siasg_precos.collect` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | continua |
| Coleta hoje → alvo | diaria → diaria |
| Frescor máximo | 10d |
| Chaves | `cnpj`, `ibge` |
| Entradas | `curada_siasg_precos`, `curada_precos_servicos` |
| Amostra de teste | `tests/fixtures/raw/siasg_precos/` |

## Origem e licença

- **URL:** https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico
- **Formato:** JSON (API Spring; `resultado`, `totalRegistros`, `totalPaginas`, `paginasRestantes`); sem chave. `codigoItemCatalogo` obrigatório, `dataCompraInicio/Fim` sem limite de período (uma janela de 2019 a 2026 funcionou em 2026-12-06), páginas de 10 a 500 itens. Sem filtro por data de atualização. O número de controle do PNCP vem de `/modulo-contratacoes/2.1_consultarItensContratacoes_PNCP_14133_Id?tipo=idCompra` (uma linha por situação do item; nem toda compra tem).
- **Licença:** Dados abertos pela Lei 12.527/2011 (LAI) e pela Lei 14.133/2021 (art. 174, PNCP); sem licença nominal publicada. Decisão do mantenedor (2026-11-10), a mesma de `siasg_contratos`
- **Uso comercial:** `permitido`
- **Termos:** https://www.gov.br/compras/pt-br/cidadao/compras-publicas-dados-abertos
- **Evidência / ressalvas:** Mesmo host e mesma avaliação de licença de `siasg_contratos`. Medição de 2026-12-06 (59 GET, pausa acima de 1 s): sem chave, sem desafio, latência de 0,14 a 7,3 s por página de 500; volume de 2026 de 0 a 1.400 itens por código; o histórico começa em dezembro de 2021; o resultado sai até 128 dias depois da compra (P90 ~35 dias); 5,7% dos `idCompra` vêm com 16 dígitos (sem o zero à esquerda da UASG) e são completados; 100% dos fornecedores lidos tinham CNPJ de 14 dígitos. Coletor com pausa de 1,1 s, uma requisição por vez; HTTP 403, 429 repetido ou resposta que não é JSON encerram a rodada na hora (código 3), sem contornar.

## Saídas

- **Normalizado (normalized/):** `summary/siasg_precos.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `itens[id]` | dict | Item de compra (`idItemCompra`): compra (`idCompra` com 17 dígitos), número do item, forma (SISPP compra firme, SISRP registro de preço), código da modalidade, critério, código do catálogo, descrição do código, unidade e sigla, quantidade, preço unitário homologado (R$), maior desconto, CNPJ do fornecedor, unidade de compra (código e nome), órgão (código e nome), município (IBGE e nome) e UF do órgão, poder, esfera, datas da compra e do resultado, objeto e descrição detalhada inteiros, última atualização e data da leitura. | Lista branca (`core.siasg_precos.item_compacto`); fornecedor sem CNPJ de 14 dígitos é descartado e contado; o nome do fornecedor não é guardado. Mescla por `idItemCompra`; na releitura completa terminada, item que a fonte não devolve mais sai. | precos_servicos → contratos/precos_observacoes.json.gz#observacoes |
| `pncp[idCompra]` | dict | Número de controle da compra no PNCP e a data da consulta (`numero` vazio = a consulta não trouxe número). | Um GET por compra, com o orçamento que sobra, primeiro as compras com observação utilizável; sem número, só volta a ser consultada depois de 30 dias. | precos_servicos → contratos/precos_observacoes.json.gz#observacoes |
| `por_codigo / codigos / ultima_execucao` | dict | Por código: data da última leitura, da última releitura completa, início da janela e total da consulta; nome e grupo dos códigos; medição da última rodada (códigos lidos, itens novos, alterados e removidos, descartados sem CNPJ, consultas ao PNCP, requisições, segundos, motivo da parada). | — | precos_servicos → contratos/precos.json.gz#coleta |

## Limites

Só compras realizadas no sistema Compras.gov.br, e só os 21 códigos da lista: serviço comprado com outro código não aparece. O município é o do órgão comprador, não o do local de entrega. Registro de preço (SISRP) é preço registrado, não despesa. A modalidade vem só como código (o rótulo é inferido). O número de controle do PNCP falta em parte das compras.

## Retenção

- **normalizado:** 52 semanas

## Quem usa

- **Produtos:** `precos_servicos`

## Pendências (nao_verificado)

- Cadência: coleta diária no pipeline (não na trilha contínua). Depois da carga inicial (~50 requisições para todos os códigos desde 2021), cada rodada lê ~25 páginas na janela de 120 dias, ~50 na releitura completa de cada código a cada 30 dias e até 150 consultas ao PNCP, num orçamento de 400 requisições (menos de 10 minutos com 1,1 s de pausa). É pouco para a trilha contínua, que existe para rodízios de horas, e o produto `precos_servicos` depende dela no mesmo dia. O lock por destino serializa com `siasg_contratos`, que usa o mesmo host.
- Medir o pico de memória e o tempo da primeira carga completa (desde 2021) no worker e ajustar `memoria_mb`.
