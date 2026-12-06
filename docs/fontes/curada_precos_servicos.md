<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Regras de extração do preço por Mbps (config/precos_servicos.yaml)

`curada_precos_servicos` · tipo **curada** · ativa

Regras (expressões regulares sobre o texto do item e do objeto) e parâmetros do extrator de preço por Mbps por mês de `core/precos_servicos.py`, faixa de plausibilidade por classe, faixas de capacidade e n mínimo dos agregados, e a medição de acerto sobre amostra rotulada. Sem modelo de linguagem e sem rede.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/precos_servicos.yaml` |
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
| `metodo_versao / capacidade / prazo / mensal / total / nao_e_link / faixa_preco_mbps_mes / faixas_capacidade / n_minimo / avaliacao` | int / dict / list | Versão do método, regras de capacidade, prazo, preço mensal e total, itens que não são link, faixa de plausibilidade por classe, faixas de capacidade, n mínimo e medição de acerto sobre amostra rotulada. | — | precos_servicos → contratos/precos.json.gz#metodo |

## Limites

Regras escolhidas por decisão editorial e ajustadas a uma amostra rotulada; não são reajustadas a cada snapshot, e a extração erra.

## Retenção

- **normalizado:** git

## Quem usa

- **Fontes derivadas:** `siasg_precos`
- **Produtos:** `pncp_servicos`, `precos_servicos`
