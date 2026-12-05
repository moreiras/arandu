<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Cadastro das empresas de telecom (dados abertos do CNPJ — Receita Federal)

`receita_cnpj` · tipo **bruta** · ativa

Lê, em fluxo e arquivo a arquivo, as partes de Estabelecimentos, Empresas e Simples do dump mensal do CNPJ e guarda só o recorte (CNPJs das outorgas SCM, SMP, STFC e SeAC, do SICI, dos titulares de ASN do Registro.br e das holdings sócias lidas do `receita_socios`, e todo estabelecimento com CNAE 61 principal ou secundário), mais as tabelas de município, natureza jurídica e CNAE. Por estabelecimento: CNPJ, matriz ou filial, situação, datas, UF, município (código da Receita), CNAE principal e secundários, e, por decisão do mantenedor (2026-12-01), e-mail, telefones e endereço completo, inclusive de pessoa natural, só no normalizado (nunca em `published/`, API nem MCP), para casar empresas pelo contato. Por empresa: natureza, capital, porte, Simples e MEI. Conta também, em todas as linhas do dump (qualquer setor), quantas empresas usam cada e-mail, domínio, telefone e endereço dos estabelecimentos guardados (count-min sketch, que só superestima). Não guarda o dump (≈ 7,5 GB por mês).

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.receita_cnpj.collect` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | mensal |
| Coleta hoje → alvo | mensal → mensal |
| Frescor máximo | 45d |
| Chaves | `cnpj` |
| Entradas | `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `anatel_sici`, `registro_br`, `receita_socios` |
| Amostra de teste | `tests/fixtures/raw/receita_cnpj/` |

## Origem e licença

- **URL:** https://arquivos.receitafederal.gov.br/index.php/s/YggdBLfdninEJX9
- **Formato:** zip/csv (`;`, aspas, latin-1, sem cabeçalho; Estabelecimentos com 30 colunas, Empresas e Simples com 7) via WebDAV Nextcloud, uma pasta por mês (AAAA-MM)
- **Licença:** Dados Abertos (Decreto 8.777/2016)
- **Uso comercial:** `nao_verificado`
- **Termos:** https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos/cadastros/cnpj
- **Evidência / ressalvas:** Coleta autorizada expressamente pelo mantenedor em 2026-11-07, apesar do `robots.txt` do host (`User-agent: *` / `Disallow: /`, lido em 2026-11-06). Condições: `User-Agent` identificado, uma requisição por vez, pausa entre downloads (`RECEITA_PAUSA_S`, padrão 2 s), só os arquivos do mês corrente. Layout conferido em 2026-11-07 contra o arquivo real Estabelecimentos1.zip de 2026-10 (30 colunas). Empresário individual (natureza 213-5): sem razão social nem nome fantasia, porque o nome é o da pessoa física.

## Saídas

- **Normalizado (normalized/):** `summary/receita_cnpj.json.gz`, `summary/receita_cnpj_contatos.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `estabelecimentos[cnpj8][]` | lista | Estabelecimentos do recorte de telecom por CNPJ básico. `c` CNPJ de 14 dígitos, `m` 1 matriz ou 2 filial, `s` situação cadastral (02 ativa, 08 baixada), `d` início da atividade, `ds` data da situação, `u` UF, `mu` código de município da Receita, `p` CNAE principal, `x` CNAEs secundários (até 20), `n` nome fantasia (ausente em empresário individual). | Estes campos podem ser publicados (lista branca `core.receita_cnpj.CAMPOS_PUBLICAVEIS`). O município é código da Receita (não é IBGE): a tradução é feita no produto, por nome e UF. | — |
| `contatos[cnpj8][].em / .t / .en` ⚠️ dado pessoal/contato | dict | Em `receita_cnpj_contatos.json.gz` (esquema 3; até o esquema 2, nos próprios estabelecimentos), com `c` e `m` do estabelecimento. Contato e endereço do estabelecimento (decisão M4, 2026-12-01): `em` e-mail em minúsculas; `t` lista de telefones DDD+número, só dígitos (colunas DDD1/TEL1 e DDD2/TEL2; fax não entra); `en` endereço (`tl` tipo do logradouro, `lg` logradouro, `nu` número, `co` complemento, `ba` bairro, `cep`). Chaves ausentes quando o dado está em branco. | Dado pessoal quando o titular é pessoa natural (empresário individual, MEI), mantido ainda assim; finalidade: casamento de vínculos entre empresas do mesmo grupo. Só no normalizado (retenção curta); nunca em `published/`, nas respostas da API nem nas do MCP. Os consumidores usam a lista branca `core.receita_cnpj.publicavel`; `tests/products/test_privacidade_contato_receita.py` reprova qualquer ocorrência no publicado. | — |
| `contatos_frequencia` ⚠️ dado pessoal/contato | dict | Em `receita_cnpj_contatos.json.gz`. Para cada e-mail, domínio de e-mail, telefone e endereço (`CEP\|LOGRADOURO\|NUMERO`, normalizado) dos estabelecimentos guardados, o número de empresas (CNPJs básicos, de qualquer setor) que o usam em todo o dump. Estimativa por count-min sketch (`core.count_min`; `config/vinculos.yaml`, seção `receita`): nunca menor que a contagem real, até o teto de 255. | Interno (chaves são os próprios contatos), nunca publicado. Filiais da mesma empresa separadas por outra empresa, ou em outra parte do dump, superestimam: erro na direção segura (o contato parece mais frequente e liga menos). | — |
| `empresa[cnpj8]` | dict | Natureza jurídica, capital social, porte (00 não informado, 01 micro, 03 pequeno, 05 demais) e razão social. | Empresário individual (natureza 2135) não leva razão social. | — |
| `simples[cnpj8]` | dict | Opção pelo Simples Nacional e pelo MEI, com as datas de opção e de exclusão. | — | — |
| `municipios_rfb / naturezas / cnaes` | dict | Tabelas de apoio da Receita (código → nome), restritas aos CNAEs que aparecem no recorte. | — | — |
| `dump_reference / linhas_lidas / estabelecimentos_guardados / universo_cnpjs_basicos / universo_por_origem / esquema / contagem` | dict | Mês (AAAA-MM) do dump, linhas lidas, estabelecimentos guardados, tamanho do universo de CNPJs (e de cada origem, a saber outorga, sici, titular_asn e holding), versão do formato do arquivo (2 = com contato) e parâmetros do sketch. | — | — |

## Limites

Uma passada pelos Estabelecimentos (e a contagem de contatos, em todas as linhas, na mesma passada): uma filial de CNAE diferente de 61 de uma empresa que só se revela telecom por outro estabelecimento, e que não está nas outorgas nem no SICI, não entra. O cadastro é o da data do dump (mensal), não o de hoje. Município por nome e UF: homônimos na mesma UF não existem, mas grafias diferentes entre a Receita e o IBGE podem ficar sem casamento.

## Retenção

- **normalizado:** 2 versões (contém contato e endereço, inclusive de pessoa natural)

## Quem usa

- **Fontes derivadas:** `siasg_contratos`, `socios_grupos`, `vinculos_contato`
- **Produtos:** `cadastro_empresas`, `contratos`, `contratos_servicos`, `interno`

## Pendências (nao_verificado)

- Termos de uso do conjunto CNPJ e uso comercial não lidos (a página oficial exige JavaScript); revisão jurídica em aberto.
- O `robots.txt` do host segue `Disallow: /` e a coleta vale pela autorização expressa do mantenedor; ela para se a Receita pedir.
