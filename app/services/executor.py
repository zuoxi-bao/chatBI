"""SQL 执行兜底：只读账号 + 会话级超时 + 行数截断。

三道防线缺一不可：
  - 只读账号：即使 prompt 被绕过，数据库层面也写不进去
  - MAX_EXECUTION_TIME：会话变量，必须 SET SESSION，写在 SQL 里无效
  - fetchmany：防止一次拉回百万行撑爆内存
"""
from sqlalchemy import text

from app.config import get_settings
from app.db import get_ro_engine


class ExecuteError(Exception):
    pass


def execute(sql: str) -> dict:
    """执行已通过 guard 的 SQL，返回列名与数据行。"""
    s = get_settings()
    engine = get_ro_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text(f"SET SESSION MAX_EXECUTION_TIME = {int(s.db_max_execution_ms)}"))
            result = conn.execute(text(sql))
            columns = list(result.keys())
            rows = [list(r) for r in result.fetchmany(s.guard_max_rows)]
            return {"columns": columns, "rows": rows, "row_count": len(rows)}
    except Exception as exc:
        raise ExecuteError(str(exc)) from exc