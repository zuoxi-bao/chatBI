"""结果呈现：图表类型判定 + ECharts option + 一句话结论。

两个设计决定：
1. 图表类型由确定性规则决定，不采信模型给的 chart_hint —— 模型会把「占比」判成柱状图。
   模型的 hint 只作为兜底参考，规则命中时一律以规则为准。
2. 结论用规则生成而非再调一次模型：省一次调用、零延迟，且不会二次幻觉编数字。
"""
from datetime import date, datetime
from decimal import Decimal
from typing import Any

PIE_WORDS = ("占比", "分布", "结构", "构成", "比例", "占多少", "百分比")


def _is_num(v: Any) -> bool:
    return isinstance(v, (int, float, Decimal)) and not isinstance(v, bool)


def _num(v: Any) -> float:
    return float(v) if isinstance(v, Decimal) else v


def _is_dateish(v: Any) -> bool:
    if isinstance(v, (date, datetime)):
        return True
    if isinstance(v, str):
        s = v.strip()
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y/%m/%d", "%Y%m%d"):
            try:
                datetime.strptime(s, fmt)
                return True
            except ValueError:
                continue
    return False


def decide_chart(question: str, columns: list[str], rows: list[list]) -> str:
    """按清单规则判定图表类型。"""
    if not rows or not columns:
        return "table"

    ncol = len(columns)

    # 1 行 1 列且是数字 → 数字卡
    if len(rows) == 1 and ncol == 1 and _is_num(rows[0][0]):
        return "number"

    # 含占比类词且有「分类 + 数值」→ 饼图（优先于柱状图）
    if ncol in (2, 3) and any(w in question for w in PIE_WORDS):
        if _is_num(rows[0][-1]) and not _is_dateish(rows[0][0]):
            return "pie"

    if ncol == 2:
        first_dates = all(_is_dateish(r[0]) for r in rows[:10])
        second_num = all(_is_num(r[1]) for r in rows[:10])
        if first_dates and second_num:
            return "line"
        if second_num:
            return "bar"
        return "table"

    # 3 列以上：分类 + 多数值仍可用柱状（多系列），否则表格兜底
    if ncol == 3 and all(_is_num(r[1]) and _is_num(r[2]) for r in rows[:10]):
        return "bar"

    return "table"


def _fmt(v: Any) -> str:
    if isinstance(v, Decimal):
        v = float(v)
    if isinstance(v, float):
        return f"{v:,.2f}".rstrip("0").rstrip(".")
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def build_option(chart: str, columns: list[str], rows: list[list]) -> dict | None:
    """产出可直接交给 ECharts.setOption 的配置。"""
    if chart in ("table", "number") or not rows:
        return None

    if chart == "pie":
        # 优先用最后一列（通常是占比），否则用第一个数值列
        val_idx = len(columns) - 1 if _is_num(rows[0][-1]) else 1
        data = [{"name": str(r[0]), "value": _num(r[val_idx])} for r in rows]
        return {
            "tooltip": {"trigger": "item", "formatter": "{b}: {c} ({d}%)"},
            "legend": {"type": "scroll", "bottom": 0},
            "series": [{
                "type": "pie",
                "radius": ["38%", "66%"],
                "center": ["50%", "45%"],
                "data": data,
                "label": {"formatter": "{b}\n{d}%"},
            }],
        }

    cats = [str(r[0]) for r in rows]
    series = []
    for idx in range(1, len(columns)):
        if not all(_is_num(r[idx]) for r in rows[:10]):
            continue
        series.append({
            "name": columns[idx],
            "type": "line" if chart == "line" else "bar",
            "smooth": chart == "line",
            "data": [_num(r[idx]) for r in rows],
            "barMaxWidth": 42,
        })
    if not series:
        return None

    return {
        "tooltip": {"trigger": "axis"},
        "legend": {"bottom": 0} if len(series) > 1 else {"show": False},
        "grid": {"left": 60, "right": 24, "top": 30, "bottom": 60, "containLabel": True},
        "xAxis": {"type": "category", "data": cats,
                  "axisLabel": {"rotate": 30 if len(cats) > 8 else 0}},
        "yAxis": {"type": "value"},
        "series": series,
    }


def build_summary(question: str, chart: str, columns: list[str], rows: list[list]) -> str:
    """规则生成结论，数字全部来自真实结果，不经模型加工。"""
    if not rows:
        return "没有查到符合条件的数据。可以放宽时间范围或去掉部分筛选条件再试。"

    if chart == "number":
        return f"{columns[0]} 为 {_fmt(rows[0][0])}。"

    if len(columns) >= 2 and _is_num(rows[0][-1]):
        val_idx = len(columns) - 1
        metric = columns[val_idx]
        pairs = [(str(r[0]), _num(r[val_idx])) for r in rows]
        total = sum(v for _, v in pairs)
        top_name, top_val = max(pairs, key=lambda x: x[1])

        if chart == "pie":
            share = top_val / total * 100 if total else 0
            return (f"共 {len(rows)} 个分类，{top_name} 占比最高，"
                    f"为 {share:.1f}%（{_fmt(top_val)}）。")

        if chart == "line":
            first, last = pairs[0][1], pairs[-1][1]
            trend = "上升" if last > first else "下降" if last < first else "持平"
            return (f"{pairs[0][0]} 至 {pairs[-1][0]} 共 {len(rows)} 个时间点，"
                    f"整体{trend}；最高 {top_name}（{_fmt(top_val)}），"
                    f"合计 {_fmt(total)}。")

        return (f"共 {len(rows)} 项，{top_name} 的{metric}最高，为 {_fmt(top_val)}；"
                f"合计 {_fmt(total)}。")

    return f"共查到 {len(rows)} 行、{len(columns)} 个字段，详见下方表格。"


def present(question: str, columns: list[str], rows: list[list],
            chart_hint: str | None = None) -> dict:
    chart = decide_chart(question, columns, rows)
    return {
        "chart": chart,
        "chart_hint_from_llm": chart_hint,
        "option": build_option(chart, columns, rows),
        "summary": build_summary(question, chart, columns, rows),
    }