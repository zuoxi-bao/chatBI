"""全局配置：从 .env 读取，运行时只使用只读数据库账号。

密钥优先取真实环境变量（如系统级 DEEPSEEK_API_KEY），避免把密钥抄进 .env。
"""
from functools import lru_cache

from pydantic import AliasChoices, Field, field_validator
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

    # 大模型：优先 LLM_API_KEY，其次系统环境变量 DEEPSEEK_API_KEY
    llm_base_url: str = "https://api.deepseek.com"
    llm_model: str = "deepseek-chat"
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("LLM_API_KEY", "DEEPSEEK_API_KEY"),
    )

    @field_validator("llm_api_key", mode="before")
    @classmethod
    def _strip_key(cls, v):
        return v.strip() if isinstance(v, str) else v

    # 向量库 / Embedding
    # DeepSeek 不提供 embedding 接口，改用 DashScope 的 OpenAI 兼容端点。
    # 选 text-embedding-v4 而非 Chroma 默认的 MiniLM：后者是英文向模型，
    # 中文表描述召回效果差，且首次使用要从 HuggingFace 下模型。
    chroma_dir: str = "./data/chroma"
    chroma_collection: str = "table_schema"
    embed_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    embed_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("EMBED_API_KEY", "DASHSCOPE_API_KEY"),
    )
    embed_model: str = "text-embedding-v4"
    embed_dim: int = 1024
    recall_top_k: int = 4
    recall_enabled: bool = True

    @field_validator("embed_api_key", mode="before")
    @classmethod
    def _strip_embed_key(cls, v):
        return v.strip() if isinstance(v, str) else v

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