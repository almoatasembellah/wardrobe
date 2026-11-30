#!/usr/bin/env bash
# Wardrobe - restore a backup made by backup.sh.
#
#   restore.sh <db-YYYYmmdd-HHMM.dump> <target database URL> [media-....tar.gz]
#
# The target database must be EMPTY (create it first, e.g. with create_roles.sql and another
# db_name). Restoring into a fresh database and switching DOLABA_DATABASE_URL to it is safer
# than overwriting the live one. Tables are created as the role in the URL (use wardrobe_owner);
# then re-run create_roles.sql for that database so wardrobe_app gets its row permissions.
set -euo pipefail

DUMP=${1:?usage: restore.sh <dump> <target-db-url> [media.tar.gz]}
TARGET=${2:?usage: restore.sh <dump> <target-db-url> [media.tar.gz]}
MEDIA=${3:-}
TARGET=${TARGET/postgresql+psycopg:/postgresql:}

TABLES=$(psql "$TARGET" -Atc "SELECT count(*) FROM pg_tables WHERE schemaname = 'public'")
if [ "$TABLES" != "0" ]; then
  echo "Refusing: the target database already has $TABLES tables. Restore into an empty one." >&2
  exit 1
fi

# Extensions (pg_trgm, vector) need a superuser: create_roles.sql already made them, so they
# are left out of the restore list.
LIST=$(mktemp); trap 'rm -f "$LIST"' EXIT
pg_restore --list "$DUMP" | grep -v ' EXTENSION ' > "$LIST"
pg_restore --dbname="$TARGET" --no-owner --no-privileges --exit-on-error --use-list="$LIST" "$DUMP"
echo "database restored. Rows in products: $(psql "$TARGET" -Atc 'SELECT count(*) FROM products')"

if [ -n "$MEDIA" ]; then
  DEST=${MEDIA_DIR:-/srv/wardrobe/backend/media}
  echo "photos go back to $(dirname "$DEST")/ (existing files with the same name are replaced)"
  tar -xzf "$MEDIA" -C "$(dirname "$DEST")"
fi
