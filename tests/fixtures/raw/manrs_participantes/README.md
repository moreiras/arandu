# manrs_participantes — tabela de participantes (SINTÉTICA)

Duas amostras **sintéticas**, uma por formato da tabela real de `https://manrs.org/netops/participants/`. Não há cópia da tabela real (termos do MANRS: só divulgação agregada) nem dado pessoal.
As duas têm as mesmas seis organizações, com nomes fictícios e ASNs de documentação (64500–64504, 64998–64999) ou de terceiros (AS15169, AS3356): uma com entidade HTML no nome, uma com dois ASNs,
uma mista (BR e US), uma estrangeira e uma sem dados.

- `participantes-2026-11.sample.html`: formato desde o redesenho do site (visto em 2026-11-29). Tabela sem `id` (`<table class="w-full min-w-[56rem] …">`), legenda só "Network Operator participants"
  (sem data de medição), cabeçalho com `data-label` (`Organization`, `Approved`, `Areas served`, `ASNs`, `Action 1: Filtering`, `Action 2: Anti-spoofing`, `Action 3: Coordination`, `Action 4: IRR`,
  `Action 4: RPKI`) e cada célula com `data-value` e `data-csv`. Nas ações, `data-csv` vale `Yes` (marca), vazio ("– No"), `No data` ou `NN%`; o RPKI pode vir `0%`, que é medida, não "não". A marcação
  (classes, ícone SVG, `sr-only`) copia a da página real; os valores são inventados. O nome da 5ª organização tem `&quot;` e o da 1ª `&amp;`; a 6ª tem a lista de ASNs com vírgula no fim, como acontece na real.
- `participantes.sample.html`: formato até 2026-11-10 (medido em 2026-11-03): `<table id="participant-table">`, legenda "Data last measured", colunas `org-name`, `date-approved` com `data-sort` em
  epoch, `areas`, `asns` (lista separada por vírgula), `action-1..4`. As células de ação variam como no site: visto (`hidden` 1), `hidden` 0, percentual com classe (`ready`/`lagging`), `No data` e, na
  ação 4, `irr` e `rpki`. Mantida porque o parser ainda lê esse formato para reprocessar brutos antigos.
