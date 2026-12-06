# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Licitações do PNCP (fonte `pncp_contratacoes`) no dataset sintético: o normalizado de uma rodada da trilha contínua.

Os registros nascem no formato da API de consulta (`orgaoEntidade`, `unidadeOrgao`, `objetoCompra`…) e passam pelo mesmo `core.pncp.registro_compacto` e pelo mesmo
classificador que o coletor usa. Há uma contratação de cada classe de telecom, em UFs e esferas variadas, e os casos que NÃO entram na lista: suspensa (vai para
`suspensas`), revogada, anulada, encerramento já passado, sem data de encerramento e ausente da consulta de propostas em aberto. Valor estimado zero (vira ausente) e
link de origem inválido também estão plantados. Órgãos, CNPJs, objetos, valores e links são inventados. Fatias: pregão eletrônico UF a UF (5 UFs lidas, com idades
diferentes, o resto sem leitura) e as demais modalidades nacionais; dias de publicação completos e o dia corrente pendente.

Itens e resultados (produto `pncp_servicos`): contratações encerradas há 60 dias (fora da janela de 30 dias do resumo das abertas, que não muda), com itens no formato da
API de integração passados por `core.pncp.item_compacto` e `resultado_compacto`: seis compras de link dedicado de 200 Mbps em SP e RJ com dois itens cada (o único recorte
de preço com n mínimo), metade pelo Compras.gov.br com código do catálogo e metade por outra plataforma sem código; um registro de preço de banda larga de plataforma
desconhecida com um resultado de pessoa física (descartado), um cancelado e um item sigiloso; telefonia móvel com código sem preço por Mbps e um item de material; uma
compra com itens e sem resultado e outra sem itens lidos. Fornecedores: as operadoras 10 e 11 do mundo e um CNPJ fora do universo publicado (sai sem nome)."""
from __future__ import annotations

import datetime as _dt

from core import contratos_classes, licitacoes_abertas, pncp
from core.siasg import cnpj_matriz
from tests.synth import market
from tests.synth.world import MUNICIPIOS, World

FIM_RODADA = "T21:30:00Z"


def _orgao(i: int) -> str:
    """CNPJ fictício de órgão (o mesmo prefixo dos órgãos sintéticos de `contratos`)."""
    return f"1100000000{i:02d}91"


#: (classe esperada, objeto, modalidade, índice do município, esfera, poder, valor estimado, dias até o encerramento ou None, situação, link de origem, srp, extra)
CASOS = [
    ("internet_dedicada", "Contratação de link dedicado de acesso à Internet com BGP e sistema autônomo próprio, com proteção contra DDoS (sintético)", 6, 0, "E", "E", 120000.0, 12, 1, "https://compras.exemplo.invalid/edital/1", True, {}),
    ("banda_larga", "Serviço de banda larga fixa para escolas municipais (sintético)", 6, 1, "M", "E", 0, 5, 1, "https://compras.exemplo.invalid/edital/2", False,
     {"itens": [(1, "Banda larga de 300 Mbps para a escola 1", 120.0, False), (2, "Banda larga de 300 Mbps para a escola 2", 130.5, False), (3, "Roteador", 50.0, True)]}),
    ("internet_nao_especificada", "Contratação de serviço de acesso à Internet para a secretaria (sintético)", 8, 2, "M", "E", 15000.0, 3, 1, "javascript:alert(1)", None, {}),
    ("transporte_l2", "Rede MPLS interligando unidades, transporte de dados ponto a ponto (sintético)", 4, 3, "F", "E", 900000.0, 30, 1, "http://usuario:senha@compras.exemplo.invalid/3", False, {}),
    ("transito_ip", "Contratação de trânsito IP para o ponto de troca de tráfego (sintético)", 6, 4, "F", "J", 48000.0, 8, 1, None, False, {}),
    ("satelite", "Serviço de Internet via satélite de órbita baixa para comunidades isoladas (sintético)", 7, 5, "M", "E", 36000.5, 2, 1, "https://compras.exemplo.invalid/edital/6", True, {}),
    ("telefonia_fixa", "Serviço de telefonia fixa comutada local e longa distância (sintético)", 8, 4, "M", "L", 9000.0, 1, 1, "https://compras.exemplo.invalid/edital/7", False, {}),
    ("telefonia_movel", "Serviço móvel pessoal com linhas de telefonia móvel e pacote de dados (sintético)", 6, 0, "E", "E", 0, 20, 1, "https://compras.exemplo.invalid/edital/8", True, {}),
    ("nuvem_datacenter", "Serviço de computação em nuvem e hospedagem em datacenter (sintético)", 6, 1, "F", "E", 2500000.0, 45, 1, "https://compras.exemplo.invalid/edital/9", True, {}),
    ("seguranca_ddos", "Serviço de mitigação de ataques DDoS (sintético)", 12, 2, "E", "E", 70000.0, 10, 1, "https://compras.exemplo.invalid/edital/10", False, {}),
    ("tv", "Serviço de TV por assinatura para o hospital (sintético)", 6, 5, "N", "N", 4800.0, 4, 1, "https://compras.exemplo.invalid/edital/11", False, {}),
    ("outros_telecom", "Serviço de radiocomunicação troncalizada para a guarda municipal (sintético)", 6, 3, "M", "E", 66000.0, 12, 1, "https://compras.exemplo.invalid/edital/12", False, {}),
    # fora da lista principal
    ("banda_larga", "Serviço de banda larga fixa para unidades de saúde, edital suspenso (sintético)", 6, 1, "M", "E", 22000.0, 9, 4, "https://compras.exemplo.invalid/edital/13", False, {}),
    ("telefonia_fixa", "Serviço de telefonia fixa para a câmara municipal, revogado (sintético)", 6, 0, "M", "L", 5000.0, 6, 2, None, False, {}),
    ("internet_nao_especificada", "Contratação de acesso à Internet para o almoxarifado, anulada (sintético)", 7, 0, "M", "E", 3000.0, 6, 3, None, False, {}),
    ("internet_dedicada", "Link dedicado de acesso à Internet para o fórum, propostas já encerradas (sintético)", 6, 3, "E", "J", 18000.0, -1, 1, None, False, {}),
    ("internet_nao_especificada", "Contratação de serviço de acesso à Internet para a biblioteca (sintético)", 6, 2, "M", "E", 12000.0, 7, 1, None, False, {"ausente": True}),
    ("telefonia_movel", "Contratação direta de linhas de telefonia móvel, sem disputa (sintético)", 8, 4, "M", "E", 2400.0, None, 1, None, False, {}),
]
#: objetos lidos e descartados (fora de telecom e sem objeto): só entram nas contagens das fatias
DESCARTADOS = ["Aquisição de gêneros alimentícios para merenda escolar (sintético)", "Aquisição de pneus para a frota (sintético)", ""]


def _bruto(i: int, caso: tuple, d: _dt.date, agora: _dt.datetime) -> dict:
    """Registro no formato da API de consulta do PNCP (campos fora da lista branca incluídos, com valores inventados, para o teste ver que não passam)."""
    _, objeto, mod, im, esfera, poder, valor, dias, sit, link, srp, _extra = caso
    ibge, nome, uf = MUNICIPIOS[im][0], MUNICIPIOS[im][1], MUNICIPIOS[im][2]
    local = agora.astimezone(pncp.BRT).replace(tzinfo=None, microsecond=0)
    enc = None if dias is None else (local + _dt.timedelta(days=dias)).replace(hour=10, minute=0, second=0)
    if dias == -1:
        enc = local - _dt.timedelta(hours=20)
    pub = (local - _dt.timedelta(days=2)).replace(hour=9, minute=i, second=0)
    cnpj = _orgao(i + 1)
    return {"numeroControlePNCP": f"{cnpj}-1-{i + 1:06d}/{d.year}", "anoCompra": d.year, "sequencialCompra": i + 1, "numeroCompra": f"{i + 1}/{d.year}", "processo": f"PROC-SINTETICO-{i}",
            "orgaoEntidade": {"cnpj": cnpj, "razaoSocial": f"ORGAO SINTETICO {i + 1:02d}", "esferaId": esfera, "poderId": poder},
            "unidadeOrgao": {"ufSigla": uf, "ufNome": uf, "municipioNome": nome, "codigoIbge": ibge, "codigoUnidade": str(900 + i), "nomeUnidade": f"UNIDADE SINTETICA {i + 1}"},
            "modalidadeId": mod, "modalidadeNome": pncp.MODALIDADES[mod], "modoDisputaId": 1, "modoDisputaNome": "Aberto", "srp": srp, "objetoCompra": objeto,
            "informacaoComplementar": "TEXTO LIVRE SINTETICO QUE NAO PODE SER GRAVADO", "usuarioNome": "PLATAFORMA SINTETICA", "valorTotalEstimado": valor, "valorTotalHomologado": None,
            "dataAberturaProposta": (pub + _dt.timedelta(days=1)).isoformat(), "dataEncerramentoProposta": enc.isoformat() if enc else None,
            "dataPublicacaoPncp": pub.isoformat(), "dataInclusao": pub.isoformat(), "dataAtualizacao": pub.isoformat(), "dataAtualizacaoGlobal": pub.isoformat(),
            "situacaoCompraId": sit, "situacaoCompraNome": pncp.SITUACOES[sit], "linkSistemaOrigem": link, "linkProcessoEletronico": None, "fontesOrcamentarias": []}


_LINK = "Contratação de link dedicado de acesso à Internet com BGP e sistema autônomo próprio, com proteção contra DDoS (sintético)"
_BANDA = "Serviço de banda larga fixa para escolas municipais (sintético)"
_MOVEL = "Serviço móvel pessoal com linhas de telefonia móvel e pacote de dados (sintético)"
FORA_DO_UNIVERSO = cnpj_matriz("12312399")
CPF_FICTICIO = "12345678909"


def _item(n: int, desc: str, un: str, q: float, vu: float, sit: int = pncp.HOMOLOGADO, tem: bool = True, sigiloso: bool = False, cat: int = 1, cod=None, mos: str = "S") -> dict:
    """Item no formato da API de integração (com campos fora da lista branca, de valor inventado)."""
    return {"numeroItem": n, "descricao": desc, "materialOuServico": mos, "valorUnitarioEstimado": vu, "valorTotal": round(vu * q, 2), "quantidade": q, "unidadeMedida": un,
            "orcamentoSigiloso": sigiloso, "criterioJulgamentoNome": "Menor preço", "situacaoCompraItem": sit, "situacaoCompraItemNome": pncp.SITUACOES_ITEM[sit],
            "temResultado": tem, "tipoBeneficioNome": "Sem benefício", "ncmNbsCodigo": None, "catalogo": {"id": cat, "nome": "catálogo sintético"},
            "catalogoCodigoItem": cod, "dataAtualizacao": "2026-01-10T10:00:00", "informacaoComplementar": "TEXTO LIVRE SINTETICO DO ITEM", "patrimonio": "PATRIMONIO-SINTETICO"}


def _res(n: int, ni: str, vu: float, q: float, tipo: str = "PJ", seq: int = 1, cancelado: bool = False) -> dict:
    return {"numeroItem": n, "niFornecedor": ni, "tipoPessoa": tipo, "nomeRazaoSocialFornecedor": "NOME SINTETICO DE FORNECEDOR QUE NAO PODE SER PUBLICADO",
            "porteFornecedorNome": "Demais", "naturezaJuridicaId": "2062", "naturezaJuridicaNome": "Sociedade Empresária Limitada", "quantidadeHomologada": q,
            "valorUnitarioHomologado": vu, "valorTotalHomologado": round(vu * q, 2), "percentualDesconto": 0.0, "situacaoCompraItemResultadoId": 2 if cancelado else 1,
            "situacaoCompraItemResultadoNome": "Cancelado" if cancelado else "Informado", "ordemClassificacaoSrp": seq, "sequencialResultado": seq, "dataResultado": None}


def _homologadas(world: World, dia: _dt.date, agora: _dt.datetime, inicio: int) -> dict[str, dict]:
    """Contratações de telecom com itens e resultados, encerradas há 60 dias (o resumo das abertas só conta o que encerrou nos últimos 30)."""
    ops = market.operators(world)
    a, b = (o["cnpj"][:8] + "0001" + o["cnpj"][-2:] for o in (ops[9], ops[10]))
    sp, rj, rs, mg = MUNICIPIOS[0], MUNICIPIOS[1], MUNICIPIOS[4], MUNICIPIOS[5]
    local = agora.astimezone(pncp.BRT).replace(tzinfo=None, microsecond=0)
    casos = []                                   # (objeto, município, esfera, modalidade, srp, usuarioNome, link, itens, resultados {n: [..]})
    for k in range(6):
        mun = sp if k % 2 == 0 else rj
        via = k < 3
        itens = [_item(j, f"{'Acesso a Internet Via Cabo ' if via else ''}Link dedicado de 200 Mbps para a unidade {2 * k + j}", "FIXO MENSAL", 12.0, 900.0,
                       cat=1 if via else 2, cod="26484" if via else f"SINT-{k}") for j in (1, 2)]
        res = {j: [_res(j, (a, b, FORA_DO_UNIVERSO)[(2 * k + j) % 3], 800.0 + 50 * (2 * k + j), 12.0)] for j in (1, 2)}
        casos.append((_LINK, mun, ("F", "E", "M")[k % 3], 6, False, "Compras.gov.br" if via else "Plataforma sintética", None, itens, res))
    casos.append((_BANDA, rs, "M", 8, True, None, None,
                  [_item(1, "Internet banda larga de 300 Mbps", "FIXO MENSAL", 24.0, 160.0), _item(2, "Internet banda larga de 100 Mbps", "FIXO MENSAL", 24.0, 90.0),
                   _item(3, "Serviço de proteção contra ataques DDoS", "Mês", 12.0, 999.0, sigiloso=True), _item(4, "Internet banda larga de 50 Mbps", "FIXO MENSAL", 12.0, 80.0)],
                  {1: [_res(1, a, 150.0, 24.0)], 2: [_res(2, CPF_FICTICIO, 85.0, 24.0, tipo="PF")], 3: [_res(3, b, 700.0, 12.0)], 4: [_res(4, b, 75.0, 12.0, cancelado=True)]}))
    casos.append((_MOVEL, mg, "E", 6, False, "Compras.gov.br", "https://cnetmobile.estaleiro.serpro.gov.br/sintetico",
                  [_item(1, "Pacote de voz e dados com 10 GB", "UNIDADE", 30.0, 50.0, cod="26387"), _item(2, "Aparelho celular", "UNIDADE", 30.0, 1200.0, cod="999999", mos="M")],
                  {1: [_res(1, b, 45.0, 30.0)], 2: [_res(2, a, 1100.0, 30.0)]}))
    casos.append((_LINK, sp, "F", 6, False, "Compras.gov.br", None, [_item(1, "Link dedicado de 1 Gbps", "FIXO MENSAL", 12.0, 5000.0, sit=pncp.EM_ANDAMENTO, tem=False)], {}))
    casos.append((_BANDA, rj, "M", 7, False, "Plataforma sintética", None, None, {}))
    saida = {}
    for i, (objeto, mun, esfera, mod, srp, usuario, link, itens, res) in enumerate(casos):
        n = inicio + i
        cnpj = _orgao(n + 1)
        pub = (local - _dt.timedelta(days=75)).replace(hour=9, minute=i, second=0)
        r = {"numeroControlePNCP": f"{cnpj}-1-{n + 1:06d}/{pub.year}", "anoCompra": pub.year, "sequencialCompra": n + 1,
             "orgaoEntidade": {"cnpj": cnpj, "razaoSocial": f"ORGAO SINTETICO {n + 1:02d}", "esferaId": esfera, "poderId": "E"},
             "unidadeOrgao": {"ufSigla": mun[2], "municipioNome": mun[1], "codigoIbge": mun[0], "nomeUnidade": f"UNIDADE SINTETICA {n + 1}"},
             "modalidadeId": mod, "modalidadeNome": pncp.MODALIDADES[mod], "srp": srp, "objetoCompra": objeto, "usuarioNome": usuario, "linkSistemaOrigem": link,
             "valorTotalEstimado": 50000.0, "valorTotalHomologado": 40000.0, "dataPublicacaoPncp": pub.isoformat(), "dataAberturaProposta": (pub + _dt.timedelta(days=1)).isoformat(),
             "dataEncerramentoProposta": (pub + _dt.timedelta(days=15)).replace(hour=10, minute=0).isoformat(), "dataAtualizacaoGlobal": pub.isoformat(),
             "situacaoCompraId": pncp.DIVULGADA, "situacaoCompraNome": pncp.SITUACOES[pncp.DIVULGADA]}
        via = pncp.via_compras_gov(r, ("Compras.gov.br",), ("cnetmobile.estaleiro.serpro.gov.br",)) if (usuario or link) else None
        reg = pncp.registro_compacto(r, pncp.utc_iso(agora - _dt.timedelta(days=1)), contratos_classes.classificar(objeto), via=via)
        if itens is not None:
            reg["itens"] = []
            for it in itens:
                c = pncp.item_compacto(it)
                if it["temResultado"]:
                    bons, fora = [], {}
                    for x in res.get(it["numeroItem"], []):
                        x["dataResultado"] = (pub + _dt.timedelta(days=25)).date().isoformat()        # dez dias depois do encerramento
                        ok, motivo = pncp.resultado_compacto(x)
                        if ok:
                            bons.append(ok)
                        else:
                            fora[motivo] = fora.get(motivo, 0) + 1
                    c["resultados"], c["resultados_de"] = bons, c["atualizado_em"]
                    if fora:
                        c["resultados_descartados"] = fora
                reg["itens"].append(c)
            reg.update({"itens_lidos_em": pncp.utc_iso(agora - _dt.timedelta(days=1)), "resultados_lidos_em": pncp.utc_iso(agora - _dt.timedelta(days=1)), "visitas": 3,
                        "proxima_visita": (dia + _dt.timedelta(days=30)).isoformat()})
        saida[reg["numero_controle"]] = reg
    return saida


def _fatia_proposta(mod: int, uf, lida_em, contagem) -> dict:
    return {"frente": "proposta", "modalidade": mod, "uf": uf, "lida_em": lida_em, "completa": bool(lida_em), "total": contagem["lidos"] if contagem else None,
            "paginas": 1 if contagem else None, "erro": None, "contagem": contagem}


def pncp_contratacoes(world: World, d: str) -> dict:
    dia = _dt.date.fromisoformat(d)
    agora = _dt.datetime.fromisoformat(f"{d}{FIM_RODADA}".replace("Z", "+00:00"))
    fim = pncp.utc_iso(agora)
    contratacoes = {}
    tuplas = []
    for i, caso in enumerate(CASOS):
        r = _bruto(i, caso, dia, agora)
        cls = contratos_classes.classificar(r["objetoCompra"])
        assert cls["classe"] == caso[0], (caso[1], cls)
        lida = pncp.utc_iso(agora - _dt.timedelta(hours=i % 5))
        reg = pncp.registro_compacto(r, lida, cls)
        if caso[8] in (pncp.DIVULGADA, pncp.SUSPENSA) and caso[7] not in (None, -1):
            reg["vista_em_aberto_em"] = lida
        if caso[11].get("ausente"):
            reg["ausente_da_consulta_em"] = fim
        if caso[11].get("itens"):                    # itens já lidos de uma licitação em aberto (sem valor estimado da contratação): um sigiloso
            reg["itens"] = [pncp.item_compacto(_item(n, d_, "Mês", 12.0, v, sit=pncp.EM_ANDAMENTO, tem=False, sigiloso=sig)) for n, d_, v, sig in caso[11]["itens"]]
            reg["itens_lidos_em"] = lida
        contratacoes[reg["numero_controle"]] = reg
        tuplas.append((r["modalidadeId"], reg["uf"], reg["esfera"], cls["classe"]))
    contratacoes.update(_homologadas(world, dia, agora, len(CASOS)))
    for j, objeto in enumerate(DESCARTADOS):
        tuplas.append((6, MUNICIPIOS[j][2], "municipal", contratos_classes.classificar(objeto)["classe"]))
    fatias = {}
    lidas = {"SP": 2, "RJ": 6, "PR": 26, "RS": 50, "MG": 100}                     # idade da leitura, em horas
    for uf in pncp.UFS:
        h = lidas.get(uf)
        cont = licitacoes_abertas.contagem([t for t in tuplas if t[0] == 6 and t[1] == uf]) if h is not None else None
        fatias[f"proposta:6:{uf}"] = _fatia_proposta(6, uf, pncp.utc_iso(agora - _dt.timedelta(hours=h)) if h is not None else None, cont)
    for mod, h in ((7, 3), (8, 10), (4, 30), (12, None)):
        cont = licitacoes_abertas.contagem([t for t in tuplas if t[0] == mod]) if h is not None else None
        fatias[f"proposta:{mod}:BR"] = _fatia_proposta(mod, None, pncp.utc_iso(agora - _dt.timedelta(hours=h)) if h is not None else None, cont)
    for mod in (6, 8):
        for k in (2, 1, 0):
            dd = (dia - _dt.timedelta(days=k)).isoformat()
            fatias[f"publicacao:{mod}:{dd}:BR"] = {"frente": "publicacao", "modalidade": mod, "uf": None, "dia": dd, "lida_em": fim if k else None, "completa": bool(k),
                                                  "total": 3, "paginas": 1, "erro": None}
    medicao = {"inicio": pncp.utc_iso(agora - _dt.timedelta(minutes=150)), "fim": fim, "requisicoes_gastas": 412, "falhas": 2, "segundos": 9000.4,
               "falhas_por_tipo": {"http_500": 2, "prazo_total": 1}, "fatias_completas": {"proposta": 8, "publicacao": 4}, "fatias_proposta": len([k for k in fatias if k.startswith("proposta")]),
               "fatias_proposta_sem_leitura": 23, "fatias_proposta_em_curso": 0, "dias_publicacao_completos": 4, "dias_publicacao_pendentes": 2, "registros_lidos": len(tuplas),
               "telecom_lidos": len(CASOS), "telecom_novos": 3, "ausentes_marcados": 1, "retiradas_por_retencao": 0, "contratacoes_guardadas": len(contratacoes),
               "contagens": licitacoes_abertas.contagem(tuplas), "parada": "tempo máximo de 9000 s da rodada esgotado", "bloqueio": False, "abortada_por_falhas": False,
               "requisicoes_rapidas_gastas": 120, "historico": {"dias_completos": 2, "dias_com_falha": 0, "completo": False}}
    return {"snapshot_date": d, "fetched_at": fim, "fonte": pncp.FONTE_URL, "api": [pncp.BASE_URL + pncp.ENDPOINT_PUBLICACAO, pncp.BASE_URL + pncp.ENDPOINT_PROPOSTA],
            "licenca": pncp.LICENCA, "formato": pncp.FORMATO,
            "parametros": {"modalidades_publicacao": [6, 8], "modalidades_proposta": [6, 7, 8, 4, 12], "por_uf": [6], "horizonte_dias": 90, "dias_iniciais": 3, "max_atraso_dias": 10,
                           "retencao_dias": 400, "intervalo_s": 2, "classificacao_metodo_versao": contratos_classes.metodo_versao(),
                           "historico_ate": "2025-01-01"},
            "contratacoes": dict(sorted(contratacoes.items())), "fatias": dict(sorted(fatias.items())), "publicacao_inicio": {"6": (dia - _dt.timedelta(days=2)).isoformat(), "8": (dia - _dt.timedelta(days=2)).isoformat()},
            "modalidades_por_uf": {}, "historico": {"6": "2025-06-01", "8": (dia - _dt.timedelta(days=2)).isoformat()},
            "dias_lidos": {"6": [["2025-06-01", (dia - _dt.timedelta(days=1)).isoformat()]], "8": [[(dia - _dt.timedelta(days=2)).isoformat(), (dia - _dt.timedelta(days=1)).isoformat()]]},
            "ultima_execucao": medicao}
