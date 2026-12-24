#!/usr/bin/env bash
# Actualiza una base creada por la versión ORIGINAL y comprueba datos, ingreso y vuelta atrás.
# Uso: ORIGINAL=/ruta/X-Project-main actualizacion.sh
. "$(dirname "$0")/comun.sh"; pg_arrancar; NUEVO=$APP_DIR; DB=actualizacion; LOG="$SALIDA/actualizacion.log"; B=http://127.0.0.1:58097
psqlq -d postgres -c "drop database if exists $DB" -c "create database $DB" 2>/dev/null
huella() { for t in $TABLAS; do cols=$(cat /dev/shm/cols_$t); echo "$t $(psqlq -d $DB -c "select count(*)||' '||md5(coalesce(string_agg(x::text,'|' order by x::text),'')) from (select $cols from $t) x")"; done; }
entrar() { curl -s -o /dev/null -w "%{http_code}" -X POST $B/auth/login -H 'Content-Type: application/json' -d "{\"username\":\"$1\",\"password\":\"$2\"}"; }
APP_DIR=$ORIGINAL; servidor $DB 58097 libre "$LOG"; $VENV/bin/python -I $AQUI/sembrar.py $B /dev/shm/semilla_act.json; parar
TABLAS=$(psqlq -d $DB -c "select tablename from pg_tables where schemaname='public' and tablename not in ('auth_sessions') order by 1")
for t in $TABLAS; do psqlq -d $DB -c "select string_agg(quote_ident(column_name), ',' order by ordinal_position) from information_schema.columns where table_schema='public' and table_name='$t'" > /dev/shm/cols_$t; done
huella > /dev/shm/h1
APP_DIR=$NUEVO; servidor $DB 58097 libre "$LOG"; huella > /dev/shm/h2
diff /dev/shm/h1 /dev/shm/h2 && echo "datos idénticos tras actualizar: $(wc -l < /dev/shm/h1) tablas"
echo "tablas nuevas: $(psqlq -d $DB -c "select string_agg(tablename,', ') from pg_tables where schemaname='public' and tablename in ('auth_attempts','trusted_devices','grade_audit')")"
echo "ingreso con claves anteriores: docente $(entrar 44000001 Clave-Ficticia-01-10000044) estudiante $(entrar E1X01 Clave-Ficticia-01-10X1E) admin $(entrar admin.carga Clave-Ficticia-Carga-01)"
echo "hash tras ingresar: $(psqlq -d $DB -c "select split_part(password_hash,'\$',2)||' / sin ingresar: '||(select split_part(password_hash,'\$',1) from users where username='E1X02') from users where username='E1X01'")"
parar
APP_DIR=$ORIGINAL; servidor $DB 58097 libre "$LOG"
echo "vuelta a la versión original: cuenta que no ingresó $(entrar E1X02 Clave-Ficticia-01-20X1E), cuenta ya migrada a Argon2id $(entrar E1X01 Clave-Ficticia-01-10X1E)"; parar; rm -f /dev/shm/cols_* /dev/shm/h1 /dev/shm/h2 /dev/shm/semilla_act.json
