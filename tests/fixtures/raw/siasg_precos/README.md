# siasg_precos — respostas da API de dados abertos do Compras.gov.br, módulo de pesquisa de preço (SINTÉTICO)

Origem do formato: `https://dadosabertos.compras.gov.br/modulo-pesquisa-preco/3_consultarServico` e
`/modulo-contratacoes/2.1_consultarItensContratacoes_PNCP_14133_Id`, conferido em 2026-12-06 (documento OpenAPI `/v3/api-docs` e respostas reais lidas só para
conferir nomes e tipos dos campos). Os `.json` desta pasta são **inventados**: CNPJs fictícios (raízes 11222333 e 77888999, com dígitos verificadores válidos), um
fornecedor pessoa física com CPF fictício (52998224725, que nunca entra), nomes de fornecedor, unidades, órgãos, valores e textos arbitrários. Nenhum registro real foi
copiado; só a forma dos campos segue a API (paginação com `totalRegistros`/`totalPaginas`/`paginasRestantes`, números, datas com hora, `idCompra` de 17 dígitos e um com 16,
sem o zero à esquerda da UASG, como a API devolve em parte dos registros).

- `precos_26484_1.json` e `precos_26484_2.json`: duas páginas do código 26484 (compra firme e registro de preço, unidades "FIXO MENSAL", "MEGA BITS/SEGUNDO" e "UNIDADE",
  um fornecedor pessoa física).
- `precos_vazio.json`: código sem registro no período.
- `pncp_99000105000012026.json`: resposta do `2.1` com o número de controle do PNCP da compra.

Gerados por um script fora do repositório; licença dos dados reais: a avaliação está em `catalog/sources/siasg_precos.yaml`.
