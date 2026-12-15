"""表结构相关接口：/tables 列表、/recall 召回调试、/index 索引状态。"""
from fastapi import APIRouter, Query

from app.services.retriever import index_status, pick_tables, recall_with_distances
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


@router.get("/index", summary="向量索引状态")
def index_state() -> dict:
    return index_status()


@router.get("/recall", summary="表召回调试：看向量命中与最终入 prompt 的表")
def recall_debug(
    q: str = Query(min_length=1, max_length=500, description="自然语言问题"),
    top_k: int = Query(default=4, ge=1, le=12),
) -> dict:
    hits = recall_with_distances(q, top_k)
    return {
        "question": q,
        "vector_hits": [{"table": t, "distance": round(d, 4)} for t, d in hits],
        "tables_used": pick_tables(q, top_k),
    }