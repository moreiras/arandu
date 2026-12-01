<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Grupos societários entre operadoras (cruzamento do QSA)

`socios_grupos` · tipo **derivada** · ativa

Cruza o quadro societário das operadoras SCM/SMP/STFC/SeAC: propriedade direta entre CNPJs da base e sócios em comum, classificando relações em 'mesmo_grupo' (quadro idêntico ou controle exclusivo) e 'relacionadas_parcial'. Holdings externas têm o cadastro resolvido via BrasilAPI.

## Resumo

| | |
|---|---|
| Módulo / arquivo | `sources.socios_grupos.enrich` |
| Publicável | sim (exposição: aberta) |
| Política de falha | opcional |
| Cadência (origem atualiza) | mensal |
| Coleta hoje → alvo | semanal → semanal |
| Frescor máximo | 8d |
| Chaves | `cnpj`, `grupo` |
| Entradas | `receita_socios`, `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `receita_cnpj`, `vinculos_dominio_site` |
| Amostra de teste | `tests/fixtures/raw/receita_socios/` |

## Origem e licença

- **URL:** https://brasilapi.com.br/api/cnpj/v1/{cnpj}
- **Formato:** JSON (holdings externas)
- **Licença:** nao_verificado
- **Uso comercial:** `nao_verificado`
- **Termos:** https://brasilapi.com.br/
- **Evidência / ressalvas:** Só para holdings externas à base; ver cnpj_geo. A base do quadro societário vem de receita_socios.

## Saídas

- **Normalizado (normalized/):** `summary/grupos_societarios.json.gz`, `../holdings_cache/cartoes.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `grupos[].grupo_id` | str | Identificador do grupo (determinístico a partir dos CNPJs básicos ordenados). | — | grupos_societarios → grupos_societarios.json.gz#grupos |
| `grupos[].classificacao` | str | Rótulo do tipo de relação que formou o grupo. | Inferido; transitividade não é aplicada dentro do grupo. | grupos_societarios → grupos_societarios.json.gz#grupos |
| `by_cnpj[cnpj].mesmo_grupo` | list | CNPJs com quadro de sócios idêntico ou controlador exclusivo. | Relação TOTAL, não inferida por transitividade. | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].relacionadas_parcial` | list[dict] | CNPJs com sócios em comum, com a contagem e os nomes dos sócios PJ em comum (pessoa física só conta). | PARCIAL: pode haver falso positivo por colisão de nome + CPF mascarado. | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].grupo_inferivel / motivo` | bool / str | `false` com `motivo` = `sa_quadro_sem_acionistas` nas sociedades anônimas (natureza jurídica 2046 e 2054 da Receita, `receita_cnpj`): o quadro da Receita de S.A. traz diretoria e conselho, não acionistas, e não gera ligação. Ausente nas demais empresas. | Decisão P8: grupo não inferido pelo quadro de S.A.; a ligação que vem do quadro de outra empresa em que a S.A. é sócia com participação continua. Comandita por ações (2097) fica como pendência, sem caso no universo. Sem nomes. | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `grupos[].curado / grupos_curados` | dict | Grupo unido por vínculo curado (`grupos_curados` em `config/curada_marcas_operadoras.yaml`): `curado` traz o nome curado e os vínculos aplicados; `grupos_curados` no topo lista os vínculos aplicados e os que ficaram fora (raiz fora da base). Cada vínculo aparece em `by_cnpj[cnpj].relacionadas_parcial` com `tipo_relacao` = `vinculo_curado`, `base`, `fonte` e `grupo_curado`. | Decisão do mantenedor (2026-11-30): controle ou participação entre S.A., que o quadro da Receita não mostra (P8), conferidos em fonte pública (fato relevante, notícia, declaração ao SICI). Une os grupos, mas não entra na classificação total/parcial, que continua dizendo só o que a Receita mostra. O nome curado vale antes da marca curada (`core.nome_grupo`). | grupos_societarios → grupos_societarios.json.gz#grupos |
| `efeito_da_regra.sociedades_anonimas_sem_inferencia` | int | Quantas raízes de CNPJ do universo são S.A. e ficam sem inferência pelo quadro (P8). | — | grupos_societarios → grupos_societarios.json.gz#efeito_da_regra |
| `by_cnpj[cnpj].holdings_externas` | list[dict] | Cadastro completo (BrasilAPI) das controladoras fora do universo de outorgas. | — | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].socios` ⚠️ dado pessoal/contato | list[dict] | Quadro de sócios do CNPJ; nome e CNPJ básico só de sócio PJ. | LGPD: sócio pessoa física ou estrangeiro sai só com tipo e qualificação, sem nome nem CPF (core.cpf.sem_socios_pessoa_fisica). | grupos_societarios → grupos_societarios.json.gz#by_cnpj |

## Limites

CPF mascarado pela Receita: nomes comuns podem colidir (falso positivo). Sócio indireto/oculto não aparece. 'Grupo' é hipótese baseada em quadro societário, não afirmação sobre controle econômico.

## Retenção

- **normalizado:** 52 semanas

## Quem usa

- **Produtos:** `grupos_societarios`, `sici_indicadores`

## Pendências (nao_verificado)

- Nome de sócio PF não é gravado nem servido; o cruzamento continua usando nome + CPF mascarado em memória.
- Linguagem de evidência antes de qualquer afirmação sobre empresas.
