#!/usr/bin/env bash
# Protocole complet du lab 12, en une commande.
#   ./scripts/run_all.sh            protocole complet (durees du sujet, 3 repetitions)
#   QUICK=1 ./scripts/run_all.sh    test de fumee (durees minuscules, 1 repetition)
# Variables utiles : REPEATS, FRAMEWORKS, SCENARIOS, ARTISAN=0|1, COOLDOWN, WARMUP_DURATION
# Regles : une seule API demarree a la fois (+ MySQL), reset de la base avant et apres
# chaque test, echauffement ecarte, pause entre les tests, ordre des frameworks tourne a chaque serie.
set -euo pipefail
source "$(dirname "$0")/lib.sh"

if [ "${QUICK:-0}" = "1" ]; then
  export MODE=smoke
  # users:rampe:duree
  LEVELS="${LEVELS:-10:1:10 50:2:10 100:3:10 200:4:10}"
  WARMUP_DURATION="${WARMUP_DURATION:-5}"
  COOLDOWN="${COOLDOWN:-3}"
  REPEATS="${REPEATS:-1}"
else
  export MODE=full
  LEVELS="${LEVELS:-10:5:60 50:10:120 100:15:180 200:20:240}"
  WARMUP_DURATION="${WARMUP_DURATION:-30}"
  COOLDOWN="${COOLDOWN:-45}"
  REPEATS="${REPEATS:-3}"
fi
read -r -a FW_BASE <<< "${FRAMEWORKS:-spring express laravel}"
read -r -a SCENARIO_LIST <<< "${SCENARIOS:-read crud}"
ARTISAN="${ARTISAN:-1}"
ALL_APPS=(spring express laravel)

mkdir -p "results/$MODE" "logs/$MODE" "reports/$MODE"

# Empeche la mise en veille pendant le protocole (Windows) : un passage smoke a ete fausse par
# une mise en veille. Sous Linux : lancer "systemd-inhibit ./scripts/run_all.sh".
awake_stop="results/$MODE/.stop_awake"
rm -f "$awake_stop"
if command -v powershell.exe > /dev/null 2>&1; then
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/keep_awake.ps1 "$awake_stop" > /dev/null 2>&1 &
fi
trap 'touch "$awake_stop"' EXIT
log "mode $MODE, niveaux [$LEVELS], $REPEATS repetition(s), echauffement ${WARMUP_DURATION}s, pause ${COOLDOWN}s"

scripts/machine_info.sh "results/$MODE/machine.txt"
cat "results/$MODE/machine.txt"

PY="$(find_python)"
find_jmeter > /dev/null

# 1. Images et verification du contrat avec les trois API demarrees
log "construction des images"
compose build
compose up -d mysql spring express laravel
scripts/wait_healthy.sh spring express laravel > /dev/null
scripts/reset_db.sh
"$PY" scripts/check_contract.py \
  "spring=http://$TARGET_HOST:$SPRING_HOST_PORT" \
  "express=http://$TARGET_HOST:$EXPRESS_HOST_PORT" \
  "laravel=http://$TARGET_HOST:$LARAVEL_HOST_PORT" | tee "results/$MODE/contract_check.txt"
scripts/reset_db.sh

startup_csv="results/$MODE/startup.csv"
[ -f "$startup_csv" ] || echo "framework;series;seconds_to_healthy" > "$startup_csv"

# Demarre uniquement l'API testee (les deux autres sont arretees)
start_only() {
  local fw="$1" svc others=() a
  svc="$(service_of "$fw")"
  for a in "${ALL_APPS[@]}"; do
    if [ "$a" != "$svc" ]; then others+=("$a"); fi
  done
  compose stop "${others[@]}" > /dev/null 2>&1 || true
  compose stop "$svc" > /dev/null 2>&1 || true
  if [ "$fw" = "laravel_artisan" ]; then
    docker compose -f docker-compose.yml -f docker-compose.artisan-serve.yml up -d --force-recreate laravel >&2
  elif [ "$fw" = "laravel" ]; then
    # recree le conteneur au cas ou la variante artisan serve l'aurait remplace
    compose up -d --force-recreate laravel >&2
  else
    compose up -d "$svc" >&2
  fi
  scripts/wait_healthy.sh "$fw" | cut -d';' -f2
}

run_framework_block() {
  local fw="$1" series="$2" secs scenario level users ramp dur
  log "=== serie $series : $fw ==="
  secs="$(start_only "$fw")"
  echo "$fw;$series;$secs" >> "$startup_csv"
  for scenario in "${SCENARIO_LIST[@]}"; do
    # echauffement (JIT, opcache, pools) : resultats ecartes
    WARMUP=1 scripts/run_scenario.sh "$fw" "$scenario" 10 "$(( WARMUP_DURATION < 5 ? 1 : 5 ))" "$WARMUP_DURATION" "s$series"
    sleep "$COOLDOWN"
    for level in $LEVELS; do
      IFS=: read -r users ramp dur <<< "$level"
      scripts/run_scenario.sh "$fw" "$scenario" "$users" "$ramp" "$dur" "r$series"
      sleep "$COOLDOWN"
    done
  done
  # logs complets du bloc, ajoutes au fichier du framework (logs_spring.txt, ...)
  {
    echo "===== serie $series, $(date -u '+%Y-%m-%dT%H:%M:%SZ') ====="
    docker logs "$(container_of "$fw")" 2>&1
  } >> "logs/$MODE/logs_$fw.txt"
}

n=${#FW_BASE[@]}
for ((r = 1; r <= REPEATS; r++)); do
  # rotation de l'ordre : spring express laravel, puis express laravel spring, ...
  order=()
  for ((i = 0; i < n; i++)); do order+=("${FW_BASE[$(( (i + r - 1) % n ))]}"); done
  log "serie $r, ordre : ${order[*]}"
  for fw in "${order[@]}"; do
    run_framework_block "$fw" "$r"
  done
done

# Serie supplementaire : Laravel sur "php artisan serve" (setup du sujet), une seule fois
if [ "$ARTISAN" = "1" ]; then
  run_framework_block laravel_artisan 1
  compose up -d --force-recreate laravel > /dev/null
fi

log "agregation"
"$PY" scripts/aggregate.py --mode "$MODE"
log "termine : results/$MODE/summary.csv, docs/results_$MODE.md, docs/charts/$MODE/"
