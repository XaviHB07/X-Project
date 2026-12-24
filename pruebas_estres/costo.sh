#!/usr/bin/env bash
# Costo por petición. Uso: costo.sh <etiqueta>
. "$(dirname "$0")/comun.sh"; pg_arrancar; DB=costo_$1
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
servidor $DB 58005 libre "$SALIDA/costo_$1.log"
$VENV/bin/python -I $AQUI/costo_por_peticion.py http://127.0.0.1:58005 $PID "host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB" | tee "$SALIDA/costo_$1.txt"
parar
