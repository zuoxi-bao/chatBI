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


def test_query_without_api_key_returns_503():
    """未配置 Key 时应给出可读错误，而不是抛堆栈。"""
    r = client.post("/query", json={"question": "上个月各城市订单量前五"})
    assert r.status_code in (503, 422)


def test_query_rejects_empty_question():
    r = client.post("/query", json={"question": ""})
    assert r.status_code == 422