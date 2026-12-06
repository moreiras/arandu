<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Grupos econômicos entre empresas (combinador de vínculos societários e operacionais)

`socios_grupos` · tipo **derivada** · ativa

Combinador do grupo econômico (decisões M1, M2, M3 e M5 do mantenedor, 2026-12-01). Os nós são as raízes de CNPJ das outorgas SCM/SMP/STFC/SeAC, os titulares de ASN do Registro.br e as holdings sócias cujo quadro foi lido. As arestas, cada uma com tipo, grau (forte ou provável) e evidências, vêm de: participação societária (propriedade direta, sócio em comum, holding em profundidade 1); gestão (a mesma pessoa na administração de uma empresa e com participação ou administração em outra, inclusive no quadro de S.A.; o quadro de empresa baixada ou nula não liga por gestão, porque fica congelado na baixa); titular de empresário individual (CPF na razão social da outorga); vínculo curado; e dos produtores externos de contato, domínio e site (`vinculos_<produtor>.json.gz`, opcionais). Forte e provável entram no `grupo_id`, sempre rotulados; indício fica fora. As relações diretas continuam em 'mesmo_grupo' (quadro idêntico ou controle exclusivo) e 'relacionadas_parcial' (as demais, com `grau`, `tipo_ligacao` e `evidencias`). Empresa baixada ou nula fica no grupo só com ASN no Registro.br, acessos declarados ao SICI depois da baixa ou pelo menos duas empresas ativas no grupo, e sai marcada (`situacao_cadastral`, `data_situacao`, `atividade_apos_baixa`). Holdings externas têm o cadastro resolvido via BrasilAPI.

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
| Entradas | `receita_socios`, `anatel_scm`, `anatel_smp`, `anatel_stfc`, `anatel_seac`, `receita_cnpj`, `vinculos_dominio_site`, `registro_br` |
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
| `grupos[].grupo_id` | str | Identificador do grupo (`grp_` + o menor CNPJ básico do componente, inclusive de membro sem outorga). Desde a decisão M1 o grupo reúne vínculos societários e operacionais; os snapshots anteriores guardam o significado antigo (só participação). | — | grupos_societarios → grupos_societarios.json.gz#grupos |
| `grupos[].classificacao` | str | Rótulo do tipo de relação de participação que formou o grupo (total, parcial ou misto, calculado só sobre as arestas de participação). Grupo sem nenhuma aresta de participação (só gestão, titular, contato...) sai `parcial` com `tem_participacao: false`. | Inferido; transitividade não é aplicada dentro do grupo. | grupos_societarios → grupos_societarios.json.gz#grupos |
| `grupos[].membros / graus / ancora` | list[dict] / dict / list[str] | Cada membro: `cnpj_basico`, `grau` (forte ou provável: o do elo mais fraco do melhor caminho até a âncora), `tipos` (tipos das ligações do grupo que tocam nele), `sem_outorga` e, se for o caso, `papel` (`titular_asn` ou `holding`). `graus` conta os membros por grau; `ancora` lista as raízes do maior núcleo forte. `cnpj_basicos`, `cnpjs` e `by_cnpj` incluem os membros sem outorga (para titular de ASN, os CNPJs do Registro.br; para holding, a matriz). | Holding que liga menos de duas outras raízes não entra no grupo. Nenhum nome de pessoa, CPF ou contato. | grupos_societarios → grupos_societarios.json.gz#grupos |
| `by_cnpj[cnpj].grau_no_grupo / tipos_ligacao / sem_outorga / papel` | str / list[str] / bool / str | Grau da empresa no grupo, tipos das ligações dela e se não tem outorga (nesse caso, o papel). | — | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `regra_agrupamento / produtores / fusoes_bloqueadas / indicios` | dict / dict / list / int | A regra e os parâmetros publicados (limite de fusão provável, guarda de grau, titular), o cabeçalho de cada produtor externo lido, os pares de raízes cuja fusão por aresta provável a guarda impediu e a contagem de arestas de grau indício (fora do grupo). | — | grupos_societarios → grupos_societarios.json.gz |
| `by_cnpj[cnpj].mesmo_grupo` | list | CNPJs com quadro de sócios idêntico ou controlador exclusivo, cada um com `grau`, `tipo_ligacao` e `evidencias` (só o tipo, a fonte e a data; nunca o valor). | Relação TOTAL, não inferida por transitividade. | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].relacionadas_parcial` | list[dict] | CNPJs com sócios em comum (a contagem e os nomes dos sócios PJ; pessoa física só conta) e as demais ligações do grupo (`tipo_relacao` = gestao, titular, contato, dominio, site, vinculo_curado), cada uma com `grau`, `tipo_ligacao`, `evidencias` e, na gestão, `pessoas_em_comum` e `qualificacoes` (códigos). | PARCIAL: pode haver falso positivo por colisão de nome + CPF mascarado. Sócio em comum e gestão não ligam por chave de pessoa presente em mais de `societario.grau_max_profundidade_1` raízes (fundos, grandes grupos). | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].grupo_inferivel / motivo` | bool / str | `false` com `motivo` = `sa_quadro_sem_acionistas` nas sociedades anônimas (natureza jurídica 2046 e 2054 da Receita, `receita_cnpj`): o quadro da Receita de S.A. traz diretoria e conselho, não acionistas, e não gera ligação por participação. Ausente nas demais empresas. Não diz que a S.A. está fora de grupo: ela pode estar em um por gestão, por outro vínculo ou por vínculo curado. | Decisão P8 (participação) e M3 (gestão): o quadro de S.A. não gera vínculo de participação, mas gera de gestão; a ligação que vem do quadro de outra empresa em que a S.A. é sócia com participação continua. Comandita por ações (2097) fica como pendência, sem caso no universo. Sem nomes. | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `grupos[].curado / grupos_curados` | dict | Grupo unido por vínculo curado (`grupos_curados` em `config/curada_marcas_operadoras.yaml`): `curado` traz o nome curado e os vínculos aplicados; `grupos_curados` no topo lista os vínculos aplicados e os que ficaram fora (raiz fora da base). Cada vínculo aparece em `by_cnpj[cnpj].relacionadas_parcial` com `tipo_relacao` = `vinculo_curado`, `base`, `fonte` e `grupo_curado`. | Decisão do mantenedor (2026-11-30): controle ou participação entre S.A., que o quadro da Receita não mostra (P8), conferidos em fonte pública (fato relevante, notícia, declaração ao SICI). Une os grupos, mas não entra na classificação total/parcial, que continua dizendo só o que a Receita mostra. O nome curado vale antes da marca curada (`core.nome_grupo`). | grupos_societarios → grupos_societarios.json.gz#grupos |
| `efeito_da_regra` | dict | Compara a regra nova com a anterior (só participação, só outorgas, sem guarda): `regra_anterior_participacao_so_outorgas` (grupos, grupos novos, fundidos, ampliados, CNPJs que entraram, membros sem outorga), `guarda_de_grau` (chaves cortadas por tipo, holdings de uma só raiz fora do grupo), `arestas_no_grupo` por tipo e grau, `arestas_holding_profundidade_1` e `fusoes_bloqueadas`. Mantém os campos da decisão D5 (`pares_ligados_so_por_cargo_sem_participacao`, `grupos_pela_regra_anterior`...). | — | grupos_societarios → grupos_societarios.json.gz#efeito_da_regra |
| `efeito_da_regra.sociedades_anonimas_sem_inferencia` | int | Quantas raízes de CNPJ do universo de outorgas são S.A. e ficam sem inferência de participação pelo quadro (P8). | — | grupos_societarios → grupos_societarios.json.gz#efeito_da_regra |
| `by_cnpj[cnpj].holdings_externas` | list[dict] | Cadastro completo (BrasilAPI) das controladoras fora do universo de outorgas. | — | grupos_societarios → grupos_societarios.json.gz#by_cnpj |
| `by_cnpj[cnpj].socios` ⚠️ dado pessoal/contato | list[dict] | Quadro de sócios do CNPJ; nome e CNPJ básico só de sócio PJ. | LGPD: sócio pessoa física ou estrangeiro sai só com tipo e qualificação, sem nome nem CPF (core.cpf.sem_socios_pessoa_fisica). | grupos_societarios → grupos_societarios.json.gz#by_cnpj |

## Limites

CPF mascarado pela Receita: nomes comuns podem colidir (falso positivo). Sócio indireto/oculto não aparece. 'Grupo' é hipótese baseada em quadro societário e em vínculos operacionais (gestão, titular, contato), não afirmação sobre controle econômico; o grau de cada empresa diz quanto a ligação é firme.

## Retenção

- **normalizado:** 52 semanas

## Quem usa

- **Produtos:** `grupos_societarios`, `sici_indicadores`

## Pendências (nao_verificado)

- Nome de sócio PF não é gravado nem servido; o cruzamento continua usando nome + CPF mascarado em memória.
- Linguagem de evidência antes de qualquer afirmação sobre empresas.
