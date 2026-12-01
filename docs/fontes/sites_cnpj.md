<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# CNPJ publicado na página inicial dos sites das empresas e redirecionamento de domínio

`sites_cnpj` · tipo **bruta** · ativa

Para os domínios corporativos (e-mails das outorgas da Anatel, contatos RDAP dos ASNs e website do PeeringDB), baixa SÓ a página inicial (https; se a conexão falhar, http), em rodízio lento, e extrai os CNPJs de dígito verificador válido (rodapé "CNPJ 00.000.000/0000-00"). Respeita o `robots.txt` de cada host (lido uma vez por rodada; proibido ou indisponível: não baixa), uma requisição por vez, no mínimo 1 s entre requisições (padrão 1,5 s), tempo curto, no máximo 1 MiB lido por página, até 4 redirecionamentos (cada salto confere o `robots.txt` do host) e registra o host final do redirecionamento. Guarda só: domínio, data, host e domínio finais, CNPJs válidos e situação. NADA do conteúdo da página. Alimenta o produtor `vinculos_dominio_site` (site publica o CNPJ de outra empresa; domínio que redireciona para o de outra empresa). Dado interno: só em normalized/.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.sites_cnpj.collect` |
| Publicável | não (exposição: nenhuma) |
| Política de falha | opcional |
| Cadência (origem atualiza) | irregular |
| Coleta hoje → alvo | diaria → diaria |
| Frescor máximo | 60d |
| Chaves | `cnpj` |
| Entradas | `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `rdap_contatos`, `peeringdb_networks` |
| Amostra de teste | `tests/fixtures/raw/sites_cnpj/` |

## Origem e licença

- **URL:** https://{dominio}/
- **Formato:** HTML da página inicial de sites de terceiros (só o CNPJ é extraído; o conteúdo não é guardado)
- **Licença:** nao_verificado
- **Uso comercial:** `nao_verificado`
- **Termos:** nao_verificado
- **Evidência / ressalvas:** Sites de terceiros, sem termos únicos. Condições da coleta: `User-Agent` identificado, `robots.txt` respeitado, uma requisição por vez, ≥ 1 s entre requisições, só a página inicial, só CNPJ (dado público de pessoa jurídica que a própria empresa publica) extraído. O destino é um molde (`{dominio}`): o executor o trata como um único destino e nunca roda duas coletas dele ao mesmo tempo.

## Saídas

- **Normalizado (normalized/):** `summary/sites_cnpj.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `dominios[dominio].cnpjs` | list[str] | CNPJs de 14 dígitos, com dígito verificador válido, encontrados na página inicial do domínio. | Só o número; nada do texto em volta. Sem pontuação, só conta depois da palavra "CNPJ". Uma página com CNPJ de 3 raízes ou mais pode ser lista de parceiros: o vínculo sai provável, nunca forte. | — |
| `dominios[dominio].host_final / dominio_final` | str | Host em que a página inicial terminou depois dos redirecionamentos, e o domínio registrável dele. | Só o host, nunca a URL completa. Base da aresta `redirecionamento_dominio`. | — |
| `dominios[dominio].em / tentou_em / status` | dict | Data da leitura, data da tentativa e situação (`ok`, `robots_proibe`, `robots_indisponivel`, `sem_resposta`, `http_erro`, `nao_texto`, `redirecionamentos_demais`). | Lido há menos de 30 dias não volta ao rodízio. | — |
| `cobertura` | dict | Domínios no universo, lidos, contagem por situação, com CNPJ e datas da leitura mais antiga e mais recente. | — | — |

## Limites

Cobertura em rodízio. Só a página inicial e só o primeiro 1 MiB do documento (rodapé além disso não é visto); site que monta o rodapé por JavaScript não é lido; página que proíbe por `robots.txt` não é baixada. O CNPJ no site pode ser de parceiro, de cliente ou de contador, por isso a aresta depende do número de raízes na página.

## Retenção

- **normalizado:** 2 versões (o estado do rodízio vive no mais recente)

## Quem usa

- **Fontes derivadas:** `vinculos_dominio_site`

## Pendências (nao_verificado)

- Termos de uso dos sites de terceiros não se aplicam em bloco; a regra é o `robots.txt` de cada host. Confirmar com o mantenedor a coleta de páginas iniciais de sites de empresas (decisão M6, 2026-12-01).
