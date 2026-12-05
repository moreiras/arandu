<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Quem vende conectividade e telecom ao poder público

`contratos_servicos` · produto

Contratações do Compras.gov.br (Lei 14.133) por classe de serviço, UF do órgão comprador, região e esfera, e por UF as empresas que venderam telecom a órgãos da UF, com o que só este projeto cruza: ASN do titular, PTTs do IX.br em que a empresa tem sessão própria, acessos de banda larga fixa declarados ao SICI na UF e grupo econômico (membros fortes e prováveis, com as contagens só com vínculo forte ao lado). Contagens de contratações, não participação de mercado. Empresas em ordem alfabética, sem valor por fornecedor. A classe é inferida por regra sobre o objeto e erra; ausência não é zero.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.contratos_servicos.build` |
| Chaves de junção | `cnpj`, `asn`, `ixp` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [siasg_contratos](../fontes/siasg_contratos.md) — uso comercial: `permitido`
- fonte [receita_cnpj](../fontes/receita_cnpj.md) — uso comercial: `nao_verificado`
- fonte [curada_contratos_classes](../fontes/curada_contratos_classes.md) — uso comercial: `permitido`
- fonte [curada_contratos_servicos](../fontes/curada_contratos_servicos.md) — uso comercial: `permitido`
- fonte [anatel_sici](../fontes/anatel_sici.md) — uso comercial: `permitido`
- fonte [lg_ixbr](../fontes/lg_ixbr.md) — uso comercial: `nao_verificado`
- produto [contratos](contratos.md)
- produto [sici](sici.md)
- produto [asn_docs](asn_docs.md)
- produto [ixp_docs](ixp_docs.md)
- produto [grupos_societarios](grupos_societarios.md)

## Saídas

- **Publicado:** `contratos/servicos.json.gz`, `contratos/ufs.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `nacional` | dict | Por recorte (`telecom`, `conectividade`, `fora_telecom`, `nao_classificada`): contratações, itens, órgãos, fornecedores (raízes de CNPJ), grupos (unidades distintas: grupo econômico, ou a raiz quando não tem grupo), `grupos_fortes` (só vínculo de fato e de grau forte), valor homologado e valor mediano por contratação. | INFERIDO: a classe vem de regra sobre o objeto. Cada contratação conta uma vez, mesmo com itens de duas empresas. Contagem, não participação de mercado. | contratos_servicos → contratos/servicos.json.gz#nacional |
| `por_classe / marcadores` | list / dict | Por classe principal, contratações, itens, órgãos, fornecedores, valor e valor mediano por contratação; e as contratações com os marcadores `bgp_as` e `anti_ddos`. | INFERIDO. A classe fina erra mais que a separação entre telecom e fora de telecom (ver `classificacao.avaliacao`). | contratos_servicos → contratos/servicos.json.gz#por_classe; contratos_servicos → contratos/servicos.json.gz#marcadores |
| `por_regiao / por_uf` | list | Por região e por UF do órgão comprador: contratações de telecom e de conectividade, órgãos, fornecedores, grupos e grupos fortes de conectividade, valor de conectividade e a parcela desse valor que vem da maior contratação (para mostrar quando um contrato domina). | INFERIDO. A UF é a do órgão comprador, não a do local de entrega. Só entram regiões e UFs com alguma contratação lida; ausência não é zero. | contratos_servicos → contratos/servicos.json.gz#por_regiao; contratos_servicos → contratos/servicos.json.gz#por_uf |
| `linhas` | list | Tabela longa por UF, esfera e classe principal, com contratações, itens, órgãos, fornecedores e valor, ordenada por UF, esfera e classe, para filtros e para o motor de consulta. | — | contratos_servicos → contratos/servicos.json.gz#linhas |
| `ufs[UF]` | dict | Por UF: a região, o resumo (contratações de telecom e de conectividade, órgãos, fornecedores e grupos de conectividade, por esfera e por classe), os fornecedores e os grupos econômicos. | INFERIDO. Sem valor por fornecedor. | contratos_servicos → contratos/ufs.json.gz#ufs |
| `ufs[UF].fornecedores` | list | Toda raiz de CNPJ com ao menos uma contratação de telecom de órgão da UF, em ordem alfabética pelo nome da empresa: CNPJ consultado (matriz), empresa, grupo e se o vínculo é só provável, ASNs do titular, PTTs com sessão própria, acessos de banda larga fixa na UF declarados ao SICI (nulo se não declara), contratações de telecom e de conectividade, órgãos atendidos, esferas, classes, marcadores e data do último resultado. | INFERIDO e MEDIDO. Traz `cnpj` e `empresa`, por isso fica sujeito à regra de pessoa natural da publicação (empresário individual e MEI saem pelo nome fantasia ou pelo rótulo "Empresário individual", com o CNPJ mascarado). Sem valor por fornecedor; a ordem é alfabética, não é ranking. | contratos_servicos → contratos/ufs.json.gz#ufs.fornecedores |
| `ufs[UF].grupos` | list | Grupos econômicos com mais de uma empresa fornecedora na UF ou com mais de um membro: empresas fornecedoras, ASNs (até o teto), PTTs com sessão própria, contratações de telecom e de conectividade, órgãos, se o vínculo é só provável e, em `fortes`, as mesmas contagens só com vínculo de fato e de grau forte. | INFERIDO: o grupo econômico tem grau. A evidência do vínculo não é publicada, só o tipo e o grau nos produtos de grupo. | contratos_servicos → contratos/ufs.json.gz#ufs.grupos |
| `cobertura / insumos / classificacao / metodo_versao` | dict / int | Contratações lidas, com UF, sem UF, sem objeto lido e com esfera; raízes no universo, lidas e com contratação; o que havia de cada insumo na data; o bloco da classificação (rótulos, grupo de conectividade e medição de acerto); a versão do método. | — | contratos_servicos → contratos/servicos.json.gz#cobertura; contratos_servicos → contratos/servicos.json.gz#insumos; contratos_servicos → contratos/servicos.json.gz#classificacao; contratos_servicos → contratos/servicos.json.gz#metodo_versao; contratos_servicos → contratos/ufs.json.gz#cobertura; contratos_servicos → contratos/ufs.json.gz#insumos; contratos_servicos → contratos/ufs.json.gz#classificacao; contratos_servicos → contratos/ufs.json.gz#metodo_versao |
| `metodo / limites / fonte / licenca / aviso / coletado_em / natureza / ordem / snapshot_date / generated_at` | dict / list / str | O método em texto, os limites (só Compras.gov.br, só matriz, universo de telecom, esfera federal sobre-representada, UF do órgão comprador, contagem e não mercado, classe por regra, ausência não é zero), a fonte e licença, o aviso, a data da coleta e o rótulo de natureza. | — | contratos_servicos → contratos/servicos.json.gz#metodo; contratos_servicos → contratos/servicos.json.gz#limites; contratos_servicos → contratos/servicos.json.gz#fonte; contratos_servicos → contratos/servicos.json.gz#licenca; contratos_servicos → contratos/servicos.json.gz#aviso; contratos_servicos → contratos/servicos.json.gz#coletado_em; contratos_servicos → contratos/servicos.json.gz#natureza; contratos_servicos → contratos/servicos.json.gz#snapshot_date; contratos_servicos → contratos/servicos.json.gz#generated_at; contratos_servicos → contratos/ufs.json.gz#metodo; contratos_servicos → contratos/ufs.json.gz#limites; contratos_servicos → contratos/ufs.json.gz#fonte; contratos_servicos → contratos/ufs.json.gz#licenca; contratos_servicos → contratos/ufs.json.gz#aviso; contratos_servicos → contratos/ufs.json.gz#coletado_em; contratos_servicos → contratos/ufs.json.gz#natureza; contratos_servicos → contratos/ufs.json.gz#ordem; contratos_servicos → contratos/ufs.json.gz#snapshot_date; contratos_servicos → contratos/ufs.json.gz#generated_at |

## Limites

Só contratações realizadas no Compras.gov.br e só a matriz de cada raiz; o universo é o de empresas de telecom (outorga, SICI ou CNAE 61); a esfera federal está sobre-representada; a UF é a do órgão comprador, não a da entrega; contagens de contratações, não participação de mercado; a classe vem de regra automática e erra; o grupo econômico é inferido e tem grau; sessão própria é a vista no route server; ausência não é zero.
