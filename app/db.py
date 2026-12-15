"""数据库引擎。

约定：应用运行时一律走只读账号（chatbi_ro）；
读写账号（chatbi_rw）只允许 scripts/ 下的建表与造数脚本使用。
"""
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from app.config import get_settings

_ro_engine: Engine | None = None


def get_ro_engine() -> Engine:
    """惰性创建只读引擎，避免导入期就连库。"""
    global _ro_engine
    if _ro_engine is None:
        s = get_settings()
        _ro_engine = create_engine(
            s.ro_url(),
            pool_pre_ping=True,
            pool_recycle=1800,
            pool_size=5,
            max_overflow=5,
        )
    return _ro_engine


def ping() -> bool:
    """轻量连通性探测，供 /health 使用。"""
    try:
        with get_ro_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False