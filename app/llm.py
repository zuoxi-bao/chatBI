"""大模型客户端：用 openai 官方 SDK，换 base_url 即可切换厂商。

统一记录 token 用量到 logs/token_usage.jsonl —— A/B 对比要用真实数字。
"""
import json
import time
from datetime import datetime
from pathlib import Path

from openai import OpenAI

from app.config import get_settings

LOG_PATH = Path("logs/token_usage.jsonl")

_client: OpenAI | None = None

# 最近一次调用的用量。A/B 对比要按「每次调用」取真实 prompt_tokens，
# 从日志文件尾部倒推容易串号，这里直接暴露最后一次。
_LAST_USAGE: dict | None = None

# 本次进程的调用流水。一次 ask 可能触发多次调用（自修复），
# 评测时按区间求和才是一次问答的真实开销。
USAGE_HISTORY: list[dict] = []


def last_usage() -> dict | None:
    return _LAST_USAGE


def usage_since(mark: int) -> dict:
    """统计从 mark 位置之后的调用合计。"""
    rows = USAGE_HISTORY[mark:]
    return {
        "calls": len(rows),
        "prompt_tokens": sum(r.get("prompt_tokens") or 0 for r in rows),
        "completion_tokens": sum(r.get("completion_tokens") or 0 for r in rows),
        "total_tokens": sum(r.get("total_tokens") or 0 for r in rows),
        "elapsed_ms": sum(r.get("elapsed_ms") or 0 for r in rows),
    }


class LLMError(Exception):
    pass


def get_client() -> OpenAI:
    global _client
    s = get_settings()
    if not s.llm_api_key:
        raise LLMError(
            "未配置模型 API Key（系统环境变量 DEEPSEEK_API_KEY 或 .env 的 LLM_API_KEY）"
        )
    if _client is None:
        _client = OpenAI(api_key=s.llm_api_key, base_url=s.llm_base_url)
    return _client


def _log_usage(tag: str, model: str, usage, elapsed: float) -> None:
    global _LAST_USAGE
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now().isoformat(timespec="seconds"),
        "tag": tag,
        "model": model,
        "prompt_tokens": getattr(usage, "prompt_tokens", None),
        "completion_tokens": getattr(usage, "completion_tokens", None),
        "total_tokens": getattr(usage, "total_tokens", None),
        "elapsed_ms": round(elapsed * 1000),
    }
    _LAST_USAGE = record
    USAGE_HISTORY.append(record)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


def chat_json(prompt: str, tag: str = "query") -> dict:
    """要求模型返回 JSON 对象。DeepSeek 的 json 模式要求 prompt 中出现 json 字样。"""
    s = get_settings()
    client = get_client()
    start = time.time()
    try:
        resp = client.chat.completions.create(
            model=s.llm_model,
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0,
        )
    except Exception as exc:
        raise LLMError(str(exc)) from exc

    _log_usage(tag, s.llm_model, resp.usage, time.time() - start)
    content = resp.choices[0].message.content or ""
    try:
        return json.loads(content)
    except json.JSONDecodeError as exc:
        raise LLMError(f"模型未返回合法 JSON：{content[:200]}") from exc