#!/usr/bin/env bash
# Memoria en prueba sostenida: carga, reposo y segunda carga sobre el mismo proceso.
# Uso: sostenida.sh <etiqueta> <min_carga> <min_reposo> <min_segunda_carga> <libre|cpu01|cpu05>   (requiere la semilla de estres.sh)
. "$(dirname "$0")/comun.sh"; pg_arrancar
L=$1 LIM=$5 PORT=58100 SEM=${SEMILLA_DB:-semilla_mejorado}; SJ=$SALIDA/../semilla_$SEM.json; DB=estres_$L; F="$SALIDA/${L}_fases.txt"
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB template $SEM" 2>/dev/null
servidor $DB $PORT $LIM "$SALIDA/${L}_uvicorn.log"
$VENV/bin/python -I $AQUI/monitor.py $PID "host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB" "$SALIDA/${L}_monitor.csv" &
carga() { ( cd $AQUI && SEMILLA="$SJ" ESCENARIO=clase $VENV/bin/locust -f locustfile.py --headless -H http://127.0.0.1:$PORT -u 50 -r 5 -t ${2}m --stop-timeout 20 --csv "$SALIDA/${L}_$1" --only-summary > "$SALIDA/${L}_$1_locust.txt" 2>&1 ); }
marca() { echo "$(date +%s.%N | cut -c1-13) $1" >> "$F"; }; : > "$F"
marca inicio; sleep 20; marca carga1; carga carga1 $2; marca reposo
for s in 0 5 15 30; do sleep $s; echo "  health $(curl -s -o /dev/null -m 20 -w "%{time_total}" http://127.0.0.1:$PORT/health)" >> "$F"; done
sleep $(( $3 * 60 - 50 )); marca carga2; carga carga2 $4; marca final; sleep 60; marca fin
parar; grep -c -E 'Error|Exception' "$SALIDA/${L}_uvicorn.log"
