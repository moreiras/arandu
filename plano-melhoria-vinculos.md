# Plano: vínculos entre empresas e ASNs nos grupos econômicos

Data: 2026-12-01. Base medida: snapshot de produção 2026-11-29 (SICI 2026-09; quadro de sócios da Receita, dump 2026-11, coletado em
2026-11-16; Registro.br de 2026-11-29). Ponto de partida: o relatório externo "vinculação entre grupos econômicos e ASNs no OBINT Brasil"
(teste de 2026-12-01), chamado aqui de "o relatório".

Todos os números deste plano foram medidos nos arquivos de `data/normalized/2026-11-29/` e `data/published/2026-11-29/` da produção, só
leitura. Os scripts de medição não imprimem nome de pessoa física nem contato; ficam fora do repositório (ver seção 9).

## 1. O problema, em uma frase

Muitas operadoras com assinantes declarados ao SICI aparecem sem ASN, porque o ASN do mesmo controlador está registrado em outro CNPJ, e o
Arandurapé não liga os dois: às vezes por regra de projeto (só participação societária liga empresas, decisão D5; o quadro de S.A. não
liga, P8), às vezes por limite de dado (o quadro de sócios só é lido para quem tem outorga), às vezes porque o ASN já está no grupo e não
desce para o CNPJ.

## 2. O que a medição confirmou e o que ela desmentiu no relatório

### 2.1 Linha de base

| Medida (2026-11-29) | Valor |
|---|---|
| Raízes de CNPJ com acessos fixos > 0 | 9.918 (58.075.574 acessos) |
| Com ASN brasileiro pelo vínculo atual (raiz, marca ou rede de terceiro) | 4.726 |
| Sem ASN | 5.192 raízes, 5.822.711 acessos |
| CNPJs com ≥ 5.000 acessos e sem ASN | 118 (o mesmo número do cartão da Home) |

### 2.2 Quanto cada causa explica

As camadas foram medidas em sequência, cada uma sobre o que sobrou da anterior. Uma raiz com sinal em mais de uma camada conta só na
primeira. Os números das camadas C a F dizem que **existe** um sinal ligando a raiz a alguma raiz com ASN; não dizem que o vínculo é
verdadeiro. A precisão de cada camada é o que a seção 7 mede.

| Camada | Raízes sem ASN alcançadas | Acessos | Das 118 com ≥ 5.000 |
|---|---|---|---|
| B. O grupo societário atual já tem ASN em outro membro, que não desce para o CNPJ | 541 | 1.167.015 | 44 |
| C. Pessoa em comum com qualquer qualificação (administrador, diretor, quadro de S.A.), entre CNPJs do universo atual | 46 | 106.362 | 7 |
| D. Sócio PJ (holding) fora do universo, cujo quadro não é lido | 75 | 1.862.421 (994.020 da Starlink e 379.056 da Kore) | n/d |
| E. Titular de ASN é empresário individual (natureza 213-5) com o nome idêntico ao de um sócio da raiz sem ASN | 10 | 3.867 | 0 |
| F. Contato da outorga na Anatel (e-mail, domínio ou telefone) em comum com raiz de ASN, contato presente em até 3 raízes | 174 (35 com dois tipos de contato) | 439.789 | 13 |
| F'. Domínio do e-mail da outorga igual ao domínio de contato RDAP de um ASN (até 2 raízes) | 153, das quais 102 fora de F | 524.367 | 16 |
| Sem nenhum sinal | 4.319 | 3.785.052 | 41 |

Outros números do universo:

- 8.844 raízes têm ASN no Registro.br, e 1.566 delas estão fora do universo de outorgas, portanto sem quadro de sócios lido. Dessas 1.566,
  580 têm cadastro em `receita_cnpj` (CNAE 61) e 986 não têm; essas incluem universidades, bancos e órgãos públicos, que não são o alvo.
- 1.036 holdings PJ são sócias de empresas do universo, e o quadro delas não é lido.
- O quadro de sócios foi coletado em 2026-11-16 com a lista de outorgas daquele dia. Outorga concedida depois disso fica sem quadro até a
  coleta seguinte.

### 2.3 Casos do relatório conferidos no dump oficial

| Afirmação do relatório | O que o dump oficial mostra | Consequência |
|---|---|---|
| Silvernet (33102382 × 29327810): "mesmo sócio-administrador PF, bug de cruzamento" (5.4) | Nos dumps 2026-09, 2026-10 e 2026-11, as duas empresas não têm nenhum sócio com o mesmo nome e os mesmos dígitos visíveis de CPF. Há dois pares com o mesmo último sobrenome, com CPFs diferentes. | **Não reproduzido.** Não há bug nesse caso; o relatório usou um agregador de terceiros. Sem outra evidência, o par fica fora do conjunto de positivos até nova revisão. |
| Lexcom (63864429 × 11784724): "dois sócios-administradores PF em comum" (5.4) | A empresa do grupo tem como sócios a holding Lexcom Participações (63594601, fora do universo) e um administrador (05). A empresa do ASN tem dois sócios-administradores PF. Não há sócio em comum entre as duas empresas. | É um caso de **holding fora do universo** (5.1): o vínculo só aparece se o quadro da holding for lido. O telefone da outorga também é comum aos dois CNPJs. |
| O filtro de qualificação poderia excluir o 49 (5.4, hipótese 4) | O 49 liga (`sources/socios_grupos/qualificacoes.py`). | Hipótese descartada. |
| Chave da PF frágil (5.4, hipótese 2) | Em nenhum dos 30 casos positivos houve par com os mesmos dígitos de CPF e nome parecido (similaridade ≥ 0,9) que a chave exata tenha perdido. | Sem evidência de falha da chave. O casamento aproximado fica como melhoria de baixa prioridade. |
| Acessanet, BLR: a mesma pessoa como 05 de um lado e 49 do outro (5.2) | Confirmado: qualificações 05 × 49 e 49 × 05. | Camada C. |
| Fibercom: titular de empresário individual (5.3) | Confirmado: 07533671 tem natureza 213-5 e nenhum quadro. A razão social abrevia o nome ("A. R. …"), e por isso o casamento exato não pega. | A camada E precisa casar pelos dígitos do CPF que estão na razão social do MEI, não pelo nome. |
| Staynet, Ultra Net: o ASN está no grupo e não desce para o CNPJ (5.5) | Confirmado. | Camada B, a de maior efeito. |
| Negativos ABCREDE (08448269 × 04323568) e CDI (31141548 × 08584873) | ABCREDE: e-mail corporativo idêntico nas duas outorgas da Anatel (presente só nessas duas raízes) e o mesmo domínio no RDAP do ASN. CDI: o mesmo domínio corporativo nas duas outorgas. | O relatório não conseguiu ler esses CNPJs. Os dois "negativos" têm evidência de vínculo e **precisam ser revisados** antes de entrar no conjunto de referência. |

Cobertura dos 30 grupos positivos do relatório pelos sinais já disponíveis (camadas B, C, F e F'): 19 têm sinal. Os outros 11 dependem de dado
que ainda não é lido:

- quadro da holding: ClickIP, SEEG, Map e Idealnet;
- contato e endereço da Receita: Nobre, Delta, Fornet e DLcenter;
- dígitos do CPF do empresário individual: Fibercom;
- sem evidência no dado oficial: Silvernet e Unic.

## 3. Princípios do desenho

1. **Um só grupo econômico, com a natureza de cada ligação à vista** (decisão M1).
   - O `grupo_id` passa a reunir tanto o *controle societário* (participação, como hoje) quanto o *vínculo operacional* (mesma gestão,
     mesmo contato, mesmo domínio, mesmo titular).
   - Cada aresta leva o seu tipo e o seu grau de certeza, e cada empresa do grupo leva o grau da ligação mais fraca do caminho que a une
     ao grupo. A tela, a API e o MCP mostram isso; nada entra em silêncio.
2. **Regra visível no lugar de escore opaco.** O relatório propõe um escore contínuo de "noisy-OR" com pesos arbitrários. A política
   editorial pede regra visível. Por isso o grau sai de **regras discretas e publicadas** (seção 5.2). Um escore numérico pode existir
   internamente, só para ordenar a fila de revisão.
3. **Um sinal fraco nunca vincula sozinho.** Nome parecido, sobrenome em comum, porte compatível pelo APNIC e distância servem para gerar e
   ordenar candidatos, nunca como prova.
4. **Raridade medida, não lista de exceções.** Um contato que aparece em muitas raízes (contador, consultoria de ASN, provedor de e-mail)
   perde força pela frequência calculada sobre a base inteira, e não por uma lista curada.
5. **Privacidade.**
   - Contato e endereço passam a ser gravados no normalizado (M4), inclusive de pessoa natural, só para uso interno do casamento.
   - Nenhum nome de pessoa física, CPF, e-mail, telefone ou endereço de rua sai em rota pública, no MCP ou em artefato publicado
     (`published/`, que a API serve).
   - A evidência publicada diz só o tipo, por exemplo "e-mail corporativo em comum na outorga da Anatel" ou "1 pessoa em comum na
     administração".
   - Empresário individual e MEI seguem `core.pessoa_natural`.
6. **Explicação junto do dado.** Toda aresta grava tipo, fonte, data da fonte e grau. Toda soma diz quais graus entram nela.

## 4. Decisões do mantenedor (2026-12-01)

| # | Decisão | O que muda |
|---|---|---|
| M1 | O vínculo operacional entra no grupo econômico **sem camada separada**. O `grupo_id` muda de significado. | O `grupo_id` deixa de ser só societário: reúne participação, gestão, titular, contato, domínio e site. Mudam todos os cálculos por grupo (assinantes, HHI e parcelas de `mercado_grupos`, `/grupos/{id}/municipios`, somas de crédito, sanções e contratos, rede). A regra D5 ("só participação liga empresas") e a P8 deixam de valer para o agrupamento e precisam ser reescritas no guia, em `qualificacoes.py`, no catálogo e nas descrições de rota e tool. |
| M2 | **Forte e provável entram no grupo**, indicados claramente. | Cada membro e cada aresta levam o grau. As somas do grupo passam a incluir os membros prováveis; por isso a resposta traz também a soma só com fato e forte, para quem quiser o recorte mais seguro (seção 5.2). O indício continua fora do grupo, na fila interna de revisão. |
| M3 | Pessoa em comum na administração cria vínculo operacional do tipo `gestao`, que **entra no `grupo_id`**. | Vale também para o quadro de S.A. (diretoria e conselho), que hoje não liga (P8). |
| M4 | Ler e **gravar contato e endereço** dos Estabelecimentos da Receita, inclusive de pessoa natural, sem disponibilizar por API ou MCP. | Revoga a exclusão de e-mail, telefone, endereço de rua e CEP da D-033 em `receita_cnpj`. O dado fica só no normalizado (interno), nunca em `published/`, porque a API serve o publicado. A regra do AGENTS.md "bruto com dado pessoal é agregado em fluxo e não gravado" precisa de exceção registrada para esta fonte. |
| M5 | Ampliar o universo do quadro de sócios (`receita_socios`). **Ação mais importante.** | Outorgas, SICI, titulares de ASN e de blocos no Registro.br e as holdings sócias desses CNPJs, com profundidade 1. O custo é medido: cerca de 2.600 raízes a mais sobre 20.921. |
| M6 | Sim para o titular de domínio pelo RDAP do Registro.br e para o CNPJ no rodapé do site. | Duas coletas novas, em rodízio com orçamento. Falta confirmar que o RDAP de domínio traz o documento do titular (hipótese, não verificada aqui). |

Consequências que a implementação precisa tratar, por causa dessas decisões:

- **Quebra de série.** Os grupos dos snapshots já publicados continuam com o significado antigo (são imutáveis). Séries por grupo
  (`historico_serie`, mercado por grupo) passam a ter um corte na data da mudança, marcado como os outros cortes de série, e a nota do
  CHANGELOG explica.
- **Erro esperado dentro do grupo.** Com o provável no grupo, a precisão do grupo é a do grau provável. Por isso a meta de precisão do
  provável sobe de 0,75 para 0,85 (seção 7.1), e o grau provável exige reforço.
- **Ids.** Grupos que se fundem ganham o id do menor CNPJ básico; `equivalencia_grupo_id` leva os ids antigos ao novo.
- **Privacidade do contato gravado (M4).** Contato de pessoa natural é dado pessoal (LGPD), ainda que venha de base pública. Precisa de:
  - registro da finalidade (casamento de vínculos) e da base legal no texto de `/privacidade`, cuja redação é do mantenedor;
  - retenção definida (proposta: só o mês corrente e o anterior no normalizado);
  - um teste que reprove qualquer campo de contato em `published/`, na API e no MCP.

## 5. O algoritmo proposto

### 5.1 Grafo

**Nós:** raízes de CNPJ do universo ampliado (M5), pessoas (chave = nome normalizado + dígitos visíveis do CPF) e contatos normalizados
(Receita, com M4; outorgas da Anatel; RDAP e PeeringDB).

Todas as arestas fortes e prováveis entram no `grupo_id` (M1, M2). A divisão abaixo é de tipo, não de camada.

**Arestas societárias** (participação):
- participação direta, sócio com participação em comum e holding em comum, como hoje, agora sobre o universo ampliado;
- **holding em profundidade 1**: a pessoa X tem participação na holding H, H tem participação na empresa A, e X tem participação na
  empresa B. Isso liga A e B por participação; é o caso Lexcom, ClickIP, SEEG, Map e Idealnet;
- vínculo curado (`grupos_curados`), como hoje.

**Arestas operacionais** (sem participação comprovada):

| Tipo | Regra | Grau |
|---|---|---|
| `gestao` | A mesma pessoa (chave idêntica) em cargo de administração em uma empresa e com qualquer qualificação na outra, inclusive no quadro de S.A. | forte |
| `titular` | Empresário individual: os 6 dígitos centrais do CPF que estão na razão social do MEI (outorga da Anatel e, com M4, razão social da Receita) casam com os dígitos visíveis de um sócio da outra empresa, e o nome é compatível (similaridade ≥ 0,9 ou iniciais compatíveis) | forte |
| `contato` | E-mail, telefone ou endereço em comum (Anatel, Receita), presente em no máximo 2 raízes; domínio corporativo (não gratuito) em comum, presente em no máximo 3 raízes | forte com dois tipos independentes; provável com um |
| `dominio_asn` | O domínio do e-mail da outorga é o domínio dos contatos RDAP ou PeeringDB do ASN, presente em no máximo 2 raízes | provável; forte com outro tipo de sinal |
| `titular_dominio` / `site_cnpj` (M6) | O titular do domínio corporativo é o CNPJ do ASN, ou o site publica o CNPJ da outra empresa (com dígito verificador válido) | forte |

**Reforço** (nunca vincula sozinho; só sobe um provável para forte quando há dois reforços):
- núcleo de nome com IDF alto em comum (o método 4.1 do relatório);
- sede a até 50 km de onde o grupo atende;
- porte do APNIC compatível (0,4 a 2,5 vezes 3 × acessos), rotulado como estimativa;
- complementaridade de municípios.

**Rebaixamento:**
- contato em mais raízes que o limite: não conta;
- e-mail gratuito: só conta igualdade exata, e só como reforço;
- domínio ou local do e-mail com termos de contabilidade: não conta;
- CNPJ do ASN baixado (situação 08): o vínculo vira histórico, sem soma.

### 5.2 Grau publicado

| Grau | Quando | Selo | Efeito |
|---|---|---|---|
| fato | Mesmo CNPJ ou mesma raiz | fato | Soma, como hoje |
| forte | Aresta societária, `gestao`, `titular`, `titular_dominio`, `site_cnpj`, ou dois sinais de contato independentes | inferido | Entra no `grupo_id`, nas somas, na lista de ASNs da operadora e no `com_asn` |
| provável | Um sinal de contato raro, ou `dominio_asn`, com ao menos um reforço | inferido, com o rótulo "provável" | Entra no `grupo_id`, nas somas, na lista de ASNs e no `com_asn` (M2), sempre rotulado |
| indício | Um sinal sem reforço, ou só reforços | — | Fora do grupo; fila interna de revisão e proposta de entrada curada |

Grau de cada membro: o da ligação mais fraca no melhor caminho até o resto do grupo (o caminho cuja ligação mais fraca é a mais forte).
Um membro ligado só por arestas prováveis é um membro provável, mesmo que a aresta seguinte seja societária.

Somas do grupo: o valor principal inclui todos os membros (M2). Ao lado, a resposta traz `somas_fortes` (só fato e forte) e a contagem de
membros por grau, para o leitor ver quanto do total depende de vínculo provável. Vale para assinantes, usuários APNIC, ASNs, HHI e
parcela por município.

Guarda contra componente gigante: o grupo só se une por uma aresta provável se a fusão não juntar dois grupos que, cada um, já têm
membros fortes acima de um tamanho T (calibrado na F0). Nesse caso a aresta fica registrada como provável, mas não funde; a fila de
revisão mostra o conflito.

### 5.3 Novos valores de vínculo ASN ↔ CNPJ

`VINCULOS_ASN` passa a ser, do mais forte ao mais fraco: `cnpj`, `raiz`, `grupo`, `marca`, `rede_terceiro`, `estrangeiro`. O `grupo`
(ASN de outra empresa do mesmo `grupo_id`) traz `grau` (`forte` ou `provavel`), `tipo_ligacao` (`societaria`, `gestao`, `titular`,
`contato`, `dominio`, `site`, `curada`), `evidencias: [{tipo, fonte, data}]` e `cnpj_registro`. O `com_asn` vale para `cnpj`, `raiz`,
`grupo` (os dois graus), `marca` e `rede_terceiro`.

A tabela curada continua valendo. Quando o algoritmo passar a achar sozinho um vínculo que hoje é curado, a entrada curada vira candidata
a sair, na revisão.

### 5.4 Contatos de terceiros: contabilidade, advocacia, assessoria e consultoria de outorga

**O que a medição mostra** (contatos das outorgas SCM na Anatel, 2026-11-29):

- O maior risco não é o contador, e sim a consultoria que tira e mantém a outorga SCM. O mesmo domínio aparece em muitas raízes:
  - `meiraisp.com.br` em 1.055;
  - `scmengenharia.com.br` em 393;
  - `portalrezende.com.br` em 161;
  - `mhemann.com.br` em 157;
  - `mosaicoconsult.com.br` em 83;
  - `dgmassessoria.com.br` em 75.
- A maioria desses domínios não tem nenhum termo como "contab", "consult" ou "assessoria" no nome. **Lista de termos não basta.**
- 222 e-mails aparecem em até 3 raízes, mas o domínio deles aparece em 4 ou mais. É o funcionário da consultoria que atende cada cliente.
  Um caso visto na amostra: um e-mail de `organizeconsult.com.br` aparece em 3 raízes, e o domínio, em 20. A raridade do e-mail sozinho
  engana.
- Dos 430 domínios corporativos que aparecem em 2 ou 3 raízes:
  - 82 têm o núcleo do domínio no nome de todas as empresas que o usam;
  - 128 têm o núcleo no nome de parte delas, o padrão de grupo (ex.: Jetz e Alternativa Telecom);
  - 220 não têm o núcleo no nome de nenhuma, o padrão de terceiro.

**Regras de mitigação, em camadas:**

1. **Raridade herdada do domínio.** A frequência de um e-mail corporativo é a maior entre a dele e a do seu domínio. A frequência de um
   telefone ou endereço é contada também entre os números e endereços do mesmo escritório (mesmo CEP + logradouro + número, com qualquer
   complemento).
2. **Frequência sobre a Receita inteira, não só sobre telecom.** Com M4, a leitura em fluxo dos Estabelecimentos conta quantas empresas de
   **qualquer setor** usam cada e-mail, domínio, telefone e endereço. Só a contagem fica gravada para quem está fora do universo. Um
   escritório de contabilidade ou advocacia com dois clientes de telecom costuma ter dezenas ou centenas de clientes de outros setores, e
   aparece como frequente.
3. **Coerência entre o domínio e o nome.** Um domínio corporativo só conta como sinal da própria empresa se o seu núcleo (sem termos
   genéricos, pesado por IDF) estiver no nome, na razão social ou no nome fantasia de ao menos uma das duas empresas, ou se o site do
   domínio publicar o CNPJ de uma delas (F4). Um domínio que não bate com nenhum dos lados é tratado como de terceiro e não conta.
4. **Fonte operacional pesa mais que fonte cadastral.**
   - Cadastral: o contato da Receita e o da outorga muitas vezes são preenchidos pelo contador ou pela consultoria.
   - Operacional: os contatos do RDAP do ASN, do PeeringDB e do site são da equipe técnica.
   - Um contato cadastral só gera grau forte junto com outro sinal de fonte diferente. Contato operacional e cadastral iguais entre as duas
     empresas valem mais que dois cadastrais.
5. **Escritório detectado pela estrutura, não pelo nome.** Um contato é marcado como provável terceiro quando:
   - liga empresas sem nenhum outro sinal entre elas;
   - as empresas que o usam estão espalhadas por muitos municípios ou UFs;
   - ou ele aparece com nomes de empresas sem núcleo em comum.
   Os termos lexicais ("contab", "advoc", "jurid", "assessor", "consult", "despach", "legaliz", "outorga", "fiscal") só rebaixam e só
   servem para ordenar a revisão.
6. **Contato nunca vincula sozinho.**
   - Um sinal de contato que passa nas regras 1 a 5 dá no máximo o grau provável, e só com reforço (nome com IDF alto, sede próxima,
     porte compatível).
   - O grau forte exige dois tipos de contato independentes, ou um contato e um sinal de outra natureza.
7. **Revisão dos contatos frequentes.** A cada mês, os contatos com grau acima do limite vão para uma lista interna de "prováveis
   escritórios", com a contagem de empresas e de setores. Essa lista calibra os limites e os termos; não é uma lista curada que o algoritmo
   precise para funcionar.

**Como verificar:**

- **Estratos de contato.** Na amostra da seção 7.1, um estrato próprio para vínculos cujo único sinal é de contato, subdividido por fonte
  (Receita, Anatel, RDAP, PeeringDB) e por faixa de frequência (1, 2, 3).
- **Limites.** O limite de cada fonte é o maior valor em que a precisão atinge a meta do grau.
- **Controle negativo.** Pares que compartilham só um contato marcado como provável escritório não podem sair com grau forte. A meta é
  zero.
- **Risco que sobra.** Escritório pequeno, com só dois clientes, ambos de telecom, e domínio sem relação com o nome de nenhum dos dois.
  As regras 2, 3 e 6 o barram em quase todos os casos. O que passar sai como provável, rotulado, e a amostra mede quanto passa.

## 6. Fases de implementação

Cada fase termina com testes verdes, commit e medição (seção 7). A ordem segue a prioridade do mantenedor (M5 primeiro) e o efeito medido.

**F0. Conjunto de referência e medição de base** (antes de qualquer mudança)
- `tests/fixtures/vinculos/referencia.yaml`: pares de raízes com rótulo (`vinculado`, `nao_vinculado`, `incerto`), evidência e fonte
  públicas, data e revisor. Nada de pessoa física.
- O conjunto parte do relatório, revisado conforme a seção 2.3:
  - Silvernet e Unic ficam como `incerto`;
  - ABCREDE e CDI precisam de nova revisão;
  - entram os vínculos curados existentes (Claro NXT e V.tal–Nio) como controle.
- `scripts/avaliar_vinculos.py --date AAAA-MM-DD`: lê `normalized/` e `published/` e grava `data/ops/vinculos/AAAA-MM-DD.json` (interno)
  com as métricas da seção 7.
- Cenários novos no dataset sintético (`tests/synth/`):
  - holding fora do universo;
  - gestão comum, inclusive em S.A.;
  - MEI titular;
  - contato raro em comum;
  - contato de contador em muitas raízes (negativo);
  - homônimo em outra cidade (negativo);
  - consultoria de ASN com o mesmo domínio em muitas redes (negativo);
  - fusão bloqueada pela guarda de componente.

**F1. Universo do quadro de sócios, holding em profundidade 1 e ASN do grupo no CNPJ** (M5; camadas B e D)
- `receita_socios`: o alvo passa a ser a união de outorgas, SICI, titulares de ASN e de blocos no Registro.br e holdings conhecidas.
  - As partes do dump ficam no diretório temporário durante a execução, para uma segunda passada só pelas holdings recém-descobertas.
  - Continua a regra de uma requisição por vez.
- `receita_cnpj`: o mesmo universo ampliado, para que titulares de ASN sem outorga tenham natureza jurídica e situação cadastral.
- `socios_grupos`:
  - nós de titulares de ASN e de holdings sem outorga;
  - arestas de holding em profundidade 1;
  - campo `grau` em cada aresta e em cada membro (aqui tudo é forte);
  - `grupos[]` ganha `membros_sem_outorga`, para a página do grupo mostrar quem registra o ASN mesmo sem outorga.
- **Guarda contra componente gigante:** uma holding ou pessoa com participação em mais de N raízes (N calibrado na F0; fundos e grandes
  grupos) continua ligando por participação direta, mas não pelo salto de profundidade 1 sem outro sinal. Medir o maior componente antes e
  depois.
- `asns_vinculados` ganha o vínculo `grupo`. Revisar quem usa `com_asn`:
  - o cartão "grandes sem ASN" (`api/routes/brasil.py`);
  - os filtros de `/acessos/operadoras`, `/outorgas` e `map.py`;
  - o `query` e o MCP;
  - `ixp_assinantes` e `operadora_alcance`, se usam o vínculo.

**F2. Gestão e titular no grupo** (M3; a camada E refeita pelos dígitos do CPF)
- Arestas `gestao` (qualquer qualificação, inclusive o quadro de S.A.) e `titular` (MEI pelos dígitos do CPF da razão social) entram no
  `grupo_id`.
- Reescrever a regra publicada: `regra_publicada()` em `qualificacoes.py`, `sociedade_anonima.regra_publicada()`, o catálogo
  `socios_grupos`, as descrições de `/grupos` e das tools, e a seção do guia. `grupo_inferivel: false` deixa de existir para S.A.;
  o campo continua por compatibilidade, com aviso de obsoleto.
- O `efeito_da_regra` passa a medir o efeito da regra nova contra a antiga (grupos fundidos, CNPJs que entraram em grupo).

**F3. Contatos** (M4; camadas F e F')
- `receita_cnpj` passa a gravar no normalizado o e-mail, o DDD e o telefone, o endereço (logradouro, número, complemento, bairro, CEP) do
  universo ampliado, inclusive de pessoa natural. Nada disso vai para `published/`.
- Normalização: e-mail em minúsculas, domínio, telefone com DDD + 8 dígitos, endereço por CEP + logradouro + número.
- Frequência de cada contato calculada sobre o universo inteiro; regras de raridade da seção 5.1.
- Fontes: Receita, outorgas da Anatel, RDAP de ASN e PeeringDB.
- Arestas `contato` e `dominio`, fortes ou prováveis, entram no `grupo_id`.

**F4. Domínio e site** (M6)
- Coletor do RDAP de domínio (`rdap.registro.br/domain/`) para os domínios corporativos das outorgas e dos contatos de ASN, em rodízio
  com orçamento (`continua: true`). Primeiro passo: confirmar que a resposta traz o documento do titular.
- Leitura do rodapé dos sites (PeeringDB `website` e domínios corporativos), com `robots.txt`, uma requisição por host e ≥ 1 s entre
  requisições; extração de CNPJ com dígito verificador válido e registro de redirecionamento de domínio.
- Arestas `titular_dominio` e `site_cnpj` entram no `grupo_id`.

**F5. Cálculos por grupo**
- Recalcular com o grupo novo: `mercado_grupos` (parcela e HHI), `/grupos/{id}/municipios`, `grupos_societarios_overview`, somas de
  crédito, sanções e contratos, rede e técnico.
- Toda soma traz `somas_fortes` e a contagem de membros por grau (seção 5.2).
- Corte de série por grupo na data da mudança, como os outros cortes de série.

**F6. Apresentação**
- **Página do grupo:** a tabela de composição lista todas as empresas do grupo.
  - Cada linha traz o tipo de ligação em texto ("participação societária", "mesma administração", "contato em comum na Anatel" e assim por
    diante) e o grau com selo: fato, forte ou provável, com símbolo e cor sem juízo e nome acessível.
  - Os ASNs ficam na linha do CNPJ que os registra.
  - O resumo do grupo diz quantas empresas estão por vínculo provável e quanto das somas depende delas.
  - "Como ler" explica cada tipo e cada grau.
- **Página da operadora:** a lista de ASNs vinculados com tipo e grau. A frase da síntese diz de onde vem o vínculo.
- **API:** `/grupos/{id}`, `/acessos/operadora/{cnpj}`, `operadoras` no `query` e `asn_detalhe` com `grau`, `tipo_ligacao` e
  `evidencias` (só o tipo da evidência, nunca o contato).
  - Aliases mantidos.
  - Contratos golden regravados conscientemente.
  - Classificação de acesso das rotas novas ou alteradas, conforme a seção 4 do AGENTS.md.
- **MCP:** `operadora_grupo`, `grupo_perfil` e `operadora_detalhe` com os mesmos campos; texto do guia.
- **Documentação:** catálogo, `docs/glossario-contagens.md`, `/metodologia`, `/privacidade` (texto do mantenedor) e CHANGELOG.

**F7. Medição contínua**
- O passo de avaliação roda a cada snapshot e grava as métricas em `data/ops/vinculos/`.
- Alerta (falha alta, código ≠ 0) se:
  - a precisão na referência cair abaixo do limite;
  - o maior componente crescer mais de X%;
  - a rotatividade semanal das arestas fortes passar de Y%.

### 6.1 O que pode andar em paralelo

As fases não precisam ser estritamente sequenciais. O que as amarra são quatro pontos:
- o módulo que monta o grupo (`sources/socios_grupos/enrich.py`), que F1 a F4 alteram;
- o formato dos dados (`grau`, `tipo_ligacao`, `evidencias`, `somas_fortes`), de que F5 e F6 dependem;
- a coleta mensal da Receita;
- a regra de só publicar grupo com o grau visível.

**Pré-requisito que destrava o paralelismo (F0, junto do conjunto de referência):**
- **Contrato de dados.** Fixar o esquema das arestas e dos membros (`tipo`, `grau`, `fonte`, `data`), o de `asns_vinculados` com `grupo`
  e o das somas com `somas_fortes`. Com ele, F5 e F6 podem trabalhar sobre o dataset sintético antes de o algoritmo existir.
- **Produtores e combinador.**
  - Cada família de sinal grava as suas arestas num arquivo próprio do normalizado (`summary/vinculos_<tipo>.json.gz`): societária,
    gestão e titular, contato, domínio e site.
  - Um único combinador aplica o grau, a guarda de fusão e o `grupo_id`.
  - Assim F1 a F4 deixam de disputar o mesmo arquivo, e cada produtor entra no combinador quando estiver pronto.

**Frentes paralelas, depois do contrato:**

| Frente | Fases | Depende de |
|---|---|---|
| A. Societária | F1 (universo do quadro, holding em profundidade 1, combinador, vínculo `grupo`) e depois F2 (gestão e titular) | F2 usa o quadro dos titulares de ASN que F1 passa a ler; é sequencial dentro da frente |
| B. Contatos | F3: coleta e gravação de contato em `receita_cnpj`, normalização e frequência; produtor de arestas | A coleta é independente. O produtor só entra no combinador depois de F1 |
| C. Domínio e site | F4: coletores do RDAP de domínio e dos sites | Independente. Convém começar cedo, porque a coleta em rodízio leva dias para cobrir os domínios |
| D. Cálculos e telas | F5 e F6 sobre o contrato e o dataset sintético | Só do contrato. A troca para o dado real acompanha cada integração |
| E. Medição | Avaliação (F0) e medição contínua (F7) | Pronta antes da primeira integração, porque é ela que aceita ou rejeita cada fase |

**O que precisa ser sequencial:**

1. **Integração no combinador:** primeiro a societária (F1), depois gestão e titular (F2), contato (F3) e domínio e site (F4). Cada
   entrada muda os grupos, e a medição só atribui o efeito a uma família se elas entrarem uma de cada vez.
2. **Calibração antes de grau:** os limites de raridade e as regras de grau do contato e do domínio dependem da amostra revisada. O
   produtor pode existir antes, mas só gera grau depois da calibração.
3. **Coleta da Receita:** as mudanças de `receita_socios` (F1) e de `receita_cnpj` (F3) devem chegar juntas antes da coleta mensal. Ambas
   leem a mesma pasta mensal (cerca de 7,5 GB). Se uma atrasar, ou se espera o mês seguinte ou se repete o download do mês com `--force`.
   Nos testes, a repetição deve ser feita no servidor de desenvolvimento.

**Implantações.** Duas entregas para a produção, não sete:

- **Entrega 1:** F0, F1 e as partes de F5 e F6 que mostram o grau e o vínculo `grupo`.
  - Os grupos ainda são só de participação, agora sobre o universo ampliado.
  - Já é a ação de maior prioridade (M5) e a de maior efeito na cobertura (camada B).
- **Entrega 2:** F2, F3 e F4, com F5 e F6 completas e o corte de série.
  - É a entrega em que o `grupo_id` muda de significado (M1).
  - Não deve ir para a produção em partes. Um grupo com vínculo de gestão ou de contato sem o grau visível contraria M2.

A coleta de F4, e a gravação de contato de F3, podem ir para a produção antes da entrega 2. Elas só acumulam dado no normalizado e não
mudam nada do que é publicado.

## 7. Como verificar a eficácia

### 7.1 Métricas e metas

| Métrica | Como medir | Meta |
|---|---|---|
| Precisão do grau forte | Amostra aleatória estratificada por tipo de evidência, 60 pares por estrato, revisada com fonte pública; intervalo de Wilson 95% | ≥ 0,95, com limite inferior ≥ 0,90 |
| Precisão do grau provável | Idem, 60 pares por estrato (o provável entra no grupo, M2) | ≥ 0,85, com limite inferior ≥ 0,75 |
| Peso do provável nas somas | Parcela dos assinantes e dos ASNs de cada grupo que vem de membro provável | Reportar; grupo com > 50% vindo de provável vai para a revisão |
| Contato fora do interno | Varredura de `published/`, das respostas da API e do MCP no dataset sintético com contatos plantados | Nenhuma ocorrência |
| Revocação na referência | Pares `vinculado` do conjunto de referência recuperados com grau forte ou provável | ≥ 0,80 (hoje: nenhum dos 30 no vínculo por CNPJ; Staynet e Ultra Net só aparecem na página do grupo) |
| Revocação dos vínculos curados | Rodar sem a tabela curada e ver se o algoritmo reencontra os vínculos curados que têm sinal no dado | Reportar; serve de controle |
| Falso positivo nos negativos | Pares `nao_vinculado` com grau forte | 0 |
| Cobertura | Raízes e acessos sem ASN, por faixa (≥ 1.000 e ≥ 5.000), antes e depois | De 118 CNPJs com ≥ 5.000 para ≤ 70; acessos sem ASN −30% |
| Integridade dos grupos | Maior componente, distribuição de tamanho e número de grupos que juntam marcas concorrentes conhecidas | Sem componente gigante nem fusão de concorrentes |
| Estabilidade | Jaccard das arestas fortes entre snapshots semanais; cada saída explicada por mudança no dado | ≥ 0,95 por semana |
| Curadoria | Entradas da tabela curada que o algoritmo passa a cobrir sozinho | Reportar |

A meta de cobertura é uma estimativa a partir da seção 2.2:
- a camada B sozinha alcança 44 das 118 raízes;
- as camadas C, F e F' alcançam até mais 36, que só contam depois de medida a precisão;
- a camada D não entra, porque é dominada por Starlink e Kore.

Ela deve ser recalculada depois da F0.

### 7.2 Procedimento

1. **Antes de cada fase:** `scripts/avaliar_vinculos.py` sobre 2026-11-29 com o código atual. Esta é a linha de base congelada.
2. **Depois de cada fase:**
   - reconstruir os normalizados de 2026-11-29 no servidor de desenvolvimento, nunca na produção, com `scripts/arandu-exclusivo.sh`;
   - rodar a avaliação e comparar com a linha de base;
   - rodar `scripts/replay.py` para as diferenças fora do escopo.
3. **Revisão humana da metodologia, não de cada resultado:**
   - a amostra estratificada da seção 7.1 calibra os limites de raridade, o N da guarda de componente e as regras de grau;
   - o rótulo e a fonte de cada par revisado vão para o conjunto de referência, que cresce a cada rodada.
4. **Testes automatizados:**
   - T1 e unitários: normalização de contato, raridade, casamento pelos dígitos do CPF, guarda de componente;
   - T2: os cenários sintéticos da F0, com ouros regravados e revisados;
   - T4 e T5: contratos de API e MCP;
   - privacidade: `tests/products/test_privacidade_pessoa_natural.py` estendido para conferir que nenhum nome de pessoa física, CPF,
     e-mail, telefone, endereço de rua ou CEP de titular sai em rota pública, no MCP ou em artefato publicado, com contatos sintéticos
     plantados no normalizado (inclusive de pessoa natural);
   - frontend: vitest do bloco de composição e da síntese, e acessibilidade dos selos novos.
5. **Critério de aceite por fase:** metas de precisão atendidas na amostra da fase e nenhum falso positivo forte nos negativos. Se uma meta
   falhar, o tipo de evidência volta a provável até nova calibração.

## 8. Riscos

- **Consultoria de ASN.** Muitas redes pequenas têm o ASN registrado e operado por uma consultoria, cujo domínio aparece no RDAP.
  - Na amostra de F', houve casos de domínio de terceiro com aparência de consultoria.
  - O limite de frequência mitiga, mas consultoria pequena com duas clientes passa.
  - Por isso `dominio_asn` sozinho é provável, nunca forte.
- **Contador, advogado, assessoria e consultoria de outorga.** Tratado na seção 5.4. Na amostra apareceram um e-mail gratuito
  compartilhado por duas empresas sem relação de nome e um e-mail de consultoria cujo domínio está em 20 raízes.
- **Família não é grupo.** Sobrenome em comum (como no caso Silvernet) é reforço, nunca prova.
- **Concentração de mercado.** Com M1 e M2, o HHI e as parcelas por grupo passam a depender de vínculos de contato e prováveis. Um falso
  vínculo entre dois provedores da mesma região soma as parcelas de concorrentes. Mitigação: `somas_fortes` ao lado de cada número, a meta
  de 0,85 para o provável, a guarda de fusão e a revisão dos grupos cuja soma depende mais do provável.
- **Contato gravado (M4).** O normalizado passa a ter contato de pessoa natural. Um vazamento por backup, cópia de `data/` ou artefato
  publicado por engano expõe dado pessoal. Mitigação: o teste de varredura, a retenção curta e nenhum campo de contato no esquema T3 do
  publicado.
- **Defasagem do quadro de sócios.** O quadro é mensal, e a outorga nova fica sem quadro até a coleta seguinte. A avaliação deve contar
  quantas raízes do SICI estão sem quadro e por quê.
- **Dado de agregador.** O relatório usou um agregador com divergências em relação ao dump oficial. O conjunto de referência só aceita fonte
  primária: o dump da Receita, a Anatel, o Registro.br ou documento da própria empresa.

## 9. Reprodutibilidade da medição

Os números das seções 2.1 e 2.2 vêm de scripts lidos na produção com
`ssh prod-arandu 'sudo -n -u arandu bash -lc "cd ~/arandu && python3 -"' < script.py`, sobre:
- `normalized/2026-11-29/summary/{receita_socios,anatel_scm,anatel_smp,anatel_stfc,anatel_seac,receita_cnpj,sici_acessos,registro_br,rdap_contatos}.json.gz`;
- `published/2026-11-29/grupos_societarios.json.gz`;
- a tabela curada da versão 2.2.88.

Na F0, a lógica deles vira o `scripts/avaliar_vinculos.py`, com testes. Até lá, os números deste plano são aproximações:
- "sem ASN" é medido por raiz e ignora o vínculo `estrangeiro`;
- a camada B não confere se o ASN do grupo é o mesmo apontado pelo relatório;
- as camadas C a F medem a existência de sinal, não a correção do vínculo.

## 10. Implementação e primeira medição com dado real (2026-12-01)

Branch `vinculos/plano`, sem integração na `main` nem implantação. A medição foi feita no servidor de desenvolvimento sobre uma cópia dos
normalizados de 2026-11-29, com a coleta da Receita refeita com o universo ampliado (dump 2026-11). Nada foi executado na produção.

### 10.1 O que foi feito

| Fase | Situação |
|---|---|
| Contrato e combinador (`core/vinculos.py`, `docs/vinculos-contrato.md`, `config/vinculos.yaml`) | feito |
| F0/F7: avaliação (`scripts/avaliar_vinculos.py`) e conjunto de referência (`tests/fixtures/vinculos/referencia.yaml`, rótulos pendentes de revisão) | feito |
| F1: quadro de sócios com titulares de ASN e holdings (segunda passada); grupo com membros sem outorga; ASN do grupo no CNPJ (vínculo `grupo`) | feito |
| F2: gestão (sem conselheiro de administração) e titular de empresário individual | feito |
| F3: contato e endereço da Receita gravados no normalizado (M4) e produtor de vínculos por contato | feito |
| F4: coletores do RDAP de domínio e do CNPJ nos sites, e produtor | feito, **sem coleta real** (rodízio diário em `arandu continuo`) |
| F5/F6: API, MCP e interface com grau, tipo de ligação e `somas_fortes` | feito; `somas_fortes` ainda não cobre crédito, sanções, contratos, HHI e `/grupos/{id}/municipios` |

### 10.2 Ajustes feitos depois da medição real

A primeira rodada real expôs falsos positivos que a revisão do plano não tinha previsto. Corrigidos:

1. **Empresas fora do universo:** os produtores enxergam todo o CNAE 61 da Receita; 8.526 de 11.149 grupos não tinham nenhuma operadora.
   Agora só entram arestas entre empresas do universo (outorgas, titulares de ASN e holdings com quadro lido).
2. **Filiais:** agência bancária dentro de tribunal e loja de rede dividiam endereço com outra empresa e formavam um grupo de 44 empresas
   com Banco do Brasil, Caixa, B3, Cielo e tribunais. Agora só a matriz da Receita gera sinal de contato.
3. **Reforço circular:** "mesmo município" não reforça mais um sinal de endereço.
4. **Conselheiro de administração (08 e 71):** deixa de formar vínculo de gestão (conselhos de S.A. de capital aberto).
   **Decisão a confirmar pelo mantenedor**, porque restringe o alcance de M3.
5. **Consultoria de ASN:** o domínio de contato do ASN sozinho só é provável quando é a marca das duas empresas.
6. **Domínio da própria marca:** usado só por empresas com a marca no nome, vale acima do limite de raridade.
7. **Normalização de contato unificada** (`core/contatos.py`) entre o coletor da Receita e o produtor.
8. **Titular de domínio:** forte só se o nome do domínio está no nome de uma das duas empresas.

### 10.3 Resultado (2026-11-29, dado real, servidor de desenvolvimento)

| Métrica | Antes | Depois | Meta |
|---|---|---|---|
| CNPJs com ≥ 5.000 acessos sem ASN | 118 | 39 (44 só com fortes) | ≤ 70 |
| Raízes com ≥ 1.000 acessos sem ASN | 829 | 541 | — |
| Acessos em raízes sem ASN | 5,82 milhões | 3,88 milhões (−33%) | −30% |
| Revocação nos 16 pares confirmados do relatório | 0,12 | 0,75 (todos fortes) | ≥ 0,80 |
| Revocação nos 13 prováveis do relatório | 0 | 0,31 | — |
| Falsos positivos fortes nos 6 negativos | — | 0 | 0 |
| Grupos | — | 1.906 (5.424 raízes; 23 sem operadora) | — |
| Maior grupo | — | 35 empresas (32 fortes), por participação societária | sem gigante |
| Grupos com mais de 50% do total vindo de membros prováveis | — | 124 | revisar |

Pares confirmados que ainda faltam:

- **Redfox:** o domínio está em 28 empresas na Receita. O site do ASN publica o CNPJ do grupo, então a F4 deve pegar o caso quando o rodízio
  chegar a esse domínio.
- **Lexcom:** sem sócio em comum no dump oficial, nem por meio da holding. O telefone em comum é frequente demais na Receita.
- **Fibercom:** a razão social do empresário individual abrevia o nome e tem sufixo.
- **Nobre:** só há e-mail gratuito em comum.

### 10.4 Pendências

- **Precisão:** a amostra estratificada (307 pares, 11 estratos, semente 20261201) precisa de revisão humana na coluna `revisao`. Só ela
  mede a precisão dos graus.
  - Leitura rápida: gestão e titular parecem plausíveis.
  - O contato provável é dominado por pares de empresários individuais com o mesmo e-mail e telefone na Receita, possivelmente da mesma
    família. Esse estrato decide se o grau provável pode continuar entrando no grupo (M2).
- **Memória da coleta da Receita (resolvido em 2026-12-01):** os 728 mil estabelecimentos em dicts ocupavam 1,4 GiB, e qualquer leitor do
  `receita_cnpj.json.gz` com contato chegava a 3,1 GiB só para abri-lo. Agora o contato vai para `receita_cnpj_contatos.json.gz` (lido só
  por `vinculos_contato`) e o recorte fica em texto JSON durante a coleta. Medido no dev com o dump de 2026-11 e teto de 3 GiB: coleta com
  pico de 1,5 GiB no processo (o cgroup chega a 3 GiB pelo cache dos ZIPs baixados, que o kernel recupera), `vinculos_contato` com 2,2 GiB,
  e o cadastro sem contato abre com ~1,9 GiB (simulado). O mesmo dump deu 42.044 arestas de contato contra 42.065 antes: as diferenças
  (0,2%, quase todas indício) vêm do DDD inválido descartado e do sketch, cujo hash é sorteado por processo.
- **Tempo da coleta da Receita:** a do cadastro levou 68 minutos no servidor de desenvolvimento.
- **F4:** os coletores precisam rodar algumas semanas em `arandu continuo` para cobrir os domínios corporativos.
- **`/privacidade`:** precisa do texto do mantenedor sobre o contato gravado (M4).
- **Integração na `main`:** versão, CHANGELOG e tag, e depois implantação com `restart-safe.sh`.
