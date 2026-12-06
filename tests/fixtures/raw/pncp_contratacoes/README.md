# pncp_contratacoes — respostas da API de consulta do PNCP (SINTÉTICO)

Origem do formato: `https://pncp.gov.br/api/consulta/v1/contratacoes/publicacao` e `/contratacoes/proposta`, conferido em 2026-12-06 no documento OpenAPI público
(`/api/consulta/v3/api-docs`) e em respostas reais lidas só para conferir nomes, tipos e o envelope (`data`, `totalRegistros`, `totalPaginas`, `numeroPagina`,
`paginasRestantes`, `empty`; HTTP 204 sem corpo quando não há registros; erro 500 com `path`, `message`, `error`, `timestamp`, `status`).

Os `.json` desta pasta são **inventados**: órgãos ("MUNICIPIO FICTICIO DE EXEMPLO"), CNPJs fictícios (raízes 11222333, 44555666 e 77888999), municípios e códigos
IBGE inexistentes (prefixo 99 depois da UF), objetos, valores, datas e links (`compras.exemplo.invalid`). Nenhum `usuarioNome`, `informacaoComplementar`, número de processo
ou nome de pessoa real: esses campos levam textos fictícios justamente para o teste verificar que nunca chegam ao normalizado. Nada do portal foi copiado.

Cobrem: duas páginas de publicação (telecom com valor estimado zero, link com esquema `ftp:`, suspensa, e dois objetos fora de telecom), uma página da consulta de propostas
em aberto de uma UF (divulgada com link `javascript:`, revogada, anulada, encerramento já passado e um objeto fora de telecom), uma página da consulta nacional de uma
modalidade e o corpo de um erro 500. Os testes montam, sobre elas, 204, 500 com queda para UF a UF, 429, prazo total esgotado e retomada do rodízio
(`tests/sources/test_t1_pncp_contratacoes.py`).

Gerados por um script de uma vez (não versionado); para mudar, edite os `.json` à mão mantendo os nomes de campo da API.
Licença dos dados reais: a avaliação está em `catalog/sources/pncp_contratacoes.yaml` (`licenca` e `nota`).
