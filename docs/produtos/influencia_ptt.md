<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Influência estimada dos PTTs do IX.br

`influencia_ptt` · produto

Os acessos de banda larga fixa do SICI de cada município e operadora repartidos entre os PTTs do IX.br, guiados pelo roteamento observado (prefixos que o grupo econômico da operadora anuncia em cada PTT, CDNs presentes em cada um e bloqueios por community). Por PTT, os acessos atribuídos, P50, P80 e P90 da distância, a curva de alcance, a origem (sessão própria ou terceiros) e a conferência com o tráfego medido; por município, a parcela de cada PTT e o que fica fora. Inferência, não medida de tráfego por município nem cobertura de rede. Substitui as visões com disputa (`diretos` e `todos`) de `area_influencia_ptt`.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.influencia_ptt.build` |
| Chaves de junção | `ibge`, `cnpj`, `asn`, `ixp`, `prefixo` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [anatel_sici](../fontes/anatel_sici.md) — uso comercial: `permitido`
- fonte [lg_ixbr](../fontes/lg_ixbr.md) — uso comercial: `nao_verificado`
- fonte [ixbr_trafego](../fontes/ixbr_trafego.md) — uso comercial: `permitido`
- fonte [curada_pix](../fontes/curada_pix.md) — uso comercial: `nao_verificado`
- fonte [curada_cdns](../fontes/curada_cdns.md) — uso comercial: `nao_verificado`
- fonte [curada_area_influencia](../fontes/curada_area_influencia.md) — uso comercial: `permitido`
- fonte [ibge_malha_municipal](../fontes/ibge_malha_municipal.md) — uso comercial: `nao_verificado`
- produto [sici](sici.md)
- produto [asn_docs](asn_docs.md)
- produto [ixp_docs](ixp_docs.md)
- produto [prefixos_ptt](prefixos_ptt.md)
- produto [rs_policy](rs_policy.md)
- produto [cdns](cdns.md)
- produto [grupos_societarios](grupos_societarios.md)
- produto [mapas_prefixos](mapas_prefixos.md)

## Saídas

- **Publicado:** `territorio/influencia_ptt.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `ptts[code]` | dict | Por PTT com PIX posicionado, o nome, a UF, o ponto médio dos PIX e os PIX usados; o número de membros; os acessos atribuídos (e a mesma soma só com vínculo de fato e de grau forte, `acessos_atribuidos_fortes`); quantas operadoras e municípios recebem pelo menos meio acesso; quantos municípios somam 80% dos acessos; P50, P80 e P90 da distância em km, pesados pelos acessos atribuídos; a origem (parte por prefixo anunciado em sessão própria e parte só por terceiros); a curva de alcance (`perfil_km`, fração acumulada dos acessos até cada distância); quantas CDNs da lista estão no PTT; o tráfego médio medido, o explicado pelo modelo e a razão entre os dois; e, por município, os acessos atribuídos e a parcela que eles são dos acessos do município (`municipios_parcela`). | INFERIDO. Os acessos de cada par (município, CNPJ) são repartidos entre os PTTs pela fração do espaço de endereços do grupo econômico visível em cada um, pela distância e pelas CDNs viáveis em cada PTT; a parte que não chega a PTT nenhum não é atribuída. Distância em linha reta do centroide do município ao PIX mais próximo. Nenhum nome de operadora, CNPJ ou grupo é publicado, só contagens. | influencia_ptt → territorio/influencia_ptt.json.gz#ptts |
| `municipios[ibge]` | dict | Acessos do SICI no município, acessos atribuídos a algum PTT, número efetivo de PTTs (1 dividido pela soma dos quadrados das parcelas), os acessos que ficam fora na ordem de `campos_fora`, e os PTTs de maior parcela com a fração dos acessos do município que cada um recebe. | INFERIDO. Guarda só os PTTs com pelo menos meio acesso, até o limite de `ptts_por_municipio` em `config/area_influencia.yaml`. | influencia_ptt → territorio/influencia_ptt.json.gz#municipios |
| `municipios_nomes[ibge]` | str | "Nome/UF" dos municípios que aparecem no índice, para a tabela de alternativa textual ao mapa. | — | influencia_ptt → territorio/influencia_ptt.json.gz#municipios_nomes |
| `totais` | dict | Acessos do SICI no país; atribuídos a algum PTT; os que ficam fora, por motivo (sem ASN, sem espaço anunciado, prefixo fora dos PTTs, conteúdo sem PTT viável, município sem centroide); pares e operadoras modelados; e, em `somas_fortes`, as mesmas somas só com vínculo de fato e de grau forte. | INFERIDO. As parcelas somam os acessos do país, a menos de arredondamento. | influencia_ptt → territorio/influencia_ptt.json.gz#totais |
| `calibracao` | dict | Constante de bps por acesso atribuído (média geométrica entre os PTTs com tráfego lido), quantos PTTs entraram, a dispersão em log10 e, com três PTTs ou mais, o R² e a inclinação do ajuste em log-log. | Só conferência. Os parâmetros do modelo não são reajustados a cada snapshot. | influencia_ptt → territorio/influencia_ptt.json.gz#calibracao |
| `parametros / metodo_versao` | dict / int | Os parâmetros usados no cálculo (de `config/area_influencia.yaml`) e a versão do método. Mudança de parâmetro muda a série e sobe a versão. | — | influencia_ptt → territorio/influencia_ptt.json.gz#parametros; influencia_ptt → territorio/influencia_ptt.json.gz#metodo_versao |
| `insumos` | dict | O que havia de cada insumo opcional na data (grupos econômicos, política dos route servers, CDNs usadas, prefixos geolocalizados, PTTs com tráfego, ASNs com prefixos nos PTTs), para saber com o que o cálculo foi feito. | — | influencia_ptt → territorio/influencia_ptt.json.gz#insumos |
| `campos_fora / metodo / limites / fontes / natureza / snapshot_date / generated_at` | list / dict / str | A ordem dos motivos em `municipios[ibge].fora`, o método em texto, os limites, as fontes (com o mês do SICI e a data da leitura do tráfego) e o rótulo de natureza. | — | influencia_ptt → territorio/influencia_ptt.json.gz#campos_fora; influencia_ptt → territorio/influencia_ptt.json.gz#metodo; influencia_ptt → territorio/influencia_ptt.json.gz#limites; influencia_ptt → territorio/influencia_ptt.json.gz#fontes; influencia_ptt → territorio/influencia_ptt.json.gz#natureza; influencia_ptt → territorio/influencia_ptt.json.gz#snapshot_date; influencia_ptt → territorio/influencia_ptt.json.gz#generated_at |

## Limites

Inferência a partir do roteamento observado, não medida de tráfego por município nem cobertura de rede. O mês do SICI difere da data do snapshot. O grupo econômico é inferido e tem grau; a lista de CDNs e os pesos de cada uma são curados. A geolocalização dos prefixos erra de cidade com frequência. Peering privado, cache dentro da rede da operadora e trânsito não aparecem. Só banda larga fixa. Distância em linha reta. A razão entre o tráfego medido e o explicado passa de 2 em vários PTTs.
