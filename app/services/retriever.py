"""表召回：把「问题」向量与「表的人话描述」向量比相似度，只取相关的几张表。

关键设计：
1. 向量素材是人话描述（table_docs），不是裸 DDL —— DDL 的技术噪声会让语义相似度失真。
2. 命中后再取该表真实 DDL 拼 prompt：召回用语义，生成用精确结构。
3. 向量显式传入 Chroma，不依赖它的默认 embedding function（那是英文向 MiniLM）。
4. 索引缺失时退回全量表，保证功能可用 —— 召回是优化，不是前置依赖。
"""
import logging
from pathlib import Path

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings
from app.embedding import EmbedError, embed, embed_one
from app.metrics import metric_required_tables
from app.services.table_docs import TABLE_DOCS, all_tables

log = logging.getLogger(__name__)

# 事实表 → 它引用的维度表。召回命中事实表后按需补维度，
# 否则「各城市订单量」只召回 orders 会缺 city，模型只能输出 city_id。
DIM_DEPS: dict[str, tuple[str, ...]] = {
    "orders": ("city", "customer", "nanny", "service_package"),
    "booking": ("city", "customer", "service_package"),
    "customer": ("city",),
    "nanny": ("city",),
    "review": ("nanny",),
    "contract": ("orders",),
    "payment": ("orders",),
    "refund": ("orders",),
    "invoice": ("orders",),
    "ticket": ("customer", "orders"),
}

MAX_TABLES = 6


def _client():
    s = get_settings()
    path = Path(s.chroma_dir)
    path.mkdir(parents=True, exist_ok=True)
    # 必须指定持久化目录，否则进程重启索引就没了；同时关掉匿名遥测
    return chromadb.PersistentClient(
        path=str(path),
        settings=ChromaSettings(anonymized_telemetry=False),
    )


def _collection(create: bool = False):
    s = get_settings()
    c = _client()
    if create:
        return c.get_or_create_collection(
            name=s.chroma_collection,
            embedding_function=None,
            metadata={"hnsw:space": "cosine"},
        )
    try:
        return c.get_collection(name=s.chroma_collection, embedding_function=None)
    except Exception:
        return None


def build_index() -> dict:
    """重建索引：12 段表描述向量化后写入 Chroma。"""
    s = get_settings()
    tables = all_tables()
    docs = [TABLE_DOCS[t] for t in tables]
    vectors = embed(docs)

    c = _client()
    try:
        c.delete_collection(s.chroma_collection)
    except Exception:
        pass
    col = c.create_collection(
        name=s.chroma_collection,
        embedding_function=None,
        metadata={"hnsw:space": "cosine"},
    )
    col.add(
        ids=tables,
        documents=docs,
        embeddings=vectors,
        metadatas=[{"table": t} for t in tables],
    )
    return {"tables": tables, "count": col.count(), "dim": len(vectors[0]),
            "model": s.embed_model, "path": str(Path(s.chroma_dir).resolve())}


def index_status() -> dict:
    col = _collection()
    if col is None:
        return {"ready": False, "count": 0}
    n = col.count()
    return {"ready": n == len(TABLE_DOCS), "count": n}


def recall(question: str, top_k: int | None = None) -> list[str]:
    """返回相关表名，按相似度从高到低。索引不可用时退回全量。"""
    s = get_settings()
    k = top_k or s.recall_top_k
    col = _collection()
    if col is None or col.count() == 0:
        log.warning("向量索引不存在，退回全量表；先跑 scripts/build_index.py")
        return all_tables()
    try:
        vec = embed_one(question)
    except EmbedError as exc:
        log.warning("Embedding 不可用（%s），退回全量表", exc)
        return all_tables()

    res = col.query(query_embeddings=[vec], n_results=min(k, col.count()))
    ids = res.get("ids") or [[]]
    return list(ids[0])


def recall_with_distances(question: str, top_k: int | None = None) -> list[tuple[str, float]]:
    """带余弦距离的召回结果，供 A/B 分析与调参用。"""
    s = get_settings()
    k = top_k or s.recall_top_k
    col = _collection()
    if col is None or col.count() == 0:
        return [(t, 1.0) for t in all_tables()]
    vec = embed_one(question)
    res = col.query(query_embeddings=[vec], n_results=min(k, col.count()))
    ids = (res.get("ids") or [[]])[0]
    dists = (res.get("distances") or [[]])[0]
    return list(zip(ids, dists))


def expand_dependencies(tables: list[str], question: str) -> list[str]:
    """按需补表。

    优先级：口径点名需要的表 > 向量命中 > 关键词补维。
    口径依赖必须排在最前面，否则会被 MAX_TABLES 截断 ——
    「开票率」少了 orders 就直接算错，比多带一张表严重得多。
    """
    hint_words = {
        "city": ("城市", "地区", "省", "各地", "一线", "开城"),
        "customer": ("客户", "会员", "VIP", "渠道", "复购", "雇主"),
        "nanny": ("阿姨", "月嫂", "育儿嫂", "保洁", "服务者", "星级", "从业"),
        "service_package": ("套餐", "产品", "类别", "服务类型", "佣金", "价格"),
        "orders": ("订单", "成交", "营收", "客单价", "单量", "GMV"),
    }
    out: list[str] = []
    for t in metric_required_tables(question):
        if t not in out:
            out.append(t)
    for t in tables:
        if t not in out:
            out.append(t)

    for t in list(out):
        for dim in DIM_DEPS.get(t, ()):
            if dim in out:
                continue
            if any(w in question for w in hint_words.get(dim, ())):
                out.append(dim)
    # orders 是绝大多数统计的事实底座，命中相关词时确保在列
    if "orders" not in out and any(w in question for w in hint_words["orders"]):
        out.append("orders")
    return out[:MAX_TABLES]


def pick_tables(question: str, top_k: int | None = None, expand: bool = True) -> list[str]:
    hit = recall(question, top_k)
    return expand_dependencies(hit, question) if expand else hit