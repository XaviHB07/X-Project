#!/usr/bin/env bash
# Invalidación de sesiones, permisos y memoria, con un reinicio intermedio. Uso: APP_DIR=/ruta invalidacion.sh <etiqueta>
. "$(dirname "$0")/comun.sh"; pg_arrancar; DB=inval_$1; O="$SALIDA/invalidacion_$1.json"; D="host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB"
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
for f in 1 2; do servidor $DB 58095 libre "$SALIDA/invalidacion_$1.log"; ( cd "$APP_DIR" && $VENV/bin/python $AQUI/invalidacion.py http://127.0.0.1:58095 "$D" "$O" $f ); parar; done
