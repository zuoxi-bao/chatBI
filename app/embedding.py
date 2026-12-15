"""Embedding 客户端：走 DashScope 的 OpenAI 兼容端点。

DeepSeek 没有 embedding 接口，所以生成和向量用两家：
生成 DeepSeek deepseek-chat，向量 DashScope text-embedding-v4。
两者都是 OpenAI 协议，用同一个 SDK，只换 base_url。
"""
import logging

from openai import OpenAI

from app.config import get_settings

log = logging.getLogger(__name__)

# text-embedding-v4 单次请求最多 10 条文本，超了会 400
BATCH_LIMIT = 10


class EmbedError(Exception):
    pass


_client: OpenAI | None = None


def _get_client() -> OpenAI:
    global _client
    s = get_settings()
    if not s.embed_api_key:
        raise EmbedError("未配置 Embedding Key（环境变量 DASHSCOPE_API_KEY）")
    if _client is None:
        _client = OpenAI(api_key=s.embed_api_key, base_url=s.embed_base_url)
    return _client


def embed(texts: list[str]) -> list[list[float]]:
    """批量取向量，自动按 10 条切批。"""
    if not texts:
        return []
    s = get_settings()
    client = _get_client()
    out: list[list[float]] = []
    for i in range(0, len(texts), BATCH_LIMIT):
        chunk = texts[i:i + BATCH_LIMIT]
        try:
            resp = client.embeddings.create(model=s.embed_model, input=chunk)
        except Exception as exc:
            raise EmbedError(f"Embedding 调用失败：{exc}") from exc
        # 按 index 排序，不能假设返回顺序与输入一致
        items = sorted(resp.data, key=lambda d: d.index)
        out.extend([list(d.embedding) for d in items])
    if len(out) != len(texts):
        raise EmbedError(f"向量数量不匹配：期望 {len(texts)}，实际 {len(out)}")
    return out


def embed_one(text: str) -> list[float]:
    return embed([text])[0]