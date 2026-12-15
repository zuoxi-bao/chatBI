#!/usr/bin/env bash
# 在服务器上执行：启动 MySQL 容器 → 等待健康 → 创建账号
# 用法： bash cloud-up.sh
set -euo pipefail
cd "$(dirname "$0")"

echo "[1/3] 启动容器"
docker compose up -d

echo "[2/3] 等待 MySQL 健康"
for i in $(seq 1 60); do
  s=$(docker inspect --format='{{.State.Health.Status}}' chatbi-mysql 2>/dev/null || echo none)
  echo "  health=$s"
  if [ "$s" = "healthy" ]; then break; fi
  if [ "$i" = "60" ]; then
    echo "等待超时，最近日志：" >&2
    docker logs --tail 40 chatbi-mysql >&2 || true
    exit 1
  fi
  sleep 5
done

echo "[3/3] 创建账号"
bash cloud-init.sh

echo
echo "=== 容器状态 ==="
docker ps --filter name=chatbi-mysql --format '{{.Names}} | {{.Status}} | {{.Ports}}'