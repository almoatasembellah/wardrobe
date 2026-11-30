#!/usr/bin/env bash
# Wardrobe - nightly backup: database (pg_dump custom format) + uploaded photos/logos.
#
# Settings (environment, e.g. /etc/wardrobe/backup.env, chmod 600):
#   BACKUP_DB_URL   postgresql://wardrobe_owner:...@127.0.0.1:5432/wardrobe   (required)
#   BACKUP_DIR      where backups go                     (default /var/backups/wardrobe)
#   MEDIA_DIR       photos folder to include             (default /srv/wardrobe/backend/media; empty = skip)
#   KEEP_DAYS       delete backups older than this       (default 14)
#   RCLONE_REMOTE   optional off-server copy, e.g. "b2:wardrobe-backups" (needs rclone set up)
#
# Every dump is test-read (pg_restore --list) right after it is written; a dump that can't be
# read makes the script fail, so systemd shows the backup as failed.
set -euo pipefail
umask 077

: "${BACKUP_DB_URL:?BACKUP_DB_URL is required}"
BACKUP_DIR=${BACKUP_DIR:-/var/backups/wardrobe}
MEDIA_DIR=${MEDIA_DIR-/srv/wardrobe/backend/media}
KEEP_DAYS=${KEEP_DAYS:-14}
DB_URL=${BACKUP_DB_URL/postgresql+psycopg:/postgresql:}   # accept the app's URL style too
STAMP=$(date +%Y%m%d-%H%M)

mkdir -p "$BACKUP_DIR"
DUMP="$BACKUP_DIR/db-$STAMP.dump"

pg_dump --dbname="$DB_URL" --format=custom --compress=6 --no-owner --no-privileges --file="$DUMP.part"
pg_restore --list "$DUMP.part" > /dev/null
mv "$DUMP.part" "$DUMP"
echo "database: $DUMP ($(du -h "$DUMP" | cut -f1))"

if [ -n "$MEDIA_DIR" ] && [ -d "$MEDIA_DIR" ]; then
  MEDIA="$BACKUP_DIR/media-$STAMP.tar.gz"
  tar -czf "$MEDIA.part" -C "$(dirname "$MEDIA_DIR")" "$(basename "$MEDIA_DIR")"
  gzip -t "$MEDIA.part"
  mv "$MEDIA.part" "$MEDIA"
  echo "photos:   $MEDIA ($(du -h "$MEDIA" | cut -f1))"
fi

find "$BACKUP_DIR" -maxdepth 1 -type f \( -name 'db-*.dump' -o -name 'media-*.tar.gz' \) \
     -mtime +"$KEEP_DAYS" -print -delete | sed 's/^/deleted old: /'

if [ -n "${RCLONE_REMOTE:-}" ]; then
  rclone copy "$BACKUP_DIR" "$RCLONE_REMOTE" --include "*-$STAMP.*"
  echo "copied off-server to $RCLONE_REMOTE"
fi
