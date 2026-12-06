<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Parâmetros do produto de contratos por classe de serviço (config/contratos_servicos.yaml)

`curada_contratos_servicos` · tipo **curada** · ativa

Parâmetros fixos do produto `contratos_servicos` (versão do método, teto de ASNs listados por grupo e ordem das esferas nas listas).

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/contratos_servicos.yaml` |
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
- **Licença:** Curadoria do projeto (parâmetros de método, sem dado de terceiros)
- **Uso comercial:** `permitido`
- **Evidência / ressalvas:** Escolha editorial do mantenedor. Mudança aqui muda a série e sobe `metodo_versao`.

## Saídas


## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `metodo_versao / asns_grupo_max / esferas` | int / int / list | Versão do método, teto de ASNs listados por grupo e ordem das esferas. | — | contratos_servicos → contratos/servicos.json.gz#metodo_versao |

## Limites

Parâmetros escolhidos por decisão editorial; não são reajustados a cada snapshot.

## Retenção

- **normalizado:** git

## Quem usa

- **Produtos:** `contratos_servicos`, `pncp_servicos`
