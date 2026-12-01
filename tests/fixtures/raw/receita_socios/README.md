# receita_socios — dump CNPJ da Receita Federal (Socios*.zip)
Origem: https://arquivos.receitafederal.gov.br (compartilhamento Nextcloud, WebDAV), arquivos `Socios0.zip…`.
O dump real traz nomes de pessoas físicas; **esta amostra é SINTÉTICA** (nomes fictícios, CPFs mascarados à
maneira da RFB) e segue o layout documentado em cnpj-metadados.pdf: CSV `;`-delimitado, latin-1, sem cabeçalho,
11 colunas. Os CNPJs básicos 19438160, 17131007 e 18362941 são os das outorgas de `anatel_outorgas`.
Há 1 linha de empresa fora da base e 1 linha malformada para exercitar o filtro.

Linhas de holdings (profundidade 1): 31313131 é titular de ASN no Registro.br (não está nas outorgas) e tem um sócio PJ, 11222333 (fora do alvo, também sócio PJ de
17131007), que por sua vez tem como sócios um PF e um PJ, 77777777 (profundidade 2: nunca entra). 18362941 tem um sócio PJ que já está no alvo (não é holding nova).
Tudo inventado; os CNPJs não têm dígito verificador válido.
