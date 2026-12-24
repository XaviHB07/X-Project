#!/usr/bin/env bash
# Pruebas en navegador. Uso: navegador.sh <carpeta_capturas>
. "$(dirname "$0")/comun.sh"; pg_arrancar; DB=navegador; mkdir -p "$1"
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
servidor $DB 58096 libre "$1/servidor.log"; $VENV/bin/python -I $AQUI/navegador.py http://127.0.0.1:58096 "$1"; parar
[ -s "$1/servidor.log" ] || rm -f "$1/servidor.log"
