# Gabarito de classificação do objeto das contratações (`siasg_contratos`)

`desenvolvimento.json`: 157 objetos reais, rotulados à mão, usados para escrever e ajustar as regras de `core/contratos_classes.py`
(`config/contratos_classes.yaml`). Campos: `id`, `estrato` (`aleatorio` ou `enriquecido`), `objeto`, `classe`, `classes`, `marcadores`,
`capacidade` e `duvida` (observação do rotulador, quando houve).

- **Origem:** objetos de contratações do Compras.gov.br (dado público, Lei 14.133), lidos no normalizado de 2026-12-01 do ambiente de
  desenvolvimento (`siasg_contratos.json.gz`).
- **Sorteio:** 220 objetos aleatórios mais 100 enriquecidos por termos de classes raras, com semente fixa, divididos em desenvolvimento e
  teste por estrato e classe. A metade de teste (`teste.json`) foi mantida fora do alcance de quem escreveu as regras e só entrou no repositório depois da medição: ela não deve orientar regra nenhuma, só medir. A medição publicada está em `config/contratos_classes.yaml` (`avaliacao`).
- **Rotulagem:** por leitura feita por um modelo de linguagem, em sessão separada do classificador e sem regras. Não é revisão humana.
- **Exclusão:** 14 objetos que citavam nome de pessoa ficaram de fora.
- **Truncamento:** alguns objetos estão truncados em 300 caracteres (terminam em "…"), como saem na publicação.

Avaliação: `python scripts/avaliar_classes_contratos.py tests/fixtures/classificacao_contratos/desenvolvimento.json` (`--json` para JSON).
Medida sobre este arquivo não é precisão do método, porque as regras foram ajustadas a ele.
