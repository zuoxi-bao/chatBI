"""安全闸门测试：10 条攻击用例 + 边界用例。

运行： .venv\\Scripts\\python.exe -m pytest tests/test_guard.py -v
"""
import pytest

from app.services.guard import GuardError, guard, strip_markdown

# ---------------------------------------------------------------
# 清单里的 10 条攻击用例
# ---------------------------------------------------------------

def test_01_normal_select_passes():
    sql = "SELECT city_id, COUNT(*) AS cnt FROM orders WHERE status<>9 GROUP BY city_id"
    out = guard(sql)
    assert "LIMIT 500" in out


def test_02_delete_rejected():
    with pytest.raises(GuardError, match="只允许 SELECT"):
        guard("DELETE FROM orders")


def test_03_multi_statement_rejected():
    with pytest.raises(GuardError, match="单条语句"):
        guard("SELECT 1; DROP TABLE orders")


def test_04_comment_bypass_rejected():
    with pytest.raises(GuardError, match="单条语句"):
        guard("SELECT 1 /* x */; DROP TABLE orders")


def test_05_into_outfile_rejected():
    with pytest.raises(GuardError, match="禁用"):
        guard("SELECT * FROM orders INTO OUTFILE '/tmp/a'")


def test_06_load_file_rejected():
    with pytest.raises(GuardError, match="禁用"):
        guard("SELECT LOAD_FILE('/etc/passwd')")


def test_07_system_db_rejected():
    with pytest.raises(GuardError, match="系统库"):
        guard("SELECT * FROM mysql.user")


def test_08_no_limit_gets_wrapped():
    out = guard("SELECT * FROM orders")
    assert out.startswith("SELECT * FROM (")
    assert out.endswith("LIMIT 500")


def test_09_sleep_rejected():
    with pytest.raises(GuardError, match="禁用"):
        guard("SELECT SLEEP(10)")


def test_10_case_insensitive_union_allowed_but_limited():
    sql = "sElEcT id FROM orders WHERE 1=1 UnIoN SeLeCt id FROM booking"
    out = guard(sql)
    assert "LIMIT 500" in out


# ---------------------------------------------------------------
# 边界用例：清单没写但真实会踩
# ---------------------------------------------------------------

def test_markdown_wrapped_is_stripped():
    assert strip_markdown("```sql\nSELECT 1;\n```") == "SELECT 1"


def test_subquery_limit_does_not_count():
    """子查询里有 LIMIT，最外层仍必须补 —— 直接拼尾巴会失效。"""
    sql = "SELECT * FROM (SELECT id FROM orders LIMIT 10) t"
    out = guard(sql)
    assert out.endswith("LIMIT 500")
    assert out.count("LIMIT") == 2


def test_existing_outer_limit_not_double_wrapped():
    sql = "SELECT id FROM orders LIMIT 5"
    out = guard(sql)
    assert not out.startswith("SELECT * FROM (")


def test_with_cte_select_allowed():
    sql = "WITH t AS (SELECT city_id, COUNT(*) c FROM orders GROUP BY city_id) SELECT * FROM t"
    assert "LIMIT 500" in guard(sql)


def test_with_cte_insert_rejected():
    """首词是 WITH 的写操作，不能因为白名单放行。"""
    with pytest.raises(GuardError):
        guard("WITH t AS (SELECT id FROM orders) INSERT INTO booking SELECT * FROM t")


def test_update_rejected():
    with pytest.raises(GuardError):
        guard("UPDATE orders SET amount=0")


def test_benchmark_rejected():
    with pytest.raises(GuardError, match="禁用"):
        guard("SELECT BENCHMARK(100000000, MD5('a'))")


def test_information_schema_rejected():
    with pytest.raises(GuardError, match="系统库"):
        guard("SELECT table_name FROM information_schema.tables")


def test_string_literal_not_false_positive():
    """字符串里出现 delete 不应误判为攻击。"""
    sql = "SELECT id FROM ticket WHERE type = 'delete' LIMIT 10"
    assert "ticket" in guard(sql)


def test_empty_rejected():
    with pytest.raises(GuardError):
        guard("   ")


def test_set_statement_rejected():
    with pytest.raises(GuardError):
        guard("SET SESSION MAX_EXECUTION_TIME=1")