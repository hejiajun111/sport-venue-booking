#!/usr/bin/env bash
# 普通 Linux 用户运行，独立 MariaDB 实例，不需要系统服务。
set -eu
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
home="${XDG_DATA_HOME:-$HOME/.local/share}/sport-venue-booking"
mkdir -p "$home"
chmod 700 "$home"
exec 9>"$home/lock"
flock -n 9 || { echo "演示实例正在运行"; exit 1; }
if ! "$home/venv/bin/python" -c 'import flask,pymysql' 2>/dev/null; then
  uv venv --python 3.12 "$home/venv"
  uv pip install --python "$home/venv/bin/python" 'Flask>=3.1,<4' 'PyMySQL>=1.1,<2'
fi
if [[ ! -d "$home/data/mysql" ]]; then
  mariadb-install-db --no-defaults --datadir="$home/data" --auth-root-authentication-method=socket --skip-test-db >"$home/init.log"
fi
runtime=$(mktemp -d /tmp/sport-course.XXXXXXXX)
export DB_SOCKET="$runtime/sql.sock" DB_USER="$(id -un)" DB_NAME=sport DB_PASSWORD=''
mariadbd --no-defaults --skip-networking --socket="$DB_SOCKET" --datadir="$home/data" --pid-file="$runtime/mysql.pid" --log-error="$home/mysql.log" &
pid=$!
cleanup() {
  kill -TERM "$pid" 2>/dev/null || true
  wait "$pid" || true
  rmdir "$runtime" 2>/dev/null || true
}
trap cleanup EXIT
for n in {1..100}; do
  if mariadb-admin --no-defaults -S "$DB_SOCKET" ping >/dev/null 2>&1; then break; fi
  sleep .1
done
sql=(mariadb --no-defaults -S "$DB_SOCKET")
if [[ ! -f "$home/ready" ]]; then
  "${sql[@]}" -e "CREATE DATABASE sport CHARACTER SET utf8mb4"
  "${sql[@]}" sport < sql/01_schema.sql
  "${sql[@]}" sport < sql/02_demo.sql
  touch "$home/ready"
fi
"${sql[@]}" sport < sql/05_settings.sql
echo "浏览器打开 http://127.0.0.1:${PORT:-5077}   账号 demo / east / lake / admin   密码 Sport1234"
"$home/venv/bin/python" app.py
