"""SQL 生成 + 自修复循环。

重试必须带上「原 SQL + 原始报错」，否则模型只是重新猜一遍，等于重来。
每次重试仍然要过 guard —— 不能因为急着救回就放行危险语句。
"""
from app.config import get_settings
from app.llm import chat_json
from app.prompts import build_prompt
from app.schemas.sql_result import SqlResult
from app.services.executor import ExecuteError, execute
from app.services.guard import GuardError, guard
from app.services.presenter import present
from app.services.retriever import pick_tables
from app.services.schema_provider import schema_text


class QueryFailed(Exception):
    pass


class Refused(Exception):
    """请求本身不该被执行（写操作、系统库、无关问题）。"""
    pass


def generate_once(question: str, schema: str, last_sql: str | None = None,
                  last_error: str | None = None,
                  history: list[dict] | None = None) -> SqlResult:
    prompt = build_prompt(question, schema, last_sql, last_error, history)
    data = chat_json(prompt, tag="sql")
    return SqlResult.model_validate(data)


def ask(question: str, tables: list[str] | None = None,
        history: list[dict] | None = None) -> dict:
    """完整链路：生成 → 校验 → 执行，失败最多重试 2 次。

    history 为 [{"question": ..., "sql": ...}]，用于解析「那上海的呢」这类追问。
    """
    s = get_settings()
    if tables is None and s.recall_enabled:
        tables = pick_tables(question)
    schema = schema_text(tables)
    attempts: list[dict] = []
    last_sql: str | None = None
    last_error: str | None = None

    for i in range(s.sql_max_retry + 1):
        result = generate_once(question, schema, last_sql, last_error, history)
        if result.refused:
            # 拒绝是终态，不重试：重试只会诱导模型换个写法绕过限制
            raise Refused(result.refuse_reason)
        last_sql = result.sql
        try:
            safe = guard(result.sql, s.guard_max_rows)
        except GuardError as exc:
            last_error = f"SQL 未通过安全校验：{exc}"
            attempts.append({"attempt": i + 1, "sql": result.sql, "error": last_error})
            continue
        try:
            data = execute(safe)
        except ExecuteError as exc:
            last_error = f"MySQL 报错：{exc}"
            attempts.append({"attempt": i + 1, "sql": result.sql, "error": last_error})
            continue

        view = present(question, data["columns"], data["rows"], result.chart)
        return {
            "question": question,
            "sql": safe,
            "raw_sql": result.sql,
            "explain": result.explain,
            "chart_hint": result.chart,
            "columns": data["columns"],
            "rows": data["rows"],
            "row_count": data["row_count"],
            "attempts": attempts,
            "repaired": len(attempts) > 0,
            "tables_used": tables or [],
            **view,
        }

    raise QueryFailed(last_error or "生成失败")