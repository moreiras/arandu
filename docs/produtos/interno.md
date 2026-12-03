<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Insumos de leitura da API e do MCP (snapshot autocontido)

`interno` · produto

Tudo o que a API e o MCP leem em tempo de execução, gravado dentro do próprio snapshot em published/<data>/interno/, para que cada snapshot dependa só da sua pasta (snapshot autocontido). Não é contrato público: nenhuma rota serve estes arquivos pelo nome; o que sai deles passa pelas regras da plataforma (máscara de pessoa natural, contatos só pelas rotas e tools de contato, com conta e cota). Rotas dos PTTs reduzidas a prefixo e AS_PATH, índices do bgp_ixp e da tabela global, membros do IX.br, cadastro por ASN já mascarado, índice de pessoa natural, contatos, eventos de IPv4 e a base de geolocalização por IP usada pelo snapshot. Snapshots publicados antes deste produto recebem a pasta por retropreenchimento aditivo (python -m publish.autocontido --retropreencher --todas), sem alterar o manifesto.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `publish.autocontido` |
| Chaves de junção | `ixp`, `asn`, `cnpj`, `prefixo` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- produto [bgp_ixp_normalizado](bgp_ixp_normalizado.md)
- fonte [ixbr_api](../fontes/ixbr_api.md) — uso comercial: `nao_verificado`
- fonte [fulltable_routeviews](../fontes/fulltable_routeviews.md) — uso comercial: `nao_verificado`
- fonte [registro_br](../fontes/registro_br.md) — uso comercial: `nao_verificado`
- fonte [cnpj_geo](../fontes/cnpj_geo.md) — uso comercial: `nao_verificado`
- fonte [receita_cnpj](../fontes/receita_cnpj.md) — uso comercial: `nao_verificado`
- fonte [asn_names](../fontes/asn_names.md) — uso comercial: `nao_verificado`
- fonte [anatel_scm](../fontes/anatel_scm.md) — uso comercial: `permitido`
- fonte [anatel_smp](../fontes/anatel_smp.md) — uso comercial: `permitido`
- fonte [anatel_stfc](../fontes/anatel_stfc.md) — uso comercial: `permitido`
- fonte [anatel_seac](../fontes/anatel_seac.md) — uso comercial: `permitido`
- fonte [peeringdb_contacts](../fontes/peeringdb_contacts.md) — uso comercial: `restrito`
- fonte [rdap_contatos](../fontes/rdap_contatos.md) — uso comercial: `nao_verificado`
- fonte [prefix_geo](../fontes/prefix_geo.md) — uso comercial: `permitido`
- fonte [ipv4_delegated](../fontes/ipv4_delegated.md) — uso comercial: `nao_verificado`

## Saídas

- **Publicado:** `interno/ptt/{ixp}/rotas-{afi}.json.gz`, `interno/ptt/{ixp}/peers-{afi}.json.gz`, `interno/ptt/{ixp}/prefix-set-{afi}.json.gz`, `interno/ptt/{ixp}/origin-prefixes-{afi}.json.gz`, `interno/ptt/membros.json.gz`, `interno/tabela_global/origin-prefixes-{afi}.json.gz`, `interno/tabela_global/prefix-set-v4.json.gz`, `interno/registro_br/prefixos-v4.json.gz`, `interno/orgs/geo_orgs.json.gz`, `interno/privacidade/pessoa_natural.json.gz`, `interno/contatos/peeringdb.json.gz`, `interno/contatos/rdap.json.gz`, `interno/contatos/cadastro_cnpj.json.gz`, `interno/ipv4/eventos_br.jsonl.gz`, `interno/geoip/{arquivo}.mmdb`, `interno/geoip/base.json`, `interno/fontes_legado.json`, `interno/autocontido.json`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `formato / caminhos / rotas` | dict | Rotas do looking glass do PTT só com prefixo e AS_PATH, na ordem da coleta. `caminhos` lista os AS_PATHs distintos; cada item de `rotas` é [prefixo, índice em `caminhos`]. Rota sem AS_PATH aponta para a lista vazia. | Derivado de routes-{afi}.json.gz do bgp_ixp sem next-hop, origin e status, que a API não usa. | interno → interno/ptt/{ixp}/rotas-{afi}.json.gz#formato; interno → interno/ptt/{ixp}/rotas-{afi}.json.gz#caminhos; interno → interno/ptt/{ixp}/rotas-{afi}.json.gz#rotas |
| `peers / origin-prefixes por PTT` | dict | Cópia dos índices do bgp_ixp por PTT e família, chaveados por ASN (estatísticas por peer direto; prefixos por ASN originador). | — | interno → interno/ptt/{ixp}/peers-{afi}.json.gz#*; interno → interno/ptt/{ixp}/origin-prefixes-{afi}.json.gz#*; interno → interno/tabela_global/origin-prefixes-{afi}.json.gz#* |
| `snapshot_date` | str | Data do snapshot a que o arquivo pertence. | — | interno → interno/ptt/membros.json.gz#snapshot_date; interno → interno/registro_br/prefixos-v4.json.gz#snapshot_date; interno → interno/orgs/geo_orgs.json.gz#snapshot_date; interno → interno/privacidade/pessoa_natural.json.gz#snapshot_date; interno → interno/contatos/peeringdb.json.gz#snapshot_date; interno → interno/contatos/rdap.json.gz#snapshot_date; interno → interno/contatos/cadastro_cnpj.json.gz#snapshot_date; interno → interno/geoip/base.json#snapshot_date; interno → interno/autocontido.json#snapshot_date |
| `membros` | dict | ASNs membros de cada PTT do IX.br pelo cadastro do IX.br, {ptt → [asn]}. | Do bruto da data ou, na falta dele, da versão do armazém citada no manifesto (ou a mais recente até a data). | interno → interno/ptt/membros.json.gz#membros |
| `asns` | list | Prefixos IPv4 alocados a cada ASN pelo Registro.br, [{asn, prefixes_v4}]. | — | interno → interno/registro_br/prefixos-v4.json.gz#asns |
| `orgs` | dict | Cadastro do CNPJ de cada ASN (razão social, nome fantasia, UF, município, CNAE, porte, natureza jurídica, endereço e ponto geocodificado da sede), sem e-mail nem telefone. | CPF embutido no nome mascarado e regra de pessoa natural aplicada na gravação (nome fantasia ou rótulo, posição no centróide do município, sem endereço). Endereço e ponto da sede não saem em rota pública. | interno → interno/orgs/geo_orgs.json.gz#orgs |
| `versao / chaves_de_nome / raizes / asn_cnpj / cnpjs / nomes / civis` | dict | Índice dos titulares de pessoa natural (empresário individual e MEI) do snapshot, usado na saída da API e do MCP. | Os nomes civis não são gravados; `nomes` e `civis` guardam só o SHA-256 da chave de comparação do nome. | interno → interno/privacidade/pessoa_natural.json.gz#versao; interno → interno/privacidade/pessoa_natural.json.gz#chaves_de_nome; interno → interno/privacidade/pessoa_natural.json.gz#raizes; interno → interno/privacidade/pessoa_natural.json.gz#asn_cnpj; interno → interno/privacidade/pessoa_natural.json.gz#cnpjs; interno → interno/privacidade/pessoa_natural.json.gz#nomes; interno → interno/privacidade/pessoa_natural.json.gz#civis |
| `contacts / contatos / dado_de_contato / visibilidade` | dict | Contatos por ASN (PeeringDB, RDAP do Registro.br e e-mail e telefone do cadastro do CNPJ). | Servidos só pelas rotas e tools de contato, com conta e cota (api/contatos_cota.py); nunca em lote. Do PeeringDB, só POCs de visibilidade Public (AUP do PeeringDB); os demais nem são gravados. | interno → interno/contatos/peeringdb.json.gz#contacts; interno → interno/contatos/peeringdb.json.gz#dado_de_contato; interno → interno/contatos/peeringdb.json.gz#visibilidade; interno → interno/contatos/rdap.json.gz#contatos; interno → interno/contatos/rdap.json.gz#dado_de_contato; interno → interno/contatos/cadastro_cnpj.json.gz#contatos; interno → interno/contatos/cadastro_cnpj.json.gz#dado_de_contato |
| `total_asns_queried / asns_with_contacts / cobertura` | dict | Metadados de cobertura das coletas de contato, como no normalizado. | — | interno → interno/contatos/peeringdb.json.gz#total_asns_queried; interno → interno/contatos/peeringdb.json.gz#asns_with_contacts; interno → interno/contatos/rdap.json.gz#cobertura |
| `id / data / tipo / inicio / quantidade / blocos / de / para` | dict | Evento do delegated do LACNIC (um por linha) com o Brasil num dos lados, até a data do snapshot. | — | interno → interno/ipv4/eventos_br.jsonl.gz#id |
| `arquivo / sha256 / bytes / citada / fornecedor / mes / aproximacao` | dict | A base de geolocalização por IP copiada para o snapshot (arquivo, SHA-256, tamanho), a base que o prefix_geo citou, o fornecedor e o mês da base usada. | `aproximacao` = true quando o arquivo do mês citado não existe mais e foi usada a base mais recente do mesmo fornecedor até aquele mês (decisão do mantenedor em 2026-12-03). | interno → interno/geoip/base.json#arquivo; interno → interno/geoip/base.json#sha256; interno → interno/geoip/base.json#bytes; interno → interno/geoip/base.json#citada; interno → interno/geoip/base.json#fornecedor; interno → interno/geoip/base.json#mes; interno → interno/geoip/base.json#aproximacao |
| `versao / generated_at / modo / arquivos / lacunas / mantidos` | dict | O que o passo gravou em interno/ (SHA-256, tamanho e origem de cada arquivo), se na publicação ou em retropreenchimento, e as lacunas (dado que não existe mais em lugar nenhum). | Escrito por último. No retropreenchimento é o registro de integridade dos arquivos acrescentados, porque o manifesto não muda. | interno → interno/autocontido.json#versao; interno → interno/autocontido.json#generated_at; interno → interno/autocontido.json#modo; interno → interno/autocontido.json#arquivos; interno → interno/autocontido.json#lacunas; interno → interno/autocontido.json#mantidos |
