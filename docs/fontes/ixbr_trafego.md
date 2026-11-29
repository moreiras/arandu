<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# IX.br — tráfego agregado semanal por PTT (gráfico de old.ix.br)

`ixbr_trafego` · tipo **bruta** · ativa

Tráfego agregado de cada PTT do IX.br na última semana, lido do gráfico semanal (`agregado_bps-weekly.png`, RRDtool) da página `old.ix.br/trafego/agregado/{code}`: máximo, média e valor atual da legenda do gráfico, e o percentil 95 estimado pela altura de cada coluna de pixels. Só o gráfico semanal é lido.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.ixbr_trafego.collect` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | continua |
| Coleta hoje → alvo | semanal → semanal |
| Frescor máximo | 8d |
| Chaves | `ixp` |
| Entradas | — |
| Amostra de teste | `tests/fixtures/raw/ixbr_trafego/` |

## Origem e licença

- **URL:** https://old.ix.br/trafego/agregado/{code}
- **Formato:** HTML com os gráficos do período (o caminho de cada PNG tem um código próprio por período e PTT) e o PNG semanal do RRDtool, 497 px de largura, em três variantes medidas em 2026-11-29: RGBA 170 px de altura com a legenda numa linha, RGBA ou RGB 187 px com a legenda em duas linhas, RGB 165 px com fonte menor. O PNG não traz texto embutido.
- **Licença:** nao_verificado
- **Uso comercial:** `nao_verificado`
- **Evidência / ressalvas:** Página pública do IX.br (NIC.br), sem robots.txt (404 em 2026-11-28) e sem termos de uso localizados, como as demais fontes do IX.br. Uma requisição por vez, com 1,2 s entre elas e User-Agent identificado: 40 páginas e 40 imagens por coleta.

## Saídas

- **Bruto (raw/):** `summary/ixbr-trafego/{ixp}.png`
- **Normalizado (normalized/):** `summary/ixbr_trafego.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `ixps[ixp].maximo_bps / media_bps / atual_bps` | int | Maximum, Average e Current da legenda do gráfico semanal, em bits por segundo: o maior valor e a média das médias de 30 minutos dos últimos 7 dias, e a última média de 30 minutos antes da coleta. | Cada glifo da legenda, recortado entre colunas vazias, é procurado por igualdade exata num gabarito curado (`config/ixbr_trafego_glifos.json`, montado com `--treinar` a partir de legendas conferidas por uma pessoa). Glifo desconhecido num número faz a leitura do PTT falhar: nada é adivinhado. A legenda tem 3 a 4 algarismos significativos. | ixp_docs → ixps/index.json#trafego |
| `ixps[ixp].p95_bps` | int | Percentil 95 estimado das médias de 30 minutos da semana (não é o p95 de amostras de 5 minutos usado em cobrança de trânsito, que seria maior). | Altura do verde em cada coluna da área do gráfico (cerca de 400 colunas, uma a cada 25 minutos), com a fração do pixel suavizado da borda; escala pelo Maximum (a coluna mais alta). Conferência: a média das colunas × escala tem de ficar a até 3% do Average da legenda; fora disso o p95 sai null, com o motivo. | ixp_docs → ixps/index.json#trafego |
| `ixps[ixp].erro_media_pct / colunas / colunas_sem_dado` | float / int | Diferença entre a média reconstruída do gráfico e o Average da legenda (qualidade da estimativa do p95), colunas medidas e colunas sem verde. | — | ixp_docs → ixps/index.json#trafego |
| `falhas` | dict | PTTs sem leitura nesta coleta e o motivo (legenda ilegível, página sem o gráfico, erro de rede). | — | — |

## Limites

Medida do IX.br, lida de um gráfico: a legenda tem 3 a 4 algarismos significativos e o p95 tem incerteza da ordem de 1 pixel em 70 a 100 (1% a 1,5% do máximo). O gráfico semanal é de médias de 30 minutos: picos mais curtos não aparecem. O valor atual depende da hora da coleta. Mudança de fonte, de layout ou de versão do RRDtool no site faz a leitura falhar até o gabarito ser atualizado; abaixo de 80% dos PTTs lidos a etapa falha.

## Retenção

- **bruto:** 4 versões
- **normalizado:** 52 semanas

## Quem usa

- **Produtos:** `ixp_docs`

## Pendências (nao_verificado)

- Termos de uso do old.ix.br não localizados (como nas demais fontes do IX.br). Entrou na lista de exceções de licença (tests/contracts/licencas_baseline.json) por pedido do mantenedor de coletar o tráfego semanal (2026-11-29), na mesma situação de ixbr_api; confirmar.
- Glifo "k" (kbps) ainda fora do gabarito; aparece só em PTT com tráfego quase nulo, e a leitura desse PTT falha até o treino.
