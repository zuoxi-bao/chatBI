"""全局配置：从 .env 读取，运行时只使用只读数据库账号。"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "ChatBI"
    app_env: str = "dev"

    # MySQL
    db_host: str = "127.0.0.1"
    db_port: int = 3306
    db_name: str = "chatbi"
    db_rw_user: str = "chatbi_rw"
    db_rw_password: str = ""
    db_ro_user: str = "chatbi_ro"
    db_ro_password: str = ""

    # 大模型
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    llm_api_key: str = ""

    # 向量库
    chroma_dir: str = "./data/chroma"
    chroma_collection: str = "table_schema"
    embed_base_url: str = ""
    embed_api_key: str = ""
    embed_model: str = "bge-m3"

    # 安全闸门
    guard_max_rows: int = 500
    db_max_execution_ms: int = 10000
    sql_max_retry: int = 2

    def ro_url(self) -> str:
        """应用运行时使用：只读账号。"""
        return (
            f"mysql+pymysql://{self.db_ro_user}:{self.db_ro_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )

    def rw_url(self) -> str:
        """仅供建表 / 造数脚本使用，应用运行时不得调用。"""
        return (
            f"mysql+pymysql://{self.db_rw_user}:{self.db_rw_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}?charset=utf8mb4"
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()