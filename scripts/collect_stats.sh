#!/usr/bin/env bash
# Echantillonne docker stats toutes les 2 s PENDANT un test (et non une seule photo apres).
# Usage : scripts/collect_stats.sh <fichier.csv> <fichier_stop> <conteneur...>
# S'arrete quand <fichier_stop> existe (ou sur SIGTERM).
# Format : timestamp;container;cpu%;memusage;memperc;netio;blockio
set -uo pipefail

out="$1"; stop_file="$2"; shift 2
interval="${STATS_INTERVAL:-2}"
running=1
trap 'running=0' TERM INT

echo "timestamp;container;cpu%;memusage;memperc;netio;blockio" > "$out"
while [ "$running" -eq 1 ] && [ ! -e "$stop_file" ]; do
  t0=$(date +%s)
  ts="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  docker stats --no-stream --format '{{.Name}};{{.CPUPerc}};{{.MemUsage}};{{.MemPerc}};{{.NetIO}};{{.BlockIO}}' "$@" 2>/dev/null \
    | tr -d '\r' | sed "s/^/$ts;/" >> "$out"
  # docker stats prend deja environ 1 a 2 s : on complete jusqu'a l'intervalle
  elapsed=$(( $(date +%s) - t0 ))
  if [ "$elapsed" -lt "$interval" ]; then
    sleep $((interval - elapsed))
  fi
done
