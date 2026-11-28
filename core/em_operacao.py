# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Regra única de "em operação" para uma outorga SCM (resultado inferido, não declarado).

Um CNPJ com outorga SCM está em operação se (i) declarou acessos fixos ao SICI (Anatel) no mês de referência, ou (ii) algum ASN brasileiro cuja
raiz de CNPJ (8 primeiros dígitos, Registro.br) é a mesma tem usuários medidos pelo APNIC Labs (`apnic_users` > 0). O critério (ii) pega o
provedor que opera e não declarou; a raiz inclui filiais, e o ASN pode estar no CNPJ de outra filial. Quem calcula, filtra e conta usa só
`classificar`: a lista, o filtro "apenas em operação", o cartão da página e o resumo de provedores ativos do snapshot.

Só vale para o SCM. O APNIC mede usuários de acesso à Internet por ASN, sem separar serviço: aplicado ao SMP, ao STFC ou ao SeAC atribuiria à
outorga um tráfego que pode ser de outro serviço do mesmo CNPJ (as operadoras móveis já declaram ao SICI móvel, que continua sendo o critério delas)."""
from __future__ import annotations

from typing import Optional

TAMANHO_RAIZ = 8

# Rótulos do recorte, na ordem de leitura. `nenhum` = fora de operação pelos dois critérios.
SICI, APNIC, AMBOS, NENHUM = "sici", "apnic", "ambos", "nenhum"
RECORTES = (SICI, APNIC, AMBOS, NENHUM)

TEXTO_CRITERIOS = (
    "Em operação (inferido) é o CNPJ com outorga SCM que declarou acessos fixos ao SICI no mês de referência, ou cujo ASN brasileiro de mesma raiz de CNPJ "
    "(8 primeiros dígitos, Registro.br) tem usuários medidos pelo APNIC Labs. Quem não declara ao SICI e não tem ASN com usuários medidos fica de fora, "
    "mas pode operar: o APNIC mede só quem tem ASN próprio e tráfego observável na amostra."
)


def raiz_cnpj(cnpj: Optional[str]) -> str:
    """Os 8 primeiros dígitos do CNPJ (a raiz que agrupa matriz e filiais); vazio se o CNPJ não tem 8 dígitos."""
    digitos = "".join(c for c in (cnpj or "") if c.isdigit())
    return digitos[:TAMANHO_RAIZ] if len(digitos) >= TAMANHO_RAIZ else ""


def classificar(declarou_sici: bool, usuarios_apnic_na_raiz: int) -> dict:
    """`{em_operacao, recorte}`: `recorte` diz qual critério vale (`sici`, `apnic`, `ambos` ou `nenhum`)."""
    por_apnic = (usuarios_apnic_na_raiz or 0) > 0
    recorte = AMBOS if declarou_sici and por_apnic else SICI if declarou_sici else APNIC if por_apnic else NENHUM
    return {"em_operacao": recorte != NENHUM, "recorte": recorte}


def contar(recortes) -> dict:
    """Contagem por recorte de uma lista de `recorte`: `total` (em operação), `so_sici`, `so_apnic`, `ambos` e `fora`."""
    n = {r: 0 for r in RECORTES}
    for r in recortes:
        n[r] += 1
    return {"total": n[SICI] + n[APNIC] + n[AMBOS], "so_sici": n[SICI], "so_apnic": n[APNIC], "ambos": n[AMBOS], "fora": n[NENHUM]}
