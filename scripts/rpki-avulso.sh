#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Antonio M. Moreiras / Internet Bit a Bit
# Este arquivo faz parte do Arandurape.
# Licença: GNU Affero General Public License v3 ou posterior.
# Texto completo: https://www.gnu.org/licenses/agpl-3.0.html
# RPKI em modo avulso: atualiza o cache RPKI, valida e grava os VRPs e ASPAs em data/cache/rpki/vrps.json; o contêiner
# morre em seguida. Quem chama: scripts/arandu-weekly.sh (antes do worker, dentro do lock do pipeline).
# sources.rpki_collector lê o arquivo.
#
#   bash scripts/rpki-avulso.sh [--timeout S]
#
# --timeout (padrão RPKI_TIMEOUT_S ou 2700 s): o pipeline não espera mais que isso; estourado, o contêiner é removido, o arquivo
# anterior fica onde está e a etapa RPKI do dia falha (política opcional; o coletor recusa arquivo velho, RPKI_MAX_IDADE_H).
# Sem data/cache/rpki/vrps.json (instalação nova ou volume perdido) o cache está frio e a execução é longa (no ambiente de teste, 2 h 58 min
# com o disco disputado; em SSD bem menos): o padrão passa a RPKI_TIMEOUT_FRIO_S (14400 s). O que já foi baixado fica no volume
# rpki_cache, então uma execução interrompida não se perde toda.
#
# Validação antes de trocar o arquivo: o Routinator sai 0 e entrega JSON bem formado mesmo quando um repositório inteiro
# falhou. Em 2026-11-19 o snapshot RRDP do RIPE NCC caiu com "Connection reset by peer" e o arquivo saiu sem nenhum ROA do RIPE
# (659 mil ROAs em vez de 1,04 milhão); publicado, todo prefixo coberto só pelo RIPE apareceria como "sem ROA". O arquivo novo é
# recusado (o anterior fica) se faltar ROA de alguma TA de RPKI_TAS (padrão: as cinco RIRs) ou se o total cair abaixo de
# RPKI_MIN_FRACAO (0,9) do arquivo anterior. --aceitar pula as duas conferências (queda legítima, conferida à mão).
#
# Snapshot RRDP: com mais de rrdp-max-delta-count (100) deltas desde a última execução o Routinator baixa o snapshot inteiro do
# repositório, e o do RIPE NCC é grande; o padrão rrdp-timeout (600 s) vale para a requisição toda e o derrubou em 2026-12-20
# ("operation timed out", nenhum ROA do RIPE). RPKI_ROUTINATOR_ARGS (padrão "--rrdp-timeout 1800") vai antes do subcomando.
# Uma saída recusada ou com erro ganha nova tentativa (RPKI_TENTATIVAS, padrão 2; cada uma com o seu timeout): o que já foi
# baixado fica no cache, e a segunda passada costuma só completar o repositório que faltou. Timeout não tenta de novo.
#
# RPKI_DESTINO troca o diretório de saída (testes; o coletor lê RPKI_JSON).
# Saída: 0 = arquivo novo gravado; 1 = falha, timeout ou saída recusada (arquivo anterior preservado).
set -uo pipefail
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

TIMEOUT_S=""
ACEITAR=0
while [[ $# -gt 0 ]]; do
    case "$1" in
        --timeout) TIMEOUT_S="$2"; shift 2 ;;
        --aceitar) ACEITAR=1; shift ;;
        -h|--help) sed -n '7,32p' "${BASH_SOURCE[0]}"; exit 0 ;;
        *) echo "argumento desconhecido: $1" >&2; exit 2 ;;
    esac
done

# Mesma escolha de arquivos compose do arandu-weekly.sh.
if grep -qE '^WEB_NETWORK_NAME=.+' "$REPO_DIR/.env" 2>/dev/null; then
    COMPOSE="docker compose -f docker-compose.yml -f docker-compose.no-nginx.yml"
else
    COMPOSE="docker compose -f docker-compose.yml"
fi
NOME="arandurape-rpki"
DESTINO="${RPKI_DESTINO:-$REPO_DIR/data/cache/rpki}"
log() { echo "[$(date -u +%FT%TZ)] [RPKI] $*"; }

mkdir -p "$DESTINO" || { log "ERRO: não consegui criar $DESTINO"; exit 1; }
if [[ -z "$TIMEOUT_S" ]]; then
    if [[ -f "$DESTINO/vrps.json" ]]; then TIMEOUT_S="${RPKI_TIMEOUT_S:-2700}"; else TIMEOUT_S="${RPKI_TIMEOUT_FRIO_S:-14400}"; log "sem vrps.json anterior: cache frio"; fi
fi
TMP="$DESTINO/vrps.json.tmp"
TENTATIVAS="${RPKI_TENTATIVAS:-2}"
ROUTINATOR_ARGS="${RPKI_ROUTINATOR_ARGS---rrdp-timeout 1800}"
# Nome fixo: duas execuções ao mesmo tempo disputariam o cache. Uma de pé = recusa; uma parada = sobra de interrupção, remove.
if [[ -n "$(docker ps -q --filter "name=^/${NOME}$")" ]]; then
    log "ERRO: já há um Routinator avulso rodando ($NOME)"
    exit 1
fi
docker rm -f "$NOME" >/dev/null 2>&1 || true

# Uma tentativa: 0 = arquivo novo em $TMP aprovado; 1 = erro ou recusa (vale nova tentativa); 2 = timeout.
tentar() {
    log "Routinator avulso (timeout ${TIMEOUT_S}s, tentativa $1/$TENTATIVAS)..."
    local t0=$SECONDS rc
    # A saída vai por stdout para um arquivo do host: o contêiner roda como o usuário do Routinator e não grava em data/.
    # shellcheck disable=SC2086
    timeout --signal=TERM "$TIMEOUT_S" $COMPOSE --profile rpki run --rm --no-TTY --name "$NOME" rpki $ROUTINATOR_ARGS vrps --format json > "$TMP"
    rc=$?
    # Com timeout, o `compose run` morre mas o contêiner não: remove.
    docker rm -f "$NOME" >/dev/null 2>&1 || true
    DUR=$(( SECONDS - t0 ))
    if [[ $rc -ne 0 ]]; then
        rm -f "$TMP"
        [[ $rc -eq 124 ]] && { log "ERRO: timeout em ${DUR}s (o cache baixado até aqui fica no volume)"; return 2; }
        log "ERRO: Routinator saiu com código $rc em ${DUR}s"
        return 1
    fi
    if ! RPKI_ACEITAR="$ACEITAR" python3 - "$TMP" "$DESTINO/vrps.json" <<'EOF'
import collections, json, os, sys
d = json.load(open(sys.argv[1]))
roas = d.get("roas") or []
if not roas:
    sys.exit("sem roas")
por_ta = collections.Counter(r.get("ta") for r in roas)
print(f"{len(roas)} ROAs, {len(d.get('aspas') or [])} ASPAs; por TA: " + ", ".join(f"{t} {n}" for t, n in sorted(por_ta.items())))
if os.environ.get("RPKI_ACEITAR") == "1":
    sys.exit(0)
faltam = [t for t in os.environ.get("RPKI_TAS", "afrinic apnic arin lacnic ripe").split() if not por_ta.get(t)]
if faltam:
    sys.exit(f"sem ROA de: {' '.join(faltam)} (o repositório falhou?)")
try:
    antes = len(json.load(open(sys.argv[2])).get("roas") or [])
except (OSError, ValueError):
    antes = 0
frac = float(os.environ.get("RPKI_MIN_FRACAO", "0.9"))
if antes and len(roas) < frac * antes:
    sys.exit(f"{len(roas)} ROAs, menos de {frac:.0%} dos {antes} do arquivo anterior")
EOF
    then
        rm -f "$TMP"
        log "ERRO: saída do Routinator inválida ou recusada (${DUR}s)"
        return 1
    fi
    return 0
}

t=1
while :; do
    tentar "$t"; RC=$?
    [[ $RC -eq 0 ]] && break
    if [[ $RC -eq 2 || $t -ge $TENTATIVAS ]]; then
        log "ERRO: sem arquivo novo; arquivo anterior preservado (--aceitar se a queda for legítima)"
        exit 1
    fi
    t=$(( t + 1 ))
    sleep "${RPKI_PAUSA_S:-60}"
done
mv -f "$TMP" "$DESTINO/vrps.json"
log "ok em ${DUR}s (tentativa $t): $DESTINO/vrps.json"
