<!-- Gerado por scripts/gen_docs.py a partir de catalog/. Não edite; altere o catálogo e regenere. -->

# Contratos públicos de operadoras (Compras.gov.br, Lei 14.133)

`contratos` · produto

Por operadora (raiz de CNPJ), os resultados de itens de contratação da Lei 14.133 realizados no sistema Compras.gov.br (cada um também publicado no PNCP): contratações, valor homologado (sem itens cancelados), órgãos, série por ano, UF e esfera e as contratações mais recentes, com a data da leitura de cada raiz; por município do órgão comprador, as operadoras que lhe venderam; e o resumo nacional. Cobertura do rodízio declarada; ausência não é zero; sem ranking de fornecedor. Resultado publicado não é contrato assinado nem pagamento.

## Resumo

| | |
|---|---|
| Módulo (hoje) | `products.contratos.build` |
| Chaves de junção | `cnpj`, `ibge` |
| Cenários de teste (dataset sintético) | — |

## Entradas

- fonte [siasg_contratos](../fontes/siasg_contratos.md) — uso comercial: `permitido`
- fonte [receita_cnpj](../fontes/receita_cnpj.md) — uso comercial: `nao_verificado`
- fonte [curada_contratos_classes](../fontes/curada_contratos_classes.md) — uso comercial: `permitido`

## Saídas

- **Publicado:** `contratos/operadoras.json.gz`, `contratos/municipios.json.gz`, `contratos/resumo.json.gz`

## Dicionário de campos

| Campo | Tipo | Significado | Tratamento | Publicado em |
|---|---|---|---|---|
| `operadoras[raiz]` | dict | Leitura da raiz (`lida_em`, `idade_dias`, `faixa`, `cnpj_consultado`) e, havendo resultado, itens, itens cancelados, contratações, órgãos, valor homologado, primeiro e último resultado, séries por ano, UF e esfera, órgãos principais e as 20 contratações mais recentes. | Valor homologado sem os itens cancelados. `resultado = sem_resultado_na_consulta` quando a raiz foi lida e o Compras.gov.br não devolveu item (com a data), diferente de raiz sem leitura, que não aparece. Esfera, município e objeto só das contratações detalhadas. | contratos → contratos/operadoras.json.gz#operadoras |
| `municipios[ibge]` | dict | Município do ÓRGÃO COMPRADOR (detalhe da contratação ou unidade de compra da tabela UASG), com contratações, itens, valor e as 20 operadoras de maior valor registrado no município. | Não é o local de entrega do serviço nem prova de que a operadora atende o município. Ordem por valor registrado numa leitura incompleta (rodízio); não é ranking de mercado. | contratos → contratos/municipios.json.gz#municipios |
| `cobertura / por_ano / por_uf / por_esfera` | dict | Cobertura do rodízio (raízes no universo, lidas, com resultado, sem leitura, datas da leitura mais antiga e mais recente, contratações detalhadas e com município) e os totais nacionais por ano, UF e esfera. | Soma só do que foi lido; raiz sem leitura não entra como zero. Sem ranking de fornecedor. | contratos → contratos/resumo.json.gz#cobertura; contratos → contratos/resumo.json.gz#por_ano; contratos → contratos/resumo.json.gz#por_uf; contratos → contratos/resumo.json.gz#por_esfera |
| `classe / classes / marcadores` | str / list / list | Classe do objeto de cada contratação, por regras sobre o texto inteiro do objeto (`core/contratos_classes.py`, `config/contratos_classes.yaml`): `classe` é a principal, `classes` são todas as que casam (principal primeiro) e `marcadores` (`bgp_as`, `anti_ddos`) são características independentes da classe. Contratação sem detalhe ou sem objeto: `nao_classificada`. Entre as 13 classes, `fora_telecom` é o que não é telecomunicações. | Inferido, não declarado pela fonte: a regra erra, objeto truncado ou genérico cai em classe menos específica e um pacote de serviços conta na classe principal. Visível por contratação em `operadoras[raiz].recentes[]` (`classe`, `marcadores`). | contratos → contratos/operadoras.json.gz#operadoras.recentes.classe; contratos → contratos/operadoras.json.gz#operadoras.recentes.marcadores |
| `por_classe / telecom / fora_telecom / nao_classificada / conectividade` | list / dict | Soma (itens, contratações e valor homologado) por classe principal e os totais separados em telecom, fora de telecom e sem objeto lido; `conectividade` soma as contratações em que alguma das `classes` está no grupo conectividade (internet dedicada, banda larga, acesso à Internet sem tipo, transporte de dados, trânsito IP e satélite). Por raiz, por município (`por_classe`, `telecom`, `conectividade`) e no resumo nacional; por fornecedor do município, `contratacoes_telecom` e `contratacoes_conectividade`; em `por_uf` e `por_esfera` do resumo, `contratacoes_telecom`, `valor_telecom` e `contratacoes_conectividade`. | Telecom, fora de telecom e sem objeto lido somam o total; conectividade é um recorte (uma contratação pode ter classe principal fora do grupo e ainda assim entrar nele por uma classe secundária). Todo total é inferido. | contratos → contratos/operadoras.json.gz#operadoras.por_classe; contratos → contratos/operadoras.json.gz#operadoras.telecom; contratos → contratos/operadoras.json.gz#operadoras.fora_telecom; contratos → contratos/operadoras.json.gz#operadoras.nao_classificada; contratos → contratos/operadoras.json.gz#operadoras.conectividade; contratos → contratos/municipios.json.gz#municipios.por_classe; contratos → contratos/municipios.json.gz#municipios.telecom; contratos → contratos/municipios.json.gz#municipios.conectividade; contratos → contratos/resumo.json.gz#por_classe; contratos → contratos/resumo.json.gz#telecom; contratos → contratos/resumo.json.gz#fora_telecom; contratos → contratos/resumo.json.gz#nao_classificada; contratos → contratos/resumo.json.gz#conectividade |
| `classificacao` | dict | Metadado do método de classificação repetido nos três arquivos: natureza (`inferido`), método, `metodo_versao`, rótulos das classes e dos marcadores, classes do grupo conectividade, `universo` (`contratos`), `avaliacao` (medição sobre amostra de contratos de fornecedores de telecomunicações rotulada por leitura, nula enquanto não houver) e limites. | — | contratos → contratos/operadoras.json.gz#classificacao; contratos → contratos/municipios.json.gz#classificacao; contratos → contratos/resumo.json.gz#classificacao |
| `fonte / licenca / aviso / limites / coletado_em / natureza` | dict | Fonte (Compras.gov.br), licença (`nao_verificado`), avisos e limites, instante da coleta e a natureza do dado (fato publicado), repetidos nos três arquivos. | — | contratos → contratos/operadoras.json.gz#fonte; contratos → contratos/operadoras.json.gz#licenca; contratos → contratos/operadoras.json.gz#aviso; contratos → contratos/operadoras.json.gz#limites; contratos → contratos/operadoras.json.gz#coletado_em; contratos → contratos/operadoras.json.gz#natureza; contratos → contratos/municipios.json.gz#fonte; contratos → contratos/municipios.json.gz#licenca; contratos → contratos/municipios.json.gz#aviso; contratos → contratos/municipios.json.gz#limites; contratos → contratos/municipios.json.gz#coletado_em; contratos → contratos/municipios.json.gz#natureza; contratos → contratos/resumo.json.gz#fonte; contratos → contratos/resumo.json.gz#licenca; contratos → contratos/resumo.json.gz#aviso; contratos → contratos/resumo.json.gz#limites; contratos → contratos/resumo.json.gz#coletado_em; contratos → contratos/resumo.json.gz#natureza |
| `cobertura / criterio_municipio / valor_homologado` | dict | A cobertura do rodízio repetida em operadoras e municípios, o critério do município (do órgão comprador) e o valor homologado nacional (sem itens cancelados) do resumo. | — | contratos → contratos/operadoras.json.gz#cobertura; contratos → contratos/municipios.json.gz#cobertura; contratos → contratos/municipios.json.gz#criterio_municipio; contratos → contratos/resumo.json.gz#valor_homologado |
| `snapshot_date / generated_at` | str | Data do snapshot e instante da geração. | — | contratos → contratos/operadoras.json.gz#snapshot_date; contratos → contratos/operadoras.json.gz#generated_at; contratos → contratos/municipios.json.gz#snapshot_date; contratos → contratos/municipios.json.gz#generated_at; contratos → contratos/resumo.json.gz#snapshot_date; contratos → contratos/resumo.json.gz#generated_at |

## Limites

Só a Lei 14.133 (o legado do SIASG fica de fora); só a matriz de cada raiz; só contratação realizada no sistema Compras.gov.br (órgãos federais e os estaduais e municipais que o usam), e a publicada no PNCP por outra plataforma não aparece; rodízio com idade declarada; município do órgão, não da entrega; esfera como informada na fonte.
