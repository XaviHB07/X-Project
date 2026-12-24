#!/usr/bin/env bash
# Quiz en vivo: 50 estudiantes + docente. Uso: quiz.sh <etiqueta> <estudiantes> <libre|cpu01|cpu05> [puerto]
. "$(dirname "$0")/comun.sh"; pg_arrancar
L=$1; N=$2; LIM=$3; PORT=${4:-58002}; DB=quiz_$L
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
servidor $DB $PORT $LIM "$SALIDA/quiz_$L.log"
$VENV/bin/python -I $AQUI/carga_quiz_en_vivo.py --base http://127.0.0.1:$PORT --pid $PID --students $N --label $L --out "$SALIDA/quiz_$L.json" \
  --pg "host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB" > /dev/null 2> "$SALIDA/quiz_$L.err"
parar; echo "arranque_ms=$ARRANQUE"
python3 - "$SALIDA/quiz_$L.json" <<'P'
import json,sys
d=json.load(open(sys.argv[1])); f=d["fases"]["3_quiz_en_vivo"]
print(d["etiqueta"],"registradas",d["respuestas_registradas"],"/",d["respuestas_esperadas"],"errores",d["total_errores"],"cpu",f.get("cpu_nucleos_promedio"),"rps",f["solicitudes_por_s"],"tx/s",f.get("bd_transacciones_por_s"),"mem",d["memoria_pico_mb"])
print("  ",{k:(v["n"],v["errores"],v["p50_ms"],v["p95_ms"]) for k,v in d["endpoints"].items() if k in("login","cambio_clave","estudiante_sondeo","docente_sondeo","responder")})
print("  ",{k:v for k,v in d["clasificacion_respuestas"].items() if v},"no persistidas:",d["aceptadas_no_persistidas"])
P
