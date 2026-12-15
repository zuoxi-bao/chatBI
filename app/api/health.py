"""GET /health —— 存活与依赖状态。"""
from fastapi import APIRouter

from app import db
from app.config import get_settings

router = APIRouter(tags=["system"])


@router.get("/health")
def health() -> dict:
    s = get_settings()
    return {
        "status": "ok",
        "app": s.app_name,
        "env": s.app_env,
        "db": "up" if db.ping() else "down",
        "llm_configured": bool(s.llm_api_key),
    }