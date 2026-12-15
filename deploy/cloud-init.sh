#!/usr/bin/env bash
# 在服务器上执行：创建 ChatBI 的读写 / 只读账号（幂等）
# 用法： bash cloud-init.sh
set -euo pipefail

cd "$(dirname "$0")"

if [ ! -f .env ]; then
  echo "缺少 .env（需含 MYSQL_ROOT_PASSWORD / DB_RW_PASSWORD / DB_RO_PASSWORD）" >&2
  exit 1
fi
set -a; . ./.env; set +a

echo "[1/3] 等待 MySQL 就绪..."
for i in $(seq 1 60); do
  if docker exec chatbi-mysql mysqladmin ping -h 127.0.0.1 -uroot -p"${MYSQL_ROOT_PASSWORD}" --silent >/dev/null 2>&1; then
    echo "  MySQL 已就绪"
    break
  fi
  sleep 3
  if [ "$i" = "60" ]; then echo "  等待超时" >&2; exit 1; fi
done

echo "[2/3] 创建账号与授权..."
docker exec -i chatbi-mysql mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" <<SQL
CREATE DATABASE IF NOT EXISTS chatbi DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;

-- 读写账号：仅供建表 / 造数脚本使用
CREATE USER IF NOT EXISTS 'chatbi_rw'@'%' IDENTIFIED BY '${DB_RW_PASSWORD}';
ALTER USER 'chatbi_rw'@'%' IDENTIFIED BY '${DB_RW_PASSWORD}';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES
  ON chatbi.* TO 'chatbi_rw'@'%';

-- 只读账号：应用运行时唯一使用的账号，只有 SELECT
CREATE USER IF NOT EXISTS 'chatbi_ro'@'%' IDENTIFIED BY '${DB_RO_PASSWORD}';
ALTER USER 'chatbi_ro'@'%' IDENTIFIED BY '${DB_RO_PASSWORD}';
GRANT SELECT ON chatbi.* TO 'chatbi_ro'@'%';

FLUSH PRIVILEGES;
SQL

echo "[3/3] 校验权限..."
docker exec -i chatbi-mysql mysql -uroot -p"${MYSQL_ROOT_PASSWORD}" -e \
  "SHOW GRANTS FOR 'chatbi_ro'@'%'; SHOW GRANTS FOR 'chatbi_rw'@'%';"

echo "完成。只读账号应只有 GRANT SELECT ON chatbi.*"