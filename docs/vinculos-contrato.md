# Contrato de dados do vínculo entre empresas (grupo econômico)

Referência para quem implementa o [plano](../plano-melhoria-vinculos.md). O código do contrato é [core/vinculos.py](../core/vinculos.py);
os parâmetros, [config/vinculos.yaml](../config/vinculos.yaml). Decisões do mantenedor (2026-12-01): o `grupo_id` reúne vínculos societários
e operacionais (M1); `forte` e `provavel` entram no grupo, rotulados (M2); gestão comum entra no grupo (M3); contato e endereço da Receita
são gravados no normalizado, inclusive de pessoa natural, e **nunca** saem por API, MCP ou `published/` (M4); o universo do quadro de
sócios inclui titulares de ASN e holdings (M5); RDAP de domínio e rodapé de site (M6).

## 1. Aresta

`core.vinculos.aresta(a, b, tipo, grau, evidencias, **detalhe)`:

```json
{"a": "11111111", "b": "22222222", "tipo": "contato", "grau": "provavel",
 "evidencias": [{"tipo": "email_comum", "fonte": "anatel_scm", "data": "2026-11-29", "frequencia": 2}],
 "detalhe": {"reforcos": ["nome"]}}
```

- `tipo` ∈ `societaria`, `gestao`, `titular`, `curada`, `contato`, `dominio`, `site`.
- `grau` ∈ `forte`, `provavel`, `indicio`.
- `evidencias[].tipo` (vocabulário aberto, em snake_case): `participacao_direta`, `socio_em_comum`, `holding_em_comum`,
  `holding_profundidade_1`, `administrador_em_comum`, `titular_mei_cpf`, `vinculo_curado`, `email_comum`, `dominio_comum`, `telefone_comum`,
  `endereco_comum`, `dominio_rdap_asn`, `dominio_peeringdb_asn`, `titular_dominio`, `site_publica_cnpj`, `redirecionamento_dominio`.
- `evidencias[].fonte`: id da fonte do catálogo (`receita_socios`, `receita_cnpj`, `anatel_scm`, `rdap_contatos`, `peeringdb_networks`, …).
- **Proibido** em qualquer campo: nome de pessoa física, CPF (mesmo mascarado), e-mail, telefone, endereço, domínio de e-mail de pessoa.
  `detalhe` leva só contagens, códigos de qualificação e rótulos.

## 2. Produtores

Cada família de sinal grava `normalized/{date}/summary/vinculos_<produtor>.json.gz` com `core.vinculos.gravar_produtor`:

| Produtor | Módulo | Tipos que emite |
|---|---|---|
| `contato` | `sources/vinculos_contato` | `contato`, `dominio` (domínio de contato RDAP/PeeringDB do ASN) |
| `dominio_site` | `sources/vinculos_dominio_site` | `dominio` (titular do domínio pelo RDAP), `site` |

As arestas `societaria`, `gestao`, `titular` e `curada` são calculadas dentro de `sources.socios_grupos.enrich`, que é o combinador: ele lê
os produtores (`ler_produtores`), junta às suas e chama `combinar`. Produtor ausente não é erro.

## 3. `grupos_societarios.json.gz` (normalizado e publicado)

Campos novos (os antigos continuam, por compatibilidade):

- `grupos[]`:
  - `membros`: `[{"cnpj_basico", "grau", "tipos", "sem_outorga": bool, "papel"?: "titular_asn" | "holding"}]`;
  - `graus`: `{"forte": n, "provavel": n}`;
  - `ancora`: raízes do núcleo forte âncora;
  - `cnpj_basicos` e `cnpjs` passam a incluir os membros sem outorga (para titular de ASN, os CNPJs do Registro.br; para holding, a matriz).
- `by_cnpj[cnpj]` (também para CNPJs de membros sem outorga): `grau_no_grupo`, `tipos_ligacao`, `sem_outorga`.
- Cada item de `mesmo_grupo` e `relacionadas_parcial`: `grau`, `tipo_ligacao`, `evidencias` (formato da seção 1).
- Topo: `regra_agrupamento` (texto e parâmetros publicados), `produtores` (cabeçalhos), `fusoes_bloqueadas` (lista de pares de raízes),
  `indicios` (só a contagem), `efeito_da_regra` (comparação com a regra anterior).

## 4. `receita_cnpj.json.gz` e `receita_cnpj_contatos.json.gz` (só normalizado; nunca publicado)

- Universo: outorgas, SICI, titulares de ASN do Registro.br e holdings sócias (lidas de `receita_socios`), além do CNAE 61.
- Esquema 3: o cadastro (`receita_cnpj.json.gz`) só tem campos publicáveis e aponta o arquivo de contato em `arquivo_contatos`. O contato
  fica em `receita_cnpj_contatos.json.gz`, lido só por `vinculos_contato`: `contatos[raiz]` é a lista dos estabelecimentos com algum
  contato, cada um com `c` (CNPJ), `m` (1 matriz, 2 filial), `em` (e-mail em minúsculas), `t` (lista de telefones `DDD+número`, só
  dígitos) e `en` (`{"tl", "lg", "nu", "co", "ba", "cep"}`). No esquema 2, `em`, `t`, `en` e `contatos_frequencia` ficavam no cadastro.
- A chave de telefone para casar é `DDD + 8 últimos dígitos` (`core.contatos.telefone`): o nono dígito do celular não conta, e número
  sem DDD válido (0800, 0300) é descartado.
- `contatos_frequencia` (no arquivo de contato): `{"email": {valor: n}, "dominio": {valor: n}, "telefone": {valor: n}, "endereco": {chave: n}}`, só para os
  valores que aparecem no universo; `n` é o número de **empresas (CNPJs básicos) de qualquer setor** na Receita inteira. Contagem
  aproximada por count-min sketch, que só superestima (erro na direção segura: contato parece mais frequente e liga menos).
  `endereco` usa a chave `CEP|logradouro|número` normalizada.

## 5. API, MCP e interface

- `asns_vinculados` ganha o vínculo `grupo`: `{"asn", "vinculo": "grupo", "selo": "inferido", "grau", "tipo_ligacao", "evidencias",
  "cnpj_registro"}`. Ordem de força: `cnpj`, `raiz`, `grupo`, `marca`, `rede_terceiro`, `estrangeiro`. `com_asn` vale para `cnpj`,
  `raiz`, `grupo`, `marca`, `rede_terceiro`.
- `GET /grupos/{id}`: `membros` com `grau` e `tipos`, `graus`, e ao lado de cada soma a versão `somas_fortes` (só fato e forte).
- Nenhum contato, nome de pessoa física ou CPF em resposta pública ou do MCP; a evidência sai só pelo tipo.
