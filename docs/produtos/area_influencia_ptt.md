<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Área de influência observada dos PTTs do IX.br

`area_influencia_ptt` · produto

Por PTT e em duas visões de alcance (só os ASNs diretamente conectados, ou todos os que anunciam prefixo próprio no PTT), a que distância atuam as operadoras que aparecem nele, medida pelos acessos de banda larga fixa do SICI por município. Traz P50, P80 e P90 da distância ponderada por acessos, a mediana por operadora e as faixas por município. Inferência, não cobertura de rede. As visões com disputa entre PTTs (`diretos` e `todos`) foram aposentadas em 2026-12-04 e substituídas pelo produto `influencia_ptt`; os snapshots publicados antes disso continuam com as quatro visões.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.area_influencia_ptt.build` |
| Chaves de junção | `ibge`, `asn`, `cnpj`, `ixp` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [anatel_sici](../fontes/anatel_sici.md) — uso comercial: `permitido`
- fonte [lg_ixbr](../fontes/lg_ixbr.md) — uso comercial: `nao_verificado`
- fonte [curada_pix](../fontes/curada_pix.md) — uso comercial: `nao_verificado`
- fonte [ibge_malha_municipal](../fontes/ibge_malha_municipal.md) — uso comercial: `nao_verificado`

## Saídas

- **Publicado:** `territorio/area_influencia_ptt.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `ptts[code].visoes[alcance_diretos|alcance_todos]` | dict | Operadoras (CNPJs), municípios e acessos no alcance do PTT; P50, P80 e P90 da distância em km (peso por acessos); mediana por operadora (cada operadora conta 1); municípios e acessos por faixa; e, por município, os acessos e a faixa (1 até o P50, 2 até o P80, 3 além). `null` quando nenhuma operadora está no PTT na visão. Snapshots publicados antes de 2026-12-04 trazem também `diretos` e `todos` (com disputa entre PTTs). | INFERIDO. Não há disputa entre PTTs. Todo par (município, CNPJ) cuja operadora está no PTT entra no alcance dele, mesmo com outro PTT mais próximo, e um município pode estar no alcance de vários PTTs (os acessos contam em cada um, sem somar entre PTTs). A operadora enxerga a união dos PTTs dos ASNs ligados ao CNPJ pelo SICI, e um CNPJ com vários ASNs conta os acessos uma vez em cada PTT. Em `alcance_diretos` entra o ASN com sessão própria e prefixo próprio visto no PTT; em `alcance_todos`, o ASN com prefixo próprio visto, com sessão ou levado por outro participante. Linha reta do centroide do município ao PIX mais próximo. Sem exclusão de operadoras. Nenhum nome de operadora é publicado, só contagens. | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#ptts |
| `ptts[code].pix` | dict | Quantos PIX do PTT têm coordenada no cadastro, quantos foram posicionados no centroide do município do endereço e quantos no da sede, se o posicionamento é aproximado, e os pontos usados no cálculo. | PIX sem coordenada em `config/pix.yaml` vai para o centroide do município do endereço; sem endereço reconhecível, para o da sede do PTT. PTT sem PIX no cadastro usa a sede. | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#ptts |
| `municipios[diretos|todos][ibge]` | list | Só nos snapshots publicados antes de 2026-12-04: [PTT principal, faixa nesse PTT, acessos atribuídos ao principal, acessos atribuídos no município, nº de PTTs que recebem acessos do município]. Nos novos, `{}`: a repartição por município está em `influencia_ptt`. | INFERIDO. Visão com disputa entre PTTs, aposentada. | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#municipios |
| `municipios_nomes[ibge]` | str | "Nome/UF" dos municípios que aparecem no alcance de algum PTT, para a tabela de alternativa textual ao mapa. | — | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#municipios_nomes |
| `totais[diretos|todos]` | dict | Só nos snapshots publicados antes de 2026-12-04, acessos do SICI no país, atribuídos a algum PTT, sem PTT visível para a operadora e em município sem centroide; CNPJs com mais de um ASN. Nos novos, `{}`. | — | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#totais |
| `ptts_com_pix_aproximado / visoes_aposentadas / faixas / metodo / limites / fontes / natureza / snapshot_date / generated_at` | list / dict / str | PTTs com algum PIX posicionado por centroide, as visões que deixaram de ser publicadas (`diretos` e `todos`, desde 2026-12-04), definição das faixas, método em texto, limites, o mês do SICI e o rótulo de natureza. | — | area_influencia_ptt → territorio/area_influencia_ptt.json.gz#visoes_aposentadas; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#ptts_com_pix_aproximado; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#faixas; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#metodo; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#limites; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#fontes; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#natureza; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#snapshot_date; area_influencia_ptt → territorio/area_influencia_ptt.json.gz#generated_at |

## Limites

Mostra onde as operadoras que aparecem no PTT declaram acessos ao SICI, não onde a rede delas chega nem por onde passa o tráfego. Sem disputa entre PTTs: a repartição dos acessos entre eles está em `influencia_ptt`. O mês do SICI difere da data do snapshot. O vínculo CNPJ ↔ ASN é o do SICI (registro do ASN); operadora sem ASN ligado fica de fora. Distância em linha reta, sem considerar rodovias ou fibra.
