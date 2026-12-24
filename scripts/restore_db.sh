#!/usr/bin/env bash
# Restaura una copia de backup_db.sh en una base VACÍA (INF-01).
# Uso: RESTORE_URL=... BACKUP_PASSPHRASE=... scripts/restore_db.sh copias/lobo_X.dump.gpg
# Se niega a escribir sobre una base que ya tenga tablas.
set -euo pipefail
export GNUPGHOME=$(mktemp -d); trap 'rm -rf "$GNUPGHOME"' EXIT
: "${RESTORE_URL:?definir RESTORE_URL (base de destino, vacía)}"; : "${BACKUP_PASSPHRASE:?}"; FILE=${1:?indicar el archivo}
URL=${RESTORE_URL/postgresql+psycopg:/postgresql:}
(cd "$(dirname "$FILE")" && sha256sum -c --quiet "$(basename "$FILE").sha256")
N=$(psql "$URL" -Atc "select count(*) from information_schema.tables where table_schema='public'")
[ "$N" = 0 ] || { echo "La base de destino ya tiene $N tablas: se cancela."; exit 1; }
gpg --batch --quiet --pinentry-mode loopback --passphrase-fd 3 --decrypt "$FILE" 3<<<"$BACKUP_PASSPHRASE" \
  | pg_restore --no-owner --no-privileges --exit-on-error --single-transaction --dbname="$URL"
psql "$URL" -Atc "select 'usuarios='||(select count(*) from users)||' estudiantes='||(select count(*) from students)||' notas='||(select count(*) from student_participations)"
echo "Restauración completa."
