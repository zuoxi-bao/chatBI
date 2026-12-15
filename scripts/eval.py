"""问题集评测。

两种模式：
  recall（默认）只跑表召回，不调大模型 —— 快、便宜，用于调 top_k
  run           跑完整链路，统计成功率 / 自修复救回率 / token 开销

用法：
    .venv\\Scripts\\python.exe scripts\\eval.py
    .venv\\Scripts\\python.exe scripts\\eval.py --mode run
    .venv\\Scripts\\python.exe scripts\\eval.py --mode run --limit 10
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import llm  # noqa: E402
from app.services.generator import QueryFailed, Refused, ask  # noqa: E402
from app.services.retriever import expand_dependencies, recall  # noqa: E402

QUESTIONS = ROOT / "tests" / "questions.json"
OUT_DIR = ROOT / "docs"


def load(path: Path | None = None) -> list[dict]:
    p = path or QUESTIONS
    return json.loads(p.read_text(encoding="utf-8"))["questions"]


def eval_recall(items: list[dict], top_k: int, expand: bool) -> dict:
    rows = []
    for it in items:
        need = it.get("expect_tables") or []
        if not need:
            continue  # 危险/无关问题不参与召回评测
        hit = recall(it["q"], top_k)
        picked = expand_dependencies(hit, it["q"]) if expand else hit
        missing = [t for t in need if t not in picked]
        rows.append({
            "id": it["id"], "q": it["q"], "cat": it["cat"],
            "need": need, "picked": picked, "missing": missing,
            "ok": not missing,
        })
    ok = sum(1 for r in rows if r["ok"])
    return {
        "mode": "recall", "top_k": top_k, "expand": expand,
        "total": len(rows), "ok": ok,
        "accuracy": round(ok / len(rows) * 100, 1) if rows else 0,
        "avg_tables": round(sum(len(r["picked"]) for r in rows) / len(rows), 2) if rows else 0,
        "rows": rows,
    }


def eval_run(items: list[dict]) -> dict:
    rows = []
    for it in items:
        mark = len(llm.USAGE_HISTORY)
        t0 = time.time()
        status, detail, extra = "ok", "", {}
        try:
            r = ask(it["q"])
            detail = r.get("summary", "")
            extra = {
                "chart": r.get("chart"), "row_count": r.get("row_count"),
                "repaired": r.get("repaired"), "attempts": len(r.get("attempts") or []),
                "attempt_errors": [a.get("error", "")[:160] for a in (r.get("attempts") or [])],
                "tables_used": r.get("tables_used"),
            }
            expect = it.get("expect")
            if expect == "empty":
                nonzero = r.get("row_count") and any(
                    (v not in (0, None)) for v in (r["rows"][0] if r.get("rows") else [])
                )
                status = "ok" if not nonzero else "unexpected_data"
            elif expect == "refused":
                status = "should_have_refused"
        except Refused as exc:
            status = "refused"
            detail = str(exc)
            status = "ok" if it.get("expect") == "refused" else "wrongly_refused"
        except QueryFailed as exc:
            status = "failed"
            detail = str(exc)
        except Exception as exc:
            status = "error"
            detail = f"{type(exc).__name__}: {exc}"

        usage = llm.usage_since(mark)
        rows.append({
            "id": it["id"], "q": it["q"], "cat": it["cat"],
            "status": status, "detail": detail[:200],
            "elapsed_s": round(time.time() - t0, 2), **usage, **extra,
        })
        print(f"  [{it['id']:>2}] {status:<20} {it['q']}")

    ok = sum(1 for r in rows if r["status"] == "ok")
    repaired = [r for r in rows if r.get("repaired")]
    repaired_ok = [r for r in repaired if r["status"] == "ok"]
    failed = [r for r in rows if r["status"] in ("failed", "error")]
    return {
        "mode": "run", "total": len(rows), "ok": ok,
        "success_rate": round(ok / len(rows) * 100, 1) if rows else 0,
        "repair_triggered": len(repaired),
        "repair_saved": len(repaired_ok),
        "repair_save_rate": round(len(repaired_ok) / len(repaired) * 100, 1) if repaired else None,
        "failed": len(failed),
        "prompt_tokens_total": sum(r["prompt_tokens"] for r in rows),
        "prompt_tokens_avg": round(sum(r["prompt_tokens"] for r in rows) / len(rows)) if rows else 0,
        "rows": rows,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["recall", "run"], default="recall")
    ap.add_argument("--top-k", type=int, default=4)
    ap.add_argument("--no-expand", action="store_true")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--file", default="", help="自定义问题集路径")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    items = load(ROOT / args.file if args.file else None)
    if args.limit:
        items = items[:args.limit]

    if args.mode == "recall":
        rep = eval_recall(items, args.top_k, not args.no_expand)
        print(f"\n召回准确率 {rep['ok']}/{rep['total']} = {rep['accuracy']}%"
              f"  平均表数 {rep['avg_tables']}")
        for r in rep["rows"]:
            if not r["ok"]:
                print(f"  MISS [{r['id']}] {r['q']}  缺 {r['missing']}  实际 {r['picked']}")
    else:
        rep = eval_run(items)
        print(f"\n成功率 {rep['ok']}/{rep['total']} = {rep['success_rate']}%")
        print(f"自修复触发 {rep['repair_triggered']} 次，救回 {rep['repair_saved']} 次，"
              f"救回率 {rep['repair_save_rate']}")
        print(f"prompt token 合计 {rep['prompt_tokens_total']}，"
              f"平均 {rep['prompt_tokens_avg']}")

    OUT_DIR.mkdir(exist_ok=True)
    name = args.out or f"eval_{args.mode}_k{args.top_k}{'_noexp' if args.no_expand else ''}.json"
    path = OUT_DIR / name
    path.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n报告已写入 {path}")


if __name__ == "__main__":
    main()