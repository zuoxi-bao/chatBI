"""表召回用例。

向量调用一律打桩：单测不依赖网络、不花 embedding 的钱。
重点验三件事：口径依赖补全、索引缺失时退回全量、补表不会被截断掉关键表。
"""
from app.metrics import metric_required_tables
from app.services import retriever
from app.services.table_docs import TABLE_DOCS, all_tables


def test_docs_cover_all_12_tables():
    assert len(TABLE_DOCS) == 12
    assert set(TABLE_DOCS) == set(all_tables())


def test_docs_are_business_language_not_ddl():
    """向量素材必须是人话：含「常见问法」，且不能是 CREATE TABLE。"""
    for t, doc in TABLE_DOCS.items():
        assert "常见问法" in doc, t
        assert "业务含义" in doc, t
        assert "CREATE TABLE" not in doc, t


def test_metric_tables_for_invoice_rate():
    """开票率分母是有效订单数，必须带上 orders。"""
    need = metric_required_tables("开票率是多少")
    assert "invoice" in need and "orders" in need


def test_metric_tables_for_contract_rate():
    need = metric_required_tables("签约率是多少")
    assert "contract" in need and "orders" in need


def test_metric_tables_ignores_unrelated_question():
    assert metric_required_tables("今天天气怎么样") == []


def test_expand_puts_metric_tables_first():
    """口径依赖必须排在最前，否则会被 MAX_TABLES 截断。"""
    picked = retriever.expand_dependencies(
        ["invoice", "ticket", "review", "refund", "payment", "booking"],
        "开票率是多少",
    )
    assert picked[0] in ("invoice", "orders")
    assert "orders" in picked
    assert len(picked) <= retriever.MAX_TABLES


def test_expand_respects_cap():
    picked = retriever.expand_dependencies(all_tables(), "各城市各套餐订单量客户阿姨")
    assert len(picked) <= retriever.MAX_TABLES


def test_expand_no_needless_dimension():
    """问题没提城市就不该硬塞 city，否则 token 又涨回去。"""
    picked = retriever.expand_dependencies(["refund"], "退款原因分布")
    assert "city" not in picked


def test_recall_falls_back_when_index_missing(monkeypatch):
    monkeypatch.setattr(retriever, "_collection", lambda *a, **k: None)
    assert retriever.recall("上个月订单量") == all_tables()


def test_recall_falls_back_when_embedding_fails(monkeypatch):
    class FakeCol:
        def count(self):
            return 12

    def boom(_):
        raise retriever.EmbedError("no key")

    monkeypatch.setattr(retriever, "_collection", lambda *a, **k: FakeCol())
    monkeypatch.setattr(retriever, "embed_one", boom)
    assert retriever.recall("上个月订单量") == all_tables()


def test_recall_uses_vector_hits(monkeypatch):
    class FakeCol:
        def count(self):
            return 12

        def query(self, **kwargs):
            assert "query_embeddings" in kwargs, "必须显式传向量，不能依赖默认 EF"
            return {"ids": [["orders", "city"]], "distances": [[0.31, 0.36]]}

    monkeypatch.setattr(retriever, "_collection", lambda *a, **k: FakeCol())
    monkeypatch.setattr(retriever, "embed_one", lambda q: [0.1] * 1024)
    assert retriever.recall("各城市订单量", top_k=2) == ["orders", "city"]


def test_pick_tables_end_to_end(monkeypatch):
    class FakeCol:
        def count(self):
            return 12

        def query(self, **kwargs):
            return {"ids": [["invoice", "ticket", "review", "refund"]]}

    monkeypatch.setattr(retriever, "_collection", lambda *a, **k: FakeCol())
    monkeypatch.setattr(retriever, "embed_one", lambda q: [0.1] * 1024)
    picked = retriever.pick_tables("开票率是多少")
    assert "orders" in picked and "invoice" in picked