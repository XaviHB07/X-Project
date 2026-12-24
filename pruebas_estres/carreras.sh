#!/usr/bin/env bash
# Condiciones de carrera sobre PostgreSQL. Uso: carreras.sh
. "$(dirname "$0")/comun.sh"; pg_arrancar; DB=carreras
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
servidor $DB 58098 libre "$SALIDA/carreras_uvicorn.log"
$VENV/bin/python -I $AQUI/carreras.py http://127.0.0.1:58098 "host=127.0.0.1 port=$PGPORT_P user=auditor dbname=$DB" "$SALIDA/carreras.json"
parar
