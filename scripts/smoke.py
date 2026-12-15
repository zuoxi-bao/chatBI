"""Day 1 自检：服务健康 + 演示主问题能否查出数据。

用法：
    .venv\\Scripts\\python.exe scripts\\smoke.py
"""
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings  # noqa: E402
from app.main import app  # noqa: E402

DEMO_SQL = """
SELECT c.name AS city, COUNT(*) AS cnt
FROM orders o JOIN city c ON c.id = o.city_id
WHERE o.status <> 9
  AND o.created_at >= DATE_FORMAT(CURDATE() - INTERVAL 1 MONTH, '%Y-%m-01')
  AND o.created_at <  DATE_FORMAT(CURDATE(), '%Y-%m-01')
GROUP BY c.name
ORDER BY cnt DESC
LIMIT 5
"""


def main() -> None:
    print("=== /health ===")
    print(" ", TestClient(app).get("/health").json())

    print("\n=== 演示主问题：上个月各城市订单量前五 ===")
    engine = create_engine(get_settings().ro_url())
    with engine.connect() as conn:
        rows = conn.execute(text(DEMO_SQL)).fetchall()
        if not rows:
            print("  ！无数据，演示会翻车")
        for name, cnt in rows:
            print(f"  {name:<6} {cnt}")

    print("\n=== 只读账号防护验证 ===")
    with engine.connect() as conn:
        try:
            conn.execute(text("DELETE FROM orders WHERE id = -1"))
            print("  ！只读账号竟然能写，权限配置有问题")
        except Exception as exc:
            print("  写操作被拒绝（预期）:", str(exc).split("\n")[0][:110])


if __name__ == "__main__":
    main()