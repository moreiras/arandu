<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Códigos do catálogo de serviços e parâmetros da coleta de preços (config/siasg_precos.yaml)

`curada_siasg_precos` · tipo **curada** · ativa

Lista editável dos códigos do catálogo de serviços (CATSER) de telecomunicações lidos pela fonte `siasg_precos`, com nome, grupo, se o extrator tenta o preço por Mbps e a classe de serviço de cada um, e os parâmetros da coleta (início, janela, releitura completa, orçamento, número de controle do PNCP).

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/siasg_precos.yaml` |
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
- **Licença:** Curadoria do projeto (lista de códigos e parâmetros, nomes do catálogo público do Compras.gov.br)
- **Uso comercial:** `permitido`
- **Evidência / ressalvas:** Escolha editorial do mantenedor. Código novo entra na próxima rodada com a carga desde o início.

## Saídas


## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `codigos / inicio / janela_dias / releitura_completa_dias / orcamento_requisicoes / pncp` | dict / str / int | Códigos lidos (nome, grupo, preco_mbps, classe) e parâmetros da coleta. | — | precos_servicos → contratos/precos.json.gz#coleta |

## Limites

Só os códigos listados são lidos; serviço comprado com outro código não aparece.

## Retenção

- **normalizado:** git

## Quem usa

- **Fontes derivadas:** `siasg_precos`
- **Produtos:** `pncp_servicos`, `precos_servicos`
