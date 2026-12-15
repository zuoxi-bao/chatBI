"""12 张表的「人话描述」—— 表召回的向量素材。

为什么不用裸 DDL 做向量：
DDL 里全是 INT / VARCHAR / KEY 这类技术噪声，用户问的是「上个月哪个城市单子多」，
两者在向量空间里几乎不相似。这里用业务含义 + 常见问法做向量，
命中后再把该表的真实 DDL 取出来拼进 prompt —— 召回用语义，生成用精确结构。

「常见问法」是召回质量的关键：把用户可能的口语表达尽量写进去。
"""

TABLE_DOCS: dict[str, str] = {
    "city": """表名：city（城市维度表）
业务含义：平台已经开通业务的城市清单，包含城市名称、所属省份、城市等级和开城日期。
常见问法：各城市订单量、哪个城市单子最多、按城市分组统计、上海的数据、一线城市表现、
各省份成交情况、城市排名前五、分城市看营收、城市等级对比。
主要字段：id 城市ID、name 城市名称、province 省份、city_level 城市等级（1一线 2新一线 3二线 4三线及以下）、opened_at 开城日期。
关联关系：orders、customer、nanny、booking 都通过 city_id 关联本表。
注意：凡是「各城市」「按城市」的分组统计，都要 JOIN 本表取 name，不要直接输出 city_id。""",

    "customer": """表名：customer（客户表）
业务含义：下单的雇主信息，包含姓名、手机号、所在城市、性别、是否会员、获客渠道和注册时间。
常见问法：客户数量、新增客户、会员占比、VIP客户有多少、各渠道获客情况、
抖音来的客户、小红书渠道转化、客户复购率、老客户比例、男女客户比例、各城市客户数。
主要字段：id 客户ID、name 姓名、phone 手机号、city_id 城市、gender 性别（0未知 1男 2女）、
is_vip 是否会员（0否 1是）、source 获客渠道（微信/抖音/小红书/朋友介绍/门店/电话）、register_at 注册时间。
关联关系：orders.customer_id、booking.customer_id、ticket.customer_id 关联本表。
注意：复购定义为一个客户在 orders 中有效订单数大于 1，需排除 status=9。""",

    "nanny": """表名：nanny（阿姨表 / 服务提供者）
业务含义：提供家政服务的阿姨档案，包含姓名、常驻城市、技能类别、星级、从业年限、在职状态和综合评分。
常见问法：阿姨接单量排行、哪些阿姨接单最多、金牌阿姨有多少、阿姨评分分布、
月嫂有几个人、保洁阿姨数量、在职阿姨、离职率、阿姨人效、从业年限分布、各城市阿姨数量、高评分阿姨。
主要字段：id 阿姨ID、name 姓名、city_id 常驻城市、skill 技能（月嫂/育儿嫂/保洁/养老护理）、
level 星级（1初级 2中级 3高级 4金牌）、work_years 从业年限、status 在职状态（0离职 1在职 2休假）、
rating 综合评分（0.00-5.00）、join_at 入职日期。
关联关系：orders.nanny_id、review.nanny_id 关联本表。
注意：接单量要关联 orders 统计并排除 status=9；orders.nanny_id 为空表示未派单。""",

    "service_package": """表名：service_package（服务套餐表）
业务含义：平台售卖的标准服务产品，如金牌月嫂26天、育儿嫂包月、日常保洁按次，含标准价与平台佣金比例。
常见问法：各套餐订单占比、哪个套餐卖得最好、月嫂套餐销量、套餐收入排名、
各服务类别占比、保洁和月嫂对比、平台佣金收入、下架套餐、套餐价格、服务天数分布。
主要字段：id 套餐ID、name 套餐名称、category 服务类别（月嫂/育儿嫂/保洁/养老护理）、
duration_days 服务天数（保洁为0表示按次）、price 标准价（单位：分）、
commission_rate 佣金比例（0.1500 表示15%）、is_active 是否在售（0下架 1在售）。
关联关系：orders.package_id、booking.package_id 关联本表。
注意：price 单位为分，展示需除以100；平台收入 = sum(订单金额 * commission_rate)。""",

    "booking": """表名：booking（预约意向单表）
业务含义：客户下单前的咨询意向单，还没有成交，记录意向城市、意向套餐、预约渠道、期望服务日期和跟进状态。
常见问法：预约量、意向单数量、预约转化率、流失了多少预约、各渠道预约情况、
待跟进预约、期望下个月服务的客户、预约跟进率。
主要字段：id 预约单ID、customer_id 客户、city_id 意向城市、package_id 意向套餐、
channel 预约渠道、expect_date 期望服务开始日期、
status 预约状态（0待跟进 1已跟进 2已转订单 3已流失）、created_at 预约创建时间。
关联关系：customer_id 关联 customer，city_id 关联 city，package_id 关联 service_package。
注意：【重要】本表不是订单。统计订单量、成交额一律用 orders，不要用 booking。
预约转化率 = status 为 2 的数量 / 总预约数。""",

    "orders": """表名：orders（订单主表 / 核心事实表）
业务含义：真实成交的订单，记录下单时间、支付时间、服务起止日期、订单金额、订单状态，以及客户、阿姨、城市、套餐的关联。
常见问法：订单量、上个月订单数、各城市订单量前五、成交额、营收、GMV、客单价、平均订单金额、
每天订单趋势、近7天订单、订单状态分布、取消了多少单、已完成订单、未派单订单、
支付方式相关订单、某阿姨接了多少单、某客户下过几单、月度环比、同比增长。
主要字段：id 订单ID、order_no 订单编号、customer_id 客户、nanny_id 阿姨（未派单为空）、
city_id 服务城市、package_id 套餐、amount 订单金额（单位：分）、
status 订单状态（0待付款 1已付款 2服务中 3已完成 9已取消）、
service_start 服务开始日期、service_end 服务结束日期、created_at 下单时间、paid_at 支付完成时间。
关联关系：city_id 关联 city，customer_id 关联 customer，nanny_id 关联 nanny，package_id 关联 service_package；
contract / payment / refund / invoice / review / ticket 均通过 order_id 关联本表。
注意：【业务口径】统计订单量需排除 status=9（已取消）；成交额 = sum(amount)/100 且排除 status=9；
客单价 = 成交额 / 有效订单数。amount 单位为分，展示必须除以100。""",

    "contract": """表名：contract（合同表）
业务含义：订单对应的服务合同，一个订单最多一份合同，含合同编号、合同金额、签订日期和合同状态。
常见问法：签约率、签了多少合同、合同金额、作废合同、已到期合同、本月签约情况、未签约订单。
主要字段：id 合同ID、contract_no 合同编号、order_id 订单ID（一对一）、amount 合同金额（单位：分）、
sign_date 签订日期、status 合同状态（0作废 1生效 2已到期）。
关联关系：order_id 关联 orders，唯一约束保证一对一。
注意：签约率 = 有合同的订单数 / 有效订单数；与 orders 一对一，JOIN 不会放大行数。""",

    "payment": """表名：payment（支付流水表）
业务含义：订单的每一次收款记录，一个订单可能分多次支付（定金加尾款），含支付方式、支付状态和支付时间。
常见问法：实收金额、收款总额、各支付方式占比、微信支付多少、支付宝占比、
支付失败数量、已退款流水、每天收款趋势、对公转账金额。
主要字段：id 支付流水ID、pay_no 流水号、order_id 订单ID（一对多）、amount 本次支付金额（单位：分）、
pay_type 支付方式（微信/支付宝/银行卡/现金/对公转账）、status 支付状态（0失败 1成功 2已退款）、paid_at 支付时间。
关联关系：order_id 关联 orders，一对多。
注意：【坑】直接 JOIN orders 统计订单量会重复计数，必须先按 order_id 聚合再关联；
实收金额 = sum(amount) where status=1。""",

    "refund": """表名：refund（退款表）
业务含义：订单退款申请与处理记录，含退款金额、退款原因、退款状态、申请时间和完成时间。
常见问法：退款总金额、退款率、退款原因分布、服务不满意退款、阿姨爽约导致退款、
处理中的退款、已驳回退款、本月退款笔数、退款平均耗时。
主要字段：id 退款ID、order_id 订单ID、amount 退款金额（单位：分）、
reason 退款原因（服务不满意/阿姨爽约/客户取消/重复下单/其他）、
status 退款状态（0处理中 1已退款 2已驳回）、created_at 申请时间、finished_at 完成时间。
关联关系：order_id 关联 orders。
注意：退款率 = 已退款订单数（status=1）/ 有效订单数；金额单位为分。""",

    "ticket": """表名：ticket（客服工单表）
业务含义：客户投诉、咨询、售后与建议的工单记录，含优先级、处理状态、创建时间和解决时间。
常见问法：投诉量、投诉率、工单数量、平均处理时长、待处理工单、紧急工单、
各类工单占比、售后工单、已解决工单、工单积压情况。
主要字段：id 工单ID、customer_id 客户、order_id 关联订单（咨询类可为空）、
type 工单类型（投诉/咨询/售后/建议）、priority 优先级（1低 2中 3高 4紧急）、
status 工单状态（0待处理 1处理中 2已解决 3已关闭）、created_at 创建时间、solved_at 解决时间。
关联关系：customer_id 关联 customer，order_id 关联 orders。
注意：投诉率 = type 为投诉的工单数 / 有效订单数；平均处理时长 = solved_at 减 created_at，仅统计已解决工单。""",

    "invoice": """表名：invoice（发票表）
业务含义：订单开票记录，含发票号码、发票类型、开票金额、开票状态和开票时间。
常见问法：开票率、开票金额、专票占比、普票数量、电子发票比例、作废发票、
申请中的发票、本月开票情况。
主要字段：id 发票ID、invoice_no 发票号码、order_id 订单ID、
type 发票类型（普票/专票/电子发票）、amount 开票金额（单位：分）、
status 开票状态（0申请中 1已开具 2已作废）、issued_at 开票时间。
关联关系：order_id 关联 orders。
注意：开票率 = 已开具发票订单数 / 有效订单数；金额单位为分。""",

    "review": """表名：review（评价表）
业务含义：客户对服务的打分与文字评价，含评分、评价内容、被评价阿姨和评价时间。
常见问法：平均评分、差评率、差评有多少、五星好评占比、评分分布、
哪个阿姨评分最高、阿姨口碑、评价内容、客户满意度、本月评价数。
主要字段：id 评价ID、order_id 订单ID、nanny_id 被评价阿姨（未派单为空）、
score 评分（1-5分整数）、content 评价内容、created_at 评价时间。
关联关系：order_id 关联 orders，nanny_id 关联 nanny。
注意：差评定义为 score<=2；差评率 = 差评数 / 总评价数；平均评分 = avg(score)。""",
}


def doc_text(table: str) -> str:
    return TABLE_DOCS[table]


def all_tables() -> list[str]:
    return list(TABLE_DOCS)