"""ChatBI 数据查询助手 —— FastAPI 入口。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import health, query, schema
from app.config import get_settings

settings = get_settings()

app = FastAPI(
    title="ChatBI 数据查询助手",
    description="一句话出 SQL，SQL 出表格和图；错 SQL 能自愈；危险 SQL 被拦下。",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(schema.router)
app.include_router(query.router)


@app.get("/", tags=["system"])
def root() -> dict:
    return {
        "app": settings.app_name,
        "env": settings.app_env,
        "docs": "/docs",
        "health": "/health",
    }