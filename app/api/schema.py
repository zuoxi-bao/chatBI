"""GET /tables —— 列出业务表与注释（表结构来自数据库 COMMENT）。"""
from fastapi import APIRouter

from app.services.schema_provider import fetch_schema

router = APIRouter(tags=["schema"])


@router.get("/tables")
def list_tables() -> dict:
    tables = fetch_schema()
    return {
        "count": len(tables),
        "tables": [
            {"table": t["table"], "comment": t["comment"], "column_count": len(t["columns"])}
            for t in tables
        ],
    }