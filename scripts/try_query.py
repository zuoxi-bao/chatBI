"""主链路手工联调：给一个问题，打印生成的 SQL 与查询结果。

用法：
    .venv\\Scripts\\python.exe scripts\\try_query.py "上个月各城市订单量前五"
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.services.generator import QueryFailed, ask  # noqa: E402


def main() -> None:
    question = sys.argv[1] if len(sys.argv) > 1 else "上个月各城市订单量前五"
    print(f"问题：{question}\n")
    try:
        r = ask(question)
    except QueryFailed as exc:
        print("查询失败：", exc)
        raise SystemExit(1)

    print("生成 SQL：")
    print(" ", r["raw_sql"])
    print("\n实际执行（已过安全闸门）：")
    print(" ", r["sql"])
    print("\n说明：", r["explain"])
    print("图表建议：", r["chart_hint"])
    if r["repaired"]:
        print("\n发生自修复，重试记录：")
        print(json.dumps(r["attempts"], ensure_ascii=False, indent=2))

    print(f"\n结果（{r['row_count']} 行）：")
    print("  " + " | ".join(r["columns"]))
    for row in r["rows"][:20]:
        print("  " + " | ".join(str(x) for x in row))


if __name__ == "__main__":
    main()