<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Vínculos entre empresas por titular de domínio e por CNPJ no site (produtor do grupo econômico)

`vinculos_dominio_site` · tipo **derivada** · ativa

Produtor `dominio_site` do vínculo entre empresas (plano-melhoria-vinculos.md, F4). Cruza os domínios corporativos que cada raiz de CNPJ usa nos contatos (e-mails das outorgas, contatos RDAP dos ASNs, website do PeeringDB) com o titular do domínio no RDAP (`rdap_dominios`) e com o CNPJ publicado no site (`sites_cnpj`) e grava as arestas: `titular_dominio` (tipo `dominio`, forte), `site_publica_cnpj` (tipo `site`; forte se a página publica também o CNPJ da outra empresa ou só uma outra raiz, provável com 3 raízes ou mais) e `redirecionamento_dominio` (tipo `dominio`, provável). Domínio usado por mais de 3 raízes é de terceiro e não liga. A aresta leva só as raízes, o tipo, o grau e a evidência {tipo, fonte, data}: nunca domínio, URL, e-mail nem conteúdo de página. Lido pelo agrupamento (`socios_grupos`), que o combina às demais arestas.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.vinculos_dominio_site.enrich` |
| Publicável | não (exposição: nenhuma) |
| Política de falha | opcional |
| Cadência (origem atualiza) | continua |
| Coleta hoje → alvo | diaria → diaria |
| Frescor máximo | 30d |
| Chaves | `cnpj` |
| Entradas | `rdap_dominios`, `sites_cnpj`, `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `rdap_contatos`, `peeringdb_networks`, `registro_br` |
| Amostra de teste | `tests/fixtures/raw/rdap_dominios/` |

## Saídas

- **Normalizado (normalized/):** `summary/vinculos_dominio_site.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `arestas[]` | list[dict] | Aresta do contrato de vínculo (docs/vinculos-contrato.md, seção 1): raízes `a` e `b` (8 dígitos), `tipo` (`dominio` ou `site`), `grau` (`forte` ou `provavel`) e `evidencias[]` com `tipo` (`titular_dominio`, `site_publica_cnpj`, `redirecionamento_dominio`), `fonte` e `data`. | Inferido; rotulado forte ou provável. Sem nome de pessoa, e-mail, telefone, domínio nem URL. | — |

## Limites

Depende da cobertura dos dois coletores em rodízio (domínio ainda não lido não gera aresta). Domínio de contador, consultoria ou hospedagem pode ter titular e site que ligam empresas sem relação de grupo; o limite de raízes por domínio e o grau provável para páginas com vários CNPJs reduzem, e a calibração (F0) mede, o erro.

## Retenção

- **normalizado:** 2 versões

## Quem usa

- **Fontes derivadas:** `socios_grupos`
