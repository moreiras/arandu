# Notas de versão

## v2.2.118 (PNCP com ritmo que se ajusta ao limite, 2026-12-22)

- **`pncp_contratacoes`:** o PNCP limita as requisições por janela de tempo, sem `Retry-After` nem limite documentado (rodada de
  2026-12-22: o primeiro 429 na 80ª requisição, a 2 s). Cada 429 passa a dobrar a pausa entre requisições até `intervalo_429_max_s`
  (16 s) pelo resto da rodada, e a rodada seguinte parte da metade da pausa final. Esgotadas as esperas, a rodada para por limite e
  não por bloqueio: se completou alguma fatia, sai com código 0 e a versão entra no armazém. Antes saía com 3, a versão não era
  registrada, e os snapshots de 13/12 e 20/12 publicaram o PNCP de 09/12. Sem progresso, continua 3; 403 e resposta que não é JSON
  seguem como bloqueio. O resumo de cada 429 traz o texto do corpo, a requisição da rodada, os segundos desde o início e a pausa em
  uso.
- **`anatel_multas`:** CSV só com cabeçalho (a Anatel publicou assim em 2026-12-22) falha dizendo que veio vazio na origem, em vez de
  sugerir download truncado.

## v2.2.117 (titular sem nome fantasia deixa de aparecer como "N/I", 2026-12-21)

- **Pessoa natural:** o índice de titulares EI/MEI toma o nome fantasia da outorga da Anatel quando a Receita não tem um, e a Anatel
  escreve "N/I" quando não há. Esse "N/I" virava o nome público do titular: depois da v2.2.116, a lista de `/operadoras` ordenada por nome
  ainda abria com 100 linhas "N/I" (snapshot 2026-12-20). Agora vale o rótulo "Empresário individual", na montagem do índice e na leitura
  dos índices já publicados.

## v2.2.116 (nome de operadora sem o "N/I" da Anatel, 2026-12-21)

- **Outorgas:** o cadastro da Anatel marca campo não informado com "N/I", e o valor chegava cru ao publicado (snapshot 2026-12-20: nome
  fantasia "N/I" em 3.179 registros de SCM, 1.187 de STFC, 278 de SeAC e 48 de SMP; razão social "N/I" em 250 de SCM, quase todos de
  empresário individual). A lista de `/operadoras` o mostrava como nome, e ele ganhava do nome real vindo de outro serviço e do SICI. A
  coleta passa a gravar o campo vazio (`core.outorgas.informado`), e a API faz a mesma limpeza na leitura dos snapshots já publicados.
  Razão social vazia de titular pessoa natural recebe o nome público, como recebia o "N/I". Sem nome nenhum, a lista mostra "Nome não
  informado na Anatel", e o popup do mapa de sedes ignora o "N/I" dos GeoJSON já publicados.

## v2.2.115 (microdados do Cetic.br pelo ZIP da edição, sem baixar o que não mudou, 2026-12-21)

- **`cetic_tic_domicilios_microdados`:** em 2026-12-08 o Cetic.br trocou o CSV solto da base de domicílios por um ZIP com a edição
  inteira (131 MB), e a coleta passou a falhar. O coletor aceita o ZIP, lê só o índice dele com uma requisição `Range` pela cauda
  (`core.zip_remoto`) e compara nome, tamanho e CRC-32 do CSV com o bruto mais recente em `raw/`. Sem mudança, recalcula as estimativas a
  partir desse bruto, sem baixar nada e sem gravar bruto na data (cerca de 164 KB por execução, contra 36 MB antes); com mudança (edição
  nova ou revisão) ou `--force`, baixa só o CSV de dentro do ZIP (cerca de 14 MB). O normalizado ganha `membro_zip`, `crc32` e
  `bruto_reaproveitado_de`.

## v2.2.114 (coletas que falhavam em silêncio ou por mudança na origem, 2026-12-20)

- **RPKI:** em 2026-12-20 o snapshot RRDP do RIPE NCC estourou o `rrdp-timeout` padrão do Routinator (600 s para a requisição inteira), o
  arquivo saiu sem ROA do RIPE, a conferência o recusou e o snapshot semanal publicou os VRPs de 13/12. O `rpki-avulso.sh` passa a dar
  `--rrdp-timeout 1800` (`RPKI_ROUTINATOR_ARGS`) e uma segunda tentativa quando a saída é recusada (`RPKI_TENTATIVAS`). O
  `arandu-weekly.sh` roda o Routinator também nos dias sem publicação, só para manter o cache em dia: com uma execução por semana
  passavam dos 100 deltas RRDP e cada repositório voltava a baixar o snapshot inteiro (`RPKI_DIARIO=off` desliga; a falha nesses dias
  não gera alerta). O `rpki_collector` mede a idade do `vrps.json` até 00:00 UTC do dia do snapshot, porque no dia de publicação a etapa
  roda até 9 h depois do Routinator.
- **`ipv4_listas`:** a lista de recursos em recuperação do Registro.br esvaziou (zero linhas desde 09/12) e o mínimo de um registro fazia a
  normalização inteira falhar, congelando também as transferências do Registro.br e do LACNIC em 08/12. Lista vazia com o cabeçalho
  `Generated on` passa a valer; sem ele, continua recusada.
- **Anatel (`fust`, `multas`, `rqual`, `reclamacoes`, `satelites` e `pdff`):** desde 15/12 os zips trazem os CSVs em subpastas.
  `core.zip_membros.localizar` acha o arquivo em qualquer pasta; no zip de arrecadação, entre os dois `multas_constituidas.csv`, vale o mais
  recente (a cópia de 2024 numa subpasta fica de fora), e empate é ambíguo e falha.
- **`pncp_contratacoes`:** o 429 deixa de encerrar a rodada na hora: a coleta espera o `Retry-After` (segundos ou data HTTP) e repete a
  mesma página; sem o cabeçalho, recua 120 s dobrando. Espera acima de `espera_429_max_s` ou mais de `esperas_429_max` por rodada continua
  sendo bloqueio. Os cabeçalhos de cada 429 e a classe de cada erro de conexão vão para `detalhes_falhas` no resumo da rodada.

## v2.2.113 (página da UF com licitações em aberto, 2026-12-08)

- **Correção:** a página da UF (aba "Qualidade e regulação") e a aba "Em aberto" de compras públicas com filtro ficavam em branco quando
  havia licitação na coleta do PNCP. No recorte, a API manda `resumo.fora_da_lista` nulo de propósito (a contagem é nacional e não pode
  passar por número da UF), e o front lia o campo sem conferir. Agora a frase do que ficou fora da lista só aparece no resumo nacional. O
  erro apareceu na produção em 2026-12-08, com a primeira carga do PNCP; antes a rota devolvia 204 e o bloco não era montado.

## v2.2.112 (unidade fora da célula do mapa, 2026-12-07)

- **Mapa da home e de `/estados`:** a distância mediana dos acessos ao PTT mostra só o número na célula. O "km" alargava o texto e quebrava a
  grade; como nas demais métricas, a unidade fica no rótulo do botão, da tabela e da dica.

## v2.2.111 (destaques e mapa da home, 2026-12-07)

- **Destaques da home:** saem as operadoras com mais de 5 mil assinantes sem ASN ligado (o número media mais a fragilidade do vínculo
  inferido que a realidade) e os ASNs com usuários APNIC 10 vezes acima do esperado pelos acessos da Anatel (lido como acusação). Os dois
  totais continuam na resposta de `GET /brasil/destaques`. Entram dois percentuais medidos na API, ESTIMADOS: `rov-usuarios`, a parcela
  dos usuários estimados pelo APNIC que não alcançam rota com origem inválida (a mesma conta do ROV por UF de `/ufs`), com o espaço das
  rotas brasileiras com origem válida por ROA (IPv6 e IPv4) e os ASNs com ASPA na frase; e `ixbr-usuarios`, a parcela dos usuários
  estimados em ASNs membros de ao menos um PTT do IX.br, cada ASN uma vez, sem grupo econômico nem cone de clientes. Medido no
  snapshot de 2026-12-01 do ambiente de teste: 6,7% (cobertura de 95,8%), 47,7% do espaço IPv6 e 40,4% do IPv4 com origem válida, e
  67,6% em 3.043 ASNs membros. O ROV do destaque pondera pelos usuários; o do Panorama técnico, pelas amostras do APNIC (6,24% na mesma
  data).
- **Mapa da home:** o "% de municípios longe de PTT" (raio de 100 km, município vazio contando como capital) dá lugar à distância mediana,
  ponderada pelos acessos fixos do SICI, do município ao PTT do IX.br mais próximo, de qualquer UF. `GET /ufs` ganha
  `km_ptt_mediana_acessos`; `/estados` oferece as duas métricas. A distância parte do centróide geométrico do município, não da sede, o
  que alonga a de UFs com municípios de área grande (AP, AC, AM): a nota da métrica diz isso.
- **Cache:** `esquema` 4 em `/brasil/destaques` e em `/ufs`, porque o `?date=` de snapshot publicado é imutável.

## v2.2.110 (carga inicial do PNCP, 2026-12-07)

- **Coleta do PNCP (`pncp_contratacoes`):** a primeira rodada passa a ler 9 dias de publicação (eram 3): o pregão tem pelo menos 8 dias úteis
  entre a publicação e a abertura, e essa é a janela do que ainda está com propostas em aberto. Só muda a primeira rodada de uma instalação.
- **Carga inicial dirigida:** `python -m sources.pncp_contratacoes.collect --carga-inicial-dias N` faz o histórico andar logo depois da
  publicação, sem teto, até N dias atrás; depois vêm itens e resultados, também sem teto, e a reconciliação das abertas com o que sobrar. O
  dia que falha é relido até três vezes. `--requisicoes-rapidas` ajusta o orçamento das rotas de itens e resultados. Sem a opção, a divisão
  do relógio entre as frentes continua a de `config/pncp_contratacoes.yaml`.

## v2.2.109 (baseline da fumaça regravado, 2026-12-06)

- **Testes (E2E):** `tests/contracts/page_budget.json` regravado sobre a v2.2.108. O baseline era o da 2.0.0 e seis páginas passavam do
  orçamento de chamadas na fumaça noturna (PTT, operadora, município, mercado, uso da Internet e segurança de roteamento). A medição por
  versão mostrou que a maior parte do crescimento vem das sínteses e dos blocos das v2.2.13 a v2.2.47, e o resto dos blocos de influência,
  de adesão e de licitações em aberto. As chamadas não foram otimizadas: o número de hoje passa a ser a referência.

## v2.2.108 (filelock no lock de desenvolvimento, 2026-12-06)

- **Dependências de desenvolvimento:** `filelock` 4.2.12 → 4.3.3 no `requirements-dev.lock`. O `pip-audit` do CI reprovava a versão antiga
  (30 CVEs, correção na 4.3.0) desde 2026-12-06 e, por ser o passo anterior ao pytest, os testes não rodavam no GitHub desde a v2.2.98. O
  pacote entra só pelo `cachecontrol`, dependência do próprio `pip-audit`: não vai para a produção e o `requirements.lock` não muda.

## v2.2.107 (filial titular de ASN no grupo, 2026-12-06)

- **Grupo econômico:** os CNPJs de uma raiz passam a ser os das outorgas e os dos titulares de ASN no Registro.br. A filial que só registra o
  ASN (Eletronet 03052673/0003-45, AS267613) entra nos CNPJs do grupo e em `by_cnpj`, e a página do grupo mostra o ASN na linha da empresa.
  Efeito na leitura: o ASN dessa filial liga ao grupo pelo CNPJ (`vinculo` = `cnpj`, fato) e não mais pela raiz (`raiz`, inferido); em
  `asns_raiz` do grupo ficam só os ASNs de CNPJs da raiz que não estão na lista. Na página da operadora, o vínculo `raiz` não muda.
- **Página da operadora:** CNPJ sem SICI nem outorga (filial só com ASN) mostra no cabeçalho o nome do cadastro da Receita da raiz, não o
  número do CNPJ.
- **Frontend:** `ESQUEMA_GRUPOS` passa a 9, para o navegador não reaproveitar a resposta do esquema 8.

## v2.2.106 (esquema 8 nas rotas de grupo, 2026-12-06)

- **Frontend:** `ESQUEMA_GRUPOS` passa a 8. As respostas com `?date=` são imutáveis por um ano no navegador, e quem já tinha aberto uma página
  continuava vendo os grupos antigos, sem a etiqueta "Baixada" e, na filial fora da base de outorgas (AS267613, Eletronet 0003-45), sem o
  grupo. O esquema novo muda a URL de todas as rotas de grupo.

## v2.2.105 (grupo da filial pela raiz, 2026-12-06)

- **`/grupos/empresa/{cnpj}`:** a filial que não está na base de outorgas (vista só no SICI, por exemplo a Eletronet 03052673/0003-45) herda o
  grupo da raiz. A rota procurava o CNPJ exato em `by_cnpj`, que só traz os CNPJs com outorga, e o cabeçalho da operadora dizia "sem
  informação do quadro societário" embora a matriz estivesse num grupo. Agora usa a linha de outro CNPJ da mesma raiz, a matriz primeiro.

## v2.2.104 (PNCP por serviço: itens, resultados e quem forneceu em todas as plataformas, 2026-12-06)

- **Fonte `pncp_contratacoes`, frentes novas:** para as contratações que o classificador marca como de telecomunicações, lê os itens
  (todas as páginas) e, quando há, os resultados por item pela API de integração do PNCP, com revisitas a 7, 21, 45, 90, 180 e 365 dias
  do encerramento das propostas, porque o resultado demora semanas. Só fica fornecedor pessoa jurídica com CNPJ válido; CPF é descartado
  e contado, e o nome vindo da fonte não é gravado. Item de orçamento sigiloso não guarda valor estimado. Com o orçamento que sobra, a
  leitura por publicação anda para trás, um dia por vez, até 2025-01-01 (`historico.ate`). A rodada passa a dividir o orçamento por
  frente (`frentes` em `config/pncp_contratacoes.yaml`): publicação sem teto, reconciliação das abertas até 70%, itens até 78%,
  resultados até 88% e histórico até 100%. Cada contratação guarda `via_compras_gov` (se veio pela plataforma Compras.gov.br), sem o
  nome da plataforma. Medido em 49 requisições de sonda: itens e resultados respondem em 0,04 s (mediana); a publicação por UF em datas
  antigas, em 8 a 30 s por página; 12 contratações de telecom em 549 registros lidos.
- **Produto novo `pncp_servicos`** (`contratos/pncp_servicos.json.gz`, `pncp_ufs.json.gz`, `pncp_precos.json.gz` e
  `pncp_precos_observacoes.json.gz`): contratações de telecomunicações homologadas (com ao menos um resultado de fornecedor pessoa
  jurídica) por classe, região, UF, esfera, modalidade e ano, com órgãos, fornecedores e grupos econômicos (e a versão só de vínculos
  fortes), separando o que veio pelo Compras.gov.br do que veio por outras plataformas; por UF, os fornecedores com ASNs, PTTs, acessos e
  grupo, em ordem alfabética, sem valor por empresa; e as observações de preço pelo mesmo extrator do `precos_servicos`, com as mesmas
  regras de agregado. INFERIDO. A medição do extrator de preço foi feita em registros do Compras.gov.br: não há medida para itens de
  outras plataformas, e o produto diz isso. A sobreposição com os produtos do Compras.gov.br é contada, não removida.
- **Licitações com propostas em aberto:** cada linha ganha `itens_total`, `itens_sigilosos` e, quando a contratação não informa valor
  estimado, `valor_estimado_itens` (soma dos estimados dos itens não sigilosos).
- **API:** `GET /api/v1/contratos/pncp/servicos`, `/contratos/pncp/ufs/{uf}`, `/contratos/pncp/precos` e
  `/contratos/pncp/precos/observacoes`, irmãs das do Compras.gov.br, todas `metered`, com as mesmas regras de login para ampliar listas.
  As rotas existentes não mudam.
- **MCP:** `uf_contratos` e `uf_precos_contratos` ganham o argumento `origem` (`compras_gov`, o padrão, ou `pncp`). Nenhuma tool nova;
  os tetos do T5 ficam como estavam.
- **Site:** seletor de origem ("Compras.gov.br, por fornecedor de telecom" ou "PNCP, todas as plataformas") nas abas "Quem fornece" e
  "Preços" de Compras públicas, com o que cada origem cobre e o aviso de que as duas se sobrepõem e não devem ser somadas; linha do PNCP
  no bloco de contratos da UF; na aba "Em aberto", a soma dos itens aparece quando o órgão não informa o valor estimado.
- **Correção:** o nome do código CATSER 26387 saía truncado em `config/siasg_precos.yaml`.
- **Não decidido nem medido:** o histórico até 2025-01-01 leva, pela conta, de 5 a 12 meses de rodadas diárias (de 2,5 a 5 sem a
  dispensa); o normalizado com o histórico inteiro pode chegar perto de 1 GiB em memória (estimativa; `memoria_mb` declarado de 1024 e
  1280); o teto de 70% deixa a reconciliação das abertas mais lenta. Não há ranking nominal nem mapa de preço por UF. O rodízio por CNPJ
  do `siasg_contratos` não mudou. Nenhuma rodada real da fonte foi feita.

## v2.2.103 (grupo econômico: Eletronet na Axia, empresa extinta e etiqueta "Baixada", 2026-12-06)

- **Vínculo curado Axia:** a Eletronet (03052673) entra no grupo da Axia Energia (00001180, ex-Eletrobras, com as subsidiárias Norte,
  Sul e Nordeste). A Eletrobras concluiu em 2025-04-29 a compra dos 51% que eram da LT Bandeirante e, com a incorporação da Eletropar,
  passou a ter 100% da Eletronet. O quadro da Receita de S.A. não mostra acionistas, e a diretoria da Eletronet, trocada em 2025, não tem
  nome em comum com a da Axia: só a curadoria junta as duas.
- **Gestão de empresa extinta:** o quadro de empresa baixada ou nula (situação da matriz em `receita_cnpj`) deixa de ligar por gestão.
  A Receita não registra a saída de administradores, e o quadro congelado na baixa juntava Eletronet, America Net (incorporada pela Vero
  e baixada em 2025) e Vero porque um diretor da America Net foi presidir a Eletronet. Inapta e suspensa continuam ligando. Medida em
  `efeito_da_regra.gestao_de_empresa_extinta`.
- **Empresa extinta no grupo:** a baixada ou nula fica no grupo só se tem ASN no Registro.br, se declara acessos ao SICI depois da baixa
  ou se o grupo tem pelo menos duas empresas ativas. Um grupo de uma ativa só, mantido por uma empresa que não existe mais, não é grupo
  econômico; o ASN ainda anunciado no CNPJ baixado é o que liga a rede a quem a opera hoje. A extinta que fica sai marcada
  (`situacao_cadastral`, `data_situacao`, `atividade_apos_baixa`) nos membros e em `by_cnpj`; medida em
  `efeito_da_regra.empresa_extinta_no_grupo`.
- **Efeito medido** no snapshot de 2026-12-01 do ambiente de teste, com as três mudanças: de 1.905 para 1.848 grupos e de 5.424 para
  5.296 empresas em grupo; 138 arestas de gestão a menos; 59 extintas sem atividade saem e 66 ficam marcadas (45 em grupo com duas
  ativas, 16 com ASN, 5 com SICI depois da baixa). O grupo da Claro perde a Telmex, baixada, e muda de id; o id publicado na produção
  (`grp_08170849`) continua resolvido pela tabela de equivalência.
- **API e MCP:** os campos da empresa extinta saem nas linhas de CNPJ e nos membros de `/grupos/{id}` e em `/grupos/empresa/{cnpj}` (a
  própria empresa, os integrantes e as relacionadas), e pelas mesmas rotinas nas tools de grupo do MCP.
- **Etiqueta "Baixada":** em cinza escuro com texto branco (destaque sem juízo de valor), na página do grupo (tabela e resumo), na lista
  de grupos, no cabeçalho da operadora (ela e os integrantes) e no cabeçalho do ASN, pelo cadastro do CNPJ. Data e sinais de atividade
  vão no título e no texto para o leitor de tela.

## v2.2.102 (licitações com propostas em aberto, 2026-12-06)

- **Fonte nova `pncp_contratacoes`** (API de consulta do PNCP, todas as esferas e plataformas), na trilha contínua, com orçamento de 150
  minutos e 700 requisições por rodada. Lê primeiro o que foi publicado desde a última rodada (`/contratacoes/publicacao`, nacional, com
  queda para UF quando a consulta falha) e, com o orçamento que sobra, reconcilia as contratações com propostas em aberto em rodízio de
  modalidade e UF (`/contratacoes/proposta`). Só as contratações que o classificador marca como de telecomunicações são guardadas; do
  resto, só contagens. `informacaoComplementar`, `usuarioNome` e `processo` não são gravados; valor estimado zero vira ausente. Licença:
  a decisão do mantenedor de 2026-11-10 para o Compras.gov.br, estendida ao PNCP em 2026-12-05. Medido em 2026-12-06 (118 requisições): a
  página máxima é 50; a consulta nacional das abertas falha em pregão eletrônico, dispensa e inexigibilidade; havia 17.935 pregões
  eletrônicos e 2.853 dispensas em aberto; a latência média foi de 22 s por página. Parâmetros em `config/pncp_contratacoes.yaml`.
- **Produto novo `licitacoes_abertas`:** `licitacoes/abertas.json.gz` no snapshot (o que estava em aberto na data) e
  `cache/licitacoes/abertas_atual.json.gz` (estado atual, regravado ao fim de cada rodada da trilha contínua). Uma linha por contratação
  de telecomunicações divulgada e com encerramento de propostas posterior à coleta, na ordem da data de encerramento; suspensas à parte;
  revogadas, anuladas e vencidas só contadas. INFERIDO (classe por regra).
- **Classificador de objetos, método versão 2** (`core/contratos_classes.py`): termos ambíguos ("rede", "chip", "celular", "tronco",
  "nuvem", "data center") só contam com contexto de serviço; ficam fora a compra de equipamento sem serviço, o que é só acessado "via
  Internet", GPS, telemarketing, infraestrutura física de data center e manutenção de rede local; a negação ("não dedicada") é
  respeitada. Gabarito novo de 406 objetos de editais do PNCP (`tests/fixtures/classificacao_editais/`, rotulado por leitura de modelo
  de linguagem, sem revisão humana). Na metade de teste de editais (203 objetos, amostra estratificada), a precisão de "é telecom" foi de
  45,5% para 78,1% (25 certos e 7 errados) e a de conectividade, de 85,7% para 92,3%, com revocação de 96,2% e 92,3%. Nos contratos de
  fornecedores de telecom, a precisão de telecom foi de 97,5% para 100% e a classe fina, de 85,2% para 87,9%. Algumas regras vieram da
  lista de erros do gabarito inteiro, então a medida de teste de editais é um pouco otimista. Cada produto publica a medição do seu
  universo (`classificacao.avaliacao.universo`); as contagens de telecom dos produtos de contratos mudam pouco (estimativa de 1,2% a
  menos, sobre 220 objetos).
- **API:** `GET /api/v1/licitacoes/abertas/resumo` (`open`; contagens, cobertura e avisos, com recorte por UF) e
  `GET /api/v1/licitacoes/abertas` (`metered`; linhas com filtros de UF, região, município, classe, grupo, esfera e modalidade; mais de
  100 linhas ou `offset` exigem login). Sem `date`, as duas leem o estado atual do cache e saem com `max-age=900`, sem `immutable` e sem
  ETag; com `date`, leem a cópia do snapshot. A API não filtra pelo relógio.
- **MCP:** tool nova `licitacao_abertas` (domínio novo `licitacao_`), com teto de 25 linhas por chamada e objeto em até 200 caracteres.
  Tetos do T5: 64 tools visíveis e 19.510 caracteres de instruções mais descrições.
- **Site:** a página "Compras públicas" ganha a aba "Em aberto", que passa a ser a primeira: situação com data e hora da coleta,
  cartões, resumo com a precisão medida da classe, filtros na URL e tabela pela data de encerramento das propostas. No estado atual, a
  tela esconde pelo relógio do navegador o que já venceu e diz quantas linhas escondeu. Blocos novos na página da UF (contagens e link
  para a lista) e na do município (licitações de órgãos sediados ali).
- **Não medido:** nenhuma rodada real da fonte (requisições, minutos e memória são estimativa); o padrão de URL do PNCP por contratação
  não foi confirmado, então a linha leva só o link do sistema de origem, quando a fonte o informa.

## v2.2.101 (preço homologado de links em compras públicas, 2026-12-06)

- **Fonte nova `siasg_precos`:** registros do módulo de pesquisa de preços do Compras.gov.br (`3_consultarServico`) para 21 códigos de
  serviço do catálogo (CATSER) de comunicação de dados, telefonia e satélite. A carga inicial vai desde 2021; depois, cada rodada relê as
  compras dos últimos 120 dias e, a cada 30 dias, o código inteiro, porque a fonte não tem filtro por data de atualização. Entra no
  pipeline diário, depois de `siasg_contratos` (mesmo host, serializado pelo lock por destino). Nome de fornecedor não é guardado; CPF é
  descartado e contado. O número de controle do PNCP vem de uma consulta a mais por compra, dentro do orçamento da rodada. Parâmetros em
  `config/siasg_precos.yaml`.
- **Extrator por regras** (`core/precos_servicos.py`, `config/precos_servicos.yaml`): lê do texto do item a capacidade em Mbps e decide o
  papel da quantidade (meses, Mbps, Mbps × meses, pontos × meses, total do prazo) para chegar a R$ por Mbps por mês. O que é ambíguo é
  descartado e contado, nunca estimado. Sem modelo de linguagem. Medido numa metade de teste de 115 registros reais que não orientou as
  regras (gabarito rotulado por leitura de modelo de linguagem, sem revisão humana): das 42 observações que o extrator declarou
  utilizáveis, 38 (90,5%) conferem com o gabarito e 4 (9,5%) são casos que o gabarito considera não calculáveis; a cobertura é de 97,4%.
  A classe de serviço concorda com o gabarito em 68,7%. Satélite e rádio não têm medida. A medição sai publicada com o dado.
- **Produto novo `precos_servicos`** (`contratos/precos.json.gz` e `contratos/precos_observacoes.json.gz`): funil do que foi lido,
  descartes por motivo e agregados por classe de serviço, faixa de capacidade, recorte (Brasil, região, UF), ano e forma (compra firme
  separada de registro de preço). Cada célula traz n, compras distintas, mínimo, quartis e máximo; a estatística só sai com pelo menos 10
  observações e 5 compras distintas, e nunca há média. INFERIDO. É preço homologado em contratações públicas realizadas no Compras.gov.br,
  não preço de mercado. `--retropreencher` gera os arquivos nas datas que têm o normalizado. Sobre os registros de 2026 baixados em
  2026-12-06: 3.574 itens lidos, 904 observações utilizáveis (607 de compra firme e 297 de registro de preço).
- **API:** `GET /api/v1/contratos/precos` (funil e agregados, com filtros de recorte, território, classe, faixa, forma e ano) e
  `GET /api/v1/contratos/precos/observacoes` (linhas na ordem da data da compra, sem ordenação por preço; mais de 100 linhas ou `offset`
  exigem login). As duas são `metered` e respondem 204 com `?opcional=1`.
- **MCP:** tool nova `uf_precos_contratos` (agregados e funil; com `observacoes`, as linhas sem o texto do objeto). Tetos do T5: 63 tools
  visíveis e 19.360 caracteres de instruções mais descrições.
- **Página nova "Compras públicas"** (`/compras-publicas`, menu Mercado), com duas abas: "Quem fornece", que dá tela aos números
  nacionais de `/contratos/servicos` (por classe, região e UF), e "Preços" (tabela de faixas, dispersão, observações, funil e o que os
  números não dizem). `ESQUEMA_CONTRATOS` sobe para 3.
- **Redação:** a descrição da avaliação do classificador de objetos deixa de dizer "rotulada à mão"; o gabarito foi rotulado por leitura
  de modelo de linguagem.
- **Não medido:** a carga completa desde 2021 e a consulta real do número do PNCP; a memória declarada das duas etapas é estimativa sobre
  os dados de 2026.

## v2.2.100 (quem vende telecomunicações a órgãos públicos, 2026-12-05)

- **Produto novo `contratos_servicos`** (`contratos/servicos.json.gz` e `contratos/ufs.json.gz`): as contratações lidas no Compras.gov.br por
  classe de serviço, UF, região e esfera do órgão comprador, e, por UF, as empresas fornecedoras de telecomunicações com o que só este
  projeto cruza: ASNs, PTTs do IX.br em que têm sessão própria, acessos de banda larga fixa declarados na UF e grupo econômico (com a
  versão só de vínculos fortes ao lado). São contagens do que foi lido, não participação de mercado: não há valor por empresa e a ordem é
  alfabética. Cada contratação conta uma vez, mesmo com itens de duas empresas. A parcela do valor que vem da maior contratação de cada UF
  e região sai publicada, para mostrar quando um contrato domina. INFERIDO (classe por regra e grupo econômico). Parâmetros em
  `config/contratos_servicos.yaml`. Medido no snapshot de 2026-12-01 do ambiente de teste: 1.985 contratações de conectividade, 788
  órgãos, 650 empresas e 598 grupos; o passo leva 9 s e 357 MiB.
- **Retropreenchimento:** `python -m products.contratos_servicos.build --retropreencher` gera os dois arquivos nos snapshots já publicados
  que ainda têm o normalizado de `siasg_contratos` (aditivo). Os arquivos antigos do produto `contratos` não são reescritos: a quebra por
  classe na operadora, no município e no grupo só existe nos snapshots novos.
- **API:** `GET /api/v1/contratos/servicos` (resumo nacional; `linhas=1` traz a tabela longa) e `GET /api/v1/contratos/ufs/{uf}` (resumo,
  empresas e grupos da UF; prévia de 100 empresas, ampliar ou avançar exige login), as duas da classe `metered`, com 204 em `?opcional=1`.
  `/contratos/resumo` passa a devolver a quebra por classe, e a soma de contratos de `/grupos/{id}` ganha `por_classe`, `telecom`,
  `fora_telecom`, `nao_classificada` e `conectividade`, também em `somas_fortes`.
- **MCP:** tool nova `uf_contratos` (sem `uf`, o resumo nacional; com `uf`, as empresas e os grupos da UF), com a nota de cobertura e a
  medição do classificador na resposta. `operadora_contratos` passa a trazer a quebra por classe.
- **Página da UF:** bloco novo "Quem vende telecomunicações a órgãos públicos (Compras.gov.br)", na aba de qualidade e regulação: cartões,
  resumo, quebra por classe e por esfera, tabela de empresas com links para a operadora, os ASNs e os PTTs, e os grupos econômicos com a
  versão só de vínculos fortes. O "Como ler" mostra a medição do classificador.
- **Operadora, município e grupo:** os blocos de contratos públicos separam telecomunicações, conectividade e fora de telecomunicações, com
  a lista por classe de serviço; as contratações recentes da operadora mostram a classe e as marcas de BGP e de proteção contra DDoS.

## v2.2.99 (contratos públicos: campos guardados e classe de serviço, 2026-12-05)

- **Coletor `siasg_contratos`:** passa a guardar o que a resposta já trazia e era descartado: o valor unitário homologado de cada item
  (`unit`) e, no detalhe da contratação, o objeto inteiro, `srp` (registro de preço), o valor total estimado (só quando a fonte diz "Compra
  sem sigilo"), o valor total homologado e a situação, com o marcador de formato `v: 2`. Os detalhes já lidos no formato antigo são
  relidos aos poucos, depois das contratações sem detalhe, dentro do orçamento diário (`contratacoes_em_formato_antigo` na medição da
  rodada). O corte do objeto em 300 caracteres saiu do coletor e ficou na publicação: o que é publicado não muda.
- **Classe de serviço por regras (`core/contratos_classes.py`, parâmetros em `config/contratos_classes.yaml`):** o objeto de cada
  contratação é classificado em 13 classes (Internet dedicada, banda larga, acesso à Internet de tipo não informado, transporte de dados e
  redes privadas, trânsito IP, satélite, telefonia fixa, telefonia móvel, nuvem e datacenter, segurança de rede e mitigação de DDoS, TV,
  outros serviços de telecomunicações e fora de telecomunicações), com os marcadores `bgp_as` e `anti_ddos`. INFERIDO, sem modelo de
  linguagem em tempo de execução.
- **Medição do método**, numa metade de teste que não orientou as regras (149 objetos reais, rotulados por leitura por modelo de
  linguagem, sem revisão humana; `tests/fixtures/classificacao_contratos/`): classe principal certa em 85,2%; quatro níveis
  (conectividade, voz, outros de telecom, fora de telecom) em 90,6%; "é telecom" com precisão de 97,5% e revocação de 96,7%; "é
  conectividade" com 95,6% e 94,2%. A classe fina erra mais em transporte de dados (precisão de 41,7%), outros de telecom e nuvem.
  Trânsito IP e mitigação de DDoS como objeto principal não tiveram nenhum caso na metade de teste. A medição sai publicada com o
  método (`classificacao.avaliacao`).
- **Produto `contratos`:** os três arquivos ganham `por_classe`, `telecom`, `fora_telecom`, `nao_classificada` e `conectividade`, e o
  bloco `classificacao` (método, rótulos, medição e limites); `recentes` ganha `classe` e `marcadores`; no resumo, `por_uf` e
  `por_esfera` ganham as contagens de telecom e de conectividade. Nenhum campo foi removido nem renomeado. Os snapshots já publicados
  não mudam.

## v2.2.98 (cobertura dos contratos públicos descrita como é, 2026-12-05)

- **Contratos públicos, descrição da cobertura:** a fonte era descrita como "espelho do PNCP". A API de dados abertos consultada só devolve as
  contratações da Lei 14.133 realizadas no sistema Compras.gov.br (órgãos federais e os estaduais e municipais que o usam); contratação
  publicada no PNCP por outra plataforma não aparece. O texto foi corrigido no catálogo, no aviso e nos limites dos arquivos publicados
  (`fonte.nome` passa a ser "Compras.gov.br (dados abertos), Lei 14.133"), nas descrições das rotas e da tool `operadora_contratos` e no
  site, onde os blocos passam a se chamar "Contratos públicos (Compras.gov.br)". Nenhuma chave, rota ou número muda.

## v2.2.97 (sessões próprias por distância e potencial por PTT, 2026-12-05)

- **Produto novo `adesao_ptt`** (`territorio/adesao_ptt.json.gz` e `territorio/adesao_ptt_grupos.json.gz`): para cada PTT, a que
  distância estão os grupos econômicos de operadoras do SICI com sessão própria no route server, em duas medidas (município atendido
  mais próximo e mediana dos acessos), e quantos grupos há em cada faixa de distância por situação: com sessão, só por terceiros, com
  sessão em outro PTT, em nenhum PTT e sem ASN. Os ASNs com sessão que não têm acessos declarados são contados à parte. A versão só
  com vínculos fortes sai ao lado. Só contagens medidas: o estudo que antecedeu o produto mostrou que o número esperado de sessões
  por PTT erra por um fator de 1,7 a 2, e ele não é publicado. Parâmetros em `config/adesao_ptt.yaml`. Snapshots já publicados
  ganham os arquivos com `python -m products.adesao_ptt.build --retropreencher` (antes do `restart-safe.sh`).
- **API e MCP:** `GET /api/v1/ixps/adesao`, `GET /api/v1/ixps/{code}/adesao` (abertas, 204 com `?opcional=1`) e
  `GET /api/v1/ixps/{code}/adesao/grupos` (lista nominal dos grupos sem sessão, do mais próximo ao mais distante; prévia de 100,
  ampliar ou avançar exige login); tool `ixp_adesao`. Em lista paginada, `offset` maior que zero passa a exigir login, como `page`.
- **Raio do potencial por PTT:** em `/ixps/{code}/potential` e na tool `ixp_potencial`, o raio deixa de ser único e nacional quando o
  snapshot tem o produto e o PTT tem pelo menos 5 grupos com sessão: passa a ser o P80 da distância desses grupos (mínimo de 25 km),
  com `raio_origem = "p80_diretos_do_ptt"`. Os números do potencial mudam nesses PTTs. A primeira consulta de cada snapshot fica
  mais cara nos PTTs de raio grande (medido no snapshot de 2026-12-01: 11,8 s em São Paulo, 9,0 s em Fortaleza, 1 a 2 s nos demais
  conferidos); depois vale o cache.
- **Página do PTT:** a seção "Potencial de crescimento" vira "Sessões próprias por distância e potencial de crescimento", com a
  curva acumulada, as barras por faixa e situação, a lista nominal e, no fim, os indicadores antigos com o raio usado.
- **Página dos PTTs:** seção nova "Grupos com sessão própria, por distância". Na influência estimada, os nomes dos PTTs da tabela e
  da legenda do mapa viram links, e o seletor de PTT do mapa fica em ordem alfabética, no padrão visual dos demais.

## v2.2.96 (motivos de "fora do IX.br" mais claros, 2026-12-05)

- **Influência estimada, motivos de "fora do IX.br":** os quatro rótulos passam a dizer quem está ausente de onde ("Operadora sem rede
  própria identificada", "Rede que não anuncia endereços na Internet", "Endereços que a operadora não anuncia em nenhum PTT" e
  "Conteúdo ausente dos PTTs em que a operadora está"), e o "Como ler" explica cada um com um exemplo. O verbete do glossário acompanha.
  As chaves da API e do MCP não mudam.

## v2.2.95 (curva de alcance, 2026-12-05)

- **Página do PTT, curva de alcance:** os rótulos "P50" e "P80" das linhas de referência eram desenhados sobre o título do gráfico. O
  gráfico ganhou margem acima para eles.

## v2.2.94 (verificação pós-implantação com certificado e e2e local, 2026-12-05)

- **`post-deploy-check` com certificado TLS de cliente:** `POST_DEPLOY_CERT` e `POST_DEPLOY_CERT_KEY`, no ambiente ou no `.env` (ou
  `--cert` e `--cert-key`), apontam o certificado e a chave em PEM para instância cuja borda exige certificado de cliente. Sem as
  variáveis nada muda. Os arquivos ficam fora do repositório. No ambiente de teste, sem isso, 14 dos 22 itens recebiam 403 e dois
  passavam pelo motivo errado (o 403 contava como "exige login").
- **`tests/e2e/run.sh`:** o nginx do contêiner de teste passa a aceitar o `X-Forwarded-For` das faixas privadas
  (`NGINX_REAL_IP_FROM`, só nesse contêiner). Os scripts já se apresentavam como IP da allowlist por esse cabeçalho, mas ele era
  ignorado e tudo rodava como visitante anônimo: 429 nas camadas de mapa, chamadas a mais na fumaça e três itens da política de acesso
  reprovados. O script também instala o `@axe-core/playwright` que o `acessibilidade.js` usa e monta o `menu.ts` onde ele o procura.
- **Pendência conhecida:** `tests/contracts/page_budget.json` está defasado em três páginas (`estatisticas`, `uso_da_internet`,
  `seguranca_roteamento`), que hoje fazem mais chamadas à API do que a referência registra. Não foi regravado.

## v2.2.93 (influência estimada dos PTTs, 2026-12-05)

- **Produto novo `influencia_ptt`** (`territorio/influencia_ptt.json.gz`): os acessos de banda larga fixa do SICI de cada par (município,
  operadora) passam a ser **repartidos** entre os PTTs do IX.br, em vez de entregues inteiros ao PTT mais próximo. A repartição segue o
  roteamento observado: a fração do espaço de endereços que o grupo econômico da operadora anuncia em cada PTT (`prefixos_ptt`, com peso
  maior para os prefixos geolocalizados perto do município), as CDNs presentes em cada PTT (`cdns`), os bloqueios por community
  (`rs_policy`, proporcionais ao espaço do ASN que bloqueia) e a distância, como preferência suave entre os PTTs viáveis. O que não aparece
  em PTT nenhum é publicado como tal: operadora sem ASN nem no grupo, ASN sem espaço anunciado, prefixo fora dos PTTs e conteúdo sem PTT
  viável. INFERIDO; nenhum nome de operadora, CNPJ ou grupo sai no arquivo.
- **Conferência com o tráfego medido:** o produto publica a constante de bps por acesso e, por PTT, o tráfego explicado e a razão medido ÷
  explicado. No snapshot de 2026-12-01 do ambiente de teste: 33.500.182 acessos atribuídos (57,7% do SICI), dispersão de 0,59 em log10 e
  R² de 0,78 nos 39 PTTs com tráfego lido. A razão passa de 2 em vários PTTs (9,3 em Manaus), e isso fica à vista.
- **Parâmetros fixos em `config/area_influencia.yaml`** (fonte curada `curada_area_influencia`), por decisão do mantenedor de 2026-12-04:
  vínculo pelo grupo econômico, com a união dos ASNs dos membros e a soma só com vínculo de fato e de grau forte ao lado (`somas_fortes`);
  peso 4 para Google, Meta e Netflix, peso 3 para Akamai, Amazon, Microsoft, Cloudflare, ByteDance, Globo, Apple, Fastly e OpenCDN, e 1
  para as demais CDNs. O pipeline não reajusta os parâmetros a cada snapshot.
- **Visões `diretos` e `todos` aposentadas** em `area_influencia_ptt` (decisão do mantenedor, 2026-12-04): os snapshots novos trazem só
  `alcance_diretos` e `alcance_todos`, com `visoes_aposentadas`, e `municipios` e `totais` vazios. O raio do Potencial não muda. Os
  snapshots já publicados continuam com as quatro visões e são servidos como antes.
- **API:** `GET /ixps/influencia` (país, com o índice por município em listas na ordem de `campos_municipio`) e
  `GET /ixps/{code}/influencia` (um PTT, com os municípios), abertas como as de alcance; 204 com `?opcional=1` nos snapshots sem o
  arquivo. Em snapshot novo, `GET /ixps/area-influencia` responde 404 e fica marcada como obsoleta, e `visao=diretos|todos` em
  `GET /ixps/{code}/area-influencia` responde 404; as duas mensagens apontam as rotas novas.
- **MCP:** tool nova `ixp_influencia` (resumo nacional, um PTT ou um município). `ixp_area_influencia` continua, para o alcance e para os
  snapshots antigos.
- **Interface:** em `/ixps`, a aba que abre passa a ser "Influência estimada" quando o snapshot traz o dado, com mapa por município em
  três leituras (PTT principal, parcela de um PTT, fora do IX.br), tabela por PTT e a conferência com o tráfego. Na página do PTT, a visão
  nova traz o mapa de parcela com os anéis de P50 e P80, a curva de alcance e a composição por origem. Glossário com quatro termos novos.
- **Dependência nova na imagem de produção: numpy** (só o worker o importa). A imagem precisa ser reconstruída na implantação.
- **Retropreenchimento:** `python -m products.influencia_ptt.build --retropreencher` gera o arquivo nos snapshots já publicados que têm
  `prefixos_ptt` e ainda não o têm (aditivo: não reescreve nada nem toca no `manifest.json`). No worker, com `scripts/arandu-exclusivo.sh`.
  Medido no ambiente de teste: de 32 a 49 s por data e pico de 585 MiB. Data sem leitura de tráfego sai sem calibração.

## v2.2.92 (permissões dos SQLite e checksums dos snapshots antigos, 2026-12-05)

- **`oauth.db` sem escrita para a API.** Em 2026-11-29 o `scripts/espelhar-dados.sh` abriu os bancos de `data/auth` no host (`mode=ro`);
  sem `-wal`/`-shm` naquele instante, o SQLite os criou com o dono e o umask do host (0644), e a limpeza diária do OAuth passou a falhar
  com `attempt to write a readonly database`. O espelho agora faz o backup sobre uma cópia dos bytes do `.db` e do `-wal`, sem abrir o
  original, e confere a integridade da cópia.
- **umask 007 na API e na manutenção.** A imagem roda com umask 022 e o `docker compose exec` chega com 0000: arquivo criado depois do
  `preparar-dados-api-sem-root.sh` saía 0644 (o `oauth.db`, o log de acesso do mês) ou gravável por todos. Agora sai 0660.
- **`scripts/recalcular_checksums_publicados.py`.** Recalcula a lista de checksums do `manifest.json` dos snapshots já publicados a partir
  do disco, com o mesmo cálculo do fechamento do pipeline; guarda o manifesto original em `--copias`, registra a correção em `correcoes`
  e relata as camadas `maps/*.geojson` cujo hash mudou (reinicie a API). Nenhum arquivo publicado muda. Motivo: nos pipelines 1.0.0 a
  1.1.5.7 o enriquecimento reescrevia ~9 mil documentos de ASN depois dos checksums; arquivos corrigidos depois da publicação e o
  `interno/` retropreenchido também não constavam. Executa a decisão do mantenedor de 2026-10-29.

## v2.2.91 (snapshot autocontido, 2026-12-03)

- **Snapshot autocontido:** a API e o MCP passam a ler em tempo de execução só `published/` (mais `auth/`, `ops/` e `cache/`, que são da
  instância). Cada snapshot depende só da própria pasta: a retenção de `normalized/` e `raw/` (`arandu gc`) não tira mais função de um
  snapshot antigo, e a mesma data responde igual em qualquer dia.
- **`published/<data>/interno/`** (passo novo `interno`, antes do manifesto; produto `interno` no catálogo): rotas dos PTTs reduzidas a
  prefixo e AS_PATH, índices do `bgp_ixp` por PTT, membros do IX.br, índices da tabela global, prefixos do Registro.br, cadastro por ASN
  já com a máscara de CPF e a regra de pessoa natural, índice de pessoa natural (nomes civis só como hash), contatos, eventos de IPv4 até a
  data e a base de geolocalização por IP que a data usou, copiada inteira. Não é contrato público; nenhuma rota serve arquivo de
  `published/` pelo nome. O manifesto ganha `autocontido: 1`. Medido no ambiente de teste (21 datas): 28,5 a 31,1 MiB por data, mais
  a base de IP copiada inteira (cerca de 65 MB a do GeoLite2 e 125 MB a do DB-IP).
- **Contatos** (PeeringDB, RDAP e e-mail e telefone do cadastro do CNPJ) em `interno/contatos/`, por decisão do mantenedor de 2026-12-03:
  os dados vêm de fontes abertas, `published/` não é exposto e a exposição segue as regras da plataforma. Continuam servidos só pelas rotas
  e tools de contato, com conta e cota. Do PeeringDB, só os POCs `Public` são gravados (AUP do PeeringDB). O contato dos Estabelecimentos
  da Receita (`receita_cnpj`) segue fora de `published/`.
- **Histórico** movido de `data/history/` para `published/_historico/` (mesmo backup, mesma regra de leitura); pasta com `_` em
  `published/` não é data.
- **Comportamento que muda:** cada data usa a própria base de IP (antes, a mais recente para qualquer data); os eventos de IPv4 de uma
  data vão até ela (antes, até hoje); a camada "membros" do mapa do PTT volta nas datas cujo bruto já tinha saído (lida do armazém).
- **Lacunas registradas** (dado que não existe mais em lugar nenhum; a função já não respondia antes): cadastro de membros do IX.br nas
  datas sem bruto nem versão no armazém, RDAP antes da primeira leitura, a base GeoLite2 de 2026-11 (as datas que a citam recebem a de
  2026-10, rotulada `aproximacao`, decisão do mantenedor de 2026-12-03). Cada data guarda as suas em `interno/autocontido.json`.
- **Retropreenchimento:** `python -m publish.autocontido --retropreencher --todas` grava `interno/` nos snapshots já publicados (aditivo:
  não reescreve nada nem toca no `manifest.json`; os SHA-256 ficam em `interno/autocontido.json`); cerca de 35 s por data no ambiente de
  teste. `--migrar-historico` move `data/history/` (a API antiga lê a pasta antiga: rodar logo antes de reiniciar). `--conferir` lista as
  datas sem a pasta; o `arandu doctor` também.
- **Validação com dados reais** (ambiente de teste, 2026-12-01): as 210 operações do OpenAPI, com o código anterior lendo `normalized/` e
  `raw/` e o novo lendo só `published/`, devolvem o mesmo conteúdo.
- **Guarda:** `tests/products/test_t4_autocontido.py` roda toda operação do OpenAPI e toda tool do MCP com um gancho de auditoria em
  `open` e reprova leitura fora de `published/`, `auth/`, `ops/` e `cache/`, e confere as mesmas respostas sobre uma cópia só com
  `published/`. Esquemas T3 novos para os arquivos de `interno/`.
- **Implantação:** construir a imagem, retropreencher com ela no worker, mover o histórico e só então reiniciar a API; sem o
  retropreenchimento, a API nova não acha em snapshot antigo o que lê em tempo de execução (o `arandu doctor` aponta).

## v2.2.90 (nomes e contagem do grupo econômico, 2026-12-02)

- **Nome de empresa sem outorga:** holdings e titulares de ASN sem outorga nem SICI apareciam com o CNPJ no lugar do nome na página do
  grupo e nas empresas relacionadas. O `grupos_societarios.json.gz` passa a levar `razao_social` da Receita em `by_cnpj` (nunca de
  empresário individual) e a API a usa depois do SICI e das outorgas. Campo aditivo; requer recalcular `socios_grupos`.
- **Perfil do AS:** "Grupo econômico (N empresas)" passa a contar o tamanho do grupo, não as ligações diretas de quadro idêntico do CNPJ.
- **Empresas relacionadas:** uma linha por CNPJ, com os rótulos de todas as ligações e o grau mais alto (antes a mesma empresa se repetia
  uma vez por tipo de ligação). Nome fantasia do cadastro do CNPJ rotulado "Receita (CNPJ, fantasia)".

## v2.2.89 (vínculos operacionais no grupo econômico, 2026-12-01)

- **Grupo econômico com vínculos operacionais** (plano em `plano-melhoria-vinculos.md`, decisões M1 a M6 do mantenedor, 2026-12-01). O
  `grupo_id` passa a reunir, além da participação societária, a administração em comum (gestão), o titular de ASN, os vínculos curados e
  dois produtores novos: `vinculos_contato` (e-mail, domínio, telefone e endereço em comum, de Anatel, Receita, RDAP e PeeringDB) e
  `vinculos_dominio_site` (titular do domínio no RDAP e CNPJ no rodapé do site). Cada ligação e cada membro levam o tipo e o grau
  (`forte` ou `provavel`, que entram no grupo rotulados; `indicio` fica fora). Prováveis unem com guarda de fusão (`config/vinculos.yaml`).
  O id é a menor raiz do grupo sem contar as holdings, e links antigos redirecionam. Contrato em `docs/vinculos-contrato.md`.
- **Contatos de escritório e de terceiros:** raridade no universo e na Receita inteira (count-min sketch sobre todos os estabelecimentos),
  e-mail gratuito só como reforço, domínio só com o nome no nome de uma das empresas, termos de escritório rebaixam, só a matriz da Receita
  gera sinal, município não reforça endereço, conselheiro (qualificações 08 e 71) não forma gestão. Telefone casa por DDD e 8 últimos
  dígitos (o nono dígito não conta; sem DDD válido, como 0800, é descartado).
- **Universo do quadro de sócios ampliado (M5):** outorgas, SICI, titulares de ASN e holdings em profundidade 1.
- **Receita (M4):** contato e endereço dos estabelecimentos, inclusive de pessoa natural, gravados só no normalizado, em
  `receita_cnpj_contatos.json.gz` (lido só por `vinculos_contato`); nunca em `published/`, API ou MCP. O `receita_cnpj.json.gz` vai ao
  esquema 3, só com campos publicáveis. Coleta com recorte compacto: pico de 1,5 GiB medido com o dump de 2026-11.
- **ASN pelo grupo:** `asns_vinculados` ganha o vínculo `grupo` (grau do elo mais fraco), que conta em `com_asn`; `/grupos/{id}` traz
  `graus`, membros com `grau` e `tipos`, e `somas_fortes` ao lado de cada soma (só fato e forte). MCP e interface mostram o grau com selo
  e o tipo de ligação em empresas relacionadas.
- **Fontes novas em coleta contínua:** `rdap_dominios` e `sites_cnpj` (rodízio diário), produtor `vinculos_dominio_site` (semanal).
- **Avaliação:** `scripts/avaliar_vinculos.py` e conjunto de referência em `tests/fixtures/vinculos/referencia.yaml`. Medido com dado
  real de 2026-11-29: CNPJs com 5 mil acessos ou mais sem ASN, de 118 para 39; acessos em raízes sem ASN, −33%; zero vínculo forte com
  empresa sabidamente sem vínculo. A precisão dos prováveis ainda depende de revisão humana da amostra.

## v2.2.88 (grupos curados e filtro de ASN em /grupos, 2026-12-01)

- **Grupos curados** (seção `grupos_curados` da tabela curada): o quadro da Receita de uma S.A. traz a diretoria, não os acionistas, e
  deixava soltas empresas do mesmo grupo. Cada vínculo curado liga duas raízes de CNPJ, com base e fonte, e vira a aresta
  `vinculo_curado` (confiança `curada`) em `socios_grupos`. Entram o grupo **Claro** (Claro S.A., Claro NXT e Desktop, controlada pela
  Claro NXT desde 2026-10-01) e o grupo **V.tal-Nio** (Oi S.A., V.tal e Client Co/Nio) (decisão do mantenedor, 2026-11-30). O vínculo
  une os grupos, mas não muda a classificação total, parcial ou misto, que segue só o quadro da Receita. O grupo leva o bloco `curado`
  e o nome curado (regra `grupo_curado`, antes da marca curada); a aba Relações mostra a ligação com base, fonte e força "curada", e o
  resumo conta as ligações curadas (`resumo.curadas`). O topo de `grupos_societarios` ganha `grupos_curados` (aplicados e fora da base).
- **Filtro de ASN em /grupos:** "Com e sem ASN", "Com ASN" e "Sem ASN" no topo da tabela, guardado na URL (`?asn=com|sem`) e aplicado
  também ao gráfico.
- O vínculo Oi ↔ V.tal se apoia na participação minoritária da Oi (27,26%), cuja venda ao BTG foi autorizada em 2026-04-01 sem
  conclusão confirmada; a base do vínculo registra a incerteza.

## v2.2.87 (cortes das séries resumidos, 2026-11-30)

- **Cortes das séries numa frase curta.** A nota das séries (nacionais de /bgp, tendência e linha do tempo dos perfis) listava um corte por
  snapshot e chegava a 18 entradas iguais ("falta a medida em um dos pontos") seguidas do hash da definição do método. Agora:
  snapshots sem a medida antes da primeira ou depois da última não são corte e viram "Medida disponível desde" e "Sem a medida desde"
  (campos `medida_desde` e `medida_sem_desde`; esses pontos ficam com `comparavel_com_anterior` nulo, como o primeiro de toda série);
  lacuna no meio vira um corte só, com o período; cortes seguidos pelos mesmos motivos se agrupam. O campo novo `cortes` traz cada
  corte (`tipo` `sem_medida` ou `nao_comparavel`, `de`, `ate`, `snapshots`, `motivos` e o `texto` pronto), e a `nota` passa a ser a frase
  curta, com datas em DD/MM/AAAA. Na tela, a frase fica visível e o detalhe de cada corte, recolhido.
- **Sem identificador interno no texto do motivo.** O motivo "método mudou" usa a descrição legível (`metodo_descricao`: "definição de
  rota brasileira", "regras do índice de prontidão") e a base das CDNs em `/cdns/mudancas` diz "lista de ASNs da CDN no catálogo"; o hash
  continua no `meta` de cada ponto.
- Variação e datas visíveis da série e da linha do tempo em DD/MM/AAAA.

## v2.2.86 (Nio e V.tal fora da marca OI, 2026-11-29)

- **Tabela curada de marcas (versão 3).** A marca OI, declarada ao SICI, juntava Oi S.A., V.tal e Client Co; a Client Co (hoje Nio) foi
  vendida à V.tal, e a V.tal não é controlada pela Oi. A marca OI fica só com a Oi S.A. (`76535764`); entram as marcas NIO (`53420564`) e
  V.TAL (`02041460`) (decisão do mantenedor, 2026-11-29). Com isso a Client Co deixa de herdar AS14571 e AS27710.
- **Vínculo ASN ↔ CNPJ `rede_terceiro`** (seção `redes_de_terceiro` da tabela curada): a empresa sem AS próprio é ligada aos ASNs da
  empresa cuja rede a atende, com selo de inferido e frase própria na síntese da operadora. Fica fora das somas de rede, como `marca`,
  mas conta em `com_asn`. A Nio passa a listar os ASNs da V.tal. O enum `vinculo` ganha o valor em `/acessos/operadora/{cnpj}`, `query`
  e no MCP.
- **Nome curado** (seção `nomes_curados`): o nome exibido da operadora vem da tabela curada quando ela o define, e o declarado ao SICI
  fica em `empresa_declarada`, com a base em `empresa_nome_base` (aditivos em `sici` e `sici_movel`). Na página da operadora, o cabeçalho
  diz como a empresa foi declarada e de onde vem o nome exibido. Client Co aparece como NIO e V.tal como V.TAL.
- Só snapshots novos mudam; os publicados continuam com a marca OI. Telefônica Brasil e Telxius seguem separadas.

## v2.2.85 (coletor do MANRS, 2026-11-29)

- **`manrs_participantes` volta a coletar.** O site do MANRS foi redesenhado em 2026-11 e a tabela de participantes perdeu o `id` e as
  classes por coluna: a coleta falhou de 2026-11-21 a 29 e o resumo `manrs/resumo.json.gz` usava a lista de 2026-11-10. O parser
  (`core.manrs`) acha agora a tabela pelos rótulos do cabeçalho (`data-label`) e lê o valor de cada célula em `data-csv`; coluna faltando,
  linha com células a mais ou a menos e valor de ação desconhecido falham alto. O formato antigo continua lido, para reprocessar brutos.
- **Normalizado (interno, nunca publicado):** `roteamento` ganha `irr_marca` e `rpki_marca` (IRR e RPKI viraram colunas separadas);
  `medido_em` passa a `null`, porque a página não informa mais a data da medição do Observatório. No resumo publicado, `fonte.medido_em`
  fica `null` e a interface mostra "data não informada".
- Conferido com a página real de 2026-11-29: 1.205 organizações, 351 com área BR; os 1.608 ASNs da lista de 2026-11-10 estão todos na
  leitura nova, que traz mais 7.

## v2.2.84 (tráfego semanal dos PTTs, 2026-11-29)

- **Tráfego semanal de cada PTT do IX.br.** Fonte nova `ixbr_trafego` (etapa semanal, opcional): lê o gráfico semanal de tráfego agregado
  (`agregado_bps-weekly.png`, RRDtool) da página `old.ix.br/trafego/agregado/{code}`, 40 páginas e 40 imagens por coleta, uma requisição
  por vez. Máximo, média e atual vêm da legenda, lida por gabarito exato de glifos (`config/ixbr_trafego_glifos.json`, curado com
  `python -m sources.ixbr_trafego.collect --treinar`); glifo desconhecido num número deixa o PTT sem leitura, sem adivinhar. O percentil 95
  é **estimado** pela altura de cada coluna do gráfico (médias de 30 minutos; não é o p95 de 5 minutos de cobrança) e sai `null` com o
  motivo quando a média reconstruída difere mais de 3% da legenda. Abaixo de 80% dos PTTs lidos a etapa falha. Coleta de teste em
  2026-11-29: 39 de 40 PTTs lidos.
- **`trafego` no índice de IXPs** (`ixps/index.json`, aditivo; ausente no PTT sem leitura): sai em `GET /ixps`, no perfil do PTT
  (`include=indice`) e nas tools `ixp_detalhe` e `ixp_lista` do MCP. Snapshots já publicados ficam sem o campo.
- **Interface.** Na lista de PTTs, grupo de colunas "Tráfego" (máximo, p95 estimado e média) e a aba "Tráfego" na seção de mapas, com gráfico
  de barras em escala logarítmica; na página do PTT, quadro "Tráfego" no resumo, depois de "Indicadores de AS".
- **Licença.** Informação pública e aberta do IX.br, com crédito à fonte (decisão do mantenedor, 2026-11-29).

## v2.2.83 (correções OBINT, 2026-11-28)

Correções e melhorias da análise do OBINT (instância pública), integradas na branch `correcoes-obint`. Os identificadores entre
parênteses remetem à análise.

- **`ixp_proximos` e `/ixps/{code}/nearby`: cadastro e sessão com o route server separados.** O `status: "direct"` desta rota era o cadastro de
  participantes do IX.br, enquanto no resto do site "direto" é a sessão com o route server (`ixps_sessao_rs`); há membro cadastrado sem
  sessão. Cada AS passa a trazer `cadastro` (consta do cadastro do PTT) e `sessao_rs` (tem sessão com o route server, mesma regra de
  `ixps_sessao_rs`), e `status` passa a valer `sessao_rs`, `cadastro` (cadastrado sem sessão), `origin` ou `absent`, nessa precedência. O
  `summary` ganha `sessao_rs`, `cadastro`, `origin`, `absent` e `with_gap`. **Obsoletos, mantidos por compatibilidade**: `status_legado`
  (o antigo `direct`/`origin`/`absent`, em que `direct` era o cadastro) e `summary.direct` (= cadastro).
- **Prefixos nos PTTs, na página do AS.** Produto novo `prefixos_ptt` (etapa depois do `rs_policy`; artefato `prefixos_ptt/meta.json` e
  `prefixos_ptt/asns/{asn}.json.gz`, esquema T3 `prefixos_ptt_asn`): dos prefixos que o AS origina na tabela global, como cada um aparece no
  route server de cada PTT do IX.br, por família (direto, direto e via terceiros, só via terceiros com os vizinhos, coberto por agregado,
  rejeitado na amostra, ausente; família sem leitura do looking glass é "sem dado"), com as rotas filtradas por sessão e o perfil por
  communities (inferido) do `rs_policy`. API: `GET /asns/{asn}/prefixos-ptt` (resumo; `?ptt=` traz a lista paginada, 100 por página, e da
  2ª página em diante pede login) e `include=prefixos_ptt` no perfil do AS; MCP: `asn_politica(visao="prefixos")`. Na página, bloco
  "Prefixos nos PTTs" na aba Interconexão, com uma linha por PTT que expande para a lista, e uma frase no resumo em texto (regras
  `sintese-as-5`). Snapshots já publicados: `python -m products.prefixos_ptt.build --date AAAA-MM-DD`. Communities por prefixo não são
  coletadas (o Alice só dá a contagem por vizinho).

- **Glossário (`/glossario`), no menu Dados logo depois do Mapa do site.** Verbetes de Internet e roteamento, segurança, interconexão, mercado e regulação, e os termos próprios do site (ASN brasileiro, Origens do Registro.br, em operação, área de influência, alcance, potencial, prontidão, selos, sem dado e zero), escritos para leigos e jornalistas. Busca sem acento e filtro por categoria no cliente, índice de letras e âncora estável por verbete (`/glossario#rov`); fonte única em `frontend/src/features/glossario/verbetes.ts` e componente `<Termo id>` para outras páginas ligarem um termo. Página aberta (`open`), no sitemap e no mapa de rotas do nginx.
- **Frase do mantenedor configurável (`SITE_MANTENEDOR`).** A frase do Sobre sobre quem mantém o site e em que condições vem inteira do `.env`; sem a variável, o Sobre não mostra a frase (outra instância pode não ser gratuita).
- **"Origens do Registro.br" no lugar de "lista/alocações do Registro.br".** O arquivo `nicbr-asn-blk` lista todos os ASes aptos a originar prefixos brasileiros, inclusive estrangeiros que receberam prefixos brasileiros; por isso tem mais ASNs que a delegação do LACNIC ao Brasil, que o Registro.br aloca. Só textos (Sobre, rótulos, descrições da API e do MCP, catálogo e glossário).
- **Comparar sem aviso falso de "sem dado".** O aviso só aparece para quem já respondeu sem dado; antes piscava enquanto as consultas carregavam.
- **OAuth 2.1 no MCP, ao lado da chave.** O ChatGPT, o claude.ai e outros clientes MCP conectam a conta do site sem copiar chave: a API passa
  a ser servidor de autorização (`/.well-known/oauth-authorization-server`, RFC 8414; `/oauth/register`, registro dinâmico RFC 7591 só para
  clientes públicos e `redirect_uri` da lista branca em `config/oauth.yaml`, limitado por rede; `/oauth/authorize` com PKCE S256 obrigatório,
  `resource` (RFC 8707) e `iss` em toda resposta (RFC 9207); `/oauth/token` com rotação do refresh; `/oauth/revoke`, RFC 7009). O login é
  o federado que já existe; a tela de consentimento é `/autorizar`. O MCP publica `/.well-known/oauth-protected-resource[/mcp]` (RFC 9728),
  aceita `Bearer <esquema>_oat_…` pela rota interna `/internal/oauth/verificar` e responde 401 com `resource_metadata`. O token resolve
  para o mesmo `conta_id` e nível *user* da chave: mesma cota diária, orçamento e cota de contatos; sem token, a prévia anônima continua.
  Com OAuth ligado, cada tool declara `_meta.securitySchemes` e `asn_contatos`/`operadora_contatos` sem conta devolvem `isError` com
  `_meta["mcp/www_authenticate"]` (Apps SDK da OpenAI). Tokens e códigos guardados só como HMAC com pepper (`data/auth/oauth.db`);
  acesso vale 1 h, refresh `OAUTH_REFRESH_DIAS` (padrão 30), código 60 s. O perfil lista os aplicativos conectados e desconecta; o pedido
  de exclusão revoga tudo e a manutenção diária apaga as concessões da conta e limpa o que venceu. Desligado por padrão: `OAUTH_ATIVO=1` e
  `OAUTH_PEPPER` (32+ caracteres) na API, `OAUTH_ATIVO=1` no MCP. CIMD fica para depois.
  Com a chave de MCP desligada (`MCP_KEY_ATIVA=0`), um `Authorization: Bearer` que não seja `_oat_` continua ignorado (anônimo), como
  antes; com a chave ligada, bearer inválido segue 401, agora com `resource_metadata` quando o OAuth está ligado.

- **Tabela "Por PTT" de /cdns desagrupa ao ordenar.** Ao ordenar por uma coluna, a tabela vira uma lista única de todos os PTTs, com a UF em
  todas as linhas, e o botão "Voltar ao agrupamento por região" restaura a ordem inicial (região, UF e código do PTT).
- **Provedores ativos do resumo do snapshot pela regra de "em operação".** `provedores_fixos_ativos` passa a ser o total da regra única do SCM
  (`core/em_operacao.py`: SICI fixo ou usuários APNIC num ASN da mesma raiz de CNPJ), igual ao cartão de `/operadoras`; antes contava
  CNPJ com ASN ou com declaração. `provedores_moveis_ativos` conta só os CNPJs com acessos móveis declarados ao SICI: o APNIC não
  separa o serviço por ASN e atribuiria à outorga SMP o acesso fixo do mesmo CNPJ. Os rótulos de `StatsOverview` mudam para "em operação"
  e `esquema` de `/brasil/snapshots/{data}` sobe para 3. **A série foi recalculada:** os números antigos de cada data mudam; regravar
  `snapshot_detail.json` com `python -m publish.snapshot_builder --date AAAA-MM-DD --detail-only` (aditivo).
- **HHI nacional por grupo econômico.** O Panorama de mercado e a síntese da home passam a trazer o HHI nacional da banda larga fixa por
  grupo econômico inferido (CNPJs do mesmo grupo, pelo quadro societário, contam como um; mesma regra do `hhi_grupo` por UF e município),
  ao lado do por CNPJ, que segue declarado. É calculado **na leitura**, a partir dos acessos nacionais por CNPJ e dos grupos societários,
  e por isso vale também para snapshots já publicados; sem `grupos_societarios` no snapshot o campo não existe e a interface cai para o
  por CNPJ, dizendo qual é. **Campos novos:** `GET /mercado/grupos` (`esquema` 3) traz em `brasil` `hhi_grupo`, `faixa_cnpj`,
  `faixa_grupo`, `n_grupos`, `lider_grupo_share` e `avisos_grupo`; `GET /brasil/indicadores` (`esquema` 10) traz em `mercado`
  `hhi_grupo`, `faixa_cnpj`, `faixa_grupo` e `n_grupos`. Nenhum arquivo publicado muda. A frase de mercado da home deixa de dizer "sem agrupar
  grupos econômicos" quando há o valor por grupo e leva o selo Inferido; o cartão por CNPJ passa a Fato. HHI e faixas foram para
  `core/hhi.py` (o produto reexporta os nomes antigos).

- **UF da sede sem "sem região" à toa.** No snapshot de 2026-11-22, 77 ASNs brasileiros ficavam sem UF: 53 por um
  `brasilapi_not_found` que o cache de CNPJ guardava para sempre (a BrasilAPI também falha de forma transitória) e 24 (Internet
  Systems Consortium) porque o campo cnpj traz um identificador de 8 dígitos, que não é CNPJ. A etapa `cnpj_geo` agora: reconsulta o
  `brasilapi_not_found` depois de 30 dias (`enrichment.cnpj_geo.nao_encontrado_ttl_days` em `config/settings.yaml`; o sucesso do
  cache não expira) e espera 1 s entre requisições à BrasilAPI; sem UF pelo cadastro, usa a UF de mais acessos declarados ao SICI pelo CNPJ (ou
  pela raiz), no detalhe por município (nunca o campo `uf` do CNPJ, que é o da primeira linha do CSV), e, depois, a UF da maioria dos prefixos alocados ao ASN no DB-IP, rotulada como inferida (empate entre UFs não infere);
  identificador com dígitos verificadores inválidos (aceita o CNPJ alfanumérico) não vai à BrasilAPI e vira sede fora do Brasil, sem
  UF. A etapa passa a depender de `anatel_sici`, `registro_br` e `prefix_geo` e roda depois de `prefix_geo` (`ordem_etapas.json`
  regravado). **Campos novos:** `geo_orgs.json.gz` (`orgs[asn]`) ganha `uf_fonte` (`brasilapi`, `sici`, `dbip_prefixos` ou nulo),
  `uf_evidencia` (`{prefixos, na_uf}` em `dbip_prefixos`; `{acessos, na_uf}` em `sici`) e `sede_exterior`, mais `uf_por_fonte` e `sede_exterior` no resumo do
  arquivo; o campo `asns` do `query` ganha `uf_fonte` e `sede_exterior`; `GET /asns` traz `uf_fonte`; `/brasil/indicadores`
  (`esquema` 8) traz em `por_regiao` a linha `sede_exterior`, separada de `sem_regiao`, e `uf_inferida` (`sici`, `dbip_prefixos`). O
  retrato regional mostra "Sede fora do Brasil" e diz de onde vem a UF onde não é o cadastro. Coordenadas já existentes não mudam; o
  SICI e o DB-IP só dão UF. Regerar o snapshot: `cnpj_geo` e as etapas que leem `geo_orgs` (ver `arandu plan`).

- **Potencial dos PTTs com raio único nacional.** O "Potencial" de `/ixp/<id>` deixa de usar 80 km fixos em volta dos PIX e passa a usar um
  raio único para todos os PTTs: a mediana, entre os PTTs do IX.br, do campo `mediana_operadora_km` da visão `alcance_diretos` da área de influência (distância
  mediana das operadoras diretamente conectadas, sem ponderar por acessos, em todos os municípios onde atuam e sem descontar PTTs mais próximos). O mesmo raio
  vale para ASes perto, /48, /24 e usuários, e torna os PTTs comparáveis. Sem o produto `area_influencia_ptt` na data, o raio fica em 80 km e
  a página diz isso. `GET /ixps/{code}/potential` (e `include=potencial`) ganha `raio_km` e `raio_origem` (`mediana_operadora_alcance_diretos` ou
  `padrao_80km`); rótulos, dicas e "Como ler" mostram o raio usado. O potencial é calculado na API, sobre o artefato publicado
  (sem etapa nova nem mudança de snapshot), mas depende de `area_influencia_ptt` da data. `esquema` do perfil do PTT sobe para 5 (cache
  imutável). `ixp_proximos` e `/ixps/{code}/nearby` seguem com `radius_km` padrão de 80 km, e as regras de 100 km de outros lugares não mudam.

- **Alcance dos PTTs, sem disputa entre PTTs.** O mapa da área de influência na página de cada PTT ganha duas visões: o alcance dos
  diretamente conectados e o de todos que anunciam, com todos os municípios onde essas operadoras declaram acessos, sem descontar PTTs
  mais próximos (faixas P50, P80 e restantes sobre esse alcance). `/ixps/{code}/area-influencia` aceita `alcance_diretos` e
  `alcance_todos`; o produto precisa ser regerado nos snapshots.
- **Como ler e fontes num só recolhido por seção.** O "Como ler" e o "Fontes e datas" das seções de cartões viram um único recolhido,
  fechado e em caixa ("Como ler e de onde vêm estes números"); em `/municipios`, o "Como ler" que abria aberto acima da tabela e as
  notas soltas abaixo dela passam a esse recolhido. O "Em resumo" da home fica com até cinco frases curtas.
- **ROA, ROV e ASPA no mapa.** O "Colorir por" das sedes dos ASes passa a ter "ROA (RPKI)" (antes "RPKI"), "ASPA (RPKI)" (publicação do
  objeto; a verificação de ASPA ainda não é medida) e o novo "ROV (RPKI)", por faixas da medição do APNIC com mínimo de amostras
  (`color_by=rov` em `/map/query`). Essas opções e o % de usuários IPv6 deixam o verde e o vermelho por tons de um mesmo azul.
  **Aviso:** no CSV das sedes, a coluna `tem_rpki` passou a se chamar `tem_roa`.
- **Orçamento sem login resistente a janela privada.** Safari e Firefox zeravam o orçamento numa janela privada nova (cookie novo e
  fingerprint alterado no canvas e no WebGL). O front passa a mandar também um fingerprint estável (família do navegador e sistema,
  idioma, fuso, tela e núcleos), procurado depois do cookie e do fingerprint completo, e o tempo somado das sessões da mesma rede no dia
  (IPv4 inteiro ou /64, por hash diário) tem teto de 3 vezes o orçamento individual (`ANON_REDE_LIMIT_MULTIPLIER`, 0 desliga), publicado
  em `/api/v1/limites`. A seção 2.1 de `/privacidade` diz o que passa a ser guardado (texto aprovado pelo mantenedor). As mensagens de
  uso esgotado dizem que entrar é gratuito.
- **Área de influência observada dos PTTs.** Produto `area_influencia_ptt`: os acessos SICI de cada operadora em cada município vão ao
  PTT mais próximo entre os que ela enxerga, em duas visões (diretamente conectados; todos que anunciam no PTT), com P50, P80 e P90 por
  acessos e a mediana por operadora. Rotas abertas `/ixps/area-influencia` e `/ixps/{code}/area-influencia`, tool `ixp_area_influencia`,
  mapa de contorno de municípios na página do PTT e mapa de `/ixps` em três abas (influência total, só diretos, Voronoi). Os 100 km
  fixos do restante do site não mudam. Snapshots já publicados precisam gerar o produto (`python -m products.area_influencia_ptt.build`).
- **Provedores da região por operadora e mapa por contorno no município.** Uma linha por CNPJ, com os ASNs na linha e os acessos uma
  vez (`/regiao` traz `cnpj` por provedor, omitido para pessoa natural); os blocos da região avisam quando o raio passa dos 50 municípios
  mais próximos; o mapa do raio desenha os contornos da malha municipal do IBGE.
- **Resumos em texto: um bloco só e linguagem revista.** Cada resumo tem um único recolhido, "Como este resumo é gerado e de onde
  vêm os dados", com o método e as fontes das frases. As frases foram reescritas sem fórmulas de contraste nem coloquialismos ("não
  entra nessa conta", "É uma estimativa, não um censo"), e um teste barra essas fórmulas nos geradores. A nota solta "Por que há
  vários totais" saiu das páginas; a explicação fica em `/sobre#contagens`.
- **Resumo da home ampliado.** Parágrafos de rede, IX.br (ASNs brasileiros diretos e indiretos, espaço IPv6 e IPv4 coberto), segurança
  (DNSSEC, ROA, ROV, ASPA), mercado (CNPJs que declararam, HHI nacional, três maiores) e usuários (alcançados pelos PTTs, cada ASN uma
  vez). `/brasil/indicadores` ganhou `ixbr` e `mercado`; `esquema` 7.
- **Rede e mercado não visto por UF em /estados (Estados 5.4).** `GET /ufs?include=rede,territorio` traz IPv6, ROV e provedor único de
  trânsito estimados, HHI do trânsito e mediana da prontidão (com n) e mercado não visto por 100 domicílios; o cartograma ganha esses
  botões, em escala de um tom, com o aviso visível de que prontidão e HHI não são veredito nem ranking. `get_uf` no MCP acompanha.
- **Síntese da UF (UF 5.5).** Frases das três maiores operadoras por acessos fixos declarados (regra e mês na frase, link para o
  ranking), dos CNPJs sem declaração e dos ASNs com sede na UF sem sessão direta em PTT (agregado novo `asns_sem_sessao_ptt`); o
  cartão de usuários APNIC passa à aba Rede.
- **Quem atende e como se conecta (município 5.2).** Bloco de abertura da aba Rede: uma linha por operadora com acessos fixos locais,
  ASN, PTTs diretos e só indiretos, e três indicadores inferidos.
- **CSV do mapa (MAPA 5.4).** Sem a coluna `situacao`, vazia, e com as colunas do SICI da camada SCM.
- **Tabela única de participantes do PTT completa (PT-24 / IXP 5.5).** A tabela passa a ter a empresa (com link para a operadora,
  nunca o CNPJ no lugar do nome), a política de peering declarada no PeeringDB, duas colunas de usuários (os usuários APNIC do AS e,
  estimados, os que ficam atrás dos prefixos do AS vistos no PTT, pela fração do espaço IPv4) e a linha aberta com prefixos próprios e
  de terceiros, porta e o botão que destaca o AS na curva de Hilbert. A soma da coluna mais a dos ASNs que anunciam no PTT sem ser
  participantes é o total de usuários do PTT, e a tela diz as duas parcelas. Os blocos de peers IPv6 e IPv4 saem da página (a rota
  `/ixps/{code}/peers` continua). `GET /ixps/{code}/participantes` ganhou `empresa`, `politica_peering`, `usuarios_apnic`,
  `usuarios_ptt`, `prefixos`, `usuarios_ptt_resumo` e as ordens `usuarios_apnic` e `usuarios_ptt`; o `esquema` da chamada passou a 3.
- **Página /ixps quebrada por feição sem geometria.** A regra de pessoa natural tira o ponto de um empresário individual ou MEI cujo
  município não tem centróide (`geometry: null`, válido pela RFC 7946); o mapa de áreas dos PTTs lia as coordenadas sem conferir e a
  página inteira caía. Os mapas passam a ignorar a feição sem ponto (o AS continua contado na UF), e o teste de console visita
  `/ixps`, `/ases`, `/cdns`, `/municipios`, `/grupos` e operadoras SMP.
- **CDNs e CAPs no bloco "Por PTT".** O bloco dizia "provedores do catálogo"; agora diz CDNs e CAPs, como o resto da página, e
  explicita que essas colunas contam empresas (uma entrada do catálogo pode ter vários ASNs), não ASNs como a de participantes.
- **Empresário individual e MEI em multas e ERBs.** O nome do titular nas multas da Anatel e nas estações rádio base fica no campo
  `entidade`, que a regra de pessoa natural não alcançava. `entidade` passa a contar como nome só em registros de multa ou de ERB
  (reconhecidos por `cnpjs`, `cnpj_matriz` ou `marca` ao lado dele), sem mudar o formato; nos eventos do histórico, onde `entidade` é o
  tipo, nada muda. A busca `q` de `/multas/empresas` passa a comparar com o nome já mascarado: buscar o nome civil de um titular não
  devolve mais a linha.
- **Curvas de Hilbert: célula IPv6 isolada e zoom pelo teclado.** Prefixo IPv6 pequeno demais para aparecer como ponto e sem vizinhos
  ganha um anel cinza ao redor, sem mudar o tamanho da célula (dito na legenda). O zoom de quadrante, antes só por clique, abre também
  pelo teclado: cada mapa tem um grupo de quadrantes com uma só parada de Tab, setas, Home e End, e Enter ou Espaço abre o zoom; o
  nome acessível traz o prefixo do quadrante na forma da RFC 5952 ("Ampliar quadrante 2800::/20"), e o foco volta ao quadrante ao
  fechar.
- **CSV da tabela de participantes do PTT (PT-24 / IXP 5.5).** O botão "Baixar CSV" da tabela baixa o PTT inteiro com o filtro, a UF, a
  busca e a ordem da tela, e todas as colunas (cadastro, direto e originador por família com IPv6 antes de IPv4, sessões e rotas
  filtradas ÷ recebidas do route server, rejeição por motivo com a idade da coleta, acessos fixos do SICI com o mês de referência, CDNs e a
  data do snapshot). Família sem coleta vem em branco, nunca como "não". Como toda exportação, exige conta: o navegador pede o login e a
  rota já trata mais de 100 linhas como `login` (nenhuma rota nova, nenhuma classe nova). Sem contatos.
- **Acessos fixos do SICI por participante do PTT (PT-24 / IXP 5.5).** A tabela de participantes ganha a coluna "Acessos fixos (SICI)",
  ordenável: os acessos de banda larga fixa que o CNPJ do ASN declarou à Anatel no mês de referência (outra data que a do snapshot, dita
  na fonte da tabela). Traço quando não há CNPJ vinculado ao ASN ou o CNPJ não declarou; "compartilhado" quando o CNPJ tem mais de um
  ASN e o mesmo total vale em cada um (não se soma). O registro traz o ASN, então a regra de empresário individual e MEI alcança a
  linha. `GET /ixps/{code}/participantes` ganhou `sici` em cada linha, `fontes.sici` e `ordem=assinantes`; o `esquema` da chamada do
  frontend passou a 2, para o navegador não servir a resposta antiga de um `?date=`. O filtro "No cadastro, sem sessão no RS" (membro
  sem sessão com o route server, com o aviso de que pode haver peering bilateral) já existia desde a integração da PT-24.
- **Estado do dado do SICI no município, grupo e outorga em "pararam de declarar", multas por empresa, camada SCM por declaração e colunas do
  raio (PT-26, itens que ficaram parciais).** Município: a série de participação passa a incluir quem esteve entre as quatro maiores
  em algum mês da janela (até seis linhas), com marcas e coluna "Evento" nos meses em que um CNPJ deixa de declarar ou volta; o maior
  ganho e a maior perda somam CNPJs de mesmo nome fantasia com movimento oposto que se compensa em 80% ou mais ("mudança de CNPJ
  provável", inferido, sem afirmar sucessão); a síntese avisa "com declaração incompleta" quando há CNPJ sem declaração no mês e o bloco
  de municípios do mesmo porte marca o município. Rankings: "pararam de declarar" traz o último nome declarado ao SICI (cadastro SCM como
  alternativa, `empresa_fonte`), a leitura de grupo em três valores com link, e "Outorga SCM no snapshot" (`scm_vigente`); o filtro
  `grupo_declara` da API vale também para essa lista. Regulatório: lista de multas "Por empresa" (`visao=raiz` em `/multas/empresas`,
  serviços somados, nome mais frequente) ao lado de "Por serviço", gráfico anual empilhado por serviço com o ano parcial marcado e
  tabela equivalente. Mapa: "Colorir por" ASN ou declaração ao SICI nas outorgas SCM (dois tons de azul) e resumo por UF do recorte.
  Localizador: colunas de tecnologia declarada pela empresa (nacional), ASNs e outorga SCM na tabela de banda larga fixa no raio.
  `esquema`: perfil de município 7. Rotas: `visao` em `/multas/empresas`, `parou_de_declarar` com mais campos, `raizes` em
  `/multas/resumo`; classes de acesso inalteradas.
- **Lente "Sem PTT a 100 km" sem rede com sessão e cobertura do cadastro de PIX no mapa (PT-25).** `/territorio/ranking` aceita
  `sem_sessao_ptt` (nenhum ASN com sede no município tem sessão direta em PTT, inferido pela sede do CNPJ; sem o produto de redes na
  data o filtro não afirma nada) e a lista tem a caixa correspondente. O painel do mapa mostra "N de M locais do cadastro com
  coordenadas" e os PTTs sem nenhum local, gerados do cadastro (`config/pix.yaml`, que ganhou `data_cadastro`) e entregues em
  `pix_cobertura` na camada `pix` de `/map/query`, com fonte e data.
- **Variação nos KPIs de segurança do panorama e Linha do tempo com comparabilidade (PT-28 / PANT 5.1).** No Panorama técnico, as rotas
  brasileiras RPKI-válidas (IPv6 e IPv4) ganham a variação em pontos percentuais desde o snapshot anterior, e um cartão novo traz as
  rotas RPKI-inválidas com a mesma variação, sempre pela regra de comparabilidade das séries nacionais (sem variação quando a medida
  falta ou a base, o método ou a cobertura mudou; nunca zero; sem cor de melhora ou de piora). "ASNs com ROA" continua sem variação:
  não há série nacional dessa contagem na mesma base. Os blocos "Linha do tempo" de AS, PTT, operadora e UF passam a usar a mesma regra
  em cada métrica: a linha só liga pontos comparáveis (mínimo de 4 seguidos), o corte aparece com o motivo, a variação só existe entre
  pontos comparáveis, os eventos da data atípica (2026-07-05, D7) são marcados e há "Como ler" e tabela com os mesmos números.
  O bloco `historico` dos perfis ganhou `metricas`, `regra` e `atipico` nos eventos; a regra de acesso não mudou (2 datas recentes
  em `include=historico`; a série inteira só em `include=historico_completo`, com login). Para quem implanta: o `esquema` dos quatro
  perfis passou a ter o sufixo `.h2` (cache imutável de `?date=`).
- **Índice fonte para páginas (PT-20 / FONT 5.5).** `/fontes` ganha "Onde cada fonte aparece": para cada fonte do catálogo, os blocos
  das páginas de AS, PTT, operadora, grupo, UF, município e prefixo que a declaram, montado do registro de blocos (sem lista à mão),
  com a ressalva de que cada bloco combina várias fontes. As fontes que nenhum bloco declara são listadas à parte. Teste garante
  que toda fonte declarada por um bloco está no índice.

- **Estado de erro e de acesso (PT-01).** Quando o tempo de uso sem login acaba, quando é preciso entrar, quando há consultas demais
  ou quando a API ou a rede falha, as páginas passam a dizer a causa e o que fazer ("Entrar", "Tentar de novo", "volte em N"). Antes,
  essas situações apareciam como "não encontrado", "sem dado neste snapshot", zeros ou seções que sumiam, em mais de 20 páginas
  (entidades, listas, comparador, mudanças, panorama, mercado de IPv4, território). "Não encontrado" e "sem dado publicado" ficam
  só para o 404 real. O front aceita o orçamento anônimo esgotado como 403 ou como 429 com `Retry-After`. Componente
  `components/ui/EstadoDados.tsx`; `AccessError` guarda `retryAfter` e o motivo do 401 (TRANSV-E1, ASN-E9, OPERADORA-E1,
  IPV4-E1, MUN-E11, UF-E1, EST-E5, MUNS-E7, LOC-E5, USO-E4, MAPA-E6).
- **Data do snapshot preservada (PT-02).** Com `?date=` na URL, todas as páginas pedem os dados daquela data (municípios, uso da
  Internet, qualidade, regulatório, mercado IPv4, communities, "Quem entrou e quem saiu" do PTT, blocos de IPv4 e FUST), e a data
  acompanha a navegação: links de entidade, abas, lentes, comparador, relatório, menu e busca. Só se sai dela pelo seletor (opção
  atual) ou pelo Voltar. Link copiado do explorar ou de uma entidade reabre o mesmo snapshot. O aviso de data antiga traz "Ir para o
  snapshot atual" e diz que navegar em datas antigas é possível com o login gratuito (TRANSV-E2, MUNS-E1, MUNS-E2, QUALIDADE-E1,
  REL-E6, IXP-E9, IPV4-E2, IXE-E10, USO-E14).
- **Glossário de contagens (V3).** `docs/glossario-contagens.md` descreve cada universo que aparece com o mesmo nome (ASNs
  brasileiros pela LACNIC ou pelo Registro.br, PTTs, participantes por sessão, cadastro ou originação, declarantes do SICI,
  municípios, usuários APNIC por AS, por UF, união ou soma por PTT), com origem no código e valor medido. É a base dos rótulos únicos
  da tela (PT-15).
- **Textos e rótulos que diziam outra coisa (PT-03).** O histórico mostra a data real do primeiro snapshot, lida da lista de
  snapshots, e /mudancas diz a janela de confirmação de cada tipo de evento (sete tipos entram com um snapshot só). O mercado de IPv4
  cita o início real da coleta das listas (2026-11-01, era "junho de 2026"). O panorama de mercado descreve o cruzamento de outorgas
  com ASN como coincidência de CNPJ, e as abas STFC e SeAC deixam de prometer acessos. Presença de CDN descrita como adesão à lista de
  membros do IX.br; grupos societários como ligações diretas e grupo por cadeia, sem "quem controla quem"; localizador como
  originação vista no route server; PTT externo com "Snapshot" no lugar de "Atualizado em"; contagens de /snapshots conforme o campo;
  legenda única dos cartogramas; "Data no cadastro" das outorgas; dica de "Dir. IX.br" como sessão com o route server; telas
  públicas sem instruções de operação (TRANSV-E7, MUD-E1, IPV4-E4, PANORAMA-E3, PANORAMA-E4, CDN-E2, CDNS-E1, GRUPO-E4, LOC-E2,
  IXE-E3, SNAP-E1, SNAP-E2, TRANSV-E15, HOME-E10, EST-E3, OPERADORAS-E6, ASES-E2).
- **Acessibilidade e 404 real (PT-29).** Endereço inexistente passa a responder 404 de verdade, com página e título próprios
  (antes toda URL respondia 200). O nginx do frontend lista as rotas da SPA (`map $rota_spa`); rota nova precisa entrar nele, e
  `components/layout/rotas.test.ts` confere (guia do desenvolvedor, seção Frontend). Quem usa leitor de tela ou só o teclado lê o
  estado de filtros e botões (`aria-pressed`, `aria-expanded`), expande linhas e seleciona grupos, e tem em tabela ("Ver dados") os
  números de mapas e cartogramas que antes só existiam como cor ou dica. Tabelas com `caption` e `scope`; o selo do relatório (fato,
  inferido, estimado) aparece escrito, também impresso; a contagem animada do PTT respeita movimento reduzido; selo SCM do
  localizador e erro do login passam de 4,5:1 de contraste (INST-E2, INST-E3, LOC-E8, INST-E10, IXP-E11, REL-E9, CDNS-E7, SEG-E1,
  EST-E7, OPERADORA-E3, OPERADORA-E4, OPERADORA-E5, GRUPO-E1, GRUPOS-E2, ASES-E8, USO-E13).
- **Cálculos de rede corrigidos (PT-04).** Números publicados que mudam:
  - interconexão do ASN (REST e MCP `asn_interconexao`): o carregador é o AS vizinho ao PTT (último do caminho gravado), e caminhos
    de um AS contam; antes se tomava o primeiro elemento de um caminho invertido e se atribuía entrega a AS sem sessão no PTT;
  - MOAS deixa de ser publicado como número (`moas: null` com `moas_indisponivel`) em `/routing-analysis`, `/brasil/indicadores`,
    MCP e telas, inclusive para snapshots antigos: a coleta da tabela global guarda uma origem por prefixo e não permitia detectar
    MOAS, então o 0 publicado era limite da coleta, não ausência de eventos (MOAS é raro, mas existe); a medição volta quando a coleta
    guardar todas as origens por prefixo e por coletor; a categoria da cobertura passa a "Várias origens, sem agregado";
  - profundidade de mais-específicos pelo pai imediato (era sempre 1); a lista de filtráveis mostra tudo por padrão;
  - originadores por PTT são a união IPv6 ∪ IPv4 (era o maior dos dois) em `ixps/index.json`, `ixp_lista`, `query(ixps)` e na série;
  - PTTs externos contam redes distintas (`redes`, `redes_br`, `portas`; `member_count` e `br_member_count` viram alias): decix-rj
    passa de 16 a 14 membros;
  - communities dos route servers contam ASNs distintos (`asns_total`; a soma por PTT fica em `asns_soma_ptts`): `65000:6939` passa
    de 1.382 a 769;
  - mapeamento PeeringDB dos PTTs: `ria` → 1847 e `rao` → 4862 (estavam trocados), sem `santa-maria`, e `cpv` → 603, `cac` → 2822,
    `cas` → 415 (estavam permutados); com a próxima coleta as instalações vão para os PTTs certos (38 de 40);
  - trânsito do AS pela inferência de relações (regra `sintese-as-2`, sem o próprio AS, irmãos e ASNs do mesmo CNPJ), com campo
    novo `n_provedores_provavel` (`n_provedores` segue contando confirmado ou acima); bloco PeeringDB do ASN e da CDN lê os campos
    que a API envia; presença de CDN nos PTTs em três critérios (membro, sessão, só por terceiros).
  Parâmetro `esquema` de `routing-analysis` e `brasil/indicadores` passa a 3 (ASN-E1, ASN-E2, ASN-E4, CMP-E5, BGP-E2, PFX-E3,
  BGP-E5, BGP-E4, BGP-E8, IXP-E3, IXPS-E1, IXE-E1, IXE-E2, COMM-E1, INST-E2, IXPS-E2, PANT-E1, IXPS-E3, CDN-E1).
- **Cálculos de mercado e território (PT-05).** Serviços da operadora só pelas outorgas: SMP só com outorga SMP; credenciamento
  de rede virtual tem rótulo próprio (acessos do credenciado são declarados pela prestadora de origem, RGST, Res. Anatel 777/2025);
  `has_smp` deixa de valer para credenciada sem outorga própria; relatório sem `b2cPct: 0` fixo nem outorga afirmada sem registro.
  `/operadoras`: aba SMP mostra o universo com o filtro desligado (eram 17 de 256), e `ativo` vale por serviço (aba SCM: 9.917
  declarantes, eram 9.919 por contar acesso móvel). `/omissao-sici`: `grupo_declara` exato (`true`, `false`, `desconhecido`) e filtro
  de UF para quem parou de declarar. UF ganha `operadoras_presentes` (quem tem acesso na UF, com acessos na UF; antes só as sediadas).
  Município: nome de quem não declarou no mês e `None` em vez de 0 na série; penetração sem arredondar a zero. Regulatório: um sistema
  NGEO por linha, sem as cópias por ano de agenda (`ngeo_sistemas`). Panorama móvel: barras de geração e modalidade com a base de
  todas as linhas, série nacional sem área "B2C" igual ao total, sem a razão de declarantes sobre licenciados. Home: destaque de
  divergências com a regra do panorama. Explorar: `float` e listas com tipo, receitas 24 e de macro-região corrigidas. Localizador:
  conta ASNs no raio e `/resolve/place` aceita UF (homônimo sem UF devolve `ambiguo`). MCP: `historico_mudancas(resumo=true)` aplica
  `uf`, `tipo` e `asn`; `uf_detalhe` ganha `operadoras_presentes`; `list_outorgas` muda a semântica de `ativo`. `esquema` de
  `/ufs/{uf}` e `/satelites/resumo` passa a 2 (OPERADORA-E8, OPERADORA-E9, REL-E1 a REL-E5, OPERADORAS-E2, OPERADORAS-E3,
  OPERADORAS-E8, OPERADORAS-E12, RANKINGS-E2, RANKINGS-E4, PANORAMA-E1, PANORAMA-E2, PANORAMA-E5, REGULATORIO-E1, MUN-E1, MUN-E2,
  MUN-E8, UF-E2, UF-E7, HOME-E3, EXP-E1, EXP-E2, EXP-E5, EXP-E7, LOC-E3, LOC-E4).
- **Pipeline, coleta e estado do dado (PT-06).**
  - "ASN brasileiro" é o ASN delegado pela LACNIC/Registro.br com país BR (`is_br`), regra única em todo o site, inclusive na
    análise de rotas e em `/brasil/indicadores`, que usavam a lista de ASNs do Registro.br: 21 ASNs saem do conjunto brasileiro
    (9.150 → 9.129 em 2026-11-22). "Rota brasileira" é a de prefixo contido em bloco alocado pelo Registro.br; a origem do anúncio
    não define. A categoria "apenas origem BR" deixa de compor o total (as categorias somam o total), e rotas de ASN brasileiro em
    espaço de outro RIR ficam numa contagem de apoio, fora do total (D4).
  - PTT com tabela de rotas vazia numa família aparece como coleta parcial ("tabela vazia"), nunca "ok" com 0%: é o caso do IPv6
    de ap, fec e rao desde 2026-10-31, quando o looking glass passou a responder sem rotas com os route servers ativos (a causa do
    lado da coleta é hipótese). Vale também para snapshots já publicados (a marcação é feita na leitura).
  - Eventos de ROA, ASPA e RPKI só são gerados quando o campo de origem estava coberto nos dois snapshots comparados; campo ausente
    não vira zero. A regra é versionada (`eventos_regra = 2`); a camada de eventos publicada será regenerada com nota de revisão
    datada (D7), corrigindo o pico de 2026-07-05.
  - 33 PIX ganham coordenada com fonte registrada (facility do PeeringDB consultada em 2026-11-24, ou a página do PTT no IX.br);
    16 seguem sem, listados com o motivo. CEP de Lajeado corrigido. cxj, igu e laj voltam ao mapa e às distâncias.
  - `/ufs`: contagem de PTTs e distância usam a mesma lista; em snapshot sem SICI, acessos e municípios saem nulos, não zero.
  - Cetic: caixa de frase preserva "Internet", "IX.br" e "IPv6"; margem registrada como zero não vira "±0,0", e precisão baixa
    é avisada. Feed Atom: título conta eventos (não ASes), `updated` na data de confirmação e links por entidade. A API de
    snapshot repassa `manifest.comparado_com`.
  `esquema` de `/ufs`, `/ixps`, `/routing-analysis` e `/brasil/indicadores` sobe (BGP-E3, IXP-E1, IXP-E2, IXPS-E4, TRANSV-E8,
  MAPA-E1, EST-E1, EST-E2, USO-E1, USO-E2, TRANSV-E18, HOME-E1).
- **Nota de revisão: eventos de ROA, ASPA e RPKI (D7), 2026-11-25.** A camada de eventos de todos os snapshots (2026-06-28 a
  2026-11-22) foi regenerada com a regra 2 (`eventos_regra = 2`), que só gera evento de ROA, ASPA ou RPKI quando o campo de origem
  estava coberto nos dois snapshots comparados (campo presente ou documento que passou pela etapa de saúde). Causa: campo ausente era
  contado como zero; o `roa_list` de ASNs estrangeiros foi publicado só em 2026-06-28 e deixou de ser em 2026-07-05, e a perda do
  campo virou perda de ROA. Contagens antes → depois, em 2026-07-05: `roa_perdido` 50.127 → 63 (os 63 de ASN brasileiro),
  `aspa_perdido` 1.827 → 2, `rpki_invalido_resolvido` 1.815 → 14. No total das 20 datas: `roa_perdido` 50.919 → 834, `aspa_perdido`
  1.864 → 38, `rpki_invalido_resolvido` 2.069 → 267, `roa_ganho` 1.140 → 1.135; `aspa_ganho`, `rpki_invalido_novo` e todos os demais
  tipos não mudam. Nas datas recentes saem também eventos de ASNs que deixaram o snapshot (o `asn_sumido` deles continua). Relatório
  por data e tipo gerado por `python -m products.history.regenerar_eventos`; a troca da camada servida é feita na implantação.
  A nota aparece também em /mudancas (quando o filtro inclui eventos de ROA, ASPA ou RPKI) e em /snapshots (PT-06c).
- **Nota de revisão: grupos societários (D5), 2026-11-25.** Só sócio com participação societária, nas duas empresas, liga empresas num
  grupo; administrador, diretor e presidente sem participação deixam de ligar (tabela de qualificações conferida no arquivo oficial de
  Qualificações dos dados abertos de CNPJ da Receita, 2026-11). Medido com dado real (snapshot 2026-11-22, etapa `socios_grupos` rodada
  em diretório de teste): grupos 1.420 → 1.336; CNPJs básicos em grupo 3.667 → 3.385; 460 pares ligados só por cargo sem participação
  deixam de ligar; 151 grupos se desfazem ou encolhem. Exemplos: TIM (raiz 02421421) e a raiz 40166794 deixam de formar grupo (eram
  ligadas só por diretores); BRISANET (04601397) e 44250088 idem. O nome do grupo passa a seguir regra visível (marca curada, senão o
  CNPJ com mais acessos) e o `grupo_id` passa a ser `grp_` + menor raiz do grupo, com tabela de equivalência e redirecionamento dos links
  antigos; séries históricas por grupo de snapshots anteriores usam os ids antigos. "Mercado consolidado" passa a selo inferido.
  Operadora mostra "Grupo no SICI (declarado à Anatel)" e "Grupo societário (inferido do quadro societário da Receita)". Sociedade
  anônima (naturezas 204-6 e 205-4 da Receita) não tem grupo inferido pelo próprio quadro, que traz diretoria e conselho e não os
  acionistas: aparece como "grupo não inferível pelo quadro societário (S.A.)", com o grupo declarado ao SICI ao lado; a ligação que
  vem do quadro de uma Ltda da qual a S.A. é sócia continua (decisão de 2026-11-25). No dado real, 161 S.A. ficam assim marcadas, e os
  totais acima não mudam (o quadro delas só trazia gestão) (GRUPOS-E1, GRUPO-E4, GRUPO-E12, GRUPO-E14, MUN-E4, OPERADORA-E10).
- **Datas por fonte e estado da coleta (PT-16).** /snapshots mostra cada indicador com valor, selo, fonte e data de referência, e um
  cartão de coleta (PTTs coletados de configurados, versão do processamento, verificações). /fontes mostra a licença e o uso comercial
  em rótulos legíveis, o aviso de itens do cadastro ainda não conferidos, o frescor ("atrasada (limite N dias)") e estados distintos
  (desativada, sem versão para o snapshot, curadoria, coleta manual); snapshot sem `manifest.sources` diz isso, sem data inventada.
  Route servers: a cobertura do rodízio chega ao produto e à tela ("N de M vizinhos lidos nesta rodada, K mantidos, S sem leitura,
  leitura mais antiga com D dias"). Instalações: o selo de cadastro mostra as datas do PeeringDB como vêm (registro e último vínculo),
  sem inferir a razão delas (decisão de 2026-11-25). Id `rpki` do bloco de grupo corrigido para `rpki_collector` (SNAP 5.1, SNAP 5.3,
  TRANSV-E9, FONT-E1 a FONT-E5, IXP-E4, COMM-E4, INS-E1, INST-E3).
- **Política editorial (PT-17; D6, D12).** "Omissão" sai do site, da API, do MCP e da documentação: o termo é "sem declaração ao SICI
  em AAAA-MM". A collection `omissao_sici` passa a `sem_declaracao_sici`, a rota `/omissao-sici` a `/sem-declaracao-sici` e
  `?visao=omissao` a `?visao=sem-declaracao`; os nomes antigos seguem como alias, com aviso de depreciação. Rankings não escondem
  linhas: a variação em 12 meses mostra a base (com "base pequena" abaixo de 1.000 acessos), pode ser ordenada pela variação absoluta, e
  quem não tem percentual vai para o fim. /ases e as páginas de PTT e BGP usam paleta neutra, sem verde e vermelho de juízo; %IPv6 com
  menos de 1.000 usuários estimados leva o selo "amostra pequena". Agregados por UF e município (prontidão, ROV, MANRS, HHI) mostram o
  número de casos e o peso do maior, com aviso em vez de supressão. Listas nominais em ordem neutra (route servers por PTT e ASN; multas
  em ordem alfabética, com "Multa constituída não é condenação definitiva"). O alerta de PTT próximo deixa de trazer recomendação de
  negócio, e o diagnóstico de BGP deixa de presumir causa (IXP-E10, ASES-E9, ASES-E10, BGP-E9, RANKINGS-E6, ASN-E6, IPV4-E15, SEG-E5,
  SEG-E11, OPERADORA-E12, OPERADORAS-E18).
- **Imutabilidade (PT-18, D8).** Snapshots e Sobre deixam de prometer imutabilidade absoluta: "Snapshots publicados não mudam,
  salvo correção registrada no CHANGELOG do projeto; quando a correção altera um número publicado, as páginas afetadas trazem uma nota
  datada." O Sobre passa a dizer que os dados são publicados semanalmente e que cada fonte é coletada no seu próprio calendário. Sem
  registro estruturado de correções: elas ficam neste CHANGELOG (TRANSV-E16).
- **Selo, fonte e data visíveis (PT-14).** Os KPIs do panorama (66) e da Home mostram, em texto e não só em dica, a natureza do
  número (fato, estimado ou inferido), a fonte e a data de referência ("Estimado · APNIC Labs · ref. 2026-11-15"), legíveis por leitor
  de tela. O /sobre explica os três selos, com o texto da mesma fonte usada nos KPIs e no relatório (TRANSV-E3, INST 5.4).
- **Motor de consulta (PT-19).** Na consulta genérica (`/query/<coleção>` e a tool `query` do MCP), a agregação passa a respeitar
  `sort` (por campo de `group_by` ou pelo nome do agregado), `limit` e `page`, e a resposta traz `total_grupos`. Mudanças de
  comportamento: `count` com `field` conta os valores não nulos do campo (antes contava linhas; sem `field` continua contando linhas), e
  `sort` por campo que não é grupo nem agregado responde 400 com as opções válidas (antes era ignorado). As coleções `municipios` e
  `acessos_municipio` ganham `mes_referencia` (mês do SICI). O explorador ganha o campo "A partir de" em eventos e séries (TRANSV-E10,
  TRANSV-E11, EXP-E4).
- **Universos de contagem e glossário (PT-15).** Cada total traz o rótulo do seu universo (cadastro do PTT, sessão com route server,
  origem), com a nota "Por que há vários totais" e a seção `/sobre#contagens`. Na consulta genérica, `ixps_membro` (cadastro) e
  `ixps_sessao_rs` (sessão com route server) substituem `ixps_direct`, que continua como alias com o valor do cadastro e devolve
  `aviso_obsoleta`. Usuários alcançáveis por PTT passam a ser apresentados como não aditivos; médias do panorama e da Home trazem
  mediana e faixas; selo, fonte e data chegam às páginas de entidade (TRANSV-E3 a E6, ASES-E2, IXPS-E5, IXP-E6, UF-E3, UF-E4, USO-E5;
  MUNS-E3 e HOME-E4 parciais, só texto).
- **Metadados por collection (PT-20).** `/schema` e `describe_schema` informam, por collection, as fontes (com licença e uso
  comercial), o selo (fato, inferido, estimado) e o uso comercial efetivo (pior caso), lidos do catálogo; o índice ganha
  `fonte_e_selo` e resumos que preservam o aviso do mês de referência do SICI. Saem contagens fixas de PTTs em textos do MCP e do
  schema; `ferramenta_detalhe` de `faixas_espectro` e `satelites_direitos` deixa de apontar para `historico_snapshots` (TRANSV-E12,
  TRANSV-E17).
  Onde a collection mistura naturezas, o selo vale como padrão e os campos de outra natureza trazem `selos_campo` (ex.: em `asns`,
  `apnic_users`, `apnic_v6_users` e `pct_v6` são estimados).
- **Limites publicados (PT-21).** Novo `GET /api/v1/limites` (aberto) publica os tetos em vigor, lidos do código e da configuração:
  orçamento diário e custo por chamada sem conta, janelas da API e do MCP, cota da chave de MCP, tetos de contatos por conta. O quadro
  "Escolha o seu acesso" de `/dados` é gerado dessa rota e, sem a chave de MCP ligada, a página não a promete. O exemplo de consulta
  passa a usar `acessos_municipio` por UF com `mes_referencia`, em vez de `operadoras` por `uf_sede`; o `llms.txt` descreve os limites
  reais (TRANSV-E13, DADOS-E1, DADOS-E2).
- **Acessibilidade.** As fatias dos gráficos de rosca do panorama têm nome acessível (PT-29).
- **Participantes por PTT (PT-24).** Nova tabela única de participantes em cada PTT (`GET /ixps/{code}/participantes`, classe
  `metered`, prévia de 100 linhas): membro do cadastro, sessão com route server por família, originador, sessões no route server,
  rotas filtradas sobre recebidas, idade da coleta e CDNs da lista curada; família sem coleta aparece como "sem coleta". A lista de
  PTTs ganha o grupo "Interligação" (sessões up/down por família e CDNs) e a coluna "dos quais brasileiros". Instalações mostram a
  situação de cada rede do prédio no PTT local (`/facilities/{id}?include=redes_perfil`) e a cobertura de PTT nomeada; a matriz de
  CDNs separa membro com sessão, membro sem sessão e presença só via outro AS; `/ases` separa "membro" de "sessão RS"
  (`ixps_membro_count`). Esquemas do front: `/ixps` 4, `/cdns/presence` 2, `/facilities` 3 (IXP 5.5, IXPS 5.1 e 5.4, CDNS 5.1,
  INSTALACAO 5.1, INSTALACOES 5.1, ASES 5.1).
- **Conformidade com regra de referência (PT-26, D11, D12).** Faixas de HHI aparecem como "método do projeto" (abaixo de 1.500,
  1.500 a 2.499, 2.500 ou mais), sem cor de juízo, citando o Guia H do CADE (2016); HHI por município e UF é cálculo do projeto. A
  coleta de acessos cita o sistema Coleta de Dados da Anatel (Res. 774/2025); o rótulo "SICI" permanece. Município ganha faixa de
  fatos de declaração e a UF um bloco de contagens "sem declaração"; as listas mostram o grupo e a causa "credenciada de rede virtual"
  só onde há contrato (RGST, Res. 777/2025). A página do AS mostra situação cadastral do CNPJ quando não ativa, ASN em recuperação e o
  texto do selo "sem outorga"; multas têm síntese com situação, ano parcial marcado e a regra de atualização (Selic, 0,33% ao dia até
  20%). Mapa e Localizador mostram a declaração das outorgas SCM com o mês. A camada `maps/scms.geojson` traz o mês de referência
  também para outorgas sem declaração (snapshots novos). `esquema`: perfis de município 5, UF 3, ASN 3; instalações 4.
- **Séries e comparabilidade (PT-28).** Regra única (`core/comparabilidade.py`): a variação não é calculada quando muda a base, o
  método ou a cobertura da coleta (25% ou mais, limiar do projeto), nem atravessa a data atípica de 2026-07-05 (D7); a tela mostra o
  corte, o motivo e o "Como ler". Novas séries com tabela, selo e fonte: estado RPKI das rotas brasileiras e prontidão, ROV e
  DNSSEC. Panorama técnico: variação em p.p. dos usuários com IPv6 desde o snapshot anterior. `/snapshots/diff` ganha `razoes` e
  `comparabilidade` (`variacao` pode ser nula); novas `GET /history/brasil/series` e `GET /cdns/mudancas` ("Mudanças entre
  snapshots" em /cdns).
- **Acessibilidade.** Alvo de 24 px nos links de PTT de /instalacoes e links sublinhados no quadro de /dados (PT-29).
- **Onde atua (PT-23).** Operadora: resumo por UF e tabela de todos os municípios com parcela no município, número de declarantes
  e HHI local, sempre com o mês de referência do SICI; `municipios_detalhe` ganha `share`, `municipio_acessos`,
  `municipio_operadores`, `municipio_hhi` e `avisos_hhi`, o que também corrige o mapa de parcela, que recebia `share` nulo. Grupo:
  `GET /grupos/{id}/municipios` e bloco "Onde o conjunto atua", com HHI local por grupo (inferido) e por CNPJ; prévia de 100 linhas.
  Panorama de mercado: municípios por faixa de HHI local (por CNPJ e por grupo) no país e por UF, e o HHI nacional por CNPJ.
  `esquema` de grupos 6 e de `/mercado/grupos` 2.
- **Síntese e portas (PT-22, PT-27).** Home, Panorama técnico e de mercado, UF, Municípios, PTT, IXPs, CDNs, Uso da Internet e
  Localizador ganham um bloco "Em resumo" com 2 a 4 frases geradas dos números da própria página, cada uma com selo, fonte e data
  (no Localizador, anunciado a leitores de tela). A Home passa a ter cinco portas por lente (técnico, regulação, jornalismo, política
  pública, empresa). Nova `GET /territorio/resumo` (agregados por distância ao PTT mais próximo), usada em `/municipios`.
- **Panorama técnico.** A variação do IPv6 pede `/snapshots/diff` com `opcional`: sem histórico, 204 em vez de erro no console.
- **Território (PT-25).** Localizador: bloco "Interconexão no IX.br das redes do raio" com o PTT onde as redes do raio mais participam
  e o mais próximo em linha reta, ambos com distância e "N de M redes" (inferido); o CSV ganha as colunas do PTT de referência. Nova
  `GET /territorio/infra-proximos` (cabos, enlaces da UIT, linhas de transmissão e instalações do PeeringDB num raio), usada no
  Localizador e na ficha do município, que ganha também a tabela de PTT efetivo (onde operadoras com 5% ou mais do fixo local têm
  sessão direta). Municípios: a distância ao PTT mostra o PIX mais próximo e a coluna "Redes com sede" (inferido); `/territorio/ranking`
  ganha `ptt_proximo_nome`, `pix_proximo` e `redes_sede` (`esquema` 2). A tool `infra_proximos` do MCP devolve também `por_status`.
  Parcial: municipio 5.2, estados 5.4 e o filtro de redes sem sessão na lente "Sem PTT a 100 km" ficam para depois.
- **Instalações do AS (P17).** A coluna passa a "PTTs no prédio" e a nota diz que não é o ponto em que a rede se conecta ao PTT (o
  IX.br não divulga em que PIX cada participante se conecta; o cruzamento é rede→prédio e prédio→PTT, ambos do PeeringDB).
- **Replay de paridade.** `scripts/replay.py` recompõe o fragmento `relacoes` dos documentos de ASN (cópia do build ou, se limpo, a
  partir do publicado); replay de 2026-11-22: 0 diferenças novas.
- **Decisões de fechamento do mantenedor (2026-11-25).** A série nacional (`/history/brasil/series`) abre sem login, com a série
  inteira, por conter só totais do Brasil; séries por ASN, PTT, UF e operadora seguem a regra de histórico. O corpo do 429 só sugere a
  chave de MCP quando ela está ligada. `/uso-aceitavel` lê de `/api/v1/limites` o orçamento e o custo por chamada e traz o e-mail de
  contato. Os overlays de produção e sem nginx repassam `MCP_KEY_ATIVA` e `MCP_COTA_DIARIA` à API.
- **Segurança: X-Forwarded-For.** O nginx do frontend só aceita o X-Forwarded-For dos IPs da borda declarados em `NGINX_REAL_IP_FROM`
  (lista de IPv6 e IPv4 separados por espaço ou vírgula; vazio = ninguém); as faixas privadas do Docker deixam de ser confiadas.
  **Quem implanta atrás de borda precisa declarar o IP dela**, senão todos os clientes aparecem com o IP da borda e dividem o
  orçamento; valor mal formado impede a subida do frontend. A imagem do frontend precisa ser reconstruída (BuildKit).
- **Textos.** O total de PTTs na tabela-resumo de `/ixps` e do painel vem do snapshot (ok + parcial + ausente); o número fixo sai do
  Sobre, das descrições de `ixp_lista`, dos recursos do MCP e da descrição da fonte `peeringdb_ixps`. Continuação do PT-15:
  `ixp_proximos` e a rota `nearby` descrevem `direct` como membro do cadastro, e as descrições de presença, `ixp-peers` e peers por PTT
  passam a dizer "sessão com o route server" (só texto; nenhum campo ou valor mudou).
- **Pós-implantação.** `scripts/post_deploy_check.py` confere `/ases`, rota real do SPA, em vez de `/asns`.
- **Rótulos de relação com o PTT.** No frontend, "peering direto", "peer direto" e "par direto" em legendas, mapa, tabelas, histórico e
  textos passam a dizer "sessão com o route server" (dado `asn_direct` do looking glass), distinto de "membro do cadastro"; rótulos em
  `RELACAO_PTT` (`lib/universos.ts`) e termo antigo vetado nos testes. As descrições da API e do MCP (`asn_interconexao`, `asn_rede`,
  histórico, catálogo da consulta, glossário "direto vs. originador") também passam a dizer "sessão com o route server"; só texto.
- **Operação.** `arandu run --force` repassa `--force` às etapas que declaram `aceita_force` no catálogo (55 etapas), em vez de só
  afetar `--retomar`: antes a `saude_asn` relatava "ok" com os alertas antigos. Sem `--only`, isso refaz coletas caras (`receita_cnpj`,
  `cnpj_geo`, `*_geo`, `irr_route_objects`); use `--only`. `anatel_sici` e `anatel_sici_movel` ainda não aceitam (`--force-full` tem
  outro efeito). `restart-safe.sh` marca o ponto de rollback e constrói com o nome de imagem declarado no compose, em vez de
  `arandurape-*` fixo: a instância com outro nome ficava sem rollback.
- **Privacidade da sede (PT-08).** Logradouro, número, complemento, bairro, CEP e coordenada exata da sede deixam de sair para
  qualquer titular no MCP (`asn_detalhe`, `asn_lote`, `outorga_*`, `operadora_detalhe`, `query`, resources de ASN, operadora e UF) e
  nas rotas REST de ASN, outorgas e operadoras; ficam município e UF. No `query`, a posição só serve ao filtro `near` e não volta na
  resposta; selecionar ou filtrar por esses campos dá erro. `geo_localizar` e `/resolve/place` passam ao centroide IBGE do município
  (campo `posicao`). A receita de `asns` deixa de sugerir telefone, e-mail e endereço. A máscara de CPF passa a valer também na lista de
  blocos IPv4 por organização (ASN-E5, ASES-E15, IPV4-E14).
- **Vínculo ASN ↔ CNPJ (PT-09, D5).** Índice único `asn_vinculo` (`cnpj`, `raiz`, `marca`, `estrangeiro`, `nenhum`; só `cnpj` é
  fato, os demais inferidos) usado por operadora, grupo, grupos, /ases, Home e MCP. ASN em filial (mesma raiz) passa a contar para a
  operadora e o grupo, sem duplicar ASN nas somas; marca curada e AS estrangeiro são listados, não somados. O destaque "sem ASN
  próprio" da Home deixa de listar Oi, Hughes e Sky (a raiz da Zaaz no Ne entra na marca SKY pelo grupo "SKY/ZAAZ" declarado ao SICI,
  selo inferido, decisão de 2026-11-25); Starlink aparece como AS estrangeiro (GRUPO-E2, GRUPO-E7, HOME-E2).
- **Página de prefixo (PT-07).** Detentor no Registro.br e origem observada (tabela global ou route servers) vêm separados, cada um
  com fonte; o estado RPKI é o do anúncio observado (`nao_avaliado` sem anúncio), com os ROAs que cobrem o prefixo; o CIDR é
  normalizado e qualquer rota observada abre, mesmo fora das alocações do Registro.br; a ausência é explicada. `origin_asn` fica como
  alias deprecado de `registro_asn`; grafia inválida responde 422 (PFX-E1, PFX-E2, PFX-E4, PFX-E5).
- **MOAS medido (PT-04b).** A coleta da tabela global passa a guardar todas as origens observadas por prefixo e por coletor
  (`origins-multi-{afi}`), e o MOAS volta a ser publicado como fato observado, sem rotular causa: contagem por família, global e de
  prefixos brasileiros, lista com as origens e os coletores que viram cada uma; "nenhum MOAS observado" quando a contagem é zero.
  Snapshots anteriores continuam sem número, com o motivo. Cartão, aba e tabela de /bgp e o bloco do prefixo voltam. A primeira
  execução depois disto coleta a tabela global de novo (BGP-E2, PFX-E3).
- **Registro do aceite (PT-13, D10).** A conta passa a guardar a versão da política aceita e a data do aceite, gravadas no login
  (contas antigas ficam "não registrada" até o próximo login). A tabela de retenção é gerada das constantes do código, com teste;
  a página de privacidade passa a exibi-la (PT-13b). A política (versão 2026-11-25, aprovada pelo mantenedor) declara: o log do servidor
  web, com IP, URL e horário, mantido por tempo indeterminado; os registros de uso sem IP; o registro de páginas visitadas por quem tem
  conta, com IP, por 3 meses; as contagens por dia, conta, origem e classe de rota por até 12 meses, com o identificador da conta
  retirado só na exclusão; os tetos do MCP por minuto, hora e dia; e o armazenamento local do navegador. Nenhuma prática de registro
  mudou. Quem já tinha conta grava a versão vigente no próximo login.
- **Acesso, lista nominal e citação (PT-12; D2, D3, D9).** Lista nominal de prontidão pública com salvaguardas (pilar sem dado é "não
  medido", ordem neutra, aviso de método). "Citar" passa a trazer os valores, a data do snapshot e as fontes, e avisa que o link abre
  sem login enquanto a data estiver entre as recentes; quem abre data antiga sem login vê o aviso de snapshot histórico. `/snapshots`
  passa a exigir login (as páginas abertas usam `/brasil/snapshots`); o detalhe de PTT externo continua sem login (D9 revista pelo
  mantenedor em 2026-11-25); as chamadas das páginas de entrada
  ficam abertas (`/brasil/destaques`, `/cdns/presence`, `/rpki/summary`, `/prontidao/resumo`, `/changes/summary` recente). Orçamento
  anônimo esgotado responde 429 com `Retry-After` até a meia-noite UTC e corpo explicando o limite. Listas mostram ao anônimo uma
  prévia de 100 linhas. As 11 fontes de exposição aberta declaram a decisão e a atribuição no catálogo e em /fontes (SEG-E2, INST-E1,
  REL-E7, TRANSV-E19, IXE-E4, TRANSV-E20, DADOS-E1, EXP-E4, OPERADORAS-E1).
  Atribuições: "Fonte: PeeringDB" nas fontes do PeeringDB e "Fonte: Anatel" nas camadas geo de outorgas, com a geocodificação do
  OpenStreetMap (ODbL) onde ela entra. `/uso-aceitavel` publica os tetos de uso sem login (600 s por dia, 3 s por chamada, 429 com
  `Retry-After` até a meia-noite UTC, rede = IPv4 inteiro ou IPv6 /64).
- **Pessoa natural (PT-11, D1).** Empresário individual e MEI (natureza jurídica da Receita) aparecem pelo nome fantasia ou como
  "Empresário individual" com ASN e CNPJ mascarado, em tela, REST, MCP e CSV, inclusive no nome de ASN e na razão social do
  cadastro; o ponto do mapa vai ao centróide do município e o endereço sai. A regra vale na publicação, na leitura, no motor de
  consulta, na busca e na saída de todas as respostas, inclusive de snapshots já publicados. Buscas por proximidade de sedes exigem
  raio de pelo menos 2 km. Nas transferências IPv4, nome estrangeiro sem marcador de empresa é tratado como pessoa provável e omitido
  (MAPA-E3, INS-E3, GRUPO-E16, TRANSV-E14, OPERADORA-E16, BGP-E18, MUN-E19, IPV4-E14).
- **Correção de manifesto dos snapshots antigos (P10), 2026-11-25.** Nos snapshots cujos documentos de ASN foram compactados em
  `asns.zip` depois do fechamento (2026-06-28 a 2026-08-23), o `manifest.json` listava os `asns/<n>.json` soltos, que já não existiam,
  e não listava o `asns.zip`. O script `scripts/mascarar_pessoa_natural_publicados.py --corrigir-manifesto` reconcilia a lista com o
  disco: tira as entradas absorvidas pelo zip (só as que estão dentro dele), acrescenta o `asns.zip` com o checksum atual e confere
  todos os checksums ao fim; nenhum documento é alterado. A regra de pessoa natural deixa de regravar documento já tratado (antes ele
  era reserializado com outra formatação, mudando bytes e checksum sem mudar o dado).
- **Apresentação e linguagem (PT-30), forma aprovada pelo mantenedor em 2026-11-26.** Home, AS e operadora mostram os cartões
  primeiro e o resumo em texto depois (`ResumoEmTexto`), com fontes e datas recolhidas (`FontesEDatas`, `ApresentacaoRecolhida`). Os
  selos de natureza do dado ficam só com símbolo e cor (círculo, triângulo, losango), com nome acessível e dica de fonte e data que
  abre por mouse, foco de teclado e toque; a legenda fica no rodapé. As caixas de destaque seguem o tom do selo (`lib/paletaSelos.ts`),
  com contraste AA e sem cor de juízo (vermelho, verde de variação). Os textos visíveis deixam de usar travessão como pontuação e
  "(s)": o plural segue o número (`palavra()` em `lib/sintese.ts`); "—" sozinho como valor ausente continua. Um teste
  (`src/test/semTravessao.test.ts`) barra travessão novo em texto; a única exceção é `Privacidade.tsx`, cuja redação é do mantenedor.
  "Sessão no route server" substitui "sessão direta" nos cartões do AS (`RELACAO_PTT`), o denominador de ROA no resumo é o conjunto
  anunciado, o alerta de upstream único diz a classificação do provedor sem a pontuação do método, e a página Sobre deixa de citar
  contagem fixa de CNPJs de STFC e SeAC.
  A mesma forma vale em PTT, UF, panorama técnico e de mercado, `/ixps`, CDNs, municípios, uso da Internet e localizador: resumo
  em texto, fontes e datas recolhidas e, onde há cartões, cartões antes do resumo; em `/ixps` a faixa colorida virou cartões com
  número neutro e selo. `SinteseTopo` fica sem uso (mantido) e um teste reprova uso novo.
- **Aba Numeração no AS (curvas de Hilbert por AS).** A página de AS ganha a aba "Numeração", logo após "Resumo", com a lista de prefixos
  alocados pelo Registro.br (agora aberta, não recolhida) e as curvas de Hilbert IPv6 e IPv4 do AS, que tinham saído da página. Cada curva
  tem três camadas ligáveis (alocado pelo Registro.br, visto só na tabela global, visto num PTT à escolha), quadrantes filtráveis (/8 no
  IPv4, /20 no IPv6) e a lista de prefixos como alternativa em texto. Só mostra onde os prefixos estão, não uso nem tráfego.
  O bloco "Recursos IPv4" (blocos delegados e se aparecem anunciados) também passa para Numeração, depois das curvas.
  As curvas passam a usar os mesmos mapas do panorama técnico (seletor e legenda de camada, dica ao passar o mouse, ampliação do /8 ou
  do /20), com as camadas do AS (alocado pelo Registro.br, visto na tabela global, alocado e visível, visto em PTT do IX.br) e a lista
  de prefixos da camada escolhida embaixo; o desenho próprio em canvas sai. O panorama técnico não muda: os componentes só ganham
  props opcionais, com o padrão de antes.
- **Curvas de Hilbert: decisões do mantenedor, 2026-11-27.** A curva IPv6 do AS passa a mostrar os seis blocos de RIR, como o panorama
  técnico, com os prefixos do AS coloridos (antes só os blocos onde o AS tinha prefixo: no AS22548, só o Legado). A camada "alocado e
  visível" é ciano (`COR_ALOCADO_VISIVEL`) no panorama, IPv4 e IPv6, e na curva do AS; o vermelho que a representava (e o que marca,
  nas outras camadas, o espaço alocado) sai. Três problemas herdados, no panorama e no AS: o zoom concorda o plural ("1 bloco /16",
  "2 blocos /32"); célula com dado tem opacidade mínima de 0,5 (antes 0,18 para 1 /24, quase invisível), crescente até 0,88, sem
  mudar a ordem; e o modal de zoom vira diálogo acessível (`ui/ModalAcessivel`: `role="dialog"`, foco preso, Esc fecha, foco volta).
  Os textos de selo da API não mudam.
- **Decisões de forma do mantenedor (PT-30), 2026-11-26.** Legenda dos selos com nova redação ("Fato: declarado pela fonte ou medido
  diretamente", "Inferido: deduzido de outros dados por uma regra pública; pode não corresponder à realidade", "Estimado: valor
  aproximado, obtido por amostragem ou modelo"). Faixas de distância ao PTT no painel da UF numa escala de um só tom, sem vermelho. Em
  `/privacidade`, seção 4, parênteses no lugar dos travessões, só pontuação; com isso o teste de travessão não tem mais exceção. O
  componente `SinteseTopo`, sem uso desde a replicação, sai. O AGENTS.md ganha o item "Apresentação" com as regras do PT-30.
- **Seções 5 restantes do PT-22 (decisão do mantenedor, 2026-11-27).** Além do resumo em texto, que não muda de lugar, cada página ganha o
  que a análise propunha e ainda faltava. Home: "O que mudou" passa a contar por tipo de evento (ASes novos e que sumiram, entradas e saídas
  de PTT, outorgas, RPKI inválido, ROA), com o período dito, os ainda em confirmação à parte e cada contagem ligada a `/mudancas` com o tipo
  já escolhido (`/brasil/destaques` ganha `o_que_mudou.por_tipo`, `ate` e `datas_atipicas`; parâmetro `esquema` 2 no front). Panorama técnico:
  tabela "Por região (sede da organização do AS)" com ASNs, usuários estimados e a parte deles com IPv6, em ASNs com ROA e em ASNs com sessão
  em route server, com a nota de que a região é a da sede (`/brasil/indicadores` ganha `por_regiao`, que fecha o total nacional; `esquema` 6).
  Panorama de mercado: cartões de banda larga fixa e móvel, cada serviço com o seu mês e nunca somados (acessos e variação em 12 meses, três
  maiores por CNPJ e por empresa ou grupo inferido, HHI nacional e municípios com HHI local de 2.500 ou mais, linhas móveis sem M2M). UF: "Brasil: X e posição
  N de 27 UFs" em cada cartão do painel, mais os cartões "Acessos por 100 domicílios" e "ASNs com sede na UF". PTT: "Este PTT entre os PTTs do IX.br"
  (medida, mediana e posição, IPv6 antes de IPv4), a UF como link com os outros PTTs da UF e o parágrafo "O que é um PTT". IXPs: o cartão de
  PTTs conta só o IX.br, o PeeringDB aparece à parte e dividido em "No Brasil" e "No exterior", a tabela agregada ganha título e há "Como citar esta
  página". CDNs: tabela "Por PTT" agrupada por região e UF, com as UFs sem provedor do catálogo. Uso da Internet: cinco cartões com valor, margem,
  universo, pesquisa e edição, cada um levando à tabela, e a pesquisa passa a ser a aba `?aba=` da URL. Localizador: ponto por latitude e longitude
  digitadas, diálogo das entidades com nome, foco e Escape, e tabela do raio em texto, paginada. `/mudancas` aceita `?tipo=`. Sem rota nova.

## v2.1.3

O software ganha logotipo, em `marca/`: globo ortográfico com o sul para cima, centrado no Brasil (Natural Earth 1:110m), com uma rota
simbólica, e o nome em contorno (Lato Semibold). `arandurape-logo.svg` (com o nome) aparece no topo do README;
`arandurape-simbolo.svg` é só o globo; `arandurape-previa-social.png` (1280×640, de `gerar_previa_social.py`) é a imagem para
Settings → Social preview do GitHub, que se envia à mão. O site não muda: segue com o "A" do software ou com a marca da instância
(`instancia/marca/`). Revê a decisão da v2.0.37 de o software não ter logotipo.

## v2.1.2

`/localizador`: o subtítulo acompanha o título novo ("Escolha um ponto no Brasil e veja as redes, os provedores e os acessos de
banda larga ao redor"; era "Encontre Sistemas Autônomos próximos a uma localização no Brasil").

## v2.1.1

Mapas e localizador.
- Cabos submarinos que chegam ao Brasil em verde-mar (`#20B2AA`, era azul); os pontos de chegada passam ao cinza dos demais cabos
  (`submarineCableOther`), como contexto.
- `/localizador`: o título passa a "Localizador de Redes" (era "Localizador de ASes").

## v2.1.0

Desempenho da API: os caminhos quentes que o perfil por amostragem (py-spy, com GIL) apontou no teste de carga da instância de
teste de 2026-11-23 deixam de ser refeitos a cada pedido.
- **Histórico dos perfis** (ASN, PTT, operadora, UF): a lista de todos os eventos, ordenada, e um índice por entidade são montados uma
  vez, sob trava, e refeitos só quando muda a lista de datas ou um arquivo de eventos. Antes, cada perfil juntava e ordenava todos os
  eventos de todas as datas: metade do tempo em que a API segurava o GIL. A saída é a mesma (comparada com o algoritmo antigo).
- **Índice de operadoras** e **outorgas sem contato**: montados uma vez por data e documento carregado (eram refeitos a cada perfil
  de UF, `/meta` e consulta; ~20% do tempo com GIL).
- **Diag leve sem `sys._debugmallocstats`**: ele percorre todas as arenas segurando o GIL e, com carga ao lado, parou a API por 21 s;
  o diag leve é o que o amostrador de memória chama a cada 30 s durante o pipeline. O bloco `pymalloc` fica só no `?deep=1`.
- Resultado na instância de teste (snapshot 2026-11-22, até 200 simultâneos, só navegação web): pior requisição de 31,7 s para 1,9 s,
  pior página de 40,5 s para 1,9 s, p99 no degrau de 200 de 4,5 s para 1,5 s, nenhuma parada do `/health` acima de 3 s (eram 7).

## v2.0.42

Aba de estabilidade de `/bgp`: os ASes com mais updates BGP nas 6 semanas do gráfico de atividade, uma grade AS × semana para IPv6 e
outra para IPv4.
- **Métrica:** volume absoluto (anúncios + retiradas + mudanças de atributo) somado nas semanas, por família. É a carga na tabela, não
  a métrica por prefixo da tabela de estabilidade, e o texto da grade diz isso. Top 10 por família, parcela dos 10 no total de cada
  semana e do período, e a janela real de cada semana (sobreposição ou lacuna em relação à anterior, arquivos do coletor faltando).
- `GET /api/v1/bgp-stability/carga?weeks=&top=` (padrão 6 e 10; até 12 e 20), classe `metered` e aberta a anônimos (decisão do
  mantenedor, 2026-11-23), como o `/history?resumo=1`. Sai de alguns inteiros por AS e semana lidos na mesma passagem que monta as séries
  horárias semanais (medido: ~2,2 MiB por semana para 8.000 ASes), sem reabrir o documento de cada semana.
- MCP: `rota_estabilidade(modo="carga", weeks, limit)`.

## v2.0.41

Coletas em paralelo, uma por destino, no orçamento de memória do worker (desligado por padrão).
- **Cortesia por destino** (decisão do mantenedor, 2026-11-22): uma requisição por vez por host; hosts diferentes podem ser consultados
  ao mesmo tempo. O executor segura um lock por host (`data/ops/destinos/`) enquanto a etapa roda, em série ou em paralelo e também
  entre o pipeline e a trilha contínua. O host vem do `origem.url` das fontes; o que mais a etapa consultar vai em `destinos`
  (`fulltable_routeviews`: RouteViews e RIPE RIS).
- `arandu run --paralelo N` / `arandu continuo --paralelo N` (ou `ARANDU_PARALELO`): só rodam lado a lado as coletas puras (fontes
  `bruta`) com destino e `memoria_mb` que caiba no orçamento (`ARANDU_MEM_ORCAMENTO_MB` ou 80% do teto do contêiner); o resto roda
  sozinho, na ordem do plano, e toda etapa espera as dependências. Em simulação da coleta de 2026-11-22 (durações medidas, sem Alice
  e RDAP), 4 em paralelo com o worker de 3g levam 5,9 h contra 7,5 h em série; o ganho cresce à medida que as coletas curtas
  ganham `memoria_mb` (`arandu memoria`).

## v2.0.40

`GET /api/v1/query/{collection}`: o `corpo` aceita até 5.120 caracteres (era 8.192), e o site passa a usar o GET até 5.000
caracteres codificados (era 6.000); acima disso, o POST, como antes. Com caracteres de 4 bytes, 8.192 caracteres viravam uma URL de
~96 KiB: o fuzz do T4 falhava às vezes porque o cliente HTTP recusava montar a URL (não era 5xx da API).

## v2.0.39

Trilha contínua: as coletas em rodízio diário com orçamento saem do pipeline.
- `continua: true` no catálogo (hoje `ixbr_alice`, `ixbr_alice_rotas` e `rdap_contatos`): a etapa roda em `arandu continuo`, à parte, com
  lock (`data/ops/arandu-continuo.lock`) e relatório (`data/ops/runs/continuo/`) próprios. No pipeline ela não coleta: restaura do
  armazém a última versão registrada (o relatório diz de quando) e quem depende dela roda como antes. Em 2026-11-22 o Alice levou 7 h
  (o orçamento dele) e o RDAP até 3 h dentro do pipeline, que passou de 16 h.
- `scripts/arandu-continuo.sh` roda a trilha no serviço novo `worker_continuo` (herda o worker, teto `WORKER_CONTINUO_MEM_LIMIT`, padrão
  1g) e alerta em caso de falha. O `instalar.sh` agenda às 18:00 UTC, para terminar antes do pipeline das 04:00.
- `gc` e compactação recusam rodar com qualquer das duas trilhas em andamento; `doctor` mostra os dois locks.
- **Implantação em instância existente:** traga o `worker_continuo` do `docker-compose.exemplo.yml` para o `docker-compose.yml` local e
  acrescente ao crontab a linha da trilha contínua (a do `instalar.sh`); sem isso as três coletas param, porque o pipeline já não as roda.

## v2.0.38

Memória medida por etapa do pipeline, base para rodar coletas em paralelo.
- O executor espera o subprocesso de cada etapa com `wait4` e grava no relatório o `pico_mem_mb` (maior RSS entre as tentativas).
- `memoria_mb` no catálogo (etapa ou `etapa:` da fonte): o pico com folga. Declarado para as coletas longas a partir do amostrador
  de memória das execuções de 2026-11-21 e 22 (contêiner do worker, a cada 30 s), com 25% de folga; a medição por `wait4` o refina.
- `arandu memoria`: pico e duração máximos por etapa nos relatórios gravados, contra o declarado.

## v2.0.37

Sai a pasta `logos/`: sobra de antes da decisão de que o software não tem logotipo (o símbolo e os ícones são da instância,
em `instancia/marca/`, fora do git). Nada a usava.

## v2.0.36

Espelho do `data/`: os bancos de `auth/` (contas, chaves de MCP, sessões) chegam ao destino sem permissão para outros
usuários do host (saíam 0664 do diretório de preparo).

## v2.0.35

Espelho do `data/`: o sal do log de uso (`ops/usage/.salt-*`) fica de fora. Só o contêiner da API o lê, então o rsync
falhava nele e o espelho parava antes de `auth/` e dos manifestos; e cada instância usa o seu.

## v2.0.34

Espelho do `data/` em outra instância (um ambiente de teste com os dados da produção, sem coletor).
- `scripts/espelhar-dados.sh`: rsync sobre SSH para `ESPELHO_DESTINO`, só quando há snapshot publicado novo (`--forcar` para a
  primeira carga). Vai tudo menos `raw/`; dele, só os `ixbr_members.json`, que a API ainda lê em tempo de execução, como lê
  `normalized/`. Os SQLite de `auth/` vão por backup consistente e os `-wal`/`-shm` antigos do destino saem antes; os manifestos vão
  por último, então o destino nunca vê um snapshot pela metade. O destino é sobrescrito a cada cópia.

## v2.0.33

Consulta genérica também por GET, cacheável: as perguntas prontas da página inicial deixam de recalcular a cada visita.
- `GET /api/v1/query/{collection}?corpo=<JSON>&date=`: o mesmo motor, os mesmos limites (custo 3 no orçamento, `LIMIT_QUERY`) e a
  mesma prévia anônima do `POST`. Com `date` de snapshot publicado sai `immutable`, e o nginx e o cache de respostas da API a guardam.
  Continua `metered` e fora do cache da Cloudflare, como o POST: a borda não passa pelo gate. O POST continua para corpos grandes.
- O site passa a consultar por GET (`queryColecao`, `frontend/src/services/api.ts`), com recurso ao POST acima de 6.000 caracteres na
  URL. Na página inicial eram quatro POST por visitante novo, de cerca de 0,45 s de CPU cada, e no teste de carga de 2026-11-21 eles
  concentraram os travamentos de 12 a 32 s na chegada de visitantes novos (656 pedidos, 2,7 s em média no servidor).
- **Política de acesso:** a URL guardada não pode depender de quem pede. O `classify` lê o `corpo` do GET: `limit` acima da prévia,
  `page` > 1, `offset` e histórico fora dos snapshots atuais (`COLECOES_HISTORICO`, agora definido em `access_policy`) tornam a URL inteira
  `login` (401 ao anônimo e `private, no-store` a quem tem acesso), como nas demais rotas.

## v2.0.32

Correção da 2.0.31: a razão social lida de `normalized/` volta a sair com o CPF mascarado.
- A API lê `normalized/<data>/summary/geo_orgs.json.gz`, que não passa pela máscara da publicação, e a 2.0.31 tinha tirado a máscara
  dessa leitura também: o nome alternativo do AS (`alt_names`, da razão social da Receita) saía com o CPF de empresário individual ou MEI
  em 9 perfis de AS na produção (varredura de 2026-11-21). A máscara volta nessa leitura (um arquivo por data, guardado em memória);
  as demais leituras de `normalized/` só usam coordenadas, prefixos ou contatos (estes, só com login).

## v2.0.32

Tabelas ordenáveis por coluna em todo o site e rótulos da home conforme o que é contado.
- **Home:** "ASes brasileiros na tabela de roteamento" contava os ASes alocados ao Brasil (delegated do LACNIC, via Registro.br),
  apareçam ou não na tabela global: passa a "ASes brasileiros alocados". "ASes BR que anunciam IPv6" contava também IPv6 só alocado:
  passa a "com IPv6 alocado ou anunciado". O cartão "sem RPKI" filtra prefixo IPv6 na tabela global (o número muda). O destaque de
  municípios com operadora dominante abre `/municipios?ordem=hhi` (o localizador não mostra esse dado) e diz o critério da consulta.
- **Tabelas:** `lib/ordenacao.ts` e `ThOrdenavel` dão às tabelas montadas à mão o comportamento do `TabelaDados` (botão, `aria-sort`,
  seta). A lista inteira é ordenada antes do corte da versão reduzida. Onde a API já ordena, o cabeçalho usa o parâmetro dela.
- `GET /acessos/divergencias/scm` aceita `ordem` e `asc`, aplicados à lista inteira antes do `limit` (tabela "Maiores divergências
  entre APNIC e Anatel").
- Ficam sem ordenação, de propósito: fichas chave/valor, matrizes transpostas, séries curtas, as tabelas marcadas "ordem alfabética, sem
  ranking" (qualidade, multas, Consumidor.gov.br) e as listas que a API ou o pipeline entregam cortadas sem parâmetro de ordem.

## v2.0.31

CPF embutido na razão social de empresário individual e MEI mascarado na publicação, não mais na leitura da API.
- `core.cpf.mascarar_snapshot` mascara os campos de nome de todos os artefatos do snapshot (JSON, GeoJSON, `.json.gz` e as entradas do
  `asns.zip` do formato compactado) no fechamento do snapshot (`publish/coleta_checks.refresh_manifest`, antes dos checksums), regravando
  só o que muda e no mesmo formato. Idempotente.
- A API deixa de percorrer cada documento lido atrás de CPF (`Store`, repositórios, mapas de outorgas, Hilbert, consultas). No perfil da
  produção de 2026-11-21 isso custava cerca de 280 s de CPU em 80 perfis: o `bgp_stability.json` (40 a 47 MB, com nomes de titular)
  passava inteiro pela máscara em cada uma das 6 semanas da série. O sócio pessoa física dos grupos societários continua retirado na
  leitura (`sem_socios_pessoa_fisica`), como antes.
- **Snapshots já publicados:** `scripts/mascarar_cpf_publicados.py DATA_DIR [--aplicar]` aplica a máscara uma vez (simula sem
  `--aplicar`), guarda os originais, atualiza os checksums dos caminhos alterados e registra em `correcoes` no manifesto. **Precisa rodar
  na implantação desta versão**, antes de reiniciar a API: sem ele, os snapshots antigos passam a servir o CPF sem máscara. Na cópia de
  2026-11-15 e 2026-11-08: 47 e 37 arquivos, cerca de 50 s por snapshot.

## v2.0.30

Guarda de memória (`api/memoria.py`) que não disputa a CPU com os pedidos nem derruba a API perto do teto.
- **Varre os caches só quando há motivo.** A cada 5 s ela só lê a memória do cgroup. Percorre as chaves quando uma consulta a data não
  residente termina, quando sai snapshot novo, sob pressão, ou a cada `API_MEMORIA_VARREDURA_S` (600). Antes varria tudo a cada 5 s: no
  perfil da produção foram 763 mil `data_da_chave` em 13 minutos, numa thread que segurava o GIL enquanto os pedidos esperavam.
- **Histerese:** depois de um expurgo por pressão, outro só após `API_MEMORIA_REPETIR_S` (60) ou se o uso subir mais
  `API_MEMORIA_REPETIR_PCT` (5) pontos. O Python nem sempre devolve ao sistema a memória solta, e a guarda repetia o expurgo sem ganho
  ("5827 → 5841 MiB"), jogando fora os caches a cada passada.
- **Crítico menos destrutivo:** a 90% esvazia o cache de respostas prontas (recalculável) e mantém só a data mais recente; o expurgo
  total, inclusive da data mais recente, passa a `API_MEMORIA_TOTAL_PCT` (95) e no máximo uma vez a cada `API_MEMORIA_TOTAL_INTERVALO_S`
  (300). No teste de carga de 2026-11-21 o expurgo total a 91% fez cada pedido recarregar as bases sob carga e a API parou de responder.
- As semanas protegidas da série de estabilidade BGP são calculadas uma vez por conjunto de datas residentes, não a cada passada.
- `LatestResponseCache.esvaziar()` troca o mapeamento inteiro (seguro entre threads); o MCP recebe a mesma guarda.

## v2.0.29

Lista de snapshots guardada em memória (`Store.list_snapshots`).
- Era chamada várias vezes por pedido (política de acesso, middleware, estabilidade BGP, guarda de memória) e cada chamada fazia dois `stat`
  por data publicada. Com 19 datas na produção e a API ocupada, cada `stat` esperava o GIL na volta: a lista custou em média 0,65 s por
  chamada no perfil medido em 2026-11-21, e o mesmo código levava 81 s para aquecer os perfis com 2 datas e 687 s com 19.
- Agora custa um `stat` de `published/`. Data nova, removida ou renomeada muda o diretório; um diretório ainda sem `manifest.json`
  (publicação em andamento) é reconferido a cada chamada até ganhá-lo (`tests/unit/test_store_snapshots.py`).

## v2.0.28

Tabelas que ordenavam só a parte que estava na tela.
- **Estabilidade BGP (`/bgp?aba=estabilidade`):** a tabela recolhida tinha os 10 primeiros por instabilidade combinada; ordenar por v4
  reordenava esses 10 e os mais instáveis em IPv4 não apareciam. `/bgp-stability/overview` passa a trazer, para cada coluna e sentido,
  os 10 primeiros da lista inteira de severidade média ou maior (`ordens`, `as_stability_ordens`), e a tabela mostra essas linhas.
- **AS_PATH (prepending e diversidade de upstreams, `/bgp`):** o pipeline guardava os 20 (50) primeiros por uma coluna só, e a tabela,
  que abre ordenada por excesso médio, ordenava esse corte: no snapshot de 2026-11-15 o AS com maior excesso médio (AS53051, 17,0) estava
  fora. O pipeline passa a guardar os N primeiros e os N últimos de cada coluna ordenável. O snapshot de 2026-11-15 foi **corrigido no
  lugar**, por decisão do mantenedor: só essas duas listas, recalculadas dos mesmos dados (conferido que a regra antiga reproduz o
  publicado), com os originais guardados e o registro em `correcoes` no manifesto. O front pede `/routing-analysis` com `esquema=2`,
  para não servir a versão antiga guardada como `immutable`.
- **Explorar:** com só uma página do resultado (mais de uma página, ou o limite do anônimo), o clique no cabeçalho refaz a consulta com
  `sort` no servidor; com o resultado inteiro, segue ordenando na tabela. `TabelaDados` ganha o modo `ordemServidor`.

## v2.0.27

CI e dependências.
- **Nenhum commit com `Co-Authored-By`** (`tests/unit/test_sem_coautor.py`): percorre o histórico inteiro (o job `python` passa a fazer o
  checkout com `fetch-depth: 0`). A única exceção é o commit da 2.0.1 (`bc4e351`), já publicado com a linha.
- Actions atualizadas (fixadas por SHA, conferido contra a tag): checkout 7.0.1, setup-python 7.1.0, setup-node 7.1.0, upload-artifact
  7.0.2. As anteriores usavam Node.js 20, que o GitHub está descontinuando nos runners.
- `dependabot.yml`: mensal, sem versões maiores (migração é feita à mão) e sem trocar o Python da imagem (só correções e digest); no npm,
  até 5 PRs abertos. Os 21 PRs da primeira execução foram fechados.

## v2.0.26

**A série histórica dos perfis não chega mais a anônimos pelo cache.** O bloco `historico` dos perfis de AS, PTT, operadora e UF mudava
conforme quem pedia (série inteira com login, 2 datas sem), mas o nginx e o cache de bytes da API guardam por URL. O aquecimento da API
monta os perfis com acesso completo, e a partir dali todo anônimo recebia a série inteira; quando o anônimo chegava primeiro, o usuário
logado recebia a série curta e o aviso para entrar.
- `include=historico` traz sempre só os 2 snapshots atuais, para todos; `include=historico_completo` traz a série inteira e é da classe
  `login` (401 ao anônimo, `private, no-store`). A resposta depende só da URL.
- O front pede `historico_completo` quando há usuário (login ou IP na allowlist), com a variante na chave do cache do React Query.
- Testes: mesma URL dá o mesmo bloco para anônimo e logado; `historico_completo` exige login nos quatro perfis.

## v2.0.25

Configuração de memória que não chegava aos contêineres. O `docker-compose.prod.yml` só vale com `PROD_OVERRIDES=true`, e era só ele que
repassava `MALLOC_ARENA_MAX` e os tamanhos de cache: no servidor, a API e o MCP rodavam sem limite de arenas do glibc e a API com os
tamanhos padrão do código, embora o `.env` definisse outros.
- `docker-compose.exemplo.yml`: `MALLOC_ARENA_MAX` (padrão 2) na API e no MCP; `LATEST_CACHE_MAX_BYTES`, `LATEST_CACHE_MAX_ENTRY_BYTES` e
  `STORE_*_LRU` na API, com os padrões do código. Teste em `tests/unit/test_ops_scripts.py`.
- `.env.example` documenta as variáveis.

## v2.0.25

O que o usuário vê fala do site, não do software. O Arandurapé é o software; a instância tem nome, contato e marca próprios.
- **Marca da instância fora do repositório.** O símbolo do cabeçalho e da tela de login e os ícones da aba (`favicon.svg`, `favicon.ico`)
  vêm de `instancia/marca/` (ignorada pelo git, só o README é versionado), copiada sobre `frontend/public/` no `Dockerfile.frontend`.
  Sem ela, o site sai com o símbolo padrão do software, um "A". Saem do git `arandu-mark.svg` (agora `marca.svg`) e `arandu-logo.svg`.
- **Página de fontes:** o `catalogo.json` é gerado com o nome do software e passa por `comIdentidade` (`frontend/src/lib/site.ts`, o mesmo
  marcador de `core/site.py`) antes de ser exibido. A nota da tabela curada de marcas deixa de trazer um e-mail fixo e aponta o contato do
  site.
- **User-Agent:** os coletores do RouteViews/RIPE RIS, da Receita (sócios), dos grupos de sócios, a sondagem do Shodan e a medição de
  RDAP usavam `arandurape/1.0` sem o endereço da instância; passam a usar `core.site.USER_AGENT` (`arandurape/<versão> (+SITE_URL)`).
- Implantação: antes do build, ponha a marca da instância em `instancia/marca/` (`marca.svg`, `favicon.svg`, `favicon.ico`); sem isso o
  site sai com o "A".

## v2.0.24

Contatos no MCP, com a cota do site.
- Tools `asn_contatos` (um AS) e `operadora_contatos` (um CNPJ, `servico=fixa|movel`), só com chave de MCP. A cobrança é da API, numa rota
  interna (`POST /internal/contatos`, com `X-Internal-Token`): mesmo custo (1 por AS revelado; a operadora custa o número de ASNs do CNPJ),
  mesmos tetos por conta, por rede e global, mesma suspensão e o mesmo registro de `api/contatos_cota.py`. A cota da conta é uma só no site
  e no MCP. O MCP não grava em `data/auth/`.
- Sem chave, a tool responde sem contato (`contatos_liberados: false`) e diz como obter a chave.
- As rotas `/asns/{asn}/contacts`, `/acessos/operadora/{cnpj}/contacts` e `/acessos-movel/…` passam a montar a lista pelas mesmas funções
  da rota interna (`montar_contatos_asn`, `montar_contatos_operadora`); a resposta delas não muda.
- Pós-implantação: além das duas tools, nenhuma tool de contato; `asn_contatos` chamada sem chave não pode devolver contato.
- Instruções do MCP (regra 9), descrições, matriz de cobertura e AGENTS.md atualizados.

## v2.0.23

O nome do site no lugar do nome do software nas respostas. Os artefatos do pipeline trazem textos como "n_redes conta os vínculos que o
Arandurapé coletou" (limitações, metodologia, fonte), e o cliente do MCP repetia o nome do software nas respostas e nas citações.
- API: a classe de resposta padrão (`api/respostas.py`) troca o nome nos corpos JSON; o teste é feito em bytes e o corpo sem o nome não é
  tocado. As rotas que montam a resposta à mão (`/asns/{asn}`, `/ixps/{code}`) usam a mesma classe.
- MCP: o resultado de cada tool, resource e template passa por `com_identidade_nos_dados` (`_com_identidade` em `mcp_server/app.py`); só
  valores de texto mudam, nunca chaves. As descrições já passavam por `com_identidade`.
- Os snapshots publicados não mudam: a troca é na saída.

## v2.0.22

Correções da terceira varredura do site, em 20/11/2026, sobre a 2.0.21.
- **A busca não sai mais `immutable`.** Com `?date=` de snapshot publicado, `/busca` era guardada por um ano no navegador, no nginx e na
  borda, mas o índice muda com o código: quem buscou "Núcleo de Informação" antes da 2.0.19 continuava a ver "nada encontrado", embora a
  API já achasse os ASes do NIC.br. A rota passa a `public, max-age=300` (`_SAIDA_DEPENDE_DO_CODIGO` em `api/main.py`). O front acrescenta
  `esquema=2` à URL da busca, o que descarta o que já estava guardado.
- `esquema` passa a ser parâmetro global no middleware de parâmetros desconhecidos, junto com `date`, `v` e `opcional`. Antes, o
  `esquema` de `/brasil/indicadores` era registrado como desconhecido e daria 400 com `API_PARAMETROS_DESCONHECIDOS=rejeitar`.
- Identificadores inválidos não chegam mais à API com erro: `/instalacao/{id}` valida o id e pede `?opcional=1` (204 no lugar de 404).
  `/relatorio/operadora/{cnpj}` e `/relatorio/asn/{asn}` validam o identificador antes da chamada, que dava 400 ou 422.

## v2.0.21

Teto de memória na API e no MCP, pré-carga do MCP e tetos dos contêineres (trabalho medido num ambiente de teste em 18/11/2026 que
ficou fora do recorte público). Os caches do `Store` eram dicionários por data sem expurgo: a API sobe a ~4,2 GiB e chegou a 5,2 GiB
de 6 GiB depois de 4 h em produção; consultar a fundo uma data antiga somava ~1,7 GiB que nunca voltava, e duas levavam ao OOM.
- `api/memoria.py`: ficam em memória a data mais recente e as `*_DATAS_EXTRAS` consultadas por último (API: 1, a anterior, usada nas
  comparações; MCP: 0). A data antiga é **sempre servida**: protegida do expurgo enquanto a consulta roda e expurgada ao fim dela. Os
  caches são achados por introspecção (mapeamentos do `Store`, dos serviços e repositórios dele, e os de nome "cache" nos módulos
  `api.*`) e a data sai da chave; as semanas da série de estabilidade BGP das datas residentes ficam.
- Guarda (a cada 5 s e depois de cada consulta a data não residente): memória anônima do cgroup acima de 80% do teto expurga tudo menos a
  data mais recente; acima de 90%, tudo, relido sob demanda. Nada recebe 503. `API_MEMORIA=0` / `MCP_MEMORIA=0` desligam; estado da API
  em `/api/v1/internal/diag` (`memoria`).
- MCP: a guarda roda numa thread e cada tool executa dentro de `usando(date)`. Pré-carga (`mcp_server/precarga.py`, `MCP_PRECARGA`,
  ligada): percorre as tools da data mais recente ao subir **e a cada snapshot novo**, com as funções originais, fora do log de uso e da
  prévia, com pausa curta entre chamadas para não prender o GIL; `start_period` do healthcheck do MCP passa a 300 s. Teste: os nomes
  chamados existem entre as tools registradas (um nome ausente seria pulado em silêncio).
- Medido com a guarda (ambiente de teste): API com teto de 6 GiB e três datas antigas a fundo terminou em 79% do teto; MCP com teto de
  5 GiB chegou a 91% com uma data antiga, a guarda expurgou tudo e a varredura seguiu em ~1,8 GiB, sem OOM. Data antiga não residente
  relê o disco a cada consulta (1.029 s contra 308 s para a mesma bateria). Restam ~2 GiB que não saem com o expurgo, a investigar.
- Tetos padrão nos três compose (exemplo, `.prod.yml`, `.no-nginx.yml`): API 6g, MCP 5g (era 1g fixo), worker 3g, Routinator 3g (nunca
  junto com o worker), frontend 512m, swap igual ao teto. `.prod.yml` e `.no-nginx.yml` tinham tetos fixos que sobrescreviam o base (API
  9G e 3G, MCP 2G, worker 1G e 2G, frontend 64M). Quem define `WORKER_MEM_LIMIT` ou `ROUTINATOR_MEM_LIMIT` no `.env` segue com o seu valor.

## v2.0.20

Duas correções do RPKI que ficaram fora do recorte público.
- **`scripts/rpki-avulso.sh` recusa saída incompleta.** Em 19/11/2026 o snapshot RRDP do RIPE NCC caiu com "Connection reset by peer"; o
  Routinator saiu 0 com JSON válido e 659 mil ROAs em vez de 1,04 milhão, e o script, que só exigia algum ROA, trocou o arquivo bom.
  Publicado, todo prefixo coberto só pelo RIPE apareceria como "sem ROA". Agora exige ROA de cada TA de `RPKI_TAS` (padrão: as cinco
  RIRs) e ao menos `RPKI_MIN_FRACAO` (0,9) dos ROAs do arquivo anterior; senão preserva o anterior e sai 1 (a etapa RPKI falha e o alerta
  avisa). `--aceitar` pula as conferências numa queda legítima, conferida à mão.
- **Routinator no bridge padrão do Docker**, sem a rede `rpki` própria: uma rede nova pega a próxima /16 livre do pool do Docker, e uma
  delas cobriu a VPN de administração de um host, que ficou inalcançável a cada subida do Docker. Teste: o compose de exemplo só define
  a rede `arandurape`. Quem já tem a rede: `docker network rm <projeto>_rpki` depois de atualizar a cópia local do compose.

## v2.0.19

Correções da varredura anônima e logada de 20/11/2026.

- **Cache na borda das rotas medidas:** a Cloudflare guardava respostas `metered` com `?date=` (`public, immutable`) e as entregava a
  quem já tinha esgotado o orçamento anônimo. Rota `metered` sai agora com `Cloudflare-CDN-Cache-Control: no-store`; navegador e nginx
  (que fica depois do gate) seguem guardando. Exceção declarada em `access_policy._BORDA_PATTERNS`: camadas de mapa e agregados
  globais ou por PTT (`/map/*`, mapas de acessos, território e qualidade, `/ixps/{code}/geo` e `hilbert`, `/bgp-stability`,
  `/bgp-stability/history`, `/bgp-stability/overview`, `/routing-analysis`), pesados (até 23 MB e 60 s medidos) e com poucas URLs;
  aceita-se entregá-los mesmo com o orçamento esgotado. `X-Anon-Limit-Reached: false` deixou de sair (só o `true` tem efeito).
- `/grupo/:id`, `/municipios` e a versão antiga de `/visao-geral` passam pelo `ProtectedRoute`; `/grupo/:id` mostra o painel de login
  em vez de "Grupo não encontrado" quando o motivo é o limite. Teste reprova rota `metered` do SPA sem `<P>`.
- React Query não repete 4xx nem erro de política (cada repetição era outra linha vermelha no console).
- Identificador inválido não chama a API (`/asn/abc`, ASN fora de 1–4294967295, código de PTT fora do formato); perfil de AS, PTT, PTT
  externo e grupo pedem `?opcional=1` (204 em vez de 404). O pré-aquecimento dos perfis acompanha a URL nova.
- `/visao-geral` deixa de ser página de entrada: é alias de `/panorama/tecnico`, que é `metered`.
- O relógio anônimo para no limite (cada `/auth/me` seguia somando tempo de quem só via o painel de login).
- `/ases`: ASN, nome e CNPJ ordenam em ordem crescente no primeiro clique; as páginas que exigem login levam cadeado. Busca: AS também
  pela razão social e nome fantasia da Receita (o nome do Registro.br vem abreviado).

## v2.0.18

- A aba "Grupos econômicos" do Panorama de mercado listava CNPJs com vários ASNs: uma só empresa que separa serviços, regiões ou redes
  incorporadas, não um grupo econômico (esses estão em `/grupos`). Virou a seção "Organizações com vários ASNs" no fim de `/ases`;
  `/panorama/mercado?aba=grupos` redireciona para `/ases?secao=organizacoes`.
- API: `GET /asns/by-organization` substitui `GET /asns/economic-groups`, que segue como alias (`Deprecation` + `Link`). Mesma resposta.
- Em `/ases` a seção é um bloco degradável (rota `metered`): com o orçamento anônimo esgotado não chama a API e avisa.

## v2.0.17

- Zero erros de console na varredura de obint.com.br (≈220 páginas, abas clicadas, visitante anônimo): `/perfil` sem login chamava
  `/auth/perfil` e recebia 401; agora só consulta com sessão de conta.
- Mapa de `/ixps`: `map/asns` e `map/prefixes` (bloco degradável) não são chamados com o orçamento anônimo esgotado, como na home.

## v2.0.16

- CSP libera o beacon do Cloudflare Web Analytics (`static.cloudflareinsights.com` em `script-src`, `cloudflareinsights.com` em
  `connect-src`), que a borda injeta e o navegador bloqueava com erro no console. A política de privacidade (seção 4) cita a medição.

## v2.0.15

- Página inicial: com o tempo de uso anônimo das páginas avançadas esgotado, os blocos opcionais (destaques, cartões de resposta,
  "o que mudou", PTT mais próximo) chamavam assim mesmo `/query/*` e `/map/pix` e recebiam 403, que o navegador registra no console
  mesmo tratado. Agora esperam o `/auth/me` e, com o orçamento esgotado, não chamam a API e mostram o mesmo aviso de login.

## v2.0.14

- Comparação de PTTs: o AS65000 (privado) e o AS270382 (sem registro no snapshot) vinham com link para `/asn/{asn}`, que dava 404.
  O cadastro do IX.br (dashboard.ix.br) traz ASNs privados e ASNs sem documento; `GET /ixp-compare/members` ganhou `has_detail` e a
  tabela só cria o link quando a página existe, indicando a faixa (RFC 6996, 5398, 6793, 7300, 7607) ou "sem registro no snapshot".
- A página explica a fonte dos conjuntos: o cadastro de cada PTT, que inclui quem só troca tráfego bilateral, enquanto a página do AS
  mostra a presença observada no BGP.
- Tabela de participantes com blocos IPv6 antes de IPv4, como o CSV.

## v2.0.13

- Pipeline diário às 04:00 UTC (1h em Brasília) em vez de 12:00 UTC (9h): a coleta e a publicação pesam na API e no disco e
  ficavam no começo do horário de uso. Padrão de `INSTALAR_HORA_PIPELINE` no `instalar.sh` e exemplos do cron; quem já instalou
  ajusta a linha no `crontab -e`.

## v2.0.12

- `/security.txt` redirecionava para `http://<host>:8080/.well-known/security.txt`: atrás do túnel o nginx escuta em 8080 e em HTTP,
  e o `return 301` absoluto levava a porta e o esquema internos. `absolute_redirect off` no `server` do nginx do frontend: vale também
  para os redirecionamentos que o nginx gera sozinho.

## v2.0.11

- Mapa Explorer: as camadas "Prefixos IPv4/IPv6 do PTT" (`prefixos_ix_v4|v6`) e o recorte `near_ix` davam 500 desde a 2.0.0
  (`'Store' object has no attribute '_ixp_geo_prefixes'`): o serviço do mapa pedia ao `Store` dois métodos do serviço de
  geolocalização que não eram delegados. O teste de vazamento do T4 pulava respostas que não eram 200 e não via; teste novo exige 200.
- Mapa Explorer abre com cabos submarinos e enlaces terrestres ligados, como os PIX.
- Cabos submarinos: `#3A5FCD` para os que tocam o Brasil e `#607B8B` para os demais (o marinho e o cinza 70% da 2.0.9 ficaram
  pesados e parecidos).

## v2.0.10

- MCP: toda tool anotada como só leitura (`readOnlyHint: true`, `destructiveHint: false`, `idempotentHint: true`,
  `openWorldHint: false`, anotações de tool da especificação do MCP). Antes nenhuma tinha anotação, e clientes que pedem confirmação
  antes de uma tool sem `readOnlyHint`, ou a tratam como ação de escrita, pediam a cada chamada. Fica no servidor (`add_tool` de
  `mcp_server/contexto.py`): vale para as tools decoradas, os aliases e as geradas das capacidades. Teste em T5.

## v2.0.9

- `config/pix.yaml`: coordenadas aproximadas para os PIX NICNET (Cravinhos) e CLIENT.CO (Ribeirão Preto), que o IX.br e o PeeringDB
  publicam sem coordenadas: a rua do endereço no OpenStreetMap (sem o número; ruas de ~0,3 e ~0,75 km). Sem lat/lon o PIX não
  aparecia no mapa.
- Mapa: cabos submarinos que tocam o Brasil em azul-marinho (blue-950) e os demais em cinza 70% (`#4d4d4d`).

## v2.0.8

- `/.well-known/security.txt` (RFC 9116), gerado pela API: `Contact` com o novo `SITE_CONTATO_SEGURANCA` (padrão `SITE_CONTATO`),
  `Expires` a 180 dias de cada resposta, `Preferred-Languages` e `Canonical`. `/security.txt` redireciona para lá; o resto de
  `/.well-known/` passa a dar 404 (antes o SPA respondia 200 com o HTML). Quem tem `docker-compose.yml` local acrescenta
  `SITE_CONTATO_SEGURANCA` ao ambiente da api, como no exemplo.
- `robots.txt`: busca e uso na resposta de IA liberados, treino não (`Content-Signal: search=yes, ai-input=yes, ai-train=no`, proposta
  da Cloudflare; os robôs de treino conhecidos barrados pelo nome). Os agentes que buscam a pedido de uma pessoa (ChatGPT-User,
  Claude-User, Perplexity-User, MistralAI-User) podem consultar a API e o MCP; os demais robôs seguem fora de `/api/`, exceto o
  OpenAPI e o Swagger.
- `llms.txt` com uma seção para agentes de IA (MCP e API anônimos com prévia, citar a data do snapshot, sem treino) e `<noscript>`
  no `index.html` apontando para eles: sem JavaScript as páginas chegavam vazias.

## v2.0.7

- `products.mapas_prefixos.ixp_prefixos` deixa de tratar `normalized/{data}/summary` como PTT: lá ficam as rotas de todos os PTTs
  juntos (1,2 milhão de prefixos IPv4 em 2026-11-15), o que custava ~46 s por data e gerava `summary-v4|v6.json.gz` que nenhuma
  rota lê.

## v2.0.6

- Camadas de prefixos dos PTTs no mapa (`/ixps/{code}/geo?layer=prefixes_v4|prefixes_v6`) pré-calculadas pelo passo `mapas_geo`
  em `published/{data}/maps/ixp_prefixes/{ptt}-{v4|v6}.json.gz`. Na API o cálculo levava mais de 2 min no IPv4 do SP (85 s no
  IPv6) na primeira chamada depois de cada reinício: a Cloudflare corta em 100 s (524) e o GIL atrasava as demais rotas. A API lê
  o arquivo e só calcula quando ele falta ou quando o Mapa Explorer filtra por AS no caminho. O cálculo saiu de
  `api/services/geolocalizacao.py` para `core/ixp_geo.py`, usado pelos dois lados; no pipeline a geolocalização de cada bloco é
  compartilhada entre os PTTs da data.
- Snapshots já publicados (aditivo, fora do manifesto, como o `.col`):
  `python -m products.mapas_prefixos.ixp_prefixos --date AAAA-MM-DD [--ixp sp] [--force]`.
- `restart-safe.sh` aquece as camadas de prefixos dos PTTs maiores (`WARM_IXP_GEO`, padrão `sp rj ce pr df rs`).

## v2.0.5

- Chave de MCP com o prefixo da instância: `<SITE_MCP_ESQUEMA>_mcp_<id>_<segredo>` (ex.: `obint_mcp_…`), antes fixo em `arandu_mcp_`. A
  verificação aceita qualquer esquema no formato, porque quem autentica é o id com o HMAC do segredo: as chaves já emitidas
  (`arandu_mcp_…`) continuam válidas. Formato e prefixo ficam em `core/site.py`, usados pela API, pelo servidor MCP e pelo perfil.
- Mapa: cabos submarinos um tom mais escuros (sky-400 para os que tocam o Brasil, violet-400 para os demais).

## v2.0.4

`config/pix.yaml` conferido com as páginas de adesão do IX.br e com o PeeringDB (2026-11-20):

- novos: BR.Digital RJO3 e Takoda (Rio de Janeiro), NICNET (Cravinhos) e CLIENT.CO (Ribeirão Preto), BR.Digital (Campo Grande);
- fora: PIX com ativações congeladas no IX.br (FAEPA, CELEPAR, VERO São Paulo, GVT-JD) e SYGO e NEXFIBRA (Porto Alegre), que
  saíram do IX.br;
- nomes atuais: GNS Fibra (antes Giganetsul), IRED TELECOM (antes PERSIS TELECOM), TMKNET (antes ZAP TELECOM);
- endereço do PIX SAMM do Rio (Internexa, Teleporto) e da BR.Digital de Florianópolis (Av. Patrício Caldeira de Andrada).

## v2.0.3

- `restart-safe.sh` reconstrói as imagens pelo compose (`docker compose build --no-cache api|frontend`) em vez de `docker build`.
  Sem o compose, os build args do `.env` não chegavam ao frontend e a cada implantação a interface voltava ao nome, à descrição e
  aos contatos padrão (`SITE_*`). Teste novo em `tests/unit/test_ops_scripts.py`.

## v2.0.2

Contatos e descrição do site configuráveis pelo `.env`, como o nome.

- `SITE_CONTATO_PRIVACIDADE` (novo): e-mail do controlador mostrado na Privacidade (3 lugares) e no Uso aceitável, antes fixo no
  código; padrão `lgpd@internetbitabit.com.br`. Repassado no `docker-compose.exemplo.yml` (api, mcp, worker e build do frontend) e no
  `Dockerfile.frontend`. **Quem já tem um `docker-compose.yml` local precisa acrescentar as mesmas linhas.**
- A descrição do `index.html` (`description` e `og:description`) e o `llms.txt` usam `SITE_NOME_EXTENSO` em vez do texto fixo.
- Teste: nenhum e-mail fixo no frontend fora dos padrões de `lib/site.ts`.

## v2.0.1

Implantação com **Docker rootless**. Os scripts detectam o modo do daemon e funcionam nos dois casos; com Docker com root o
comportamento não muda.

- `scripts/lib-docker.sh` (novo): `docker_rootless` e `docker_host_atual`.
- `scripts/preparar-dados-api-sem-root.sh`: no rootless, roda sem sudo e faz o `chown 1001:0` de dentro de um contêiner da imagem da
  API (o UID 1001 do contêiner é outro UID no host; um `chown` no host entregaria `data/auth` a outra conta). `--uid` só numérico.
- `scripts/instalar.sh`: no rootless, nada pede sudo; as permissões de `data/` são acertadas depois do build e antes de subir; as linhas
  do cron levam o `DOCKER_HOST`; o vigia vai para o systemd do usuário; confere linger e delegação dos controladores do cgroup (o aviso
  de `userland-proxy` só vale com root).
- `restart-safe.sh`: no rootless, roda como o usuário do serviço e recusa sudo; com root, exige root como antes.
- `docker/systemd/user/arandurape-vigia.{service,timer}` (novos): vigia no systemd do usuário, com o socket do rootless.
- Documentação: seção 9 do `recomendacoes-deployment.md`, README, guia, `AGENTS.md` e `.env.example`.

## v2.0.0

Primeira versão pública do projeto.
