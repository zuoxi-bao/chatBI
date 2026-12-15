"""表结构提供：从数据库读取表注释与字段注释，拼成 prompt 用的结构文本。

注释是召回与准确率的生命线，所以这里读的是 COMMENT，不是裸 DDL。
Day 4 接入表召回后，只传召回出来的那几张表。
"""
from sqlalchemy import text

from app.db import get_ro_engine

BUSINESS_TABLES = [
    "city", "customer", "nanny", "service_package", "booking", "orders",
    "contract", "payment", "refund", "ticket", "invoice", "review",
]


def fetch_schema(tables: list[str] | None = None) -> list[dict]:
    """返回 [{table, comment, columns:[{name, type, comment}]}]"""
    names = tables or BUSINESS_TABLES
    engine = get_ro_engine()
    out: list[dict] = []
    with engine.connect() as conn:
        for t in names:
            tc = conn.execute(
                text("SELECT TABLE_COMMENT FROM information_schema.TABLES "
                     "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t"),
                {"t": t},
            ).scalar()
            cols = conn.execute(
                text("SELECT COLUMN_NAME, COLUMN_TYPE, COLUMN_COMMENT "
                     "FROM information_schema.COLUMNS "
                     "WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = :t "
                     "ORDER BY ORDINAL_POSITION"),
                {"t": t},
            ).fetchall()
            out.append({
                "table": t,
                "comment": tc or "",
                "columns": [{"name": c[0], "type": c[1], "comment": c[2] or ""} for c in cols],
            })
    return out


def schema_text(tables: list[str] | None = None) -> str:
    blocks = []
    for t in fetch_schema(tables):
        lines = [f"表 {t['table']}：{t['comment']}"]
        for c in t["columns"]:
            lines.append(f"  - {c['name']} {c['type']}  {c['comment']}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)