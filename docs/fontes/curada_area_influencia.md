<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Parâmetros da influência estimada dos PTTs (config/area_influencia.yaml)

`curada_area_influencia` · tipo **curada** · ativa

Parâmetros fixos do produto `influencia_ptt` (nível de vínculo, decaimentos por distância, pesos de sessão própria e de terceiros, parcela que não é das CDNs, fração mínima de bloqueio) e o peso de cada CDN no tráfego, escolhidos na calibração contra o tráfego medido dos PTTs e por decisão do mantenedor.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `config/area_influencia.yaml` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | irregular |
| Coleta hoje → alvo | sob_demanda → sob_demanda |
| Frescor máximo | 800d |
| Chaves | `asn` |
| Entradas | — |

## Origem e licença

- **URL:** —
- **Formato:** YAML mantido à mão em config/
- **Licença:** Curadoria do projeto (parâmetros de método, sem dado de terceiros)
- **Uso comercial:** `permitido`
- **Evidência / ressalvas:** Escolha editorial do mantenedor (2026-12-04). Não há no sistema medida da participação de cada CDN no tráfego; mudança aqui muda a série e sobe `metodo_versao`.

## Saídas


## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `vinculo / lambda_km / tau / omega / alpha / r0_km / fracao_bloqueio` | str / float | Parâmetros do método de repartição. | — | influencia_ptt → territorio/influencia_ptt.json.gz#parametros |
| `pesos_cdn / peso_cdn_padrao` | dict / float | Peso de cada CDN no tráfego, pelo nome usado em config/cdns.yaml. | Escolha editorial, não medida. | influencia_ptt → territorio/influencia_ptt.json.gz#parametros |

## Limites

Parâmetros escolhidos por calibração e por decisão editorial; não são reajustados a cada snapshot.

## Retenção

- **normalizado:** git

## Quem usa

- **Produtos:** `influencia_ptt`
