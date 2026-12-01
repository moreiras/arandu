# rdap_dominios — respostas do RDAP do Registro.br para `domain` (SINTÉTICO)

Origem do formato: `https://rdap.registro.br/domain/{dominio}` (RDAP, RFC 9083), conferido em 2026-12-01 com `nic.br` e `registro.br`, só nos NOMES das
chaves e dos papéis; nenhum valor da resposta real foi copiado. Os `.json` desta pasta são **inventados**: domínios de fantasia, CNPJ com dígito verificador
válido mas fictício (`11.111.111/0001-91`), CPF fictício, nomes e e-mails em `example` (RFC 2606).

Forma real: o titular é a entidade com `roles: ["registrant"]`, cujo `handle` são os dígitos do documento; `publicIds` traz `{"type": "cnpj", "identifier": "NN.NNN.NNN/NNNN-NN"}`
(pessoa jurídica) ou o tipo de CPF (pessoa física). A entidade administrativa vem aninhada no `registrant`; o técnico, no topo.

- `domain_pj.json`: titular pessoa jurídica com CNPJ.
- `domain_pf.json`: titular pessoa física (CPF). O coletor NÃO grava o documento.
- `domain_incompleto.json`: sem a entidade `registrant` (resposta incompleta; não vale como leitura).

A 404, o 429 e a conexão derrubada são simulados nos testes (respx). Nada de dado pessoal real.
