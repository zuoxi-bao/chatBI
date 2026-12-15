"""ChatBI 造数脚本。

硬要求（决定演示成败）：
  1. 时间跨最近 180 天 —— 否则「上个月」「近三月」查出来是空的
  2. 金额对数正态分布 —— 否则图表是一条直线
  3. 状态有分布 —— 否则饼图是一整块
  4. 留脏数据：2% 订单未派单（nanny_id 为空）、1% 金额为 0

用法：
    .venv\\Scripts\\python.exe scripts\\seed.py
"""
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, text

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.config import get_settings  # noqa: E402

random.seed(42)

NOW = datetime.now().replace(hour=23, minute=59, second=59, microsecond=0)
SPAN_DAYS = 180

CITIES = [
    ("上海", "上海", 1), ("北京", "北京", 1), ("深圳", "广东", 1), ("广州", "广东", 1),
    ("杭州", "浙江", 2), ("南京", "江苏", 2), ("苏州", "江苏", 2), ("成都", "四川", 2),
    ("武汉", "湖北", 2), ("西安", "陕西", 2), ("重庆", "重庆", 2), ("天津", "天津", 2),
    ("长沙", "湖南", 2), ("郑州", "河南", 2), ("青岛", "山东", 2), ("宁波", "浙江", 2),
    ("合肥", "安徽", 2), ("福州", "福建", 2), ("济南", "山东", 2), ("无锡", "江苏", 2),
    ("厦门", "福建", 3), ("温州", "浙江", 3), ("常州", "江苏", 3), ("南通", "江苏", 3),
    ("徐州", "江苏", 3), ("扬州", "江苏", 3), ("嘉兴", "浙江", 3), ("绍兴", "浙江", 3),
    ("芜湖", "安徽", 4), ("蚌埠", "安徽", 4),
]

PACKAGES = [
    ("金牌月嫂26天", "月嫂", 26, 1880000, 0.1800),
    ("高级月嫂26天", "月嫂", 26, 1480000, 0.1800),
    ("金牌月嫂42天", "月嫂", 42, 2880000, 0.1800),
    ("高级月嫂42天", "月嫂", 42, 2280000, 0.1800),
    ("中级月嫂26天", "月嫂", 26, 1080000, 0.1500),
    ("育儿嫂包月", "育儿嫂", 30, 880000, 0.1500),
    ("育儿嫂季度单", "育儿嫂", 90, 2400000, 0.1500),
    ("育儿嫂半年单", "育儿嫂", 180, 4500000, 0.1500),
    ("日常保洁按次", "保洁", 0, 20000, 0.2000),
    ("深度保洁按次", "保洁", 0, 60000, 0.2000),
    ("养老护理包月", "养老护理", 30, 780000, 0.1500),
    ("养老护理季度单", "养老护理", 90, 2100000, 0.1500),
]

SURNAMES = "王李张刘陈杨黄赵吴周徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾"
GIVEN = "芳娜秀英敏静丽强磊军洋勇艳杰娟涛明超秀兰霞平刚桂英建华文辉力俊峰"
CHANNELS = ["微信", "抖音", "小红书", "朋友介绍", "门店", "电话"]
SKILLS = ["月嫂", "育儿嫂", "保洁", "养老护理"]
PAY_TYPES = ["微信", "支付宝", "银行卡", "现金", "对公转账"]
REFUND_REASONS = ["服务不满意", "阿姨爽约", "客户取消", "重复下单", "其他"]
TICKET_TYPES = ["投诉", "咨询", "售后", "建议"]
INVOICE_TYPES = ["普票", "专票", "电子发票"]

REVIEW_GOOD = ["阿姨很专业，照顾得很细致", "服务态度好，准时守约", "经验丰富，家里人都满意", "做事麻利，推荐"]
REVIEW_MID = ["整体还行，有些细节可以改进", "服务一般，中规中矩", "基本满意，沟通稍慢"]
REVIEW_BAD = ["迟到多次，态度差", "技能不熟练，不满意", "中途要求加价，体验很差"]


def rand_name() -> str:
    return random.choice(SURNAMES) + "".join(random.choice(GIVEN) for _ in range(random.randint(1, 2)))


def rand_phone() -> str:
    return "1" + random.choice("3578") + "".join(random.choice("0123456789") for _ in range(9))


def rand_dt(days_back: int = SPAN_DAYS) -> datetime:
    """最近 days_back 天内的随机时刻，白天权重更高。"""
    d = NOW - timedelta(days=random.randint(0, days_back - 1))
    hour = int(min(23, max(7, random.gauss(14, 4))))
    return d.replace(hour=hour, minute=random.randint(0, 59), second=random.randint(0, 59))


def batch_insert(conn, table: str, cols: list[str], rows: list[tuple], size: int = 1000) -> None:
    if not rows:
        return
    placeholders = ", ".join(f":{c}" for c in cols)
    stmt = text(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({placeholders})")
    for i in range(0, len(rows), size):
        chunk = rows[i:i + size]
        conn.execute(stmt, [dict(zip(cols, r)) for r in chunk])
    print(f"  {table:<16} {len(rows):>6} 行")


def main() -> None:
    s = get_settings()
    engine = create_engine(s.rw_url())
    print(f"目标库 {s.db_host}:{s.db_port}/{s.db_name}")

    with engine.begin() as conn:
        for t in ["review", "invoice", "ticket", "refund", "payment", "contract",
                  "orders", "booking", "service_package", "nanny", "customer", "city"]:
            conn.execute(text(f"DELETE FROM {t}"))
            conn.execute(text(f"ALTER TABLE {t} AUTO_INCREMENT = 1"))

        # 1. city
        rows = [(n, p, lv, (date.today() - timedelta(days=random.randint(200, 1200))).isoformat())
                for n, p, lv in CITIES]
        batch_insert(conn, "city", ["name", "province", "city_level", "opened_at"], rows)

        # 2. service_package
        batch_insert(conn, "service_package",
                     ["name", "category", "duration_days", "price", "commission_rate", "is_active"],
                     [(n, c, d, p, r, 1) for n, c, d, p, r in PACKAGES])

        # 3. customer 20000
        rows = []
        for _ in range(20000):
            rows.append((rand_name(), rand_phone(), random.randint(1, 30),
                         random.choices([0, 1, 2], [0.15, 0.2, 0.65])[0],
                         1 if random.random() < 0.18 else 0,
                         random.choices(CHANNELS, [30, 22, 18, 15, 8, 7])[0],
                         rand_dt(400)))
        batch_insert(conn, "customer",
                     ["name", "phone", "city_id", "gender", "is_vip", "source", "register_at"], rows)

        # 4. nanny 3000
        rows = []
        for _ in range(3000):
            rows.append((rand_name(), rand_phone(), random.randint(1, 30),
                         random.choices(SKILLS, [35, 35, 20, 10])[0],
                         random.choices([1, 2, 3, 4], [25, 35, 28, 12])[0],
                         random.randint(0, 15),
                         random.choices([0, 1, 2], [8, 85, 7])[0],
                         round(min(5.0, max(2.5, random.gauss(4.4, 0.5))), 2),
                         (date.today() - timedelta(days=random.randint(30, 1500))).isoformat()))
        batch_insert(conn, "nanny",
                     ["name", "phone", "city_id", "skill", "level", "work_years", "status", "rating", "join_at"], rows)

        # 5. booking 15000（意向单，独立于订单）
        rows = []
        for _ in range(15000):
            created = rand_dt()
            rows.append((random.randint(1, 20000), random.randint(1, 30), random.randint(1, 12),
                         random.choices(CHANNELS, [28, 25, 20, 12, 8, 7])[0],
                         (created.date() + timedelta(days=random.randint(3, 60))).isoformat(),
                         random.choices([0, 1, 2, 3], [20, 25, 35, 20])[0],
                         created))
        batch_insert(conn, "booking",
                     ["customer_id", "city_id", "package_id", "channel", "expect_date", "status", "created_at"], rows)

        # 6. orders 12000（核心事实表）
        # 状态权重：待付款4% 已付款8% 服务中10% 已完成68% 已取消10%
        status_pool = random.choices([0, 1, 2, 3, 9], [4, 8, 10, 68, 10], k=12000)
        pkg_price = {i + 1: p[3] for i, p in enumerate(PACKAGES)}
        orders_meta = []
        rows = []
        for i in range(12000):
            oid = i + 1
            st = status_pool[i]
            pid = random.choices(range(1, 13), [12, 12, 8, 8, 10, 12, 8, 6, 8, 6, 6, 4])[0]
            created = rand_dt()
            amount = int(pkg_price[pid] * random.lognormvariate(0, 0.22) / 100) * 100
            if random.random() < 0.01:          # 1% 零金额脏数据
                amount = 0
            nanny_id = None if random.random() < 0.02 else random.randint(1, 3000)  # 2% 未派单
            paid_at = created + timedelta(hours=random.randint(1, 72)) if st in (1, 2, 3) else None
            if paid_at and paid_at > NOW:
                paid_at = NOW
            dur = PACKAGES[pid - 1][2] or 1
            start = paid_at.date() + timedelta(days=random.randint(1, 10)) if (st in (2, 3) and nanny_id) else None
            end = start + timedelta(days=dur) if start else None
            rows.append((f"OB{created:%Y%m%d}{oid:07d}", random.randint(1, 20000), nanny_id,
                         random.randint(1, 30), pid, amount, st,
                         start.isoformat() if start else None,
                         end.isoformat() if end else None,
                         created, paid_at))
            orders_meta.append((oid, st, amount, created, paid_at, nanny_id))
        batch_insert(conn, "orders",
                     ["order_no", "customer_id", "nanny_id", "city_id", "package_id", "amount",
                      "status", "service_start", "service_end", "created_at", "paid_at"], rows)

        paid = [o for o in orders_meta if o[1] in (1, 2, 3)]
        done = [o for o in orders_meta if o[1] == 3]

        # 7. contract 10000（1:1）
        picked = random.sample(paid, min(10000, len(paid)))
        rows = [(f"CT{o[3]:%Y%m%d}{o[0]:07d}", o[0], o[2],
                 (o[4] or o[3]).date().isoformat(),
                 random.choices([0, 1, 2], [3, 82, 15])[0]) for o in picked]
        batch_insert(conn, "contract", ["contract_no", "order_id", "amount", "sign_date", "status"], rows)

        # 8. payment 12000（1:N，部分订单定金+尾款）
        rows = []
        for o in paid:
            ts = o[4] or o[3]
            rows.append((f"PY{ts:%Y%m%d}{o[0]:07d}A", o[0], o[2],
                         random.choices(PAY_TYPES, [40, 32, 15, 8, 5])[0],
                         random.choices([0, 1, 2], [2, 95, 3])[0], ts))
        extra = 12000 - len(rows)
        if extra > 0:
            for o in random.sample(paid, min(extra, len(paid))):
                ts = (o[4] or o[3]) + timedelta(days=random.randint(1, 20))
                if ts > NOW:
                    ts = NOW
                rows.append((f"PY{ts:%Y%m%d}{o[0]:07d}B", o[0], int(o[2] * 0.3),
                             random.choices(PAY_TYPES, [40, 32, 15, 8, 5])[0], 1, ts))
        batch_insert(conn, "payment", ["pay_no", "order_id", "amount", "pay_type", "status", "paid_at"], rows[:12000])

        # 9. refund 800
        rows = []
        for o in random.sample(paid, min(800, len(paid))):
            created = (o[4] or o[3]) + timedelta(days=random.randint(1, 25))
            if created > NOW:
                created = NOW
            st = random.choices([0, 1, 2], [10, 80, 10])[0]
            rows.append((o[0], int(o[2] * random.choice([0.3, 0.5, 1.0])),
                         random.choice(REFUND_REASONS), st, created,
                         created + timedelta(days=random.randint(1, 7)) if st == 1 else None))
        batch_insert(conn, "refund", ["order_id", "amount", "reason", "status", "created_at", "finished_at"], rows)

        # 10. ticket 5000
        rows = []
        for _ in range(5000):
            created = rand_dt()
            st = random.choices([0, 1, 2, 3], [10, 15, 60, 15])[0]
            oid = None if random.random() < 0.3 else random.choice(orders_meta)[0]
            rows.append((random.randint(1, 20000), oid,
                         random.choices(TICKET_TYPES, [30, 40, 22, 8])[0],
                         random.choices([1, 2, 3, 4], [20, 45, 25, 10])[0],
                         st, created,
                         created + timedelta(hours=random.randint(1, 96)) if st in (2, 3) else None))
        batch_insert(conn, "ticket",
                     ["customer_id", "order_id", "type", "priority", "status", "created_at", "solved_at"], rows)

        # 11. invoice 3000
        rows = []
        for o in random.sample(paid, min(3000, len(paid))):
            st = random.choices([0, 1, 2], [8, 88, 4])[0]
            ts = (o[4] or o[3]) + timedelta(days=random.randint(1, 30))
            if ts > NOW:
                ts = NOW
            rows.append((f"IV{ts:%Y%m%d}{o[0]:07d}", o[0],
                         random.choices(INVOICE_TYPES, [45, 25, 30])[0], o[2], st,
                         ts if st == 1 else None))
        batch_insert(conn, "invoice", ["invoice_no", "order_id", "type", "amount", "status", "issued_at"], rows)

        # 12. review 8000（已完成订单）
        rows = []
        for o in random.sample(done, min(8000, len(done))):
            score = random.choices([1, 2, 3, 4, 5], [2, 4, 9, 30, 55])[0]
            content = random.choice(REVIEW_BAD if score <= 2 else REVIEW_MID if score == 3 else REVIEW_GOOD)
            ts = (o[4] or o[3]) + timedelta(days=random.randint(5, 60))
            if ts > NOW:
                ts = NOW
            rows.append((o[0], o[5], score, content, ts))
        batch_insert(conn, "review", ["order_id", "nanny_id", "score", "content", "created_at"], rows)

    print("\n=== 数据校验 ===")
    with engine.connect() as conn:
        for t in ["city", "customer", "nanny", "service_package", "booking", "orders",
                  "contract", "payment", "refund", "ticket", "invoice", "review"]:
            n = conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
            print(f"  {t:<16} {n:>6}")
        span = conn.execute(text("SELECT MIN(created_at), MAX(created_at) FROM orders")).first()
        print(f"  订单时间跨度: {span[0]} ~ {span[1]}")
        nulls = conn.execute(text("SELECT COUNT(*) FROM orders WHERE nanny_id IS NULL")).scalar()
        zeros = conn.execute(text("SELECT COUNT(*) FROM orders WHERE amount = 0")).scalar()
        print(f"  未派单订单: {nulls} | 零金额订单: {zeros}")
        last = conn.execute(text(
            "SELECT COUNT(*) FROM orders WHERE status<>9 "
            "AND created_at >= DATE_FORMAT(CURDATE() - INTERVAL 1 MONTH, '%Y-%m-01') "
            "AND created_at < DATE_FORMAT(CURDATE(), '%Y-%m-01')")).scalar()
        print(f"  上月有效订单数: {last}  <- 演示主问题必须有数据")


if __name__ == "__main__":
    main()