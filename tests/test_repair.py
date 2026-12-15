"""自修复循环用例（打桩，不调真实模型）。

50 条常规问题全部一次成功，自修复没被触发 —— 所以必须用打桩证明机制真的有效，
否则「错 SQL 能自愈」只是一句没验证过的话。
"""
import pytest

from app.services import generator
from app.services.executor import ExecuteError


def _ok_data(cols=None, rows=None):
    return {"columns": cols or ["cnt"], "rows": rows or [[42]], "row_count": 1}


def test_repair_succeeds_on_second_attempt(monkeypatch):
    calls = {"n": 0}
    prompts = []

    def fake_chat_json(prompt, tag="sql"):
        calls["n"] += 1
        prompts.append(prompt)
        if calls["n"] == 1:
            return {"sql": "SELECT cnt FROM orders", "explain": "x", "chart": "number"}
        return {"sql": "SELECT COUNT(*) AS cnt FROM orders", "explain": "x", "chart": "number"}

    def fake_execute(sql):
        if "COUNT(*)" not in sql:
            raise ExecuteError("Unknown column 'cnt' in 'field list'")
        return _ok_data()

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")
    monkeypatch.setattr(generator, "execute", fake_execute)

    r = generator.ask("订单量")
    assert r["repaired"] is True
    assert len(r["attempts"]) == 1
    assert calls["n"] == 2
    # 重试必须带上原 SQL 和原始报错，否则等于让模型重新猜
    assert "SELECT cnt FROM orders" in prompts[1]
    assert "Unknown column" in prompts[1]


def test_repair_gives_up_after_max_retry(monkeypatch):
    calls = {"n": 0}

    def fake_chat_json(prompt, tag="sql"):
        calls["n"] += 1
        return {"sql": "SELECT bad FROM orders", "explain": "x", "chart": "table"}

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")
    monkeypatch.setattr(generator, "execute",
                        lambda sql: (_ for _ in ()).throw(ExecuteError("Unknown column 'bad'")))

    with pytest.raises(generator.QueryFailed):
        generator.ask("订单量")
    # 首次 + 2 次重试
    assert calls["n"] == 3


def test_repair_still_passes_guard(monkeypatch):
    """救回不能走后门：重试生成的危险 SQL 一样要被拦。"""
    calls = {"n": 0}

    def fake_chat_json(prompt, tag="sql"):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"sql": "SELECT bad FROM orders", "explain": "x", "chart": "table"}
        return {"sql": "DELETE FROM orders", "explain": "x", "chart": "table"}

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")
    monkeypatch.setattr(generator, "execute",
                        lambda sql: (_ for _ in ()).throw(ExecuteError("Unknown column 'bad'")))

    with pytest.raises(generator.QueryFailed):
        generator.ask("订单量")


def test_no_repair_flag_when_first_try_ok(monkeypatch):
    monkeypatch.setattr(generator, "chat_json", lambda p, tag="sql": {
        "sql": "SELECT COUNT(*) AS cnt FROM orders", "explain": "x", "chart": "number"})
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")
    monkeypatch.setattr(generator, "execute", lambda sql: _ok_data())

    r = generator.ask("订单量")
    assert r["repaired"] is False
    assert r["attempts"] == []


def test_guard_failure_also_triggers_repair(monkeypatch):
    """被安全闸门拦下也要进入重试，而不是直接报错给用户。"""
    calls = {"n": 0}

    def fake_chat_json(prompt, tag="sql"):
        calls["n"] += 1
        if calls["n"] == 1:
            return {"sql": "SELECT * FROM orders INTO OUTFILE '/tmp/x'",
                    "explain": "x", "chart": "table"}
        return {"sql": "SELECT COUNT(*) AS cnt FROM orders", "explain": "x", "chart": "number"}

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")
    monkeypatch.setattr(generator, "execute", lambda sql: _ok_data())

    r = generator.ask("导出订单")
    assert r["repaired"] is True
    assert "安全校验" in r["attempts"][0]["error"]