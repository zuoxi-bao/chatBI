"""POST /query —— 主接口：自然语言 → SQL → 安全校验 → 执行 → 结果。"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.llm import LLMError
from app.services.generator import QueryFailed, ask

router = APIRouter(tags=["query"])


class QueryIn(BaseModel):
    question: str = Field(min_length=1, max_length=500, description="自然语言问题")


@router.post("/query")
def query(body: QueryIn) -> dict:
    try:
        return ask(body.question)
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=f"模型服务不可用：{exc}") from exc
    except QueryFailed as exc:
        raise HTTPException(status_code=422, detail=f"这个问题没能查出来：{exc}") from exc