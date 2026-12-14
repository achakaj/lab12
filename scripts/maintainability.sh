#!/usr/bin/env bash
# Criteres de maintenabilite mesures par commande (et non estimes) :
# lignes de code ecrites a la main, nombre de dependances embarquees, taille des images,
# temps de build (optionnel, BUILD_NO_CACHE=1) et temps de demarrage (depuis startup.csv).
# Usage : scripts/maintainability.sh [mode]   -> docs/maintainability.md
set -euo pipefail
source "$(dirname "$0")/lib.sh"
mode="${1:-full}"
out="docs/maintainability.md"
mkdir -p docs

# lignes non vides des fichiers ecrits pour le lab (hors code genere et dependances)
count_lines() {
  cat "$@" | tr -d '\r' | grep -cv '^[[:space:]]*$'
}
spring_files=$(find springboot/src/main -type f \( -name '*.java' -o -name '*.properties' \))
express_files=$(find express/src -type f -name '*.js')
laravel_files="laravel/app/Models/Product.php laravel/app/Http/Controllers/ProductController.php laravel/routes/api.php laravel/bootstrap/app.php"
# shellcheck disable=SC2086
loc_spring=$(count_lines $spring_files)
# shellcheck disable=SC2086
loc_express=$(count_lines $express_files)
# shellcheck disable=SC2086
loc_laravel=$(count_lines $laravel_files)
loc_docker_spring=$(count_lines springboot/Dockerfile)
loc_docker_express=$(count_lines express/Dockerfile)
loc_docker_laravel=$(count_lines laravel/Dockerfile laravel/docker/*)

# dependances reellement embarquees dans les images
deps_spring=$(docker run --rm --entrypoint unzip lab12-spring:latest -l app.jar | grep -c 'BOOT-INF/lib/.*\.jar' || true)
deps_express=$(docker run --rm --entrypoint sh lab12-express:latest -c 'npm ls --omit=dev --all --parseable 2>/dev/null | tail -n +2 | sort -u | wc -l' || true)
deps_laravel=$(docker run --rm --entrypoint php lab12-laravel:latest -r '$j=json_decode(file_get_contents("vendor/composer/installed.json"),true); echo count($j["packages"] ?? $j);' || true)

size_mb() {
  docker image inspect -f '{{.Size}}' "$1" | awk '{printf "%.0f", $1/1000/1000}'
}

disk_size() {
  docker image ls --format '{{.Size}}' "$1" | head -1
}

build_time() {
  local svc="$1" t0
  t0=$(date +%s)
  compose build --no-cache "$svc" > /dev/null 2>&1
  echo $(( $(date +%s) - t0 ))
}
if [ "${BUILD_NO_CACHE:-0}" = "1" ]; then
  bt_spring=$(build_time spring); bt_express=$(build_time express); bt_laravel=$(build_time laravel)
else
  bt_spring="non mesure"; bt_express="non mesure"; bt_laravel="non mesure"
fi

startup() {
  local f="results/$mode/startup.csv"
  if [ -f "$f" ]; then
    awk -F';' -v fw="$1" '$1==fw {print $3}' "$f" | sort -n | awk '{a[NR]=$1} END {if (NR==0) print "n/d"; else print a[int((NR+1)/2)]}'
  else
    echo "n/d"
  fi
}

{
  echo "<!-- fichier produit par scripts/maintainability.sh $mode le $(date -u '+%Y-%m-%d %H:%M UTC') -->"
  echo "| Critere | Spring Boot | Express.js | Laravel |"
  echo "|---|---:|---:|---:|"
  echo "| Lignes de code applicatif (non vides) | $loc_spring | $loc_express | $loc_laravel |"
  echo "| Lignes Dockerfile et configuration serveur | $loc_docker_spring | $loc_docker_express | $loc_docker_laravel |"
  echo "| Dependances embarquees (jars, paquets npm, paquets composer) | $deps_spring | $deps_express | $deps_laravel |"
  echo "| Taille de l'image, contenu compresse (Mo, docker image inspect) | $(size_mb lab12-spring:latest) | $(size_mb lab12-express:latest) | $(size_mb lab12-laravel:latest) |"
  echo "| Taille de l'image sur disque (docker image ls) | $(disk_size lab12-spring:latest) | $(disk_size lab12-express:latest) | $(disk_size lab12-laravel:latest) |"
  echo "| Build sans cache (s) | $bt_spring | $bt_express | $bt_laravel |"
  echo "| Demarrage jusqu'a healthy, mediane (s, mode $mode) | $(startup spring) | $(startup express) | $(startup laravel) |"
} > "$out"
cat "$out"

# remplace la section MAINTENABILITE de docs/RAPPORT.md par le tableau ci-dessus
report="docs/RAPPORT.md"
if [ -f "$report" ] && grep -q '<!-- MAINTENABILITE:DEBUT -->' "$report"; then
  awk -v table="$out" '
    /<!-- MAINTENABILITE:DEBUT -->/ { print; while ((getline line < table) > 0) print line; skip = 1; next }
    /<!-- MAINTENABILITE:FIN -->/ { skip = 0 }
    !skip { print }
  ' "$report" > "$report.tmp" && mv "$report.tmp" "$report"
  echo "section maintenabilite de $report mise a jour"
fi
