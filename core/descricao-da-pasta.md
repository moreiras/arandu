# core/ — núcleo compartilhado

> Licença: AGPL-3.0-or-later — Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit

Código usado por mais de uma camada (coleta, produtos, publicação, API, MCP). Não importa `api`, `mcp_server` nem `products`: as
regras de camada estão em `.importlinter` e a ligação por referência entre camadas em `plugins.py`.

## Infraestrutura

| Arquivo | Papel |
|---|---|
| `common.py` | Utilitários de todo o pipeline: caminhos de `data/`, logging, YAML, JSON gzip, `app_version()` (lê `VERSION`) e o bruto do LG por data de origem (`raw_bgp_ixp`). |
| `site.py` | Identidade pública do site (nome, URL, esquema de URI do MCP, prefixo dos arquivos baixados, endereço do código-fonte), lida do `.env`; `com_identidade` troca o marcador "Arandurapé" na saída. |
| `telnet.py` | Cliente Telnet assíncrono dos looking glasses do IX.br. |
| `layout.py` | Leitura de `published/<data>/` nos dois formatos (`layout_version` 1 e 2, compactado). |
| `autocontido.py` | Snapshot autocontido: caminhos e formatos de `published/<data>/interno/` (rotas enxutas dos PTTs, índices, cadastro, índice de pessoa natural, contatos, eventos de IPv4, base de IP), o que a API e o MCP leem em tempo de execução. |
| `integridade.py` | Checksums dos artefatos publicados: o manifesto cobre tudo o que está em `published/<data>/`. |
| `zip_membros.py` | Membros de um ZIP pelo nome do arquivo, em qualquer subpasta (os ZIPs de dados abertos da Anatel passaram a usar pastas). |
| `zip_remoto.py` | Um membro de um ZIP remoto por HTTP `Range`: lê o índice pela cauda e baixa só o membro escolhido (microdados do Cetic.br). |
| `intermediarios.py` | Entregas entre produtos do build, em `build/<data>/intermediarios/`. |
| `compose.py` | Fragmentos e montagem (`compose`) do documento de ASN: um bloco novo exige só um produto novo. |
| `chaves_registro.py` | Nomes das contagens do Registro.br no resumo, no manifesto e no detalhe do snapshot: `registro_br_*` e, ao lado, `m3_*` (nome mantido por compatibilidade); a API completa o par que faltar. |
| `jsonio.py` | Leitura tolerante de JSON dos artefatos de build (ausente ou ilegível devolve o padrão). |
| `rov_faixas.py` | Faixas do ROV medido pelo APNIC por ASN e mínimo de amostras: regra única do produto `seguranca` e do Mapa Explorer. |
| `colunar.py` | Tabela colunar de um arquivo só, lida por `mmap`, para coleções grandes (`maps/global_prefixes.col`). |
| `ixp_coleta.py` | Estado da coleta de um PTT por família (`ok`, `vazia`: o looking glass respondeu com a tabela vazia, `missing`) e `status` do PTT, comum ao índice publicado, à API e ao MCP. |
| `ixp_geo.py` | Camada de prefixos de um PTT no mapa (rotas do LG geolocalizadas e agregadas por cidade): calculada pelo pipeline em `maps/ixp_prefixes/` e lida pela API, que só calcula na hora se o arquivo faltar. |
| `plugins.py` | Ligação por referência entre camadas: a camada de serviço não importa `products`. |
| `capacidades.py` | Capacidades declaradas em `serve/capabilities/<entidade>.yaml`: o que cada entidade oferece, escrito uma vez. |
| `cobertura.py` | Matriz de cobertura API × MCP × interface: toda rota de dados existe, ou tem justificativa, no MCP e na interface (`docs/cobertura.md`). |
| `em_operacao.py` | Regra única de "em operação" da outorga SCM (SICI fixo ou usuários APNIC na raiz do CNPJ): classificação e contagem. |
| `consulta_outorgas.py` | Consulta às outorgas, comum à REST e ao MCP gerados das capacidades. |
| `rodizio.py` | Peças comuns da coleta em rodízio: fontes que não cabem numa execução e cobrem o universo ao longo dos dias. |
| `vigia_diretorios.py` | Vigia dos diretórios do Registro.br e do LACNIC: arquivo novo, padrão de nome novo e mudança de cabeçalho. |
| `xlsx_leve.py` | Leitor mínimo de XLSX só com a biblioteca padrão. |
| `geo.py` | Funções geográficas (distância haversine e afins), usadas pelo `Store`, pela consulta e pelos alertas. |
| `geoip.py` | Leitura da base de geolocalização por IP (DB-IP City Lite). |
| `cpf.py` | Máscara do CPF embutido em nomes empresariais e remoção de sócios pessoa física. |
| `dominios.py` | Domínios e CNPJ dos sinais de vínculo: DV do CNPJ, extração de CNPJ de texto, domínio registrável e universo de domínios corporativos. |
| `pessoa_natural.py` | Pessoa natural (EI e MEI, D1): critério pela natureza jurídica, nome fantasia ou rótulo no lugar do nome civil, ponto no centróide do município; índice do snapshot e percurso aplicado na publicação, na leitura e na saída. |
| `universo_telecom.py` | Universo de CNPJs (raiz de 8 dígitos) de telecom: outorgas, SICI e recorte da Receita. |
| `outorgas.py` | Registro dos serviços de outorga da Anatel (SCM, SMP, STFC, SeAC): a única lista, da qual coleta, publicação, API e manifesto derivam. |
| `marcas.py` | Ligação marca → raiz do CNPJ (`config/curada_marcas_operadoras.yaml`). |
| `ixp_peers.py` | Estatísticas por peer direto de um PTT. |
| `prontidao_agregado.py` | Agregação do índice de prontidão em segurança de roteamento: por grupo de ASNs, classes, média ponderada e cobertura dos pilares. |

## Regras de leitura de fontes

Formato de arquivo e recorte de cada fonte, compartilhados pelo coletor (`sources/`) e pelo produto (`products/`):

| Arquivo | Fonte |
|---|---|
| `cetic.py`, `cetic_microdados.py` | Pesquisas TIC do Cetic.br (tabelas oficiais; estimativas por UF a partir dos microdados, com erro-padrão por réplicas). |
| `consumidor.py` | Consumidor.gov.br (arquivo mensal de reclamações finalizadas). |
| `reclamacoes.py`, `rqual.py` | Reclamações e indicadores de qualidade (RQUAL) da Anatel. |
| `erbs.py` | Estações do SMP licenciadas na Anatel (uma linha por estação). |
| `fust.py`, `multas.py`, `pdff.py`, `satelites.py` | FUST, multas constituídas, atribuição de faixas (PDFF) e satélites, da Anatel. |
| `financiamento.py` | BNDES e sanções da CGU (CEIS e CNEP). |
| `receita_cnpj.py` | Dados abertos do CNPJ da Receita Federal. |
| `siasg.py` | Contratos públicos (Compras.gov.br). |
| `contratos_classes.py` | Classificação por regras do objeto das contratações públicas (`config/contratos_classes.yaml`): classe, classes e marcadores; medição por universo (contratos do Compras.gov.br, editais do PNCP). |
| `pncp.py` | PNCP (API de consulta): constantes, domínios (modalidade, esfera, poder, situação) e o registro de lista branca de uma contratação. |
| `licitacoes_abertas.py` | Documento das licitações de telecom com propostas em aberto, montado do normalizado de `pncp_contratacoes`; usado pelo coletor (estado atual em `cache/`) e pelo produto (snapshot). |
| `siasg_precos.py` | Preços homologados do módulo de pesquisa de preço do Compras.gov.br: parâmetros (`config/siasg_precos.yaml`), lista branca do item, `idCompra` e modalidade. |
| `precos_servicos.py` | Extração por regras do preço por Mbps por mês de um item de compra (`config/precos_servicos.yaml`): capacidade, papel da quantidade, mensalidade, classe e motivo do descarte. |
| `ipv4_listas.py`, `listas_numeracao.py`, `ipv4_eventos.py` | Listas de numeração do Registro.br e do LACNIC (transferências, recuperação, `delegated-extended`) e o diff diário em eventos do IPv4. |
| `ipv4_subasignacao.py` | Sub-asignações de IPv4: adaptador com esquema **hipotético**, pronto e desativado até a fonte existir. |
| `irr.py` | Dumps de IRR (RPSL): `route`/`route6` e `aut-num` dos ASNs brasileiros, em fluxo. |
| `ixbr_communities.py` | Communities do IX.br pelo dicionário do Alice-LG. |
| `ixbr_trafego.py` | Tráfego semanal dos PTTs lido do gráfico PNG do RRDtool: legenda por gabarito de glifos (sem OCR) e p95 estimado pela altura das colunas. |
| `manrs.py` | Participantes do MANRS. |
| `moas.py` | MOAS: definição, "como ler", limites e o motivo quando não medido; o que a API e o MCP servem da análise de roteamento e do resumo em cada snapshot. |
| `ooni.py` | Medições do OONI: classificação e agregação por ASN. |
| `radar.py` | Cloudflare Radar (formatos da API v4). |
| `shodan.py` | Shodan: constantes e classes de risco. |
| `spoofer.py` | CAIDA Spoofer: agregados por ASN, sem o endereço do cliente. |

## Subpastas

| Pasta | Papel |
|---|---|
| `catalog/` | Esquema (`schema.py`), carregador e validador (`loader.py`) e cobertura do dicionário de dados (`coverage.py`) do catálogo; os YAML ficam em `catalog/` na raiz. |
| `store/` | Armazém de versões de fonte em `data/sources/<id>/<as_of>/`: registro e resolução de versões (`versions.py`), ponte com o catálogo (`fontes.py`), bloco `sources[]` do manifesto (`manifesto.py`) e índice dos snapshots anteriores ao armazém (`legado.py`). |
