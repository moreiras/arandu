# sites_cnpj — página inicial e robots.txt de sites (SINTÉTICO)

Arquivos **inventados** no formato de um site de provedor: o CNPJ aparece no rodapé formatado, junto de um CNPJ de dígito verificador inválido (descartado) e de um
número de 14 dígitos soltos (protocolo) que não deve ser lido como CNPJ. CNPJs fictícios com DV válido (`11.111.111/0001-91`, `22.222.222/0001-91`).

- `pagina_rodape.html`: página com dois CNPJs válidos, um inválido e 14 dígitos soltos sem a palavra "CNPJ".
- `robots_livre.txt`: só `/privado/` proibido (a página inicial é livre).
- `robots_proibe.txt`: `Disallow: /`.

Nenhuma página real foi gravada; redirecionamentos, 404, timeouts e limites de bytes são simulados nos testes (respx).
