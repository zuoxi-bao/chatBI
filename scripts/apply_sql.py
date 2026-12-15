"""执行 SQL 脚本文件（建表等 DDL），使用读写账号。

用法：
    .venv\\Scripts\\python.exe scripts\\apply_sql.py scripts\\init_db.sql
"""
import sys
from pathlib import Path

import sqlparse
from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings  # noqa: E402


def main() -> None:
    if len(sys.argv) < 2:
        print("用法: python scripts/apply_sql.py <sql文件>")
        raise SystemExit(1)

    path = Path(sys.argv[1])
    sql_text = path.read_text(encoding="utf-8")
    statements = [s.strip() for s in sqlparse.split(sql_text) if s.strip()]

    s = get_settings()
    engine = create_engine(s.rw_url())
    ok = 0
    with engine.begin() as conn:
        for stmt in statements:
            # 跳过纯注释块
            body = "\n".join(
                ln for ln in stmt.splitlines() if not ln.strip().startswith("--")
            ).strip()
            if not body:
                continue
            conn.execute(text(body))
            ok += 1
    print(f"执行完成：{ok} 条语句 -> {s.db_host}:{s.db_port}/{s.db_name}")


if __name__ == "__main__":
    main()