<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Licitações de telecom com recebimento de propostas em aberto

`licitacoes_abertas` · produto

Contratações de telecomunicações publicadas no PNCP com recebimento de propostas até uma data posterior ao instante da coleta, segundo o PNCP nesse instante: órgão, esfera, UF, região e município da unidade compradora, modalidade, classe de serviço inferida do objeto, objeto resumido, valor estimado (quando informado), datas e link do sistema de origem; e o resumo por classe, grupo (telecom e conectividade), UF, região, esfera e modalidade, com a faixa de datas de encerramento. As suspensas saem numa lista à parte; revogadas e anuladas só são contadas. Ordem declarada: encerramento das propostas, crescente. O snapshot leva a cópia imutável ("o que estava em aberto em D"); o estado atual, sem data, fica em `cache/licitacoes/abertas_atual.json.gz`, regravado a cada rodada da coleta.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.licitacoes_abertas.build` |
| Chaves de junção | `cnpj`, `ibge`, `uf` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [pncp_contratacoes](../fontes/pncp_contratacoes.md) — uso comercial: `permitido`
- fonte [curada_contratos_classes](../fontes/curada_contratos_classes.md) — uso comercial: `permitido`

## Saídas

- **Publicado:** `licitacoes/abertas.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `licitacoes` | list | Uma linha por contratação de telecomunicações com situação "Divulgada no PNCP" e encerramento do recebimento de propostas posterior ao instante da coleta: número de controle do PNCP, ano e sequencial, CNPJ e razão social do órgão, esfera, poder, UF, região, município e código IBGE da unidade, nome da unidade, modalidade (código e nome), modo de disputa, SRP, classe, classes, marcadores, se é de conectividade, objeto resumido (300 caracteres), valor total estimado (ausente = não informado), datas de abertura e de encerramento das propostas, de publicação e de atualização (com o fuso de Brasília), situação, link do sistema de origem, instante da leitura (`lida_em`) e da última vez em que constou na consulta de propostas em aberto (`vista_em_aberto_em`); quando os itens já foram lidos, `itens_total`, `itens_sigilosos` (orçamento sigiloso) e, sem valor estimado da contratação, `valor_estimado_itens` (soma do valor total estimado dos itens que o informam; nulos enquanto os itens não foram lidos). | Classe INFERIDA por regra sobre o objeto. Ordem: encerramento das propostas, crescente; empate pelo número de controle. Fica fora a contratação que deixou de constar numa leitura completa da consulta de propostas em aberto da sua fatia. O órgão é pessoa jurídica (razão social e CNPJ como na fonte); a fonte não traz fornecedor. | licitacoes_abertas → licitacoes/abertas.json.gz#licitacoes |
| `suspensas` | list | Contratações de telecomunicações com situação "Suspensa" e encerramento das propostas posterior à coleta (ou sem data), no mesmo formato e na mesma ordem da lista principal. | — | licitacoes_abertas → licitacoes/abertas.json.gz#suspensas |
| `resumo` | dict | Totais da lista: licitações, de conectividade, com e sem valor estimado e a soma dos valores informados; por grupo (telecom e conectividade), por classe principal, UF, região, esfera e modalidade; marcadores; primeira e última data de encerramento; e o que ficou fora da lista (suspensas, revogadas, anuladas, encerramento já passado, sem data de encerramento e ausentes da consulta), contado entre as de encerramento nos 30 dias anteriores à coleta ou depois. | Soma de valor só sobre as licitações com valor informado, com a contagem ao lado; valor ausente não é zero. | licitacoes_abertas → licitacoes/abertas.json.gz#resumo |
| `cobertura` | dict | O que a coleta leu: fatias da consulta de propostas em aberto (modalidade e UF, ou BR), quantas lidas e sem leitura, a leitura mais antiga e a mais recente, a idade de cada fatia em horas e os registros na fonte; contratações em aberto lidas nas fatias, de telecom, fora de telecom e sem objeto; dias de publicação completos e pendentes por modalidade; a rodada (início, fim, requisições, segundos, motivo da parada) e o horizonte da consulta. | Ausência de leitura não é ausência de licitação: fatia sem leitura ou antiga é declarada. | licitacoes_abertas → licitacoes/abertas.json.gz#cobertura |
| `coletado_em / referencia` | str | Instante (UTC) do fim da rodada de coleta que gerou o documento, e o instante de referência da seleção (o mesmo, salvo quando o estado atual é montado à mão com outra referência). | — | licitacoes_abertas → licitacoes/abertas.json.gz#coletado_em; licitacoes_abertas → licitacoes/abertas.json.gz#referencia |
| `classificacao` | dict | O bloco do classificador por regras (`core.contratos_classes`): natureza inferida, versão do método, rótulos das classes e marcadores, grupo de conectividade, `universo` (`editais`) e a medição de precisão e revocação no gabarito de editais do PNCP (amostra estratificada, com a estimativa ponderada pela população dos estratos), e os limites. A publicação reclassifica cada registro do normalizado com a versão corrente do método. | — | licitacoes_abertas → licitacoes/abertas.json.gz#classificacao |
| `metodo / limites / aviso / ordem / natureza / fonte / licenca / regioes / snapshot_date / generated_at` | dict / list / str | O método em texto, os limites (situação muda em horas, sem filtro de texto na fonte, classe por regra que erra, valor ausente não é zero, município do órgão, o PNCP só tem o que foi publicado nele, horizonte da consulta), o aviso, a regra de ordenação, o rótulo de natureza, a fonte e a licença, as regiões, a data do snapshot e o instante da montagem. | — | licitacoes_abertas → licitacoes/abertas.json.gz#metodo; licitacoes_abertas → licitacoes/abertas.json.gz#limites; licitacoes_abertas → licitacoes/abertas.json.gz#aviso; licitacoes_abertas → licitacoes/abertas.json.gz#ordem; licitacoes_abertas → licitacoes/abertas.json.gz#natureza; licitacoes_abertas → licitacoes/abertas.json.gz#fonte; licitacoes_abertas → licitacoes/abertas.json.gz#licenca; licitacoes_abertas → licitacoes/abertas.json.gz#regioes; licitacoes_abertas → licitacoes/abertas.json.gz#snapshot_date; licitacoes_abertas → licitacoes/abertas.json.gz#generated_at |

## Limites

A situação muda em horas e cada fatia da consulta tem a própria idade; só o que foi publicado no PNCP; sem filtro de texto na fonte, a seleção de telecom é feita por regra e erra; valor estimado ausente não é zero; o município é o da unidade compradora; licitação com encerramento além do horizonte da consulta só aparece se a leitura por publicação a alcançou. Lista de dados da fonte, sem juízo de valor e sem recomendação.
