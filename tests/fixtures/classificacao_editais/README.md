# Gabarito de classificação do objeto de editais do PNCP (todo tipo de contratação)

`desenvolvimento.json` e `teste.json`: 203 objetos reais cada, rotulados por leitura, para medir `core/contratos_classes.py`
(`config/contratos_classes.yaml`) fora do universo em que ele foi escrito (contratos de fornecedores de telecomunicações, gabarito em
`tests/fixtures/classificacao_contratos/`). Campos: `id` (número de controle do PNCP), `estrato`, `modalidade`, `esfera`, `uf`, `objeto`,
`classe`, `classes` (a principal primeiro), `marcadores` e `duvida` (observação do rotulador, quando houve).

- **Origem:** objetos (`objetoCompra`) de contratações publicadas no PNCP (dado público, Lei 14.133), lidos da API de consulta
  (`/contratacoes/publicacao` e `/contratacoes/proposta`) em 2026-12-06, mais 2 do normalizado de `pncp_contratacoes` da mesma data. Rotulado em 2026-12-06. Universo: 2.751 contratações distintas por número de
  controle, de todas as modalidades lidas e de todas as esferas (municipal 1.392, estadual 600, federal 585, não informada 160, distrital 14).
- **Estratos e sorteio** (`random.seed(20261206)`), disjuntos:

  | estrato | população | no gabarito (dev + teste) |
  |---|---:|---:|
  | `previsto_telecom`: o que a regra da versão 1 do método marcava como telecom (censo) | 111 | 110 (55 + 55) |
  | `vizinho`: previsto fora, mas com termo vizinho de telecom no texto (internet, link, rede, dados, fibra, telefon, rádio, satélite, Wi-Fi, nuvem, data center, chip, celular, cabeamento e outros) | 235 | 146 (73 + 73) |
  | `aleatorio`: o resto | 2.405 | 150 (75 + 75) |

  A amostra é enriquecida: medida bruta sobre ela não é taxa na população. `scripts/avaliar_classes_editais.py` dá as medidas brutas e a
  estimativa ponderada pela população dos estratos. A divisão entre desenvolvimento e teste agrupou os objetos por (estrato, classe
  rotulada), embaralhou com a mesma semente e os distribuiu alternadamente.
- **Exclusão:** 9 objetos que citavam nome de pessoa física (hospital, escola, prédio ou rua com nome de pessoa, um paciente) ficaram de fora;
  nome de município e marca comercial não contaram. Conferido por script que nenhum objeto traz CPF, e-mail ou telefone (os números longos
  que restam são de processo administrativo).
- **Rotulagem:** por leitura feita por um modelo de linguagem, objeto a objeto, sem a previsão do classificador e em ordem embaralhada.
  **Não é revisão humana.** 59 objetos têm `duvida`. Depois da rotulagem, 30 rótulos sorteados foram relidos (uma correção).
- **Uso:** as regras da versão 2 foram ajustadas só com `desenvolvimento.json`. `teste.json` só mede; a medição publicada está em
  `config/contratos_classes.yaml` (`avaliacao.editais`). Medida sobre `desenvolvimento.json` não é precisão do método.

## Critério

A classe é a do **serviço de telecomunicações contratado**; num pacote, a principal é o primeiro serviço mencionado ou o predominante. Onde o
gabarito de contratos não decide ou oscila, valem estas decisões (o classificador segue este gabarito quando os dois divergem):

- Software, SaaS, licenças e sistema acessado pela Internet ou "em nuvem" são `fora_telecom`, inclusive correio eletrônico institucional em
  nuvem. `nuvem_datacenter` fica para IaaS, PaaS, colocation, servidor em data center externo e computação em nuvem genérica.
- Data center físico (compra, climatização, manutenção predial ou elétrica, cabeamento) é `fora_telecom`.
- Cabeamento estruturado e rede local (LAN, Wi-Fi, switches, pontos de acesso, OLT), na compra, instalação ou manutenção, são `fora_telecom`.
- Compra de equipamento (rádios, aparelhos telefônicos, smartphones, TVs, GPS, câmeras, firewall) é `fora_telecom`. Locação, implantação ou
  manutenção de sistema de radiocomunicação é `outros_telecom`.
- PABX virtual, tronco SIP, STFC, locação de PABX e software IPBX são `telefonia_fixa`; manutenção de centrais e de cabeamento telefônico é
  `outros_telecom`; "serviços de telefonia" sem tipo é `telefonia_fixa`. Telemarketing é `fora_telecom`.
- Videomonitoramento, CFTV, telemedicina e compra de dados anonimizados de telefonia móvel são `fora_telecom`; o link que interliga câmeras é
  conectividade. `seguranca_ddos` é proteção de borda ou anti-DDoS como serviço; SOC e firewall comprado ficam fora.

Avaliação: `python scripts/avaliar_classes_editais.py tests/fixtures/classificacao_editais/teste.json` (`--json` para JSON).
