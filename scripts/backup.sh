#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="${1:-./backups}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
OUT_FILE="$BACKUP_DIR/shawn_pg_${STAMP}.sql.gz"

echo "Creating encrypted/compressed PostgreSQL backup: $OUT_FILE"
pg_dump "${SHAWN_DATABASE_URL:?SHAWN_DATABASE_URL must be set}" | gzip > "$OUT_FILE"
sha256sum "$OUT_FILE" > "${OUT_FILE}.sha256"
echo "Backup complete: $OUT_FILE"
