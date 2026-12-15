"""ChatBI 数据查询助手 —— FastAPI 入口。"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import health, query, schema
from app.config import get_settings

settings = get_settings()
WEB_DIR = Path(__file__).resolve().parent.parent / "web"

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

# 前端静态资源：ECharts 已本地化，演示不依赖 CDN
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/ui", tags=["system"], summary="演示页面")
def ui() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@app.get("/", tags=["system"])
def root() -> dict:
    return {
        "app": settings.app_name,
        "env": settings.app_env,
        "ui": "/ui",
        "docs": "/docs",
        "health": "/health",
    }