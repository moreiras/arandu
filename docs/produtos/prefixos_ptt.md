<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Prefixos de cada AS nos PTTs do IX.br

`prefixos_ptt` · produto

Por AS e por PTT do IX.br, família por família (IPv6 antes de IPv4): dos prefixos que o AS origina na tabela global, quantos o route server recebe direto do AS, quantos também ou só por outros vizinhos (e quais), quantos aparecem cobertos por um agregado menos específico, quantos faltam e quantos estão na amostra de rejeitados; rotas rejeitadas por sessão (exatas) e por motivo, e o perfil por communities (INFERIDO) do rs_policy. Família sem leitura do looking glass é "sem dado", nunca "ausente".

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.prefixos_ptt.build` |
| Chaves de junção | `asn`, `ixp`, `prefixo` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- produto [bgp_ixp_normalizado](bgp_ixp_normalizado.md)
- fonte [fulltable_routeviews](../fontes/fulltable_routeviews.md) — uso comercial: `nao_verificado`
- fonte [ixbr_alice](../fontes/ixbr_alice.md) — uso comercial: `nao_verificado`
- produto [rs_policy](rs_policy.md)

## Saídas

- **Publicado:** `prefixos_ptt/meta.json`, `prefixos_ptt/asns/{asn}.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `ptts[].familias[afi]` | dict | Por família, o tamanho do universo (prefixos originados pelo AS na tabela global) e a contagem por estado (direto, direto_e_terceiros, so_terceiros, coberto_por_agregado, rejeitado, ausente, sem_dado), os prefixos fora do universo, os vizinhos que levam prefixos do AS (vizinhos_terceiros), o estado da sessão no route server e se o AS aparece como vizinho no looking glass. | Rotas do looking glass do PTT (leitura completa da tabela do route server); família sem arquivo na data = sem_dado. Coberto = um menos específico aparece no PTT, de qualquer origem (a origem vai no item). | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#ptts |
| `ptts[].prefixos[]` | list | Um item por prefixo do universo (e por prefixo visto fora dele): p (prefixo), f (família), e (estado), via (outros vizinhos que levam o prefixo), agregado e agregado_origem (o menos específico que cobre), rejeicao (códigos dos motivos), fora_universo. | `rejeitado` só para prefixos na amostra do rs_policy (até 5 por motivo); um rejeitado fora da amostra aparece como ausente. Communities por prefixo não são coletadas. | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#ptts |
| `ptts[].rejeicoes` | dict | Rotas filtradas pelo route server por família (das sessões do Alice, exatas; o maior número entre os route servers) e os motivos do rs_policy, com motivos_status ok, sem_dado (vizinho não lido no rodízio) ou sem_rejeicao. | — | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#ptts |
| `ptts[].communities` | dict | Perfil por communities do rs_policy (aberto, seletivo ou restritivo, INFERIDO), critério, ações por classe com a maior fração e os 5 primeiros alvos; status sem_dado quando o AS tem sessão e as rotas recebidas não foram lidas. | — | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#ptts |
| `asn` | int | Número do AS. | — | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#asn |
| `snapshot_date` | str | Data do snapshot em que o artefato foi gerado. | — | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#snapshot_date; prefixos_ptt → prefixos_ptt/meta.json#snapshot_date |
| `generated_at` | str | Instante UTC em que o artefato foi gerado. | — | prefixos_ptt → prefixos_ptt/asns/{asn}.json.gz#generated_at; prefixos_ptt → prefixos_ptt/meta.json#generated_at |
| `meta` | dict | Cabeçalho: ASes com arquivo (asns), PTTs e famílias com leitura do looking glass (ptts_com_leitura), estados possíveis, definição do universo e o que não é coletado por prefixo (communities_por_prefixo, rejeitados_por_prefixo). | — | prefixos_ptt → prefixos_ptt/meta.json#asns; prefixos_ptt → prefixos_ptt/meta.json#ptts_com_leitura; prefixos_ptt → prefixos_ptt/meta.json#estados; prefixos_ptt → prefixos_ptt/meta.json#universo; prefixos_ptt → prefixos_ptt/meta.json#communities_por_prefixo; prefixos_ptt → prefixos_ptt/meta.json#rejeitados_por_prefixo |
