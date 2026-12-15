"""Day 1 冒烟测试：应用能起、/health 可用、占位接口如实返回 501。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_root():
    r = client.get("/")
    assert r.status_code == 200
    assert r.json()["app"]


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    # 数据库尚未建好时 db 为 down，属预期，不应导致接口失败
    assert body["db"] in ("up", "down")


def test_tables_lists_12_business_tables():
    r = client.get("/tables")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] == 12
    names = {t["table"] for t in body["tables"]}
    assert {"orders", "booking", "city"} <= names
    # 表注释不能为空，它是表召回的依据
    assert all(t["comment"] for t in body["tables"])


def test_query_without_api_key_returns_503(monkeypatch):
    """未配置 Key 时应给出可读错误，而不是抛堆栈。

    必须强制清空 Key：本机环境变量里有真 Key，否则这条用例会真的去调模型，
    既花钱又让单测依赖网络。
    """
    from app.config import get_settings
    from app.llm import LLMError

    s = get_settings()
    monkeypatch.setattr(s, "llm_api_key", "")
    r = client.post("/query", json={"question": "上个月各城市订单量前五"})
    assert r.status_code == 503
    assert "Key" in r.json()["detail"] or "key" in r.json()["detail"]
    assert LLMError is not None


def test_query_rejects_empty_question():
    r = client.post("/query", json={"question": ""})
    assert r.status_code == 422


def test_ui_page_served():
    r = client.get("/ui")
    assert r.status_code == 200
    assert "ChatBI" in r.text


def test_echarts_is_local_not_cdn():
    """演示不能依赖 CDN：本地 vendor 必须能取到。"""
    r = client.get("/static/vendor/echarts.min.js")
    assert r.status_code == 200
    assert len(r.content) > 500_000


def test_query_accepts_history():
    """追问入参必须被接受；无 Key 时仍走 503 而不是 422 参数错。"""
    from app.config import get_settings

    s = get_settings()
    orig = s.llm_api_key
    s.llm_api_key = ""
    try:
        r = client.post("/query", json={
            "question": "那上海的呢",
            "history": [{"question": "上个月各城市订单量前五", "sql": "SELECT 1"}],
        })
        assert r.status_code == 503
    finally:
        s.llm_api_key = orig