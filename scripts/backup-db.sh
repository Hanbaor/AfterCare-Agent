#!/usr/bin/env bash
set -euo pipefail
REPO_DIR="$(cd "$(dirname "$0")/.." && pwd)"
BACKUP_DIR="${BACKUP_DIR:-$HOME/backups/aftercare}"
mkdir -p "$BACKUP_DIR"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"

# Load DB passwords from .env without printing them
set -a
# shellcheck disable=SC1091
source "$REPO_DIR/.env"
set +a

PG_OUT="$BACKUP_DIR/postgres_${STAMP}.sql.gz"
MY_OUT="$BACKUP_DIR/mysql_${STAMP}.sql.gz"

docker exec -e PGPASSWORD="$PGPASSWORD" aftercare-local-postgres-1   pg_dump -U aftercare aftercare | gzip -9 > "$PG_OUT"

docker exec -e MYSQL_PWD="$MYSQL_APP_PASSWORD" aftercare-local-mysql-1   mysqldump -u aftercare --single-transaction --no-tablespaces aftercare_mall | gzip -9 > "$MY_OUT"

chmod 600 "$PG_OUT" "$MY_OUT"
# Keep 7 days of daily backups
find "$BACKUP_DIR" -name "*.sql.gz" -type f -mtime +7 -delete
echo "Backup complete: $(basename "$PG_OUT") ($(du -h "$PG_OUT" | cut -f1)), $(basename "$MY_OUT") ($(du -h "$MY_OUT" | cut -f1))"
