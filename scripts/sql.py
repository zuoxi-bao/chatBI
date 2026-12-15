"""用只读账号跑一条 SELECT，排查数据/口径问题时用。

用法：
    .venv\\Scripts\\python.exe scripts\\sql.py "SELECT COUNT(*) FROM orders"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from sqlalchemy import text  # noqa: E402

from app.db import get_ro_engine  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        raise SystemExit('用法: python scripts/sql.py "SELECT ..."')
    sql = sys.argv[1]
    with get_ro_engine().connect() as conn:
        rs = conn.execute(text(sql))
        cols = list(rs.keys())
        rows = rs.fetchall()
    print(" | ".join(cols))
    for row in rows[:60]:
        print(" | ".join(str(x) for x in row))
    print(f"({len(rows)} 行)")


if __name__ == "__main__":
    main()