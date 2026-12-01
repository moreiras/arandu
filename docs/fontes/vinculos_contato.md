<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Vínculos entre empresas por contato em comum

`vinculos_contato` · tipo **derivada** · ativa

Produtor de arestas `contato` e `dominio` entre raízes de CNPJ para o agrupamento (`socios_grupos`). Cruza e-mail, domínio, telefone e endereço das outorgas da Anatel e da Receita com os contatos RDAP e PeeringDB e o site da rede, descartando o que é de escritório, consultoria ou e-mail gratuito: raridade no universo (o e-mail herda a frequência do domínio), frequência na Receita inteira, coerência entre o núcleo do domínio e o nome das empresas e termos de escritório (só rebaixam). Forte exige dois tipos de contato independentes com fonte operacional, ou da Receita e da Anatel; provável, um sinal raro com reforço; o resto é indício. Grava também um arquivo interno de contatos frequentes para a revisão.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.vinculos_contato.enrich` |
| Publicável | não (exposição: nenhuma) |
| Política de falha | opcional |
| Cadência (origem atualiza) | semanal |
| Coleta hoje → alvo | semanal → semanal |
| Frescor máximo | 8d |
| Chaves | `cnpj`, `asn` |
| Entradas | `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `receita_cnpj`, `rdap_contatos`, `registro_br`, `peeringdb_networks`, `peeringdb_contacts`, `anatel_sici` |
| Amostra de teste | `tests/fixtures/raw/vinculos_contato/` |

## Saídas

- **Normalizado (normalized/):** `summary/vinculos_contato.json.gz`, `summary/contatos_frequentes.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `arestas[]` | list[dict] | Aresta entre duas raízes de CNPJ: `a`, `b`, `tipo` (`contato` ou `dominio`), `grau` (`forte`, `provavel`, `indicio`), `evidencias` e `detalhe` (reforços, número de tipos de contato, se há fonte operacional). | Evidência só com tipo, fonte, data e frequência: nunca e-mail, telefone, endereço nem domínio de pessoa (core.vinculos.aresta rejeita outras chaves; teste de privacidade em tests/sources/test_t1_vinculos_contato.py). O contato de origem fica no normalizado das fontes, que já é restrito. | — |
| `metricas` | dict | Arestas por tipo e grau, contatos descartados por regra (frequência no universo, frequência na Receita, domínio sem relação com o nome, termo de escritório, domínio gratuito), raízes com sinal e entradas lidas. | — | — |
| `contatos_frequentes.dominios[]` | list[dict] | Domínios corporativos em mais raízes que o limite, com o número de raízes e de empresas na Receita, para a revisão mensal dos limites e dos termos (plano 5.4, regra 7). | Arquivo interno, não publicável. E-mails, telefones e endereços frequentes saem só como histograma de contagens, sem o valor. | — |

## Limites

Contato cadastral (Receita, Anatel) costuma ser preenchido por contador ou consultoria: nunca dá grau forte sozinho. Sem `contatos_frequencia` na Receita (arquivo anterior à leitura dos contatos) a frequência fora do universo não é conferida. Coerência entre domínio e nome é lexical: marca diferente da razão social não passa.

## Retenção

- **normalizado:** 4 semanas (deriva de dado de contato)
