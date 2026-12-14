#!/usr/bin/env bash
# Lance UNE execution JMeter contre UNE API, avec reset de la base avant et apres,
# collecte docker stats pendant le test, logs de l'API et tableau de bord JMeter.
#
# Usage : scripts/run_scenario.sh <framework> <read|crud> <users> <ramp_s> <duree_s> <run>
#   framework : spring | express | laravel | laravel_artisan
# Variables : MODE (smoke|full, defaut full), WARMUP=1 (resultats ecartes), DASHBOARD=0 (pas de -g)
set -euo pipefail
source "$(dirname "$0")/lib.sh"

if [ $# -ne 6 ]; then
  sed -n '2,8p' "$0"; exit 2
fi
fw="$1"; scenario="$2"; users="$3"; ramp="$4"; duration="$5"; run="$6"
case "$scenario" in read|crud) ;; *) echo "scenario inconnu : $scenario (read ou crud)" >&2; exit 2 ;; esac

MODE="${MODE:-full}"
container="$(container_of "$fw")"
port="$(port_of "$fw")"
JMETER="$(find_jmeter)"
export HEAP="${JMETER_HEAP:--Xms1g -Xmx1g}"

name="${fw}_${scenario}_${users}_${run}"
res_dir="results/$MODE"
log_dir="logs/$MODE"
if [ "${WARMUP:-0}" = "1" ]; then
  res_dir="results/$MODE/warmup"
  log_dir="logs/$MODE/warmup"
fi
mkdir -p "$res_dir" "$log_dir"

jtl="$res_dir/$name.jtl"
stats="$res_dir/stats_$name.csv"
jmcpu="$res_dir/jmcpu_$name.csv"
stop_file="$res_dir/.stop_$name"
# JMeter ajoute a un .jtl existant : on repart d'un fichier vide
rm -f "$jtl" "$stats" "$jmcpu" "$stop_file"

scripts/reset_db.sh > /dev/null

start_iso="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
scripts/collect_stats.sh "$stats" "$stop_file" "$container" mysql_lab &
stats_pid=$!

log "JMeter $name : $users utilisateurs, rampe ${ramp}s, duree ${duration}s, port $port"
# chemins relatifs : evite les soucis d'encodage du dossier (accents, espaces) sous Windows
jm_t0=$(date +%s)
set +e
"$JMETER" -n -t jmeter/testplan.jmx \
  -Jhost="$TARGET_HOST" -Jport="$port" -Jscenario="$scenario" \
  -Jthreads="$users" -Jramp="$ramp" -Jduration="$duration" -Jpause="${PAUSE_MS:-0}" \
  -Jcpulog="$jmcpu" \
  -Jjmeter.save.saveservice.output_format=csv \
  -l "$jtl" -j "$log_dir/jmeter_$name.log" > "$log_dir/jmeter_console_$name.txt" 2>&1
jm_status=$?
set -e
jm_wall=$(( $(date +%s) - jm_t0 ))

touch "$stop_file"
wait "$stats_pid" 2>/dev/null || true
rm -f "$stop_file"
end_iso="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"

if [ "$jm_status" -ne 0 ]; then
  echo "JMeter a echoue (code $jm_status), voir $log_dir/jmeter_console_$name.txt" >&2
  exit "$jm_status"
fi

count_rows() {
  docker exec -e MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysql_lab \
    mysql -uroot -N -B "${MYSQL_DATABASE:-products_db}" -e 'SELECT COUNT(*) FROM products' | tr -d '\r'
}

# Vidange : un serveur sature (ex. artisan serve) peut encore traiter des requetes en file
# apres l'arret de JMeter. On attend que le nombre de lignes soit stable avant de compter et de reset.
drain_start=$(date +%s)
prev="$(count_rows)"
while true; do
  sleep 3
  rows_after="$(count_rows)"
  if [ "$rows_after" = "$prev" ]; then
    break
  fi
  prev="$rows_after"
  if [ $(( $(date +%s) - drain_start )) -ge "${DRAIN_TIMEOUT:-180}" ]; then
    echo "$name : la table change encore apres ${DRAIN_TIMEOUT:-180}s" >&2
    break
  fi
done
drain_s=$(( $(date +%s) - drain_start ))

# Logs de l'API pendant le test, lignes ERROR et OOM kill
docker logs --since "$start_iso" "$container" > "$log_dir/app_$name.log" 2>&1 || true
log_errors="$(grep -ciE '(^|[^a-z])(error|exception|fatal)' "$log_dir/app_$name.log" || true)"
oom="$(docker inspect -f '{{.State.OOMKilled}}' "$container" 2>/dev/null || echo unknown)"
# duree anormale (mise en veille de la machine, blocage de Docker...) : le test est a rejouer
if [ "$jm_wall" -gt $(( duration + ramp + ${JMETER_OVERHEAD_MAX:-240} )) ]; then
  echo "$name : JMeter a dure ${jm_wall}s pour ${duration}s prevus (mise en veille ?), test a rejouer" | tee -a "$log_dir/anomalies.txt" >&2
fi
if [ "$log_errors" != "0" ] || [ "$oom" = "true" ]; then
  echo "$name : $log_errors ligne(s) d'erreur dans les logs, OOMKilled=$oom" | tee -a "$log_dir/anomalies.txt" >&2
fi

scripts/reset_db.sh > /dev/null

if [ "${WARMUP:-0}" != "1" ]; then
  runs_csv="$res_dir/runs.csv"
  [ -f "$runs_csv" ] || echo "name;framework;scenario;users;ramp;duration;run;start;end;rows_after;log_errors;oom_killed;drain_s;jmeter_wall_s" > "$runs_csv"
  echo "$name;$fw;$scenario;$users;$ramp;$duration;$run;$start_iso;$end_iso;$rows_after;$log_errors;$oom;$drain_s;$jm_wall" >> "$runs_csv"

  if [ "${DASHBOARD:-1}" = "1" ]; then
    # -o exige un dossier vide ou inexistant (le sujet reutilise "reports" et echoue)
    report_dir="reports/$MODE/$name"
    rm -rf "$report_dir"
    mkdir -p "reports/$MODE"
    "$JMETER" -g "$jtl" -o "$report_dir" -j "$log_dir/jmeter_report_$name.log" > /dev/null 2>&1 \
      || echo "generation du tableau de bord echouee pour $name" >&2
  fi
fi
log "fin $name (lignes apres test : $rows_after, vidange ${drain_s}s)"
