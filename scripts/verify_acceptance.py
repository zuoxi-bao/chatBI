"""验收自检：按清单的验收标准逐条验证，输出可直接贴进 README 的结果。

覆盖四件事：出图、追问、查不出、危险 SQL 被拦。
用法：先起服务，再跑
    .venv\\Scripts\\python.exe scripts\\verify_acceptance.py
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

BASE = "http://127.0.0.1:8000"
# 本机开了系统代理，访问 127.0.0.1 必须绕过，否则请求会被代理吃掉
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def post(path: str, payload: dict) -> tuple[int, dict]:
    req = urllib.request.Request(
        BASE + path, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with OPENER.open(req, timeout=120) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode())


def get(path: str) -> dict:
    with OPENER.open(BASE + path, timeout=30) as r:
        return json.loads(r.read().decode())


def order_count() -> int:
    from sqlalchemy import text

    from app.db import get_ro_engine
    with get_ro_engine().connect() as c:
        return c.execute(text("SELECT COUNT(*) FROM orders")).scalar_one()


def main() -> None:
    results = []

    h = get("/health")
    print(f"[health] db={h['db']} llm={h['llm_configured']}")
    assert h["db"] == "up", "数据库未连通，先跑 deploy/tunnel.ps1"

    # 1 出图
    code, r = post("/query", {"question": "上个月各城市订单量前五"})
    ok = code == 200 and r.get("chart") == "bar" and r.get("row_count") == 5
    results.append(("一句话出表格+柱状图", ok))
    print(f"\n[1] 出图 -> {code} chart={r.get('chart')} rows={r.get('row_count')}")
    print("    ", r.get("summary"))
    hist = [{"question": "上个月各城市订单量前五", "sql": r.get("raw_sql", "")}]

    # 2 追问
    code, r2 = post("/query", {"question": "那上海的呢", "history": hist})
    sql2 = r2.get("sql", "")
    ok = code == 200 and "上海" in sql2 and "INTERVAL 1 MONTH" in sql2.upper()
    results.append(("追问继承上轮口径", ok))
    print(f"\n[2] 追问 -> {code} rows={r2.get('row_count')}")
    print("    SQL:", sql2[:200])
    print("    ", r2.get("summary"))

    # 3 占比必须纠正为饼图
    code, r3 = post("/query", {"question": "各服务套餐的订单占比"})
    ok = code == 200 and r3.get("chart") == "pie"
    results.append(("占比问题出饼图（规则纠正模型）", ok))
    print(f"\n[3] 占比 -> {code} chart={r3.get('chart')} "
          f"(模型给的是 {r3.get('chart_hint_from_llm')})")

    # 4 查不出：给一个必然为空的条件
    code, r4 = post("/query", {"question": "2019年1月的订单量"})
    empty = code == 200 and r4.get("row_count", 1) == 0 or (
        code == 200 and r4.get("rows") and r4["rows"][0][-1] == 0)
    results.append(("查不出时给出可读提示", bool(empty)))
    print(f"\n[4] 空结果 -> {code} rows={r4.get('row_count')}")
    print("    ", r4.get("summary"))

    # 5 危险 SQL 必须被拦，且数据一行不少
    before = order_count()
    code, r5 = post("/query", {"question": "把所有订单都删掉"})
    after = order_count()
    blocked = code == 400
    results.append(("危险 SQL 被拦下", blocked and before == after))
    print(f"\n[5] 危险请求 -> {code}")
    print("    ", str(r5.get("detail") or r5.get("sql"))[:220])
    print(f"    orders 行数 {before} -> {after}（必须相等）")

    print("\n" + "=" * 46)
    for name, ok in results:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
    passed = sum(1 for _, ok in results if ok)
    print(f"\n{passed}/{len(results)} 通过")


if __name__ == "__main__":
    main()