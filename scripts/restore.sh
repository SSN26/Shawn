#!/usr/bin/env bash
set -euo pipefail

BACKUP_FILE="${1:?Usage: restore.sh <backup.sql.gz>}"
sha256sum -c "${BACKUP_FILE}.sha256"
echo "Restoring PostgreSQL backup from $BACKUP_FILE..."
gunzip -c "$BACKUP_FILE" | psql "${SHAWN_DATABASE_URL:?SHAWN_DATABASE_URL must be set}"
echo "Restore complete."
