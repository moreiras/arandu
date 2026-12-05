<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Grupos com sessão própria nos PTTs do IX.br, por distância

`adesao_ptt` · produto

Por PTT, a que distância estão os grupos econômicos das operadoras com acessos de banda larga fixa no SICI que têm sessão própria no route server, e quantos grupos há em cada faixa de distância que ainda não têm sessão ali (com prefixo que chega por outro participante, com sessão só em outro PTT, ou em nenhum PTT). A unidade é o grupo econômico (membros fortes e prováveis; sem grupo, a raiz do CNPJ) e as mesmas contagens só com vínculo forte saem ao lado. Só contagens medidas, sem estimar quantos grupos vão aderir. Os ASNs com sessão que não pertencem a grupo com acessos declarados (conteúdo, trânsito, redes corporativas) são contados à parte. O segundo arquivo traz, por PTT, os grupos sem sessão mais próximos, com CNPJ e nome da empresa.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.adesao_ptt.build` |
| Chaves de junção | `ibge`, `cnpj`, `asn`, `ixp` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [anatel_sici](../fontes/anatel_sici.md) — uso comercial: `permitido`
- fonte [lg_ixbr](../fontes/lg_ixbr.md) — uso comercial: `nao_verificado`
- fonte [curada_pix](../fontes/curada_pix.md) — uso comercial: `nao_verificado`
- fonte [curada_cdns](../fontes/curada_cdns.md) — uso comercial: `nao_verificado`
- fonte [curada_adesao_ptt](../fontes/curada_adesao_ptt.md) — uso comercial: `permitido`
- fonte [ibge_malha_municipal](../fontes/ibge_malha_municipal.md) — uso comercial: `nao_verificado`
- produto [sici](sici.md)
- produto [asn_docs](asn_docs.md)
- produto [ixp_docs](ixp_docs.md)
- produto [cdns](cdns.md)
- produto [grupos_societarios](grupos_societarios.md)

## Saídas

- **Publicado:** `territorio/adesao_ptt.json.gz`, `territorio/adesao_ptt_grupos.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `ptts[code]` | dict | Por PTT com PIX posicionado e sessões lidas, o nome, a UF, o número de membros e de CDNs da lista presentes; as sessões (ASNs vizinhos diretos do route server, os de grupos com acessos declarados, os sem acessos declarados e quantos grupos têm sessão); a distância dos grupos com sessão (P50, P80 e P90 em km, pelo município atendido mais próximo e pela mediana dos acessos); a curva acumulada (`perfil`, fração dos grupos com sessão até cada distância, nas duas medidas); e as faixas de distância, cada uma com os grupos e a situação deles (com sessão, por terceiros, sessão em outro PTT, em nenhum PTT, sem ASN). | MEDIDO e INFERIDO. A sessão vem do route server; a distância é em linha reta do centroide do município ao PIX mais próximo do PTT; o grupo econômico é inferido e tem grau. O grupo entra na faixa da distância do município atendido mais próximo que tenha a parcela mínima de seus acessos. Nenhum nome ou CNPJ neste arquivo, só contagens. | adesao_ptt → territorio/adesao_ptt.json.gz#ptts |
| `ptts[code].fortes` | dict | As mesmas contagens (grupos com sessão, distância e faixas) só com vínculo de fato e de grau forte, para comparar com a versão que inclui os vínculos prováveis. | — | adesao_ptt → territorio/adesao_ptt.json.gz#ptts |
| `totais` | dict | Grupos e acessos considerados no país, grupos e acessos sem ASN (não têm como abrir sessão), grupos com sessão em algum PTT, acessos em municípios sem centroide e, em `fortes`, as contagens principais só com vínculo forte. | MEDIDO e INFERIDO, como em `ptts`. | adesao_ptt → territorio/adesao_ptt.json.gz#totais |
| `parametros / metodo_versao / situacoes / insumos` | dict / int / list | Os parâmetros usados (de `config/adesao_ptt.yaml`), a versão do método, a ordem das situações e o que havia de cada insumo opcional na data (grupos econômicos, CDNs, PTTs com sessões lidas). | — | adesao_ptt → territorio/adesao_ptt.json.gz#parametros; adesao_ptt → territorio/adesao_ptt.json.gz#metodo_versao; adesao_ptt → territorio/adesao_ptt.json.gz#situacoes; adesao_ptt → territorio/adesao_ptt.json.gz#insumos |
| `metodo / limites / fontes / natureza / snapshot_date / generated_at` | dict / list / str | O método em texto, os limites, as fontes (com o mês do SICI) e o rótulo de natureza. | — | adesao_ptt → territorio/adesao_ptt.json.gz#metodo; adesao_ptt → territorio/adesao_ptt.json.gz#limites; adesao_ptt → territorio/adesao_ptt.json.gz#fontes; adesao_ptt → territorio/adesao_ptt.json.gz#natureza; adesao_ptt → territorio/adesao_ptt.json.gz#snapshot_date; adesao_ptt → territorio/adesao_ptt.json.gz#generated_at |
| `ptts[code]` | dict | Segundo arquivo. Por PTT, o total de grupos sem sessão (por terceiros, sessão em outro PTT ou em nenhum PTT) e a lista dos mais próximos, ordenada por distância e depois por acessos, até `lista_max`. Cada linha traz o CNPJ e o nome da empresa de maior número de acessos do grupo, quantas empresas e ASNs (até 20) o grupo reúne, os acessos, a distância do município mais próximo e a mediana, a situação e se o vínculo é só provável. | MEDIDO e INFERIDO. Traz `cnpj` e `empresa`, por isso fica sujeito à regra de pessoa natural da publicação (empresário individual e MEI saem pelo nome fantasia ou pelo rótulo "Empresário individual", com o CNPJ mascarado). | adesao_ptt → territorio/adesao_ptt_grupos.json.gz#ptts |

## Limites

Só entram como grupo as operadoras com acessos de banda larga fixa declarados ao SICI. O grupo econômico é inferido e tem grau. Sessão própria é a vista no route server; acordo bilateral sem sessão com o route server não aparece. Distância em linha reta do centroide, não de rede. PTT próximo de outro maior recebe nas faixas os grupos da região vizinha. As contagens descrevem a data do snapshot; o produto não estima quantos grupos vão abrir sessão.
