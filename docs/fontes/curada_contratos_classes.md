<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Regras de classificação do objeto das contratações (config/contratos_classes.yaml)

`curada_contratos_classes` · tipo **curada** · ativa

Regras (expressões regulares sobre o texto do objeto), exclusões, precedência entre classes, grupo "conectividade", rótulos de exibição e medição de avaliação em dois universos (contratos de fornecedores de telecomunicações do Compras.gov.br e editais de todo tipo do PNCP). A classificação é inferida por regra, sem modelo de linguagem e sem rede.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/contratos_classes.yaml` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | irregular |
| Coleta hoje → alvo | sob_demanda → sob_demanda |
| Frescor máximo | 800d |
| Chaves | — |
| Entradas | — |

## Origem e licença

- **URL:** —
- **Formato:** YAML mantido à mão em config/
- **Licença:** Curadoria do projeto (regras de método, sem dado de terceiros)
- **Uso comercial:** `permitido`
- **Evidência / ressalvas:** Escolha editorial do mantenedor. Mudança aqui muda a série e sobe `metodo_versao`.

## Saídas


## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `metodo_versao / classes / marcadores / conectividade / avaliacao / limites` | int / dict / dict / list / dict / str | Versão do método, rótulos das classes e dos marcadores, classes do grupo conectividade, medição de acerto sobre amostra rotulada por leitura (uma por universo, `contratos` e `editais`; cada produto publica a do seu) e limites do método. | — | licitacoes_abertas → licitacoes/abertas.json.gz#classificacao; contratos → contratos/operadoras.json.gz#classificacao; contratos → contratos/municipios.json.gz#classificacao; contratos → contratos/resumo.json.gz#classificacao |

## Limites

Regras escolhidas por decisão editorial e ajustadas às metades de desenvolvimento de duas amostras rotuladas por leitura de modelo de linguagem, sem revisão humana; não são reajustadas a cada snapshot, e a classe resultante erra.

## Retenção

- **normalizado:** git

## Quem usa

- **Fontes derivadas:** `pncp_contratacoes`
- **Produtos:** `contratos`, `contratos_servicos`, `licitacoes_abertas`, `pncp_servicos`, `precos_servicos`
