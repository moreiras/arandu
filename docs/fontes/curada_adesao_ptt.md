<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Parâmetros dos grupos com sessão própria por distância (config/adesao_ptt.yaml)

`curada_adesao_ptt` · tipo **curada** · ativa

Parâmetros fixos do produto `adesao_ptt` (nível de vínculo do grupo econômico, parcela mínima dos acessos para um município definir a distância mais próxima, faixas e eixo da curva de distância e tamanho da lista nominal de cada PTT).

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/adesao_ptt.yaml` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | irregular |
| Coleta hoje → alvo | sob_demanda → sob_demanda |
| Frescor máximo | 800d |
| Chaves | `ixp` |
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
| `vinculo / parcela_minima_municipio / faixas_km / perfil_km / lista_max` | str / float / list / int | Parâmetros do método (nível de vínculo, parcela mínima, faixas de distância, eixo da curva acumulada, tamanho da lista nominal). | — | adesao_ptt → territorio/adesao_ptt.json.gz#parametros |

## Limites

Parâmetros escolhidos por decisão editorial; não são reajustados a cada snapshot.

## Retenção

- **normalizado:** git

## Quem usa

- **Produtos:** `adesao_ptt`
