<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Preço homologado de links em contratações públicas (Compras.gov.br)

`precos_servicos` · produto

Preço homologado em contratações públicas realizadas no Compras.gov.br, em R$ por Mbps por mês, de itens de link (cabo, rádio, satélite, banda larga do STFC, Internet e linha dedicada): capacidade, papel da quantidade e mensalidade extraídos por regra do texto do item e do objeto, da unidade e da quantidade, com descarte explícito e contado do que a regra não sabe ler. Agregados por classe de serviço, faixa de capacidade, Brasil, região, UF, ano da compra e forma (compra firme ou registro de preço), com mínimo, quartis, mediana e máximo só quando há ao menos 10 observações; nunca média, sem ranking e sem juízo sobre o valor. As observações saem uma a uma, com o CNPJ do fornecedor e o nome já publicado pelo projeto, sujeitas à regra de pessoa natural.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.precos_servicos.build` |
| Chaves de junção | `cnpj`, `ibge` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [siasg_precos](../fontes/siasg_precos.md) — uso comercial: `permitido`
- fonte [curada_precos_servicos](../fontes/curada_precos_servicos.md) — uso comercial: `permitido`
- fonte [curada_siasg_precos](../fontes/curada_siasg_precos.md) — uso comercial: `permitido`
- fonte [curada_contratos_classes](../fontes/curada_contratos_classes.md) — uso comercial: `permitido`
- produto [contratos](contratos.md)
- produto [sici](sici.md)

## Saídas

- **Publicado:** `contratos/precos.json.gz`, `contratos/precos_observacoes.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `funil / descartes / fora_da_faixa_por_classe / funil_por_codigo` | dict / list | Registros lidos, os que são link (código com preço por Mbps, não é instalação nem outro serviço, classe de conectividade), os com capacidade, os com o papel da quantidade decidido, os dentro da faixa de plausibilidade e os utilizáveis; descartes por motivo; o que ficou fora da faixa por classe; o mesmo funil por código do catálogo. | INFERIDO. Cada registro para na primeira etapa que não passa, com o motivo (`core.precos_servicos.MOTIVOS`). | precos_servicos → contratos/precos.json.gz#funil; precos_servicos → contratos/precos.json.gz#descartes; precos_servicos → contratos/precos.json.gz#fora_da_faixa_por_classe; precos_servicos → contratos/precos.json.gz#funil_por_codigo |
| `agregados` | list | Uma linha por recorte (`brasil`, `regiao`, `uf`), território, ano da compra, forma (`compra_firme`, `registro_de_preco`), classe de serviço e faixa de capacidade com ao menos uma observação: n, compras distintas, a fração das observações que vem da compra com mais itens (itens da mesma compra repetem texto e preço e não são independentes), observações por esfera e, em `preco_mbps_mes`, mínimo, P25, mediana, P75 e máximo do preço por Mbps por mês (R$), só quando n alcança `n_minimo` e as compras distintas alcançam `compras_minimo`; senão, `preco_mbps_mes` é nulo e `sem_estatistica_por` diz o motivo (`n` ou `compras`; nulo quando há estatística). | INFERIDO. Quartis pelo método inclusivo (interpolação linear). Nunca média. Ordem: recorte, território, ano decrescente, forma, classe e faixa; nada ordenado por preço. | precos_servicos → contratos/precos.json.gz#agregados |
| `observacoes / observacoes_por_forma / observacoes_com_numero_pncp / observacoes_com_nome` | int / dict | Total de observações utilizáveis, por forma, com número de controle do PNCP e com nome de empresa. | — | precos_servicos → contratos/precos.json.gz#observacoes; precos_servicos → contratos/precos.json.gz#observacoes_por_forma; precos_servicos → contratos/precos.json.gz#observacoes_com_numero_pncp; precos_servicos → contratos/precos.json.gz#observacoes_com_nome |
| `observacoes[]` | list | Uma linha por observação utilizável: id do item, `id_compra` (17 dígitos), número de controle do PNCP (quando houver), ano e data da compra, UF, região, IBGE do município do órgão, esfera, poder, modalidade (código e rótulo, `natureza: inferida`), forma, código e nome do catálogo, classe, capacidade (Mbps), faixa, onde a capacidade foi achada (item ou objeto), papel da quantidade, meses, mensalidade (R$), preço por Mbps por mês (R$), regra aplicada, quantidade, unidade e preço unitário da fonte, objeto resumido, trecho de até 160 caracteres em volta da capacidade, `cnpj` do fornecedor e `empresa` (nome já publicado pelo projeto, ou nulo). | INFERIDO e DECLARADO (preço unitário homologado). Traz `cnpj` e `empresa`, por isso passa pela regra de pessoa natural (empresário individual e MEI pelo nome fantasia ou pelo rótulo "Empresário individual"). O nome não vem da fonte: só do que o projeto já publicou (`contratos/operadoras.json.gz`, SICI). A descrição detalhada do item não é publicada. Ordem: data da compra decrescente, depois o id. | precos_servicos → contratos/precos_observacoes.json.gz#observacoes; precos_servicos → contratos/precos_observacoes.json.gz#ordem |
| `metodo / nao_afirma / unidade / coleta / faixas_capacidade / n_minimo / compras_minimo / formas / regioes` | dict / list | Método (regras, versão, avaliação medida sobre amostra rotulada, faixas de plausibilidade, etapas e motivos), o que não dá para afirmar (prazo, SLA, última milha, instalação e equipamento embutidos; impostos e ICMS por UF; lote com vários serviços; registro de preço não é despesa; município do órgão e não da entrega; só Compras.gov.br), a unidade, a coleta (códigos, janela e última rodada), as faixas de capacidade, o n mínimo, as formas e as regiões. | — | precos_servicos → contratos/precos.json.gz#metodo; precos_servicos → contratos/precos.json.gz#nao_afirma; precos_servicos → contratos/precos.json.gz#unidade; precos_servicos → contratos/precos.json.gz#coleta; precos_servicos → contratos/precos.json.gz#faixas_capacidade; precos_servicos → contratos/precos.json.gz#n_minimo; precos_servicos → contratos/precos.json.gz#compras_minimo; precos_servicos → contratos/precos.json.gz#formas; precos_servicos → contratos/precos.json.gz#regioes; precos_servicos → contratos/precos_observacoes.json.gz#metodo; precos_servicos → contratos/precos_observacoes.json.gz#nao_afirma; precos_servicos → contratos/precos_observacoes.json.gz#unidade |
| `nome / fonte / licenca / coletado_em / natureza / metodo_versao / snapshot_date / generated_at` | str / dict / int | O nome do que se publica ("preço homologado em contratações públicas realizadas no Compras.gov.br"), a fonte e a licença, a data da coleta, o rótulo de natureza e a versão do método. | — | precos_servicos → contratos/precos.json.gz#nome; precos_servicos → contratos/precos.json.gz#fonte; precos_servicos → contratos/precos.json.gz#licenca; precos_servicos → contratos/precos.json.gz#coletado_em; precos_servicos → contratos/precos.json.gz#natureza; precos_servicos → contratos/precos.json.gz#metodo_versao; precos_servicos → contratos/precos.json.gz#snapshot_date; precos_servicos → contratos/precos.json.gz#generated_at; precos_servicos → contratos/precos_observacoes.json.gz#nome; precos_servicos → contratos/precos_observacoes.json.gz#fonte; precos_servicos → contratos/precos_observacoes.json.gz#licenca; precos_servicos → contratos/precos_observacoes.json.gz#coletado_em; precos_servicos → contratos/precos_observacoes.json.gz#natureza; precos_servicos → contratos/precos_observacoes.json.gz#metodo_versao; precos_servicos → contratos/precos_observacoes.json.gz#snapshot_date; precos_servicos → contratos/precos_observacoes.json.gz#generated_at |

## Limites

Só compras realizadas no Compras.gov.br e só os códigos listados; o município é o do órgão comprador; prazo, SLA, instalação, equipamento e impostos podem estar embutidos no preço; item de lote pode ter preço distribuído; registro de preço não é despesa; capacidade, papel da quantidade e classe são inferidos por regra e erram (ver `metodo.avaliacao`); o que a regra não sabe ler é descartado e contado. Não é comparação com o preço pago por empresas privadas nem avaliação do valor.
