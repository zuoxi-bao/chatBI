"""模型输出结构：不合法直接抛错，不写 if-else 兜字段。"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class SqlResult(BaseModel):
    sql: str = Field(min_length=1, description="一条 MySQL SELECT 语句")
    explain: str = Field(default="", description="一句话说明查什么")
    chart: Literal["bar", "line", "pie", "number", "table"] = "table"

    @field_validator("sql")
    @classmethod
    def _clean(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("sql 不能为空")
        return v