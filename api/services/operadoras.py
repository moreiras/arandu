# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
"""Operadoras e grupos: índices de operadoras (fixa e móvel), sócios e grupos societários, empresas relacionadas e contatos PeeringDB.

Serviço sobre o `Store`: guarda os caches e a lógica deste assunto; o que lê de outros artefatos pede ao `Store` por
`__getattr__`, então o `Store` segue sendo a fachada e delega aqui os métodos públicos.
"""
from __future__ import annotations

import gzip
import json
import threading
from typing import Optional

from api.store import _log, _strip_scm_contacts
from core import autocontido, marcas, vinculos
from api.services.grupo_relacoes import evidencias_publicas
from core.cpf import sem_socios_pessoa_fisica
from core.nome_grupo import nome_do_grupo
from core.outorgas import eh_outorga
from core.receita_cnpj import campos_de_extincao
from core.sociedade_anonima import marca_do_cnpj


#: Vínculo ASN ↔ CNPJ (decisão D5), do mais forte ao mais fraco. `cnpj`: o ASN está registrado no Registro.br com o mesmo CNPJ de 14 dígitos (fato);
#: `raiz`: com outro CNPJ da mesma raiz de 8 dígitos, matriz ou filial da mesma pessoa jurídica (inferido); `grupo`: com a raiz de OUTRA empresa do mesmo
#: grupo econômico (`grupo_id`), seja a ligação participação societária, administração em comum, titular, contato, domínio, site ou vínculo curado
#: (inferido, com o `grau` da ligação, forte ou provável, e o tipo; decisões M1 e M2 do plano de vínculos); `marca`: com a raiz de outra empresa da mesma
#: marca na tabela curada `config/curada_marcas_operadoras.yaml` (inferido); `rede_terceiro`: AS de OUTRA empresa cuja rede atende a operadora, pela seção
#: `redes_de_terceiro` da mesma tabela (inferido; a Nio, sem ASN próprio, pela rede da V.tal); `estrangeiro`: AS de fora do Brasil ligado à marca pela
#: seção `asns_estrangeiros` (inferido, rótulo próprio). `nenhum`: nada disso.
VINCULOS_ASN = ("cnpj", "raiz", "grupo", "marca", "rede_terceiro", "estrangeiro")
SELO_VINCULO = {"cnpj": "fato", "raiz": "inferido", "grupo": "inferido", "marca": "inferido", "rede_terceiro": "inferido", "estrangeiro": "inferido"}
#: vínculos que contam como "tem ASN brasileiro" (`com_asn`): todos menos o estrangeiro
VINCULOS_COM_ASN = ("cnpj", "raiz", "grupo", "marca", "rede_terceiro")
REGRA_VINCULO = ("Vínculo ASN ↔ CNPJ: `cnpj` = ASN registrado no Registro.br com o mesmo CNPJ (fato); `raiz` = com outro CNPJ da mesma raiz de 8 dígitos, matriz "
                 "ou filial (inferido); `grupo` = com a raiz de outra empresa do mesmo grupo econômico, ligada por participação societária, administração em "
                 "comum, titular, contato, domínio, site ou vínculo curado, com o `grau` da ligação (`forte` ou `provavel`) e o tipo em `tipo_ligacao` (inferido); "
                 "`marca` = com a raiz de outra empresa da mesma marca na tabela curada do projeto (inferido); `rede_terceiro` = AS de outra "
                 "empresa cuja rede atende a operadora, pela tabela curada (inferido); `estrangeiro` = AS de fora do "
                 "Brasil ligado pela marca (inferido); `nenhum` = nenhum desses. Somas de rede usam só `cnpj` e `raiz` (a mesma pessoa jurídica).")

#: Tipo de ligação da relação do quadro de sócios quando o documento de grupos ainda não traz `tipo_ligacao` (snapshots anteriores ao plano de vínculos).
TIPO_DA_RELACAO = {"vinculo_curado": "curada"}


LIMITE_INTEGRANTES_CABECALHO = 12     # integrantes do grupo societário listados no cabeçalho da operadora; o resto vai no link para o grupo


def _so_evidencia_publica(doc: Optional[dict]) -> Optional[dict]:
    """Deixa em cada relação do documento de grupos só o tipo, a fonte, a data e a frequência das evidências (`CHAVES_EVIDENCIA`): o que vier a mais
    (valor de contato, nome, documento) não chega a nenhuma resposta, mesmo que um produtor o grave por engano. No próprio objeto."""
    for r in ((doc or {}).get("by_cnpj") or {}).values():
        for lista in ("mesmo_grupo", "relacionadas_parcial"):
            for e in r.get(lista) or []:
                if "evidencias" in e:
                    e["evidencias"] = evidencias_publicas(e["evidencias"])
    return doc


class OperadorasService:
    def __init__(self, store):
        self._s = store
        # Cache: date_str → (scm, sici, linhas) do operadora_index; vale enquanto o SCM e o SICI carregados forem os mesmos objetos
        self._operadora_index_cache: dict[str, tuple] = {}
        self._operadora_index_trava = threading.Lock()
        # Cache: "{date}/cnpj_asns" → {cnpj14: [asn, ...]}
        self._cnpj_asns_cache: dict[str, dict[str, list[int]]] = {}
        # Cache: date_str → {str(asn): [poc_dict, ...]} de peeringdb_contacts.json.gz
        self._pdb_contacts_cache: dict[str, Optional[dict]] = {}
        # Cache: date_str → (mtime, doc) de rdap_contatos.json.gz (muda a cada rodada diária, por isso a chave inclui o mtime)
        self._rdap_contatos_cache: dict[str, tuple[float, Optional[dict]]] = {}
        # Cache: date_str → índice do vínculo ASN ↔ CNPJ (`vinculo_asn_index`)
        self._vinculo_cache: dict[str, dict] = {}
        # Cache: date_str → dict completo de grupos_societarios.json.gz (sócios, `socios_grupos`)
        self._socios_grupos_cache: dict[str, Optional[dict]] = {}

    def __getattr__(self, nome):
        if nome == "_s":
            raise AttributeError(nome)
        return getattr(self._s, nome)

    def operadora_movel_index(self, date_str: str) -> list[dict]:
        """Uma linha por CNPJ operador móvel: cadastro SMP + acessos SICI móvel + ASNs.

        Espelha operadora_index, mas para SMP — mantido separado porque o universo é
        bem menor (~30 CNPJs) e majoritariamente disjunto do de SCM.
        """
        smp = self._load_smp(date_str)
        sici = self._load_sici_movel(date_str)
        if not smp and not sici:
            return []
        sici_cnpjs = (sici or {}).get("cnpjs", {})
        mes_ref = (sici or {}).get("mes_referencia", "")
        rows: dict[str, dict] = {}

        for cnpj, recs in (smp or {}).get("by_cnpj", {}).items():
            rec = _strip_scm_contacts(recs[0]) if recs else {}
            rows[cnpj] = {
                "cnpj": cnpj,
                "razao_social": rec.get("razao_social", ""),
                "nome_fantasia": rec.get("nome_fantasia", ""),
                "municipio_sede": rec.get("municipio", ""),
                "uf_sede": rec.get("uf", ""),
                "data_outorga": rec.get("data_outorga", ""),
                "outorgas": len(recs),
                "asns": rec.get("asns", []),
                "licenciado": True,
                "ativo": False,
                "rede_virtual": rec.get("rede_virtual"),
            }

        for cnpj, agg in sici_cnpjs.items():
            row = rows.setdefault(cnpj, {
                "cnpj": cnpj, "razao_social": "", "nome_fantasia": "",
                "municipio_sede": "", "uf_sede": "", "data_outorga": "",
                "outorgas": 0,
                "asns": agg.get("asns", []), "licenciado": False,
            })
            row.update({
                "ativo": True,
                "mes_referencia": mes_ref,
                "empresa": agg.get("empresa", ""),
                "grupo_economico": agg.get("grupo", ""),
                "porte": agg.get("porte", ""),
                "acessos": agg.get("acessos", 0),
                "acessos_pf": agg.get("pf", 0),
                "acessos_pj": agg.get("pj", 0),
                "acessos_m2m": agg.get("acessos_m2m", 0),
                "municipios": agg.get("municipios", 0),
                "geracao_predominante": agg.get("geracao_predominante", ""),
                "acessos_compartilhados": agg.get("acessos_compartilhados", False),
            })
            if not row["asns"]:
                row["asns"] = agg.get("asns", [])
        for row in rows.values():
            row.setdefault("acessos", 0)
            row.setdefault("acessos_pf", 0)
            row.setdefault("acessos_pj", 0)
            row.setdefault("municipios", 0)
            self._marcar_vinculo(date_str, row)
        return list(rows.values())

    def acessos_movel_municipio_index(self, date_str: str) -> list[dict]:
        """Uma linha por (município, operador móvel): acessos, share e ASNs."""
        rows: list[dict] = []
        for ibge, mun in self.sici_movel_municipios(date_str).items():
            for op in mun.get("operadores", []):
                rows.append({
                    "ibge": ibge,
                    "municipio": mun.get("nome", ""),
                    "uf": mun.get("uf", ""),
                    "cnpj": op.get("cnpj", ""),
                    "empresa": op.get("empresa", ""),
                    "acessos": op.get("acessos", 0),
                    "share": op.get("share", 0.0),
                    "asns": op.get("asns", []),
                    **self.vinculo_resumo(date_str, op.get("cnpj", "")),
                    "municipio_acessos": mun.get("acessos", 0),
                    "municipio_operadores": mun.get("operadores_count", 0),
                    "municipio_hhi": mun.get("hhi", 0),
                })
        return rows

    def operadora_index(self, date_str: str) -> list[dict]:
        """Uma linha por CNPJ operador: cadastro SCM + acessos SICI + ASNs.

        É a entidade que faltava no modelo: `scms` tem uma linha por OUTORGA, não por
        operadora. Inclui também CNPJs licenciados que não declaram acesso (`ativo`
        falso) — metade da base.
        """
        scm = self._load_scm(date_str)
        sici = self._load_sici(date_str)
        if not scm and not sici:
            return []
        # Memoizado: refeito a cada chamada, era ~12% do tempo da API no teste de carga de 2026-11-23 (o perfil de UF e o /meta o chamam
        # por pedido). As linhas são compartilhadas entre pedidos: só leitura.
        atual = self._operadora_index_cache.get(date_str)
        if atual is not None and atual[0] is scm and atual[1] is sici:
            return atual[2]
        with self._operadora_index_trava:
            atual = self._operadora_index_cache.get(date_str)
            if atual is not None and atual[0] is scm and atual[1] is sici:
                return atual[2]
            linhas = self._montar_operadora_index(date_str, scm, sici)
            self._operadora_index_cache[date_str] = (scm, sici, linhas)
            return linhas

    def _montar_operadora_index(self, date_str: str, scm, sici) -> list[dict]:
        sici_cnpjs = (sici or {}).get("cnpjs", {})
        mes_ref = (sici or {}).get("mes_referencia", "")
        rows: dict[str, dict] = {}

        for cnpj, recs in (scm or {}).get("by_cnpj", {}).items():
            rec = _strip_scm_contacts(recs[0]) if recs else {}
            rows[cnpj] = {
                "cnpj": cnpj,
                "razao_social": rec.get("razao_social", ""),
                "nome_fantasia": rec.get("nome_fantasia", ""),
                "municipio_sede": rec.get("municipio", ""),
                "uf_sede": rec.get("uf", ""),
                "data_outorga": rec.get("data_outorga", ""),
                "outorgas": len(recs),
                "asns": rec.get("asns", []),
                "licenciado": True,
                "ativo": False,
            }

        for cnpj, agg in sici_cnpjs.items():
            row = rows.setdefault(cnpj, {
                "cnpj": cnpj, "razao_social": "", "nome_fantasia": "",
                "municipio_sede": "", "uf_sede": "", "data_outorga": "",
                "outorgas": 0,
                "asns": agg.get("asns", []), "licenciado": False,
            })
            row.update({
                "ativo": True,
                "mes_referencia": mes_ref,
                "empresa": agg.get("empresa", ""),
                "grupo_economico": agg.get("grupo", ""),
                "porte": agg.get("porte", ""),
                "acessos": agg.get("acessos", 0),
                "acessos_pf": agg.get("pf", 0),
                "acessos_pj": agg.get("pj", 0),
                "capacidade_mbps": agg.get("capacidade_mbps", 0.0),
                "velocidade_media_mbps": agg.get("velocidade_media_mbps", 0.0),
                "velocidade_mediana_mbps": agg.get("velocidade_mediana_mbps", 0.0),
                "municipios": agg.get("municipios", 0),
                "tecnologia": agg.get("tecnologia_predominante", ""),
                "meio": agg.get("meio_predominante", ""),
                "acessos_compartilhados": agg.get("acessos_compartilhados", False),
            })
            if not row["asns"]:
                row["asns"] = agg.get("asns", [])
        for row in rows.values():
            row.setdefault("acessos", 0)
            row.setdefault("acessos_pf", 0)
            row.setdefault("acessos_pj", 0)
            row.setdefault("municipios", 0)
            self._marcar_vinculo(date_str, row)
        return list(rows.values())

    # -------------------------------------------------------------------------
    # Sócios — cruzamento de quadro societário (Receita Federal: `receita_socios` e `socios_grupos`)
    # -------------------------------------------------------------------------

    def _load_socios_grupos(self, date_str: str) -> Optional[dict]:
        """Carrega grupos_societarios.json.gz do snapshot. None se não disponível."""
        if date_str not in self._socios_grupos_cache:
            path = self._pub(date_str) / "grupos_societarios.json.gz"
            if not path.exists():
                self._socios_grupos_cache[date_str] = None
            else:
                try:
                    with gzip.open(path, "rt", encoding="utf-8") as f:
                        self._socios_grupos_cache[date_str] = _so_evidencia_publica(sem_socios_pessoa_fisica(json.load(f)))      # snapshots antigos ainda trazem sócio pessoa física
                except Exception:
                    _log.warning("failed to load grupos_societarios.json.gz for %s", date_str)
                    self._socios_grupos_cache[date_str] = None
        return self._socios_grupos_cache[date_str]

    def socios_grupos_index(self, date_str: str) -> list[dict]:
        """Uma linha por CNPJ: grupo societário, sócios, empresas relacionadas
        e holdings externas cruzadas via dados abertos de CNPJ da Receita.

        CNPJs sem nenhuma relação societária relevante (grupo de tamanho 1)
        não aparecem aqui — só o universo com algum sinal de cruzamento.
        """
        data = self._load_socios_grupos(date_str)
        if not data:
            return []
        return [row for row in data.get("by_cnpj", {}).values() if row.get("grupo_id")]

    def nome_comercial_do_cnpj(self, date_str: str, cnpj: str) -> Optional[str]:
        """Nome comercial de exibição de um CNPJ (cadeia de `_display_name_for_cnpj`), ou None quando nenhuma fonte tem nome: quem exibe não mostra o CNPJ como nome."""
        agg = self.sici_for_cnpj(date_str, cnpj)
        if agg and agg.get("empresa"):
            return agg["empresa"]
        agg_movel = self.sici_movel_for_cnpj(date_str, cnpj)
        if agg_movel and agg_movel.get("empresa"):
            return agg_movel["empresa"]
        for outorgas in (
            self.scm_for_cnpj(date_str, cnpj),
            self.smp_for_cnpj(date_str, cnpj),
            self.stfc_for_cnpj(date_str, cnpj),
            self.seac_for_cnpj(date_str, cnpj),
        ):
            if outorgas:
                nome = outorgas[0].get("razao_social") or outorgas[0].get("nome_fantasia")
                if nome:
                    return nome
        # sem outorga nem SICI (holding, titular de ASN): a razão social da Receita que o grupo societário publica (empresário individual não a tem)
        return ((self._load_socios_grupos(date_str) or {}).get("by_cnpj", {}).get(cnpj) or {}).get("razao_social") or None

    def _display_name_for_cnpj(self, date_str: str, cnpj: str) -> str:
        """Nome comercial de exibição — mesma cadeia de fallback da página de
        Operadora (OperadoraPage.tsx): SICI fixo → SICI móvel → outorga SCM →
        SMP → STFC → SeAC → razão social da Receita (grupo societário) → o próprio CNPJ, se nada mais existir. Um CNPJ que só
        tem outorga SMP/STFC/SeAC (sem SCM nem declaração ao SICI) não tinha
        nome nenhum antes desse fallback completo."""
        return self.nome_comercial_do_cnpj(date_str, cnpj) or cnpj

    def outorgas_flags_for_cnpj(self, date_str: str, cnpj: str) -> dict[str, bool]:
        """Quais das 4 outorgas Anatel (SCM/SMP/STFC/SeAC) um CNPJ tem — para
        badges nas listas (Grupos de Empresas, empresas relacionadas, grupo
        econômico SICI). Um único lookup em `by_cnpj` de cada fonte já
        publicada, sem nova estrutura de dados."""
        return {
            "has_scm": cnpj in (self._load_scm(date_str) or {}).get("by_cnpj", {}),
            # credenciamento de rede virtual não é outorga SMP (`core.outorgas.eh_outorga`)
            "has_smp": any(eh_outorga(r) for r in (self._load_smp(date_str) or {}).get("by_cnpj", {}).get(cnpj, [])),
            "has_stfc": cnpj in (self._load_stfc(date_str) or {}).get("by_cnpj", {}),
            "has_seac": cnpj in (self._load_seac(date_str) or {}).get("by_cnpj", {}),
        }

    def _grupos_e_individuais(self, date_str: str) -> list[dict]:
        """Grupos societários (2+ empresas, de `grupos`) seguidos das empresas
        individuais — CNPJ básico da base sem relação societária com nenhuma
        outra — como "grupos de uma empresa só" (`grupo_id` = ``ind_{básico}``,
        classificação ``individual``; `cnpjs` = matriz + filiais do básico)."""
        socios_data = self._load_socios_grupos(date_str)
        if not socios_data:
            return []
        grupos = [
            {
                "grupo_id": g["grupo_id"],
                "classificacao": g.get("classificacao", "parcial"),
                "tamanho": g.get("tamanho", len(g.get("cnpjs", []))),
                "cnpjs": g.get("cnpjs", []),
                **({"curado": g["curado"]} if g.get("curado") else {}),
                **({"membros": g["membros"]} if g.get("membros") else {}),
            }
            for g in socios_data.get("grupos", [])
        ]
        individuais: dict[str, list[str]] = {}
        for cnpj, row in socios_data.get("by_cnpj", {}).items():
            if not row.get("grupo_id"):
                individuais.setdefault(cnpj[:8], []).append(cnpj)
        grupos.extend(
            {
                "grupo_id": f"ind_{basico}",
                "classificacao": "individual",
                "tamanho": 1,
                "cnpjs": sorted(cnpjs),
            }
            for basico, cnpjs in sorted(individuais.items())
        )
        return grupos

    def _grupos_indice(self, date_str: str) -> tuple[dict[str, dict], dict[str, str]]:
        """({grupo_id: grupo}, {cnpj básico: grupo_id}) de `_grupos_e_individuais`, cacheado por data."""
        chave = f"{date_str}/grupos_indice"
        atual = self._query_tables.get(chave)
        if atual is None:
            por_id: dict[str, dict] = {}
            por_basico: dict[str, str] = {}
            for g in self._grupos_e_individuais(date_str):
                por_id[g["grupo_id"]] = g
                for c in g["cnpjs"]:
                    por_basico[c[:8]] = g["grupo_id"]
            atual = self._query_tables[chave] = (por_id, por_basico)
        return atual

    def _grupo_info(self, date_str: str, g: dict) -> dict:
        """Composição de um grupo por empresa (raiz de 8 dígitos), cacheada por data: `membros` {raiz: {cnpj_basico, cnpjs, grau, tipos, sem_outorga,
        papel?}} e `pares` {(raiz, raiz): [evidência]} com as evidências das ligações diretas (só tipo, fonte, data e frequência).

        Com `membros` no documento de grupos (contrato de vínculos §3) vale o que ele traz. Sem ele (snapshots anteriores ao plano de vínculos) todo
        membro conta como `forte` e os `tipos` vêm da relação direta do quadro de sócios (`societaria`; `curada` para o vínculo curado).
        Empresa individual (`ind_…`) não tem ligação: `membros` vazio."""
        cache = self._query_tables.setdefault(f"{date_str}/grupo_info", {})
        atual = cache.get(g["grupo_id"])
        if atual is not None:
            return atual
        membros: dict[str, dict] = {}
        pares: dict[tuple[str, str], list[dict]] = {}
        if not g["grupo_id"].startswith("ind_"):
            by = (self._load_socios_grupos(date_str) or {}).get("by_cnpj") or {}
            cnpjs_por_raiz: dict[str, list[str]] = {}
            for c in g["cnpjs"]:
                cnpjs_por_raiz.setdefault(c[:8], []).append(c)
            doc = {m["cnpj_basico"]: m for m in g.get("membros") or [] if m.get("cnpj_basico")}
            tipos_da_relacao: dict[str, set[str]] = {r: set() for r in cnpjs_por_raiz}
            for c in g["cnpjs"]:
                for lista in ("mesmo_grupo", "relacionadas_parcial"):
                    for e in (by.get(c) or {}).get(lista) or []:
                        outra = (e.get("cnpj") or "")[:8]
                        if outra == c[:8] or outra not in cnpjs_por_raiz:
                            continue
                        tipos_da_relacao[c[:8]].add(e.get("tipo_ligacao") or TIPO_DA_RELACAO.get(e.get("tipo_relacao"), "societaria"))
                        evs = pares.setdefault(tuple(sorted((c[:8], outra))), [])
                        evs[:] = evidencias_publicas(evs + (e.get("evidencias") or []))
            ordem_tipos = {t: i for i, t in enumerate(vinculos.TIPOS)}
            for raiz in sorted(cnpjs_por_raiz):
                m = doc.get(raiz) or {}
                tipos = m["tipos"] if "tipos" in m else sorted(tipos_da_relacao[raiz], key=lambda t: ordem_tipos.get(t, 99))
                membros[raiz] = {
                    "cnpj_basico": raiz, "cnpjs": sorted(cnpjs_por_raiz[raiz]),
                    "grau": m.get("grau") if m.get("grau") in vinculos.GRAUS_NO_GRUPO else "forte",
                    "tipos": list(tipos or []),
                    "sem_outorga": bool(m["sem_outorga"]) if "sem_outorga" in m else self._sem_outorga(date_str, cnpjs_por_raiz[raiz]),
                    **({"papel": m["papel"]} if m.get("papel") else {}),
                    **campos_de_extincao(m),
                }
        atual = cache[g["grupo_id"]] = {"membros": membros, "pares": pares}
        return atual

    def _nome_do_membro(self, date_str: str, cnpjs: list[str]) -> Optional[str]:
        """Nome de uma empresa do grupo: o nome comercial de um dos CNPJs (o de mais acessos primeiro) ou, sem outorga, a razão social do cadastro do ASN que ela
        registra; None se nenhuma fonte tem nome (quem exibe não mostra o CNPJ como nome). A regra de pessoa natural (EI e MEI) age na saída, pelo `cnpj_basico`."""
        for c in sorted(cnpjs, key=lambda c: (-((self.sici_for_cnpj(date_str, c) or {}).get("acessos", 0)), c)):
            nome = self.nome_comercial_do_cnpj(date_str, c)
            if nome:
                return nome
        geo = self._load_geo_orgs(date_str) or {}
        for c in cnpjs:
            for asn in self.cnpj_asns_index(date_str).get(c, []):
                nome = ((geo.get(str(asn)) or {}).get("razao_social") or "").strip()
                if nome:
                    return nome
        return None

    def _sem_outorga(self, date_str: str, cnpjs: list[str]) -> bool:
        return not any(any(self.outorgas_flags_for_cnpj(date_str, c).values()) for c in cnpjs)

    def grupo_do_cnpj(self, date_str: str, cnpj: str) -> Optional[dict]:
        """O grupo (de `_grupos_e_individuais`) que contém a raiz do CNPJ, ou None."""
        por_id, por_basico = self._grupos_indice(date_str)
        gid = por_basico.get(cnpj[:8])
        return por_id.get(gid) if gid else None

    def grupo_equivalente(self, date_str: str, grupo_id: str) -> Optional[str]:
        """Id atual do grupo para um `grupo_id` antigo (GRUPO-E14): o id de snapshots anteriores era a raiz da union-find (`grp_` + um CNPJ básico
        do conjunto, qualquer um) e hoje é o menor CNPJ básico. Ordem: o próprio id, a tabela `equivalencia_grupo_id` do snapshot, e o grupo (ou a
        empresa individual) que hoje contém o CNPJ básico do id (`grp_X`, `ind_X`). `None` se o CNPJ básico saiu da base."""
        por_id, por_basico = self._grupos_indice(date_str)
        if grupo_id in por_id:
            return grupo_id
        eq = ((self._load_socios_grupos(date_str) or {}).get("equivalencia_grupo_id") or {}).get(grupo_id)
        if eq in por_id:
            return eq
        prefixo, _, basico = grupo_id.partition("_")
        if prefixo in ("grp", "ind") and len(basico) == 8 and basico.isdigit():
            return por_basico.get(basico)
        return None

    def grupos_societarios_overview(self, date_str: str) -> list[dict]:
        """Uma linha por grupo societário (`grupo_id`), para a página "Grupos de
        Empresas": classificação (total/misto/parcial/individual), CNPJs membros,
        visibilidade BGP (algum AS do grupo origina bloco na tabela global),
        total de assinantes (acessos fixos SICI/SCM — não inclui móvel) e a
        distribuição municipal agregada dos acessos de todos os CNPJs do grupo
        (para o mapa). Inclui as empresas individuais (ver
        `_grupos_e_individuais`).

        Cacheado em memória por snapshot — é uma agregação um pouco pesada
        (itera `por_municipio` de cada CNPJ) e a página pede isso uma vez só.
        """
        cache_key = f"{date_str}/grupos_overview"
        cached = self._query_tables.get(cache_key)
        if cached is not None:
            return cached

        cnpj_asns = self.cnpj_asns_index(date_str)
        asn_map = self.asn_map(date_str)
        try:
            curada_marcas = marcas.carregar_curada()
        except Exception:
            _log.warning("curada_marcas_operadoras ilegível: nome do grupo sem marca curada", exc_info=True)
            curada_marcas = None

        by_socios = (self._load_socios_grupos(date_str) or {}).get("by_cnpj") or {}
        sa_por_cnpj = {c: True for c, r in by_socios.items() if r.get("grupo_inferivel") is False}
        extincao_por_cnpj = {c: x for c, r in by_socios.items() if (x := campos_de_extincao(r))}
        rows: list[dict] = []
        for g in self._grupos_e_individuais(date_str):
            cnpjs = g["cnpjs"]
            raizes_sa = {c[:8] for c in cnpjs if sa_por_cnpj.get(c)}
            info = self._grupo_info(date_str, g)
            fortes = {r for r, m in info["membros"].items() if m["grau"] == "forte"} if info["membros"] else {c[:8] for c in cnpjs}
            assinantes = 0
            assinantes_fortes = 0
            assinantes_por_cnpj: dict[str, int] = {}
            municipios: dict[str, dict] = {}
            municipios_fortes: set[str] = set()
            for cnpj in cnpjs:
                agg = self.sici_for_cnpj(date_str, cnpj)
                if agg:
                    acessos_cnpj = agg.get("acessos", 0)
                    assinantes += acessos_cnpj
                    assinantes_por_cnpj[cnpj] = acessos_cnpj
                    if cnpj[:8] in fortes:
                        assinantes_fortes += acessos_cnpj
                        municipios_fortes.update(agg.get("por_municipio", {}))
                    for ibge, mun in agg.get("por_municipio", {}).items():
                        entry = municipios.setdefault(ibge, {
                            "ibge": ibge, "nome": mun.get("nome", ""), "uf": mun.get("uf", ""),
                            "acessos": 0, "pf": 0, "pj": 0,
                        })
                        entry["acessos"] += mun.get("acessos", 0)
                        entry["pf"] += mun.get("pf", 0)
                        entry["pj"] += mun.get("pj", 0)
            # vínculo pela raiz (D5): o ASN registrado numa filial que não declara (AS26615 da TIM, AS4230 da Claro) entra no grupo;
            # a soma é sobre o conjunto de ASNs, então um ASN com dois CNPJs do grupo não conta duas vezes
            vinculados = self.asns_do_grupo(date_str, cnpjs)
            asns_do_grupo = {v["asn"] for v in vinculados}
            asns_fortes = {v["asn"] for v in vinculados if v["grau"] == "forte"}

            usuarios_apnic = sum(
                (asn_map.get(asn, {}).get("apnic_users") or 0) for asn in asns_do_grupo
            )
            # Algum AS do grupo origina ao menos um bloco na tabela BGP global.
            visibilidade_bgp = any(
                (asn_map.get(asn, {}).get("global_prefixes_v4_count") or 0)
                + (asn_map.get(asn, {}).get("global_prefixes_v6_count") or 0) > 0
                for asn in asns_do_grupo
            )

            cnpjs_out = sorted(
                (
                    {
                        "cnpj": cnpj,
                        "empresa": self._display_name_for_cnpj(date_str, cnpj),
                        "assinantes": assinantes_por_cnpj.get(cnpj, 0),
                        "asns": cnpj_asns.get(cnpj, []),
                        **self.outorgas_flags_for_cnpj(date_str, cnpj),
                        **({"grupo_inferivel": False} if sa_por_cnpj.get(cnpj) else {}),
                        **extincao_por_cnpj.get(cnpj, {}),
                    }
                    for cnpj in cnpjs
                ),
                key=lambda c: -c["assinantes"],
            )

            membros_out = [
                {**{k: v for k, v in m.items() if k != "tipos"},
                 "empresa": self._nome_do_membro(date_str, m["cnpjs"]),
                 "tipos": [{"tipo": t, "rotulo": vinculos.ROTULO_TIPO.get(t, t)} for t in m["tipos"]],
                 "asns": sorted({a for c in m["cnpjs"] for a in cnpj_asns.get(c, [])} | {v["asn"] for v in vinculados if v["cnpj_registro"][:8] == m["cnpj_basico"]})}
                for m in info["membros"].values()
            ]
            graus = {gr: sum(1 for m in info["membros"].values() if m["grau"] == gr) for gr in vinculos.GRAUS_NO_GRUPO} if info["membros"] \
                else {"forte": len({c[:8] for c in cnpjs}), "provavel": 0}

            rows.append({
                "grupo_id": g["grupo_id"],
                **nome_do_grupo(cnpjs, assinantes_por_cnpj, lambda c: self._display_name_for_cnpj(date_str, c), curada_marcas, g.get("curado")),
                "classificacao": g["classificacao"],
                "tamanho": g["tamanho"],
                "sociedades_anonimas": len(raizes_sa),             # empresas (raízes) do grupo cujo quadro não informa acionistas (P8)
                **(marca_do_cnpj({"grupo_inferivel": False}) if g["classificacao"] == "individual" and raizes_sa else {}),
                "assinantes": assinantes,
                "usuarios_apnic": usuarios_apnic,
                "visibilidade_bgp": visibilidade_bgp,
                "asns": sorted(asns_do_grupo),                                       # vínculos `cnpj` e `raiz` (D5)
                "asns_raiz": [v["asn"] for v in vinculados if v["vinculo"] == "raiz"],    # os que entram só pela raiz (filial que não está no grupo)
                "membros": membros_out,        # uma entrada por empresa (raiz); `[]` na empresa individual
                "graus": graus,                # empresas por grau no grupo: o que depende de vínculo provável aparece aqui
                # as mesmas somas só com as empresas de grau forte (e fato), para quem quiser o recorte mais seguro (decisão M2)
                "somas_fortes": {
                    "assinantes": assinantes_fortes,
                    "usuarios_apnic": sum((asn_map.get(a, {}).get("apnic_users") or 0) for a in asns_fortes),
                    "asns": len(asns_fortes),
                    "municipios": len(municipios_fortes),
                    "empresas": graus["forte"],
                },
                "cnpjs": cnpjs_out,
                "municipios": sorted(municipios.values(), key=lambda m: -m["acessos"]),
            })

        self._query_tables[cache_key] = rows
        return rows

    def grupo_prefixos_geo(self, date_str: str, grupo_id: str) -> Optional[dict]:
        """Fallback de mapa para grupos sem acessos declarados ao SICI: bolhas
        dos blocos IPv6/IPv4 (tabela global) de todos os ASNs das empresas do
        grupo, agregadas por cidade — reaproveita `asn_geo` (fulltable_v4/v6),
        a mesma fonte do mapa de um AS individual.

        Calculado SOB DEMANDA (não em `grupos_societarios_overview`): geolocalizar
        prefixo por prefixo na base mmdb é caro demais para fazer eager nos
        ~18 mil grupos/empresas — só vale a pena para o grupo em foco na página, e só quando ele
        não tem município nenhum vindo do SICI.
        """
        grupo = next(
            (g for g in self._grupos_e_individuais(date_str) if g["grupo_id"] == grupo_id),
            None,
        )
        if not grupo:
            return None

        asns = {v["asn"] for v in self.asns_do_grupo(date_str, grupo.get("cnpjs", []))}
        if not asns:
            return {"type": "FeatureCollection", "features": []}

        agg: dict[tuple, dict] = {}
        for asn in asns:
            for afi in ("v4", "v6"):
                fc = self.asn_geo(date_str, asn, f"fulltable_{afi}")
                if not fc:
                    continue
                for feat in fc.get("features", []):
                    coords = (feat.get("geometry") or {}).get("coordinates")
                    props = feat.get("properties") or {}
                    if not coords:
                        continue
                    lon, lat = coords[0], coords[1]
                    key = (round(lat, 2), round(lon, 2), afi)
                    entry = agg.setdefault(key, {
                        "lat": lat, "lon": lon, "afi": afi,
                        "city": props.get("city", ""), "uf": props.get("uf", ""),
                        "block_count": 0,
                    })
                    entry["block_count"] += props.get("block_count", 0)

        features = [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [e["lon"], e["lat"]]},
                "properties": {k: v for k, v in e.items() if k not in ("lat", "lon")},
            }
            for e in agg.values()
        ]
        return {"type": "FeatureCollection", "features": features}

    def _cnpj_da_raiz_nos_grupos(self, date_str: str, by_socios: dict) -> dict[str, str]:
        """{raiz: CNPJ de `by_cnpj` de `grupos_societarios`} (o menor, que é a matriz quando ela está lá), cacheado por data."""
        chave = f"{date_str}/grupos_cnpj_da_raiz"
        atual = self._query_tables.get(chave)
        if atual is None:
            atual = {}
            for c in sorted(by_socios):
                atual.setdefault(c[:8], c)
            self._query_tables[chave] = atual
        return atual

    def empresas_relacionadas(self, date_str: str, cnpj: str) -> dict:
        """Empresas relacionadas a um CNPJ via quadro societário (Receita), com
        nome comercial e ASNs resolvidos — para as seções "Empresas relacionadas"
        das páginas de Operadora e ASN."""
        socios_data = self._load_socios_grupos(date_str)
        by_socios = (socios_data or {}).get("by_cnpj") or {}
        # O grupo é da raiz: filial fora da base de outorgas (vista só no SICI, por exemplo) não está em `by_cnpj` e herda a linha de outro CNPJ
        # da mesma raiz (a matriz primeiro). Sem isso a página da filial dizia "sem informação do quadro societário".
        row = by_socios.get(cnpj) or by_socios.get(self._cnpj_da_raiz_nos_grupos(date_str, by_socios).get(cnpj[:8], ""), {})
        cnpj_asns = self.cnpj_asns_index(date_str)

        def _enrich(items: list[dict]) -> list[dict]:
            return [
                {
                    **item,
                    "empresa": self._display_name_for_cnpj(date_str, item["cnpj"]),
                    "asns": cnpj_asns.get(item["cnpj"], []),
                    **{k: v for k, v in self.vinculo_resumo(date_str, item["cnpj"]).items() if k != "com_asn"},
                    **self.outorgas_flags_for_cnpj(date_str, item["cnpj"]),
                    **campos_de_extincao(by_socios.get(item["cnpj"])),
                }
                for item in items
            ]

        grupo_id = row.get("grupo_id") or (f"ind_{cnpj[:8]}" if row else None)
        por_id, _ = self._grupos_indice(date_str)
        g = por_id.get(grupo_id) if grupo_id else None
        resumo = None
        if g:
            acessos = {c: (self.sici_for_cnpj(date_str, c) or {}).get("acessos", 0) for c in g["cnpjs"]}
            try:
                curada = marcas.carregar_curada()
            except Exception:
                curada = None
            resumo = {
                "grupo_id": g["grupo_id"], "classificacao": g["classificacao"], "tamanho": g["tamanho"],
                **nome_do_grupo(g["cnpjs"], acessos, lambda c: self._display_name_for_cnpj(date_str, c), curada, g.get("curado")),
                "integrantes": [{"cnpj": c, "empresa": self._display_name_for_cnpj(date_str, c), **self.outorgas_flags_for_cnpj(date_str, c),
                                 **campos_de_extincao(by_socios.get(c))}
                                for c in g["cnpjs"] if c != cnpj][:LIMITE_INTEGRANTES_CABECALHO],
                "integrantes_total": len([c for c in g["cnpjs"] if c != cnpj]),
                **marca_do_cnpj(row),
            }
        return {
            "cnpj": cnpj,
            **marca_do_cnpj(row),
            **campos_de_extincao(row),
            "grupo_id": grupo_id,     # leva à página do grupo (`GET /grupos/{grupo_id}`)
            "grupo_societario": resumo,
            "mesmo_grupo": _enrich(row.get("mesmo_grupo", [])),
            "relacionadas_parcial": _enrich(row.get("relacionadas_parcial", [])),
        }

    def acessos_municipio_index(self, date_str: str) -> list[dict]:
        """Uma linha por (município, operador): acessos, share e ASNs, com o mês do SICI (`mes_referencia`)."""
        rows: list[dict] = []
        mes = self.sici_meta(date_str).get("mes_referencia") or None
        for ibge, mun in self.sici_municipios(date_str).items():
            for op in mun.get("operadores", []):
                rows.append({
                    "ibge": ibge,
                    "municipio": mun.get("nome", ""),
                    "uf": mun.get("uf", ""),
                    "cnpj": op.get("cnpj", ""),
                    "empresa": op.get("empresa", ""),
                    "acessos": op.get("acessos", 0),
                    "share": op.get("share", 0.0),
                    "asns": op.get("asns", []),
                    **self.vinculo_resumo(date_str, op.get("cnpj", "")),
                    "municipio_acessos": mun.get("acessos", 0),
                    "municipio_operadores": mun.get("operadores_count", 0),
                    "municipio_hhi": mun.get("hhi", 0),
                    "mes_referencia": mes,
                })
        return rows

    def cnpj_asns_index(self, date_str: str) -> dict[str, list[int]]:
        """Índice CNPJ (14 dígitos) → [asn, ...], a partir de geo_orgs. Cacheado.

        Independe de dados SCM; serve para listar ASNs de um mesmo grupo econômico.
        """
        key = f"{date_str}/cnpj_asns"
        cached = self._cnpj_asns_cache.get(key)
        if cached is not None:
            return cached
        import re as _re
        idx: dict[str, list[int]] = {}
        geo = self._load_geo_orgs(date_str) or {}
        for asn, org in geo.items():
            cnpj = _re.sub(r"\D", "", (org or {}).get("cnpj") or "")
            if len(cnpj) == 14:
                idx.setdefault(cnpj, []).append(int(asn))
        for v in idx.values():
            v.sort()
        self._cnpj_asns_cache[key] = idx
        return idx

    # -------------------------------------------------------------------------
    # Vínculo ASN ↔ CNPJ (decisão D5): fonte única para operadora, grupo, grupos, /ases, Home e MCP
    # -------------------------------------------------------------------------

    def vinculo_asn_index(self, date_str: str) -> dict:
        """Índice do vínculo ASN ↔ CNPJ de uma data: `por_raiz` {raiz: [(asn, cnpj14)]} (Registro.br, via `cnpj_asns_index`), `marcas_por_raiz`
        {raiz: [marca]}, `terceiros_por_raiz` e `estrangeiros_por_raiz` {raiz: [entrada]} da tabela curada (`core.marcas.carregar_curada`). Cacheado por data."""
        atual = self._vinculo_cache.get(date_str)
        if atual is not None:
            return atual
        from core import marcas

        por_raiz: dict[str, list[tuple[int, str]]] = {}
        for cnpj, asns in self.cnpj_asns_index(date_str).items():
            por_raiz.setdefault(cnpj[:8], []).extend((a, cnpj) for a in asns)
        for v in por_raiz.values():
            v.sort()
        try:
            curada = marcas.carregar_curada()
        except Exception:
            _log.warning("curada_marcas_operadoras ilegível: vínculo ASN ↔ CNPJ sem `marca` nem `estrangeiro`", exc_info=True)
            curada = {"marcas": {}, "asns_estrangeiros": [], "redes_de_terceiro": []}
        marcas_por_raiz: dict[str, list[dict]] = {}
        for chave in sorted(curada["marcas"]):
            m = curada["marcas"][chave]
            for r in m["raizes"]:
                marcas_por_raiz.setdefault(r, []).append(m)
        estrangeiros_por_raiz: dict[str, list[dict]] = {}
        for e in curada.get("asns_estrangeiros") or []:
            for r in e["raizes"]:
                estrangeiros_por_raiz.setdefault(r, []).append(e)
        terceiros_por_raiz: dict[str, list[dict]] = {}
        for t in curada.get("redes_de_terceiro") or []:
            for r in t["raizes"]:
                terceiros_por_raiz.setdefault(r, []).append(t)
        idx = {"por_raiz": por_raiz, "marcas_por_raiz": marcas_por_raiz, "terceiros_por_raiz": terceiros_por_raiz,
               "estrangeiros_por_raiz": estrangeiros_por_raiz, "memo": {}}
        self._vinculo_cache[date_str] = idx
        return idx

    def usuarios_apnic_da_raiz(self, date_str: str, cnpj: str) -> int:
        """Soma dos usuários medidos pelo APNIC nos ASNs do Registro.br cuja raiz de CNPJ é a do `cnpj` (0 sem ASN ou sem usuários medidos). Só o vínculo
        pela raiz (inclui o do mesmo CNPJ); marca e AS estrangeiro não entram. Calculado uma vez por data, junto do índice do vínculo."""
        from core.em_operacao import raiz_cnpj
        idx = self.vinculo_asn_index(date_str)
        por = idx.get("usuarios_por_raiz")
        if por is None:
            mapa = self.asn_map(date_str)
            por = {raiz: sum((mapa.get(asn) or {}).get("apnic_users") or 0 for asn, _ in regs) for raiz, regs in idx["por_raiz"].items()}
            idx["usuarios_por_raiz"] = por
        return por.get(raiz_cnpj(cnpj), 0)

    def em_operacao_scm(self, date_str: str, cnpj: str, declarou_sici: bool) -> dict:
        """A regra única de `core.em_operacao` aplicada a um CNPJ com outorga SCM: `{em_operacao, recorte}` (`sici`, `apnic`, `ambos`, `nenhum`)."""
        from core.em_operacao import classificar
        return classificar(declarou_sici, self.usuarios_apnic_da_raiz(date_str, cnpj))

    def asns_vinculados(self, date_str: str, cnpj: str) -> list[dict]:
        """ASNs ligados a um CNPJ, um por ASN com o vínculo mais forte (`VINCULOS_ASN`): `{asn, vinculo, selo, cnpj_registro, marca?, base?, data?}`,
        em ordem de vínculo e ASN. `cnpj_registro` é o CNPJ do ASN no Registro.br (nulo no `estrangeiro`). O vínculo `grupo` traz `grau` (`forte` ou
        `provavel`), `tipo_ligacao` (lista de tipos de `core.vinculos.TIPOS`) e `evidencias` (só tipo, fonte, data e frequência da ligação direta, se houver)."""
        cnpj = "".join(c for c in (cnpj or "") if c.isdigit())
        if len(cnpj) != 14:
            return []
        idx = self.vinculo_asn_index(date_str)
        memo = idx["memo"]
        if cnpj in memo:
            return memo[cnpj]
        raiz = cnpj[:8]
        vistos: dict[int, dict] = {}

        def por(asn: int, vinculo: str, **extra) -> None:
            if asn not in vistos:
                vistos[asn] = {"asn": asn, "vinculo": vinculo, "selo": SELO_VINCULO[vinculo], **extra}

        registrados = idx["por_raiz"].get(raiz, ())
        for asn, reg in registrados:
            if reg == cnpj:
                por(asn, "cnpj", cnpj_registro=reg)
        for asn, reg in registrados:
            por(asn, "raiz", cnpj_registro=reg)
        g = self.grupo_do_cnpj(date_str, cnpj)
        if g and g["grupo_id"].startswith("grp_"):
            info = self._grupo_info(date_str, g)
            eu = info["membros"].get(raiz) or {}
            for outra, m in info["membros"].items():
                if outra == raiz:
                    continue
                # a ligação vale o que vale o seu elo mais fraco: duas empresas só são "forte" entre si se as duas são fortes no grupo
                grau = "forte" if m["grau"] == "forte" and eu.get("grau", "forte") == "forte" else "provavel"
                for asn, reg in idx["por_raiz"].get(outra, ()):
                    por(asn, "grupo", grau=grau, tipo_ligacao=list(m["tipos"]), evidencias=list(info["pares"].get(tuple(sorted((raiz, outra)))) or []), cnpj_registro=reg)
        for m in idx["marcas_por_raiz"].get(raiz, ()):
            for outra in m["raizes"]:
                if outra != raiz:
                    for asn, reg in idx["por_raiz"].get(outra, ()):
                        por(asn, "marca", cnpj_registro=reg, marca=m["marca"], base=m["base"], data=m["data"])
        for t in idx["terceiros_por_raiz"].get(raiz, ()):
            for outra in t["raizes_rede"]:
                for asn, reg in idx["por_raiz"].get(outra, ()):
                    por(asn, "rede_terceiro", cnpj_registro=reg, marca=t["marca"], base=t["base"], data=t["data"])
        for e in idx["estrangeiros_por_raiz"].get(raiz, ()):
            for asn in e["asns"]:
                por(asn, "estrangeiro", cnpj_registro=None, marca=e["marca"], base=e["base"], data=e["data"])
        ordem = {v: i for i, v in enumerate(VINCULOS_ASN)}
        out = sorted(vistos.values(), key=lambda x: (ordem[x["vinculo"]], x["asn"]))
        memo[cnpj] = out
        return out

    def asn_vinculo(self, date_str: str, cnpj: str) -> str:
        """O vínculo mais forte do CNPJ com algum ASN (`cnpj`, `raiz`, `grupo`, `marca`, `rede_terceiro`, `estrangeiro`) ou `nenhum`."""
        v = self.asns_vinculados(date_str, cnpj)
        return v[0]["vinculo"] if v else "nenhum"

    def asns_mesma_pj(self, date_str: str, cnpj: str) -> list[int]:
        """ASNs da mesma pessoa jurídica (vínculos `cnpj` e `raiz`): a base das somas de rede de uma operadora."""
        return sorted(v["asn"] for v in self.asns_vinculados(date_str, cnpj) if v["vinculo"] in ("cnpj", "raiz"))

    def vinculo_resumo(self, date_str: str, cnpj: str) -> dict:
        """Campos do vínculo numa linha de collection: `asn_vinculo`, `asns_vinculados` (todos os vínculos) e `com_asn` (algum ASN brasileiro
        ligado: `cnpj`, `raiz`, `grupo`, `marca` ou `rede_terceiro`; o `estrangeiro` não conta)."""
        v = self.asns_vinculados(date_str, cnpj)
        vinculo = v[0]["vinculo"] if v else "nenhum"
        return {"asn_vinculo": vinculo, "asns_vinculados": [x["asn"] for x in v], "com_asn": vinculo in VINCULOS_COM_ASN}

    def _marcar_vinculo(self, date_str: str, row: dict) -> None:
        # `asns` segue sendo o do mesmo CNPJ (fato); o vínculo pela raiz, pelo grupo, pela marca, pela rede de terceiro e o estrangeiro vêm em `asns_vinculados`
        row.update(self.vinculo_resumo(date_str, row.get("cnpj", "")))

    def asns_do_grupo(self, date_str: str, cnpjs: list[str]) -> list[dict]:
        """ASNs de um conjunto de CNPJs (grupo econômico) pelos vínculos da mesma pessoa jurídica: `cnpj` quando o ASN está registrado num
        dos CNPJs do conjunto, `raiz` quando está noutro CNPJ de uma das raízes (filial que não declara). Cada ASN traz o `grau` da empresa que o
        registra no grupo (`forte` ou `provavel`; `forte` quando o documento de grupos não traz graus). Um ASN aparece uma vez. Marca não
        entra: liga empresas que podem estar em outro grupo, e um ASN não pode somar em dois grupos."""
        idx = self.vinculo_asn_index(date_str)
        membros = set(cnpjs)
        vistos: dict[int, dict] = {}
        g = self.grupo_do_cnpj(date_str, cnpjs[0]) if cnpjs else None
        graus = {r: m["grau"] for r, m in self._grupo_info(date_str, g)["membros"].items()} if g else {}
        for raiz in sorted({c[:8] for c in cnpjs}):
            grau = graus.get(raiz, "forte")
            for asn, reg in idx["por_raiz"].get(raiz, ()):
                vinculo = "cnpj" if reg in membros else "raiz"
                atual = vistos.get(asn)
                if atual is None or (atual["vinculo"] == "raiz" and vinculo == "cnpj"):
                    vistos[asn] = {"asn": asn, "vinculo": vinculo, "selo": SELO_VINCULO[vinculo], "grau": grau, "cnpj_registro": reg}
        return sorted(vistos.values(), key=lambda x: (x["vinculo"] != "cnpj", x["asn"]))

    # -------------------------------------------------------------------------
    # PeeringDB contacts
    # -------------------------------------------------------------------------

    def _load_pdb_contacts(self, date_str: str) -> Optional[dict]:
        """Contatos do PeeringDB do snapshot (`interno/contatos/peeringdb.json.gz`). None se não disponível.

        Snapshot autocontido (decisão do mantenedor, 2026-12-03): o arquivo fica em `published/<data>/interno/`, que não é exposto; só as rotas e
        tools de contato o leem, com conta e cota. Pela AUP do PeeringDB, a publicação grava só os POCs `Public` e a leitura filtra de novo.
        """
        if date_str not in self._pdb_contacts_cache:
            path = autocontido.caminho(self.base, date_str, autocontido.CONTATOS_PEERINGDB)
            if not path.is_file():
                self._pdb_contacts_cache[date_str] = None
            else:
                try:
                    with gzip.open(path, "rt", encoding="utf-8") as f:
                        self._pdb_contacts_cache[date_str] = json.load(f)
                except Exception:
                    _log.warning("failed to load peeringdb_contacts.json.gz for %s", date_str)
                    self._pdb_contacts_cache[date_str] = None
        return self._pdb_contacts_cache[date_str]

    def peeringdb_contacts_for_asn(self, date_str: str, asn: int) -> list[dict]:
        """Contatos PeeringDB de visibilidade `Public` para um ASN. [] se não disponível.

        Só `Public`. Arquivo de coleta anterior a essa mudança não traz `visible`: nada dele é servido,
        porque ali `Public` e `Users` estão misturados; a coleta semanal seguinte repõe os públicos."""
        data = self._load_pdb_contacts(date_str)
        if not data:
            return []
        return [c for c in data.get("contacts", {}).get(str(asn), []) if c.get("visible") == "Public"]

    # -------------------------------------------------------------------------
    # RDAP do Registro.br: contatos administrativo e de abuso
    # -------------------------------------------------------------------------

    def _load_rdap_contatos(self, date_str: str) -> Optional[dict]:
        """Contatos do RDAP do snapshot (`interno/contatos/rdap.json.gz`: a leitura mais recente até a data, escolhida na publicação). Dado de
        contato: só as rotas e tools de contato o leem. None se não houver."""
        arq = autocontido.caminho(self.base, date_str, autocontido.CONTATOS_RDAP)
        if not arq.is_file():
            return None
        mtime = arq.stat().st_mtime
        cache = self._rdap_contatos_cache.get(date_str)
        if cache and cache[0] == mtime:
            return cache[1]
        try:
            with gzip.open(arq, "rt", encoding="utf-8") as f:
                doc = json.load(f)
        except Exception:
            _log.warning("failed to load rdap_contatos.json.gz for %s", date_str)
            doc = None
        self._rdap_contatos_cache[date_str] = (mtime, doc)
        return doc

    def rdap_contatos_for_asn(self, date_str: str, asn: int) -> dict:
        """Contatos RDAP de um ASN: {contatos: [{papel, email, handle}], leitura_em, tentou_em, status, cobertura}. Sem arquivo ou sem o ASN: contatos vazios.

        Só serve rota protegida por login. `cobertura` é o resumo do rodízio (contagens e datas, sem dado pessoal): "N de M ASNs com contato lido"."""
        doc = self._load_rdap_contatos(date_str) or {}
        v = (doc.get("contatos") or {}).get(str(asn)) or {}
        return {"contatos": v.get("contatos") or [], "leitura_em": v.get("em"), "tentou_em": v.get("tentou_em"), "status": v.get("status"),
                "cobertura": doc.get("cobertura")}
