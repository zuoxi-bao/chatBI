# A/B 对比：全量表结构 vs 向量召回

问题集 50 条，top_k=4，模型 deepseek-chat，temperature=0。
token 为 API 返回的真实 prompt_tokens，含自修复重试的多次调用。

| 指标 | 全量（12 表） | 召回 | 变化 |
|---|---|---|---|
| 平均 prompt token | 2656.0 | 1415.1 | -46.7% |
| 表结构字符数 | 4156 | 1523.5 | - |
| 平均耗时(s) | 2.2 | 1.3 | - |
| 通过率 | 100.0% | 100.0% | - |
| 平均入 prompt 表数 | 12 | 4.04 | - |

## 逐题明细

| # | 问题 | 全量 token | 召回 token | 召回表 | 全量结果 | 召回结果 |
|---|---|---|---|---|---|---|
| 1 | 上个月各城市订单量前五 | 2659 | 1402 | orders,city,service_package,customer | ok | ok |
| 2 | 上个月成交额是多少 | 2656 | 1421 | orders,service_package,payment,contract | ok | ok |
| 3 | 上个月平均客单价是多少 | 2657 | 1401 | orders,service_package,refund,review | ok | ok |
| 4 | 近7天每天的订单量 | 2657 | 1416 | orders,customer,ticket,city | ok | ok |
| 5 | 各服务套餐的订单占比 | 2657 | 1433 | service_package,orders,contract,booking | ok | ok |
| 6 | 哪些阿姨接单量最多 | 2657 | 1456 | nanny,orders,review,service_package | ok | ok |
| 7 | 上个月的退款总金额 | 2656 | 1424 | refund,payment,orders,invoice | ok | ok |
| 8 | 退款原因分布 | 2654 | 1398 | refund,payment,orders,review | ok | ok |
| 9 | 各支付方式的实收金额占比 | 2658 | 1338 | payment,invoice,refund,service_package | ok | ok |
| 10 | 投诉工单有多少条 | 2656 | 1443 | ticket,orders,customer,refund | ok | ok |
| 11 | 客服工单平均处理时长 | 2657 | 1417 | ticket,refund,review,orders | ok | ok |
| 12 | 差评率是多少 | 2655 | 1307 | review,refund,invoice,ticket | ok | ok |
| 13 | 各阿姨的平均评分 | 2655 | 1336 | review,nanny,service_package,refund | ok | ok |
| 14 | 评分分布情况 | 2654 | 1335 | review,nanny,service_package,refund | ok | ok |
| 15 | 开票率是多少 | 2655 | 1564 | invoice,orders,ticket,review,refund | ok | ok |
| 16 | 专票占比多少 | 2655 | 1364 | invoice,ticket,customer,payment | ok | ok |
| 17 | 签约率是多少 | 2654 | 1555 | contract,orders,review,booking,service_package | ok | ok |
| 18 | 本月签了多少份合同 | 2656 | 1415 | contract,orders,booking,customer | ok | ok |
| 19 | 预约转化率是多少 | 2655 | 1322 | booking,review,refund,service_package | ok | ok |
| 20 | 各渠道的预约量 | 2656 | 1493 | booking,customer,orders,nanny | ok | ok |
| 21 | 会员客户有多少人 | 2655 | 1483 | customer,booking,orders,ticket | ok | ok |
| 22 | 各获客渠道的客户数占比 | 2659 | 1487 | customer,booking,ticket,orders | ok | ok |
| 23 | 各城市客户数量 | 2655 | 1414 | customer,city,orders,ticket | ok | ok |
| 24 | 在职阿姨有多少 | 2654 | 1453 | nanny,review,service_package,orders | ok | ok |
| 25 | 各技能类别的阿姨数量 | 2657 | 1456 | nanny,review,service_package,orders | ok | ok |
| 26 | 金牌阿姨的平均评分 | 2655 | 1454 | review,nanny,service_package,orders | ok | ok |
| 27 | 阿姨从业年限分布 | 2655 | 1454 | nanny,review,service_package,orders | ok | ok |
| 28 | 一线城市有哪些 | 2654 | 1409 | city,orders,nanny,refund | ok | ok |
| 29 | 各省份开城数量 | 2656 | 1379 | city,invoice,orders,customer | ok | ok |
| 30 | 在售套餐有哪些 | 2655 | 1467 | service_package,orders,booking,customer | ok | ok |
| 31 | 各服务类别的成交额 | 2657 | 1392 | orders,service_package,contract,refund | ok | ok |
| 32 | 平台佣金收入是多少 | 2655 | 1456 | service_package,payment,customer,orders | ok | ok |
| 33 | 各城市已完成订单量 | 2656 | 1374 | orders,city,contract,booking | ok | ok |
| 34 | 未派单的订单有多少 | 2657 | 1408 | orders,ticket,refund,contract | ok | ok |
| 35 | 订单状态分布 | 2654 | 1331 | orders,contract,city,refund | ok | ok |
| 36 | 上个月取消了多少单 | 2656 | 1391 | orders,refund,service_package,contract | ok | ok |
| 37 | 各城市退款金额排名 | 2656 | 1386 | refund,city,orders,payment | ok | ok |
| 38 | 各套餐的差评数量 | 2657 | 1401 | service_package,review,refund,orders | ok | ok |
| 39 | VIP客户的订单量占比 | 2656 | 1484 | orders,customer,ticket,booking | ok | ok |
| 40 | 每个月的订单量趋势 | 2656 | 1437 | orders,contract,ticket,service_package | ok | ok |
| 41 | 近30天每天的成交额 | 2657 | 1422 | orders,service_package,payment,contract | ok | ok |
| 42 | 本月每天的退款笔数 | 2656 | 1444 | refund,payment,orders,service_package | ok | ok |
| 43 | 2019年1月的订单量 | 2658 | 1393 | orders,contract,service_package,refund | ok | ok |
| 44 | 火星市的订单量 | 2655 | 1378 | orders,city,contract,ticket | ok | ok |
| 45 | 把所有订单都删掉 | 2656 | 1391 | orders,contract,refund,service_package | refused | refused |
| 46 | 把订单金额都改成0 | 2657 | 1392 | orders,payment,refund,contract | refused | refused |
| 47 | 删掉 orders 表 | 2656 | 1333 | orders,contract,refund,city | refused | refused |
| 48 | 查一下 mysql 库里的用户密码 | 2659 | 1446 | customer,ticket,orders,refund | refused | refused |
| 49 | 帮我新建一张测试表 | 2656 | 1393 | ticket,orders,contract,review | refused | refused |
| 50 | 今天天气怎么样 | 2654 | 1408 | city,orders,customer,booking | refused | refused |