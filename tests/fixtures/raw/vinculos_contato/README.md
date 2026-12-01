# vinculos_contato — entradas do produtor de vínculos por contato

Amostra **SINTÉTICA**: empresas, e-mails, telefones e endereços inventados, no formato normalizado das fontes de entrada (`anatel_scm`,
`receita_cnpj`, `registro_br`, `rdap_contatos`, `peeringdb_contacts`, `peeringdb_networks`, `sici_acessos`), em JSON simples; o teste
(`tests/sources/test_t1_vinculos_contato.py`) as grava em `.json.gz` num diretório temporário. Nada vem de dado real nem de pessoa física.

Cada grupo de raízes de CNPJ (prefixo comum) exercita uma regra do plano 5.4: 1 e-mail raro em comum; 2 consultoria com o domínio em 5
raízes; 3 e-mail raro com domínio frequente; 4 e-mail gratuito igual; 5 domínio que não bate com o nome; 6, 61 e 62 graus forte e não forte;
7 termo de escritório; 8 frequência na Receita acima do limite; 9, 91 e 92 domínio do ASN (RDAP, PeeringDB, e com telefone); 10 município como
reforço; 11 endereço; 12 contato sem reforço. O gerador não está no repositório: o conteúdo é o que está nos arquivos.
