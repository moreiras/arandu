# Gabarito do extrator de preço por Mbps (`siasg_precos`, `core/precos_servicos.py`)

`desenvolvimento.json` e `teste.json`: 115 registros cada do módulo de pesquisa de preço do Compras.gov.br (`3_consultarServico`), rotulados por leitura.
Campos de entrada: `idItemCompra`, `codigoItemCatalogo`, `descricaoItem`, `descricaoDetalhadaItem`, `objetoCompra`, `nomeUnidadeMedida`, `quantidade`,
`precoUnitario`, `forma`, `modalidade`, `estado`, `esfera`, `dataCompra`; mais `estrato` (`aleatorio` ou `reforco`) e `rotulo` (`capacidade_mbps`,
`varias_capacidades`, `papel_quantidade`, `meses`, `mensalidade`, `preco_mbps_mes`, `utilizavel`, `motivo_nao_utilizavel`, `servico`, `confianca`, `nota`).

- **Origem:** respostas reais lidas em 2026-12-06 (dado público). Universo de 2.380 itens com compra em 2026 nos códigos 26484, 26506, 26476, 26174 e 26522;
  120 sorteados e 110 de reforço (unidade ausente, "FIXO MENSAL", "UNIDADE", quantidades 1, 24, 30, 36, 60 e outras, texto sem capacidade, preço abaixo de
  R$ 5 e acima de R$ 100.000), semente fixa, divididos em duas metades estratificadas por estrato e código.
- **Sem fornecedor:** nem `niFornecedor` nem `nomeFornecedor`; os nomes de fornecedor (e um CNPJ) citados no texto do objeto foram trocados por
  "[fornecedor omitido]". 7 registros que citavam nome de pessoa física (homenagem em prédio, logradouro) ficaram de fora e foram repostos.
- **Rotulagem:** por leitura feita por um modelo de linguagem, registro a registro, em sessão separada do extrator e sem as regras dele. Não é revisão humana.
  Na dúvida, o rótulo é "não utilizável".
- **Uso:** as regras de `config/precos_servicos.yaml` foram escritas e ajustadas só com `desenvolvimento.json` e com a leitura de registros reais não rotulados (sem os da metade de teste). `teste.json` foi rodado depois, para medir,
  e nenhuma regra mudou olhando para os erros dele. A medição publicada está em `config/precos_servicos.yaml` (`avaliacao`); a feita sobre
  `desenvolvimento.json` não mede o método, porque as regras foram ajustadas a ela.
- **Limites:** nenhum registro de satélite; nenhum utilizável de rádio; itens da mesma compra repetem texto e preço, e não são observações independentes.

Avaliação: `python scripts/avaliar_precos_servicos.py tests/fixtures/precos_servicos/teste.json` (`--json` para JSON).
