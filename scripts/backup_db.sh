#!/usr/bin/env bash
# Copia de seguridad cifrada de PostgreSQL (INF-01, H-011).
# Uso: DATABASE_URL=... BACKUP_PASSPHRASE=... scripts/backup_db.sh [carpeta]
# pg_dump debe ser de la misma versión mayor que el servidor, o posterior.
# Guardar la carpeta FUERA del proveedor de la base, y la frase en otro lugar.
set -euo pipefail
umask 077
export GNUPGHOME=$(mktemp -d)   # sin dejar rastro en el directorio personal
: "${DATABASE_URL:?definir DATABASE_URL}"; : "${BACKUP_PASSPHRASE:?definir BACKUP_PASSPHRASE}"
DIR=${1:-copias}; mkdir -p "$DIR"; OUT="$DIR/lobo_$(date -u +%Y%m%dT%H%M%SZ).dump.gpg"
URL=${DATABASE_URL/postgresql+psycopg:/postgresql:}
trap 'rm -rf "$OUT.tmp" "$GNUPGHOME"' EXIT
pg_dump --format=custom --no-owner --no-privileges --dbname="$URL" \
  | gpg --batch --yes --pinentry-mode loopback --passphrase-fd 3 --symmetric --cipher-algo AES256 -o "$OUT.tmp" 3<<<"$BACKUP_PASSPHRASE"
mv "$OUT.tmp" "$OUT"; (cd "$DIR" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
echo "Copia creada: $OUT ($(stat -c %s "$OUT") bytes)"
# Retención: conserva las últimas KEEP copias (30 por defecto).
ls -1t "$DIR"/lobo_*.dump.gpg | tail -n +$(( ${KEEP:-30} + 1 )) | while read -r f; do rm -f "$f" "$f.sha256"; done
