#!/usr/bin/env bash
# Decrit la machine hote et les versions utilisees (Linux, macOS ou Git Bash sous Windows).
# Usage : scripts/machine_info.sh [fichier_sortie]
set -uo pipefail
source "$(dirname "$0")/lib.sh"
out="${1:-/dev/stdout}"

cpu_model() {
  if [ -r /proc/cpuinfo ]; then
    grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ *//'
  elif command -v powershell.exe > /dev/null 2>&1; then
    powershell.exe -NoProfile -Command '(Get-CimInstance Win32_Processor).Name' | tr -d '\r'
  elif command -v sysctl > /dev/null 2>&1; then
    sysctl -n machdep.cpu.brand_string
  fi
}

ram_mb() {
  if command -v free > /dev/null 2>&1; then
    free -m | awk '/^Mem:/ {print $2}'
  elif command -v powershell.exe > /dev/null 2>&1; then
    powershell.exe -NoProfile -Command '[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1MB)' | tr -d '\r'
  fi
}

os_name() {
  if command -v powershell.exe > /dev/null 2>&1; then
    powershell.exe -NoProfile -Command '(Get-CimInstance Win32_OperatingSystem).Caption + " " + (Get-CimInstance Win32_OperatingSystem).Version' | tr -d '\r'
  elif [ -r /etc/os-release ]; then
    # shellcheck disable=SC1091
    . /etc/os-release; echo "$PRETTY_NAME"
  else
    uname -sr
  fi
}

JM="$(find_jmeter 2>/dev/null || true)"
{
  echo "date=$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
  echo "cpu_model=$(cpu_model)"
  echo "nproc=$(nproc 2>/dev/null || getconf _NPROCESSORS_ONLN)"
  echo "ram_mb=$(ram_mb)"
  echo "os=$(os_name)"
  echo "kernel=$(uname -srm)"
  echo "docker_version=$(docker version --format '{{.Server.Version}}' 2>/dev/null)"
  echo "docker_compose=$(docker compose version --short 2>/dev/null)"
  echo "docker_ncpu=$(docker info --format '{{.NCPU}}' 2>/dev/null)"
  echo "docker_mem_mb=$(( $(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0) / 1024 / 1024 ))"
  echo "docker_os=$(docker info --format '{{.OperatingSystem}} / {{.KernelVersion}}' 2>/dev/null)"
  echo "java=$(java -version 2>&1 | head -1)"
  echo "node=$(node --version 2>/dev/null)"
  echo "php=$(php -r 'echo PHP_VERSION;' 2>/dev/null)"
  if [ -n "$JM" ]; then
    echo "jmeter=$("$JM" --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -1)"
  fi
} > "$out"
