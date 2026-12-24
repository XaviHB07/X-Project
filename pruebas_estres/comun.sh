# Funciones comunes de las pruebas locales (datos ficticios, solo 127.0.0.1).
set -u
AQUI=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
VENV=${VENV:-$HOME/.cache/lobo_pruebas/venv}          # entorno con requirements-dev.txt
SALIDA=${SALIDA:-$AQUI/../../resultados_locales}      # carpeta de resultados
PGDIR=${PGDIR:-/dev/shm/lobo_pg}; PGPORT_P=55432; PGBIN=${PGBIN:-/usr/lib/postgresql/17/bin}
APP_DIR=${APP_DIR:-$(cd "$AQUI/.." && pwd)}
mkdir -p "$SALIDA"
psqlq() { psql -h 127.0.0.1 -p $PGPORT_P -U auditor -q -t -A "$@"; }
pg_arrancar() {
  [ -d $PGDIR/data ] || { mkdir -p $PGDIR; $PGBIN/initdb -D $PGDIR/data -U auditor --auth=trust -E UTF8 >/dev/null; }
  $PGBIN/pg_ctl -D $PGDIR/data status >/dev/null 2>&1 || $PGBIN/pg_ctl -w -D $PGDIR/data -o "-p $PGPORT_P -k $PGDIR -c listen_addresses=127.0.0.1 -c max_connections=100" -l $PGDIR/log.txt start >/dev/null
}
pg_parar() { $PGBIN/pg_ctl -D $PGDIR/data stop >/dev/null 2>&1; }
# servidor <base> <puerto> <libre|cpu01|cpu05> <registro> ; deja PID y ARRANQUE
servidor() {
  local db=$1 port=$2 lim=$3 log=$4 pre=""
  case $lim in cpu01) pre="systemd-run --user --scope --quiet -p CPUQuota=10% -p MemoryMax=512M -p MemorySwapMax=0";;
               cpu05) pre="systemd-run --user --scope --quiet -p CPUQuota=50% -p MemoryMax=512M -p MemorySwapMax=0";; esac
  local t0=$(date +%s%N)
  ( cd "$APP_DIR" && export APP_ENV=development LOG_LEVEL=WARNING ADMIN_USERNAME=admin.carga ADMIN_PASSWORD=Clave-Ficticia-Carga-01 \
      DATABASE_URL="postgresql+psycopg://auditor@127.0.0.1:$PGPORT_P/$db" && unset AUTH_COOKIE_SECURE LIVE_RESULTS_EMAILS_ENABLED && \
      exec $pre $VENV/bin/uvicorn src.api.main:app --host 127.0.0.1 --port $port --log-level warning ) > "$log" 2>&1 &
  for i in $(seq 1 600); do curl -s -o /dev/null http://127.0.0.1:$port/health && break; sleep 0.2; done
  ARRANQUE=$(( ($(date +%s%N) - t0) / 1000000 ))
  PID=$(pgrep -f "[u]vicorn src.api.main:app --host 127.0.0.1 --port $port" | tail -1)
}
parar() { kill $PID 2>/dev/null; while kill -0 $PID 2>/dev/null; do sleep 0.2; done; }
