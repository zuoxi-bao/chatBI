"""POST /query —— 主接口：自然语言 → SQL → 安全校验 → 执行 → 结果。"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.llm import LLMError
from app.services.generator import QueryFailed, Refused, ask

router = APIRouter(tags=["query"])


class Turn(BaseModel):
    question: str = Field(max_length=500)
    sql: str = Field(max_length=8000)


class QueryIn(BaseModel):
    question: str = Field(min_length=1, max_length=500, description="自然语言问题")
    history: list[Turn] = Field(
        default_factory=list,
        description="此前的问答，用于解析「那上海的呢」这类追问；只取最近一轮",
    )


@router.post("/query")
def query(body: QueryIn) -> dict:
    # 只传最近一轮，避免历史越长 prompt 越贵、且旧口径干扰本轮
    history = [t.model_dump() for t in body.history[-1:]]
    try:
        return ask(body.question, history=history)
    except Refused as exc:
        # 400：请求被安全策略拒绝，与「查不出来」(422) 区分开
        raise HTTPException(status_code=400, detail=f"请求被拒绝：{exc}") from exc
    except LLMError as exc:
        raise HTTPException(status_code=503, detail=f"模型服务不可用：{exc}") from exc
    except QueryFailed as exc:
        raise HTTPException(status_code=422, detail=f"这个问题没能查出来：{exc}") from exc