"""A/B 对比：全量表结构 vs 向量召回表结构。

两条都跑真实模型调用，token 取 API 返回的 prompt_tokens，不用字符数估算。
一次问答若触发自修复会有多次调用，按区间求和才是真实开销。

用法：
    .venv\\Scripts\\python.exe scripts\\ab_compare.py
    .venv\\Scripts\\python.exe scripts\\ab_compare.py --limit 10
"""
import argparse
import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import llm  # noqa: E402
from app.services.generator import QueryFailed, Refused, ask  # noqa: E402
from app.services.retriever import pick_tables  # noqa: E402
from app.services.schema_provider import schema_text  # noqa: E402
from app.services.table_docs import all_tables  # noqa: E402

OUT = ROOT / "docs"


def run_once(question: str, tables: list[str] | None) -> dict:
    mark = len(llm.USAGE_HISTORY)
    t0 = time.time()
    status, note = "ok", ""
    try:
        r = ask(question, tables=tables)
        note = f"{r.get('chart')}/{r.get('row_count')}行"
        if r.get("repaired"):
            note += f" 修复{len(r['attempts'])}次"
    except Refused as exc:
        status, note = "refused", str(exc)[:80]
    except QueryFailed as exc:
        status, note = "failed", str(exc)[:80]
    except Exception as exc:
        status, note = "error", f"{type(exc).__name__}: {exc}"[:80]
    u = llm.usage_since(mark)
    return {"status": status, "note": note, "wall_s": round(time.time() - t0, 2), **u}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--top-k", type=int, default=4)
    args = ap.parse_args()

    items = json.loads((ROOT / "tests" / "questions.json").read_text(encoding="utf-8"))["questions"]
    if args.limit:
        items = items[:args.limit]

    full_schema_chars = len(schema_text(all_tables()))
    rows = []
    for it in items:
        picked = pick_tables(it["q"], args.top_k)
        a = run_once(it["q"], all_tables())
        b = run_once(it["q"], picked)
        rows.append({
            "id": it["id"], "q": it["q"], "cat": it["cat"],
            "picked": picked, "schema_chars": len(schema_text(picked)),
            "full": a, "recall": b,
        })
        print(f"[{it['id']:>2}] full {a['prompt_tokens']:>5}t {a['status']:<8} | "
              f"recall {b['prompt_tokens']:>5}t {b['status']:<8} | {it['q']}", flush=True)

    def agg(key: str, field: str) -> float:
        vals = [r[key][field] for r in rows if r[key][field]]
        return round(statistics.mean(vals), 1) if vals else 0

    full_avg = agg("full", "prompt_tokens")
    recall_avg = agg("recall", "prompt_tokens")
    reduction = round((full_avg - recall_avg) / full_avg * 100, 1) if full_avg else 0

    def ok_rate(key: str) -> float:
        # refused 对危险/无关问题是正确行为，计入通过
        good = sum(1 for r in rows if r[key]["status"] in ("ok", "refused"))
        return round(good / len(rows) * 100, 1)

    summary = {
        "questions": len(rows),
        "top_k": args.top_k,
        "full_schema_chars": full_schema_chars,
        "recall_schema_chars_avg": round(statistics.mean([r["schema_chars"] for r in rows]), 1),
        "prompt_tokens_avg_full": full_avg,
        "prompt_tokens_avg_recall": recall_avg,
        "token_reduction_pct": reduction,
        "total_tokens_full": sum(r["full"]["total_tokens"] for r in rows),
        "total_tokens_recall": sum(r["recall"]["total_tokens"] for r in rows),
        "latency_avg_full_s": agg("full", "wall_s"),
        "latency_avg_recall_s": agg("recall", "wall_s"),
        "pass_rate_full_pct": ok_rate("full"),
        "pass_rate_recall_pct": ok_rate("recall"),
        "avg_tables_recall": round(statistics.mean([len(r["picked"]) for r in rows]), 2),
    }

    OUT.mkdir(exist_ok=True)
    (OUT / "ab_report.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, ensure_ascii=False, indent=2),
        encoding="utf-8")

    md = ["# A/B 对比：全量表结构 vs 向量召回", "",
          f"问题集 {len(rows)} 条，top_k={args.top_k}，模型 deepseek-chat，temperature=0。",
          "token 为 API 返回的真实 prompt_tokens，含自修复重试的多次调用。", "",
          "| 指标 | 全量（12 表） | 召回 | 变化 |", "|---|---|---|---|",
          f"| 平均 prompt token | {full_avg} | {recall_avg} | -{reduction}% |",
          f"| 表结构字符数 | {full_schema_chars} | {summary['recall_schema_chars_avg']} | - |",
          f"| 平均耗时(s) | {summary['latency_avg_full_s']} | {summary['latency_avg_recall_s']} | - |",
          f"| 通过率 | {summary['pass_rate_full_pct']}% | {summary['pass_rate_recall_pct']}% | - |",
          f"| 平均入 prompt 表数 | 12 | {summary['avg_tables_recall']} | - |", "",
          "## 逐题明细", "",
          "| # | 问题 | 全量 token | 召回 token | 召回表 | 全量结果 | 召回结果 |",
          "|---|---|---|---|---|---|---|"]
    for r in rows:
        md.append(f"| {r['id']} | {r['q']} | {r['full']['prompt_tokens']} | "
                  f"{r['recall']['prompt_tokens']} | {','.join(r['picked'])} | "
                  f"{r['full']['status']} | {r['recall']['status']} |")
    (OUT / "ab_report.md").write_text("\n".join(md), encoding="utf-8")

    print("\n" + json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"\n报告：{OUT / 'ab_report.md'}")


if __name__ == "__main__":
    main()