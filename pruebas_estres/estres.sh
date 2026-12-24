#!/usr/bin/env bash
# Uso general con Locust. Uso: estres.sh <etiqueta> <clase|mixto> <usuarios> <altas/s> <duración> <libre|cpu01|cpu05>
. "$(dirname "$0")/comun.sh"; pg_arrancar
L=$1 ESC=$2 U=$3 RATE=$4 DUR=$5 LIM=$6 PORT=58100; SEM=${SEMILLA_DB:-semilla_mejorado}; SJ=$SALIDA/../semilla_$SEM.json
if [ ! -f "$SJ" ] || [ "$(psqlq -d postgres -c "select count(*) from pg_database where datname='$SEM'")" = 0 ]; then
  psqlq -d postgres -c "drop database if exists $SEM" -c "create database $SEM" 2>/dev/null
  servidor $SEM 58099 libre /dev/null; $VENV/bin/python -I $AQUI/sembrar.py http://127.0.0.1:58099 "$SJ"; parar; fi
DB=estres_$L; psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB template $SEM" 2>/dev/null
servidor $DB $PORT $LIM "$SALIDA/${L}_uvicorn.log"
Q="select (select count(*) from quick_activity_responses)||','||(select count(*) from student_participations)||','||(select count(*) from decision_runs)"
ANTES=$(psqlq -d $DB -c "$Q"); REF=$(for i in $(seq 10); do curl -s -o /dev/null -w "%{time_total}\n" http://127.0.0.1:$PORT/health; done | sort -n | sed -n 5p)
$VENV/bin/python -I $AQUI/monitor.py $PID "host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB" "$SALIDA/${L}_monitor.csv" &
( cd $AQUI && SEMILLA="$SJ" ESCENARIO=$ESC $VENV/bin/locust -f locustfile.py --headless -H http://127.0.0.1:$PORT -u $U -r $RATE -t $DUR --stop-timeout 20 --csv "$SALIDA/$L" --only-summary ${LOCUST_EXTRA:-} > "$SALIDA/${L}_locust.txt" 2>&1 )
REC=""; for w in 2 8 20; do sleep $w; REC="$REC $(curl -s -o /dev/null -m 20 -w "%{time_total}" http://127.0.0.1:$PORT/health)"; done
DESPUES=$(psqlq -d $DB -c "$Q")
DUP=$(psqlq -d $DB -c "select (select count(*) from (select 1 from quick_activity_responses group by activity_id,student_id,attempt having count(*)>1) x)||','||(select count(*) from (select 1 from student_participations group by decision_run_id,student_id having count(*)>1) y)")
parar
echo "{\"etiqueta\":\"$L\",\"escenario\":\"$ESC\",\"usuarios\":$U,\"tasa_alta\":$RATE,\"duracion\":\"$DUR\",\"limite\":\"$LIM\",\"arranque_s\":$(python3 -c "print($ARRANQUE/1000)"),\"health_antes_s\":$REF,\"health_despues_s\":\"$REC\",\"filas_antes\":\"$ANTES\",\"filas_despues\":\"$DESPUES\",\"duplicados\":\"$DUP\",\"errores_log_servidor\":$(grep -c -E 'Error|Exception' "$SALIDA/${L}_uvicorn.log")}" | tee "$SALIDA/${L}_meta.json"
