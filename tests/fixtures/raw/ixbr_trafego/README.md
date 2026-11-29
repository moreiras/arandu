# ixbr_trafego — gráficos semanais de tráfego agregado (REAIS)

Coletados em 2026-11-28 e 2026-11-29 de `https://old.ix.br/trafego/agregado/{code}` (gráfico `agregado_bps-weekly.png`), sem alteração.
São gráficos públicos do IX.br, sem dado pessoal. O texto da legenda de cada um foi conferido por uma pessoa olhando a imagem.

| Arquivo | Variante | Legenda (Maximum / Average / Current) | Papel |
|---|---|---|---|
| `se_semanal.png` | RGBA 497 × 170, legenda em uma linha | 14.26 / 5.99 / 10.79 Gbps | treino do gabarito |
| `pr_semanal.png` | RGB 497 × 187, legenda em duas linhas, avanço fracionário | 1.03 Tbps / 555.27 Gbps / 805.75 Gbps | treino do gabarito |
| `ap_semanal.png` | RGB 497 × 165, fonte menor | 29.36 / 2.24 / 1.18 Mbps | treino do gabarito; p95 descartado pela conferência da média |
| `rao_semanal.png` | RGB 497 × 165, fonte menor | 9.37 / 4.94 / 7.84 Gbps | treino do gabarito |
| `bel_semanal.png` | RGBA 497 × 170 | 62.96 / 22.98 / 52.80 Gbps | **controle**: fora do treino |
| `the_semanal.png` | RGBA 497 × 187, legenda em duas linhas | 44.56 / 15.56 / 40.29 Gbps | **controle**: fora do treino |

`agregado_se.html` é **reconstruída**: só as linhas `<IMG SRC=…agregado_bps-…png>` da página real de Aracaju (2026-11-28), num HTML mínimo. Cada período tem um código
próprio no caminho; o coletor só usa o semanal.

O gabarito de glifos (`config/ixbr_trafego_glifos.json`) foi montado com `python -m sources.ixbr_trafego.collect --treinar` a partir dos quatro gráficos de treino acima
e de outros oito gráficos (df, ba e cac semanais; pr diário, mensal e anual; rao e ap mensais), só para completar os glifos de cada variante: a fonte da legenda
é a mesma em todos os períodos. Os anuais de rao e ap não servem ao treino (o eixo de meses fica colado à legenda).
