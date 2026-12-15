"""业务口径字典。

口径配置化，而不是写死在 prompt 字符串里 —— 改口径不用改代码，
也是「如果重做一次你会改什么」这个问题的答案。
"""

METRICS: dict[str, str] = {
    "订单量": "orders 表按 id 计数，必须排除 status=9（已取消）",
    "有效订单": "orders 表中 status<>9 的订单",
    "成交额": "sum(orders.amount)/100，单位元，排除 status=9",
    "客单价": "成交额 / 有效订单数",
    "实收金额": "sum(payment.amount)/100，仅 status=1（成功）的流水",
    "退款率": "refund 中 status=1 的订单数 / 有效订单数",
    "差评率": "review 中 score<=2 的数量 / 总评价数",
    "平均评分": "avg(review.score)",
    "投诉率": "ticket 中 type='投诉' 的数量 / 有效订单数",
    "预约转化率": "booking 中 status=2 的数量 / 总预约数",
    "签约率": "contract 关联到的订单数 / 有效订单数",
    "开票率": "invoice 中 status=1 的订单数 / 有效订单数",
    "复购客户": "在 orders 中有效订单数大于 1 的客户",
    "平台收入": "sum(orders.amount * service_package.commission_rate)/100",
}

RULES: list[str] = [
    "所有金额字段单位为分，展示给用户时必须除以 100 换算成元",
    "orders 是订单主表；booking 是预约意向单，不是订单，统计订单量绝不能用 booking",
    "payment 与 orders 是一对多，直接 JOIN 后计数会重复，需先按 order_id 聚合",
    "contract 与 orders 是一对一",
    "「上个月」指上一个自然月，用 DATE_FORMAT(CURDATE() - INTERVAL 1 MONTH, '%Y-%m-01') 作下界，"
    "DATE_FORMAT(CURDATE(), '%Y-%m-01') 作上界，不要用最近30天",
    "nanny_id 为空表示未派单，做阿姨维度统计时需注意空值",
    "分组维度必须输出可读名称：按城市/阿姨/客户/套餐分组时 JOIN 对应维度表取 name，"
    "不要直接输出 city_id、nanny_id 这类无意义 ID",
    "只允许生成一条 SELECT 语句，禁止任何写操作",
]


def metrics_text() -> str:
    lines = [f"- {k}：{v}" for k, v in METRICS.items()]
    return "【指标口径】\n" + "\n".join(lines)


def rules_text() -> str:
    return "【业务规则】\n" + "\n".join(f"- {r}" for r in RULES)


def metric_required_tables(question: str) -> list[str]:
    """问题命中某个指标时，返回该指标口径里点名需要的表。

    为什么需要这个：「开票率」「签约率」的分母是有效订单数，必须有 orders，
    但问题字面里没有「订单」二字，靠关键词补维会漏。口径字典已经写明了依赖，
    直接用它推导，比猜关键词可靠。
    """
    known = ("orders", "payment", "refund", "review", "ticket",
             "booking", "contract", "invoice", "service_package",
             "customer", "nanny", "city")
    need: list[str] = []
    for name, definition in METRICS.items():
        if name not in question:
            continue
        for t in known:
            if t in definition and t not in need:
                need.append(t)
        # 「有效订单数」这类表述指向 orders，口径文字里未必出现表名
        if "有效订单" in definition and "orders" not in need:
            need.append("orders")
    return need