"""模型输出结构：不合法直接抛错，不写 if-else 兜字段。

拒绝分支单独建模：用户要求删改数据时，模型必须显式拒绝，
不能悄悄改写成一条无害的 SELECT —— 那样用户拿到的是答非所问的结果。
"""
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class SqlResult(BaseModel):
    sql: str = Field(default="", description="一条 MySQL SELECT 语句；拒绝时为空")
    explain: str = Field(default="", description="一句话说明查什么")
    chart: Literal["bar", "line", "pie", "number", "table"] = "table"
    refused: bool = Field(default=False, description="是否拒绝本次请求")
    refuse_reason: str = Field(default="", description="拒绝原因，面向用户")

    @field_validator("sql")
    @classmethod
    def _clean(cls, v: str) -> str:
        return v.strip()

    @model_validator(mode="after")
    def _check_consistency(self):
        if self.refused:
            if not self.refuse_reason:
                raise ValueError("refused 为真时必须给出 refuse_reason")
        elif not self.sql:
            raise ValueError("非拒绝场景下 sql 不能为空")
        return self