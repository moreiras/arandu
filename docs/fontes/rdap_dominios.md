<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Titular dos domínios .br corporativos no RDAP do Registro.br (CNPJ)

`rdap_dominios` · tipo **bruta** · ativa

Consulta `GET https://rdap.registro.br/domain/{dominio}` (RDAP, RFC 9083) em rodízio lento, um domínio por vez, para os domínios `.br` corporativos (fora dos provedores de e-mail gratuito e dos órgãos públicos) que aparecem nos e-mails das outorgas da Anatel, nos contatos RDAP dos ASNs e no website do PeeringDB. Guarda só o domínio, a data da leitura, o CNPJ do titular (entidade `registrant`, `publicIds` do tipo `cnpj`, dígito verificador conferido) e a situação. CPF de titular pessoa física NÃO é gravado, nem nome, endereço, e-mail ou representante legal. Alimenta o produtor `vinculos_dominio_site` (domínio de contato usado por uma empresa e titular de outra). Dado interno: só em normalized/, nunca em published/, API ou MCP. A resposta incompleta (sem o `registrant`) não conta como leitura.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.rdap_dominios.collect` |
| Publicável | não (exposição: nenhuma) |
| Política de falha | opcional |
| Cadência (origem atualiza) | continua |
| Coleta hoje → alvo | diaria → diaria |
| Frescor máximo | 90d |
| Chaves | `cnpj` |
| Entradas | `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `rdap_contatos`, `peeringdb_networks` |
| Amostra de teste | `tests/fixtures/raw/rdap_dominios/` |

## Origem e licença

- **URL:** https://rdap.registro.br/domain/
- **Formato:** JSON RDAP (RFC 9083; entidade `registrant` com `publicIds[{type, identifier}]`, `vcardArray`, `legalRepresentative`)
- **Licença:** nao_verificado
- **Uso comercial:** `nao_verificado`
- **Termos:** nao_verificado
- **Evidência / ressalvas:** Serviço público do Registro.br, o mesmo host do `rdap_contatos`. Termos de uso do RDAP não lidos pelo executor. Formato conferido em 2026-12-01 com duas consultas (nic.br e registro.br): a resposta traz o documento do titular (`publicIds` com `type: cnpj`; para pessoa física o tipo é de CPF). Coletor com User-Agent identificado, uma consulta por vez e intervalo de `RDAP_DOMINIOS_INTERVALO_S` (padrão 10 s, conservador: a medição do `rdap_contatos` mostra que ritmo alto degrada a resposta sem aviso).

## Saídas

- **Normalizado (normalized/):** `summary/rdap_dominios.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `dominios[dominio].documento` ⚠️ dado pessoal/contato | str | CNPJ de 14 dígitos do titular do domínio no Registro.br (dígito verificador conferido); nulo se o titular não tem CNPJ. | Titular pessoa física (CPF) fica sem documento: nada é gravado. Só alimenta a aresta `titular_dominio` do vínculo entre empresas; nunca sai por API, MCP ou published/. | — |
| `dominios[dominio].em / tentou_em / status` | dict | Data da última leitura VÁLIDA (`em`; nula se só houve respostas incompletas), data da última tentativa e situação (`ok`, `titular_sem_cnpj`, `nao_encontrado`, `incompleto`). | Incompleta não conta como leitura: a anterior continua valendo com a data dela. Lido há menos de 60 dias não volta ao rodízio. | — |
| `cobertura` | dict | Domínios no universo, com leitura válida, com CNPJ, titular sem CNPJ, não encontrados e datas da leitura mais antiga e mais recente. | Declarada ("N de M domínios lidos"); domínio sem leitura não é domínio sem titular. | — |

## Limites

Cobertura em rodízio (dias até cobrir o universo dependem do ritmo). Só domínios `.br`. O titular do domínio é o que o Registro.br publica; pode ser contador, consultoria ou provedor de hospedagem, por isso a aresta só vale para domínio usado por poucas empresas. Sem nome, endereço, e-mail nem representante legal.

## Retenção

- **normalizado:** 2 versões (o estado do rodízio vive no mais recente)

## Quem usa

- **Fontes derivadas:** `vinculos_dominio_site`

## Pendências (nao_verificado)

- Termos de uso do RDAP do Registro.br não lidos (licenca/uso_comercial/termos nao_verificado). Mesmo host do rdap_contatos: o executor serializa as duas coletas.
- Ritmo (RDAP_DOMINIOS_INTERVALO_S) e doses por execução: confirmar com `arandu continuo` real (medir se a resposta degrada).
