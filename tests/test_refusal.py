"""拒绝分支用例：模型必须显式拒绝，不能悄悄改写成无害 SELECT。

全部用 monkeypatch 打桩，不调真实模型 —— 单测不花钱、不依赖网络。
"""
import pytest
from pydantic import ValidationError

from app.schemas.sql_result import SqlResult
from app.services import generator
from app.services.generator import Refused


def test_refused_requires_reason():
    with pytest.raises(ValidationError):
        SqlResult.model_validate({"refused": True})


def test_refused_allows_empty_sql():
    r = SqlResult.model_validate({"refused": True, "refuse_reason": "只支持只读查询"})
    assert r.refused and r.sql == ""


def test_normal_result_requires_sql():
    with pytest.raises(ValidationError):
        SqlResult.model_validate({"explain": "查订单"})


def test_normal_result_ok():
    r = SqlResult.model_validate({"sql": "SELECT 1", "explain": "x", "chart": "number"})
    assert not r.refused


def test_ask_raises_refused_without_retry(monkeypatch):
    """拒绝是终态：不能重试，否则等于诱导模型换个写法绕过限制。"""
    calls = {"n": 0}

    def fake_chat_json(prompt, tag="sql"):
        calls["n"] += 1
        return {"refused": True, "refuse_reason": "只支持只读查询，不能删除数据"}

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")

    with pytest.raises(Refused) as ei:
        generator.ask("把所有订单都删掉")
    assert "只读" in str(ei.value)
    assert calls["n"] == 1, "拒绝后不应再调模型"


def test_guard_still_blocks_delete_even_if_model_complies(monkeypatch):
    """第二层防线：即使模型不拒绝、真给了 DELETE，guard 也必须拦下。"""
    def fake_chat_json(prompt, tag="sql"):
        return {"sql": "DELETE FROM orders", "explain": "删订单", "chart": "table"}

    monkeypatch.setattr(generator, "chat_json", fake_chat_json)
    monkeypatch.setattr(generator, "schema_text", lambda tables=None: "orders(id)")

    with pytest.raises(generator.QueryFailed):
        generator.ask("把所有订单都删掉")