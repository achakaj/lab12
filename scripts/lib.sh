#!/usr/bin/env bash
# Fonctions communes aux scripts du lab 12 (a sourcer, pas a executer)

LAB_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$LAB_ROOT" || exit 1

# Charge .env sans ecraser les variables deja definies dans l'environnement
load_env() {
  local file="$LAB_ROOT/.env" key value
  if [ ! -f "$file" ]; then
    echo "Fichier .env absent : cp .env.example .env puis adapter les valeurs" >&2
    exit 1
  fi
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    case "$line" in ''|'#'*) continue ;; esac
    key="${line%%=*}"
    value="${line#*=}"
    # guillemets optionnels autour de la valeur
    case "$value" in
      \"*\") value="${value#\"}"; value="${value%\"}" ;;
      \'*\') value="${value#\'}"; value="${value%\'}" ;;
    esac
    if [ -z "${!key+x}" ]; then
      export "$key=$value"
    fi
  done < "$file"
}
load_env

SPRING_HOST_PORT="${SPRING_HOST_PORT:-8080}"
EXPRESS_HOST_PORT="${EXPRESS_HOST_PORT:-3000}"
LARAVEL_HOST_PORT="${LARAVEL_HOST_PORT:-8000}"
TARGET_HOST="${TARGET_HOST:-localhost}"

# Nom de service compose et de conteneur pour chaque framework
container_of() {
  case "$1" in
    spring) echo spring_app ;;
    express) echo express_app ;;
    laravel|laravel_artisan) echo laravel_app ;;
    *) echo "framework inconnu : $1" >&2; return 1 ;;
  esac
}

service_of() {
  case "$1" in
    laravel_artisan) echo laravel ;;
    *) echo "$1" ;;
  esac
}

port_of() {
  case "$1" in
    spring) echo "$SPRING_HOST_PORT" ;;
    express) echo "$EXPRESS_HOST_PORT" ;;
    laravel|laravel_artisan) echo "$LARAVEL_HOST_PORT" ;;
    *) return 1 ;;
  esac
}

# Interpreteur python qui fonctionne vraiment (sous Windows python3 peut etre un raccourci du Store)
find_python() {
  local cand
  for cand in python3 python; do
    if command -v "$cand" > /dev/null 2>&1 && "$cand" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 8) else 1)' > /dev/null 2>&1; then
      echo "$cand"
      return 0
    fi
  done
  echo "python 3 introuvable" >&2
  return 1
}

# Commande jmeter : JMETER_BIN dans .env, sinon jmeter dans le PATH
find_jmeter() {
  if [ -n "${JMETER_BIN:-}" ] && [ -e "$JMETER_BIN" ]; then
    echo "$JMETER_BIN"
  elif command -v jmeter > /dev/null 2>&1; then
    command -v jmeter
  else
    echo "JMeter introuvable : renseigner JMETER_BIN dans .env" >&2
    return 1
  fi
}

compose() {
  docker compose -f "$LAB_ROOT/docker-compose.yml" "$@"
}

log() {
  printf '[%s] %s\n' "$(date '+%H:%M:%S')" "$*"
}
