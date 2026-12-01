# sources/vinculos_contato/ — vínculos entre empresas por contato em comum

> Licença: AGPL-3.0-or-later — Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit

Produtor de arestas `contato` e `dominio` entre raízes de CNPJ para o combinador `sources.socios_grupos` (contrato em `core/vinculos.py` e
`docs/vinculos-contrato.md`; plano, seção 5.4, em `plano-melhoria-vinculos.md`; parâmetros em `config/vinculos.yaml`, seções `contato` e
`dominio`).

- `enrich.py`: lê e-mail, telefone, endereço e município (Anatel, Receita), contatos RDAP e PeeringDB e o site da rede; aplica raridade no
  universo, frequência na Receita inteira, coerência entre domínio e nome, e-mail gratuito e termos de escritório; grava
  `normalized/{date}/summary/vinculos_contato.json.gz` e o arquivo interno `contatos_frequentes.json.gz` (revisão; nunca publicado).
  `python -m sources.vinculos_contato.enrich --date AAAA-MM-DD`.

As arestas levam só tipo, fonte, data e frequência da evidência: o valor do contato nunca é gravado nelas. Entradas ausentes não são erro;
sem nenhuma, o produtor grava lista vazia e avisa. Teste: `tests/sources/test_t1_vinculos_contato.py`.
