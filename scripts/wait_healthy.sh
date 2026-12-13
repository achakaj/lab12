#!/usr/bin/env bash
# Attend que les conteneurs passent a l'etat healthy puis appelle /health.
# Usage : scripts/wait_healthy.sh [spring|express|laravel ...]   (defaut : les trois)
# Affiche le temps d'attente en secondes (utilise pour le temps de demarrage).
set -euo pipefail
source "$(dirname "$0")/lib.sh"

TIMEOUT="${WAIT_TIMEOUT:-480}"
frameworks=("$@")
if [ ${#frameworks[@]} -eq 0 ]; then frameworks=(spring express laravel); fi

wait_container() {
  local name="$1" start now status
  start=$(date +%s)
  while true; do
    status="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$name" 2>/dev/null || echo absent)"
    now=$(date +%s)
    if [ "$status" = "healthy" ]; then
      echo $((now - start))
      return 0
    fi
    if [ $((now - start)) -ge "$TIMEOUT" ]; then
      echo "timeout : $name est '$status' apres ${TIMEOUT}s" >&2
      return 1
    fi
    sleep 1
  done
}

wait_container mysql_lab > /dev/null
for fw in "${frameworks[@]}"; do
  c="$(container_of "$fw")"
  secs="$(wait_container "$c")"
  url="http://$TARGET_HOST:$(port_of "$fw")/health"
  body="$(curl -fsS --max-time 5 "$url")"
  log "$fw ($c) healthy en ${secs}s, $url -> $body" >&2
  echo "$fw;$secs"
done
