#!/usr/bin/env bash
# 在 Compose 项目根目录运行。仅创建备份，不清除历史文件。
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
dir="${BACKUP_DIR:-/opt/backups/sport}"
mkdir -p "$dir"
target="$dir/sport-$(date +%Y%m%d-%H%M%S).sql.gz"
docker compose exec -T db sh -c 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --single-transaction --source-data=2 --set-gtid-purged=OFF --routines --triggers --events --no-tablespaces --databases sport' | gzip > "$target.part"
gzip -t "$target.part"
mv "$target.part" "$target"
sha256sum "$target" > "$target.sha256"
echo "$target"
