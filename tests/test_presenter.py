"""图表判定与结论生成的用例。

重点覆盖「模型判错、规则纠正」的场景：占比问题模型给 bar，规则必须给 pie。
"""
from datetime import date
from decimal import Decimal

from app.services.presenter import build_option, build_summary, decide_chart


def test_single_number():
    assert decide_chart("上月成交额", ["gmv"], [[123456]]) == "number"


def test_single_number_decimal():
    assert decide_chart("客单价", ["avg"], [[Decimal("16520.47")]]) == "number"


def test_time_series_is_line():
    cols = ["d", "cnt"]
    rows = [[date(2026, 12, 9), 60], [date(2026, 12, 10), 68]]
    assert decide_chart("近7天每天订单量", cols, rows) == "line"


def test_time_series_string_date():
    rows = [["2026-12-09", 60], ["2026-12-10", 68]]
    assert decide_chart("每天订单量", ["d", "cnt"], rows) == "line"


def test_category_is_bar():
    rows = [["扬州", 85], ["芜湖", 79]]
    assert decide_chart("各城市订单量前五", ["city", "cnt"], rows) == "bar"


def test_share_overrides_llm_bar_hint():
    """模型给 bar，但问题含「占比」，规则必须纠正为 pie。"""
    rows = [["金牌月嫂26天", 1308, 12.15], ["育儿嫂包月", 1285, 11.94]]
    assert decide_chart("各服务套餐的订单占比", ["pkg", "cnt", "pct"], rows) == "pie"


def test_share_two_columns():
    rows = [["月嫂", 60], ["保洁", 40]]
    assert decide_chart("各类服务占比", ["kind", "cnt"], rows) == "pie"


def test_distribution_word():
    rows = [["20-30岁", 100], ["30-40岁", 200]]
    assert decide_chart("阿姨年龄分布", ["bucket", "cnt"], rows) == "pie"


def test_three_numeric_columns_multi_bar():
    rows = [["扬州", 85, 1200.5], ["芜湖", 79, 980.0]]
    assert decide_chart("各城市订单量与成交额", ["city", "cnt", "gmv"], rows) == "bar"


def test_wide_result_falls_back_to_table():
    rows = [["扬州", "张三", "13800000000", "金牌", 85]]
    assert decide_chart("列出订单明细", ["a", "b", "c", "d", "e"], rows) == "table"


def test_empty_result_is_table():
    assert decide_chart("上月订单", ["cnt"], []) == "table"


def test_non_numeric_two_columns_is_table():
    rows = [["扬州", "张三"], ["芜湖", "李四"]]
    assert decide_chart("城市和负责人", ["city", "name"], rows) == "table"


def test_pie_option_uses_last_numeric_column():
    rows = [["金牌月嫂26天", 1308, 12.15], ["育儿嫂包月", 1285, 11.94]]
    opt = build_option("pie", ["pkg", "cnt", "pct"], rows)
    assert opt["series"][0]["type"] == "pie"
    assert opt["series"][0]["data"][0]["value"] == 12.15


def test_bar_option_shape():
    rows = [["扬州", 85], ["芜湖", 79]]
    opt = build_option("bar", ["city", "cnt"], rows)
    assert opt["xAxis"]["data"] == ["扬州", "芜湖"]
    assert opt["series"][0]["data"] == [85, 79]


def test_number_has_no_option():
    assert build_option("number", ["gmv"], [[100]]) is None


def test_summary_no_data_guides_user():
    s = build_summary("上月订单", "table", ["cnt"], [])
    assert "没有查到" in s


def test_summary_numbers_come_from_rows():
    rows = [["扬州", 85], ["芜湖", 79]]
    s = build_summary("各城市订单量", "bar", ["city", "cnt"], rows)
    assert "扬州" in s and "85" in s and "164" in s


def test_summary_line_mentions_trend():
    rows = [["2026-12-09", 60], ["2026-12-10", 68]]
    s = build_summary("每天订单量", "line", ["d", "cnt"], rows)
    assert "上升" in s


def test_summary_pie_share():
    rows = [["月嫂", 60], ["保洁", 40]]
    s = build_summary("占比", "pie", ["kind", "cnt"], rows)
    assert "60.0%" in s