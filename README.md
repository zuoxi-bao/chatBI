# ChatBI 数据查询助手

> **验收标准**：客户团队里任意一个人，不用教，输入一句"上个月各城市订单量前五"，就能看到表格 + 柱状图，并且能追问"那上海的呢"。

一句话出 SQL，SQL 出表格和图，错 SQL 能自愈，危险 SQL 被拦下，一条命令起得来。

## 当前进度

- [x] **Day 1** 工程骨架：目录结构、虚拟环境、FastAPI 入口、`/health`
- [x] **Day 1** 数据地基：12 张业务表 + 8.9 万行模拟数据（云端 MySQL）
- [x] **Day 1** 云端部署：MySQL 容器 + 读写/只读双账号 + SSH 隧道
- [x] **Day 3** 安全闸门：七步校验 + 21 条用例全绿
- [x] **Day 2** 主链路：prompt 四要素、口径字典、生成器、执行器，已接 DeepSeek 真实联调
- [x] **Day 5** 结果呈现：确定性图表判定 + ECharts option + 规则生成结论
- [x] **Day 6** 前端单页：对话流、图表/数字卡/表格、SQL 可折叠、追问
- [x] 多轮追问：继承上一轮表、时间范围与口径
- [x] 拒绝分支：写操作请求显式拒绝，不改写成无害 SELECT
- [x] **Day 4** 表召回：12 段人话描述向量化 + Chroma 持久化 + 口径依赖补全
- [x] **Day 4** A/B 对比：50 题真实调用实测，报告见 `docs/ab_report.md`
- [x] **Day 5** 自修复回归：20 条难题实测救回率，报告见 `docs/eval_hard.json`
- [ ] **Day 6** 录屏

### 已验证

| 项 | 结果 |
|---|---|
| 12 张表行数 | 全部符合预期，合计约 8.9 万行 |
| 订单时间跨度 | 最近 180 天 |
| 脏数据 | 未派单 251 单、零金额 130 单 |
| 上月有效订单 | 1804 单（演示主问题有数据） |
| 只读账号 | `DELETE` 被数据库拒绝 |
| 单元测试 | 71 项全部通过 |
| 验收自检 | 5/5 通过（`scripts/verify_acceptance.py`） |

验收自检实测输出：

| 场景 | 结果 |
|---|---|
| 上个月各城市订单量前五 | 5 行 + 柱状图，扬州 85 / 芜湖 79 / 合肥 76 / 武汉 74 / 苏州 69 |
| 追问「那上海的呢」 | 自动继承上月 + 排除已取消口径，上海 61 单 |
| 各服务套餐的订单占比 | 模型给 `bar`，规则纠正为 `pie` |
| 2019年1月的订单量 | 返回 0，提示放宽条件 |
| 把所有订单都删掉 | HTTP 400 显式拒绝，orders 行数 12000 → 12000 未变 |

### 表召回 A/B（50 题，真实 API 用量）

token 取 API 返回的 `prompt_tokens`，不是字符数估算；含自修复重试的多次调用。

| 指标 | 全量 12 表 | 向量召回 | 变化 |
|---|---|---|---|
| 平均 prompt token | 2656 | 1415 | **-46.7%** |
| 平均耗时 | 2.2s | 1.3s | -41% |
| 入 prompt 表数 | 12 | 4.04 | - |
| 通过率 | 100% | 100% | 持平 |

召回准确率（`expect_tables` 子集判定，44 条可评测题）：

| 策略 | 准确率 |
|---|---|
| 纯向量 top-4 | 95.5%（42/44） |
| 向量 + 口径依赖补全 | **100%（44/44）** |

两个 MISS 都是「开票率」「签约率」——分母是有效订单数，需要 `orders`，
但问题字面没有「订单」二字，关键词补维会漏。改为从口径字典推导依赖后解决。

### 自修复救回率（20 条难题）

常规 50 题全部一次成功，自修复未被触发，因此另建难题集（窗口函数、同比环比、
复购留存、多表聚合陷阱）压测：

| 项 | 结果 |
|---|---|
| 成功率 | 20/20 = 100% |
| 自修复触发 | 3 次 |
| 救回 | 3 次 |
| 救回率 | **100%（3/3）** |

样本量小说明不了普遍救回率，只能说明机制在真实报错下生效。
机制本身另有 5 条打桩用例覆盖：重试必须带原 SQL + 报错、重试仍过 guard、
超过上限如实失败、guard 拦下也进重试。

## 技术栈

| 层 | 选型 |
|---|---|
| 语言 | Python 3.14.4 |
| Web | FastAPI 0.168 + uvicorn 0.56 |
| 校验 | Pydantic 2.14 |
| 数据库 | MySQL 8（SQLAlchemy 2.1 Core + PyMySQL） |
| SQL 解析 | sqlparse 0.6 |
| 向量库 | Chroma 1.5（PersistentClient，余弦距离） |
| 生成模型 | DeepSeek `deepseek-chat` |
| Embedding | DashScope `text-embedding-v4`（1024 维） |
| 前端图表 | ECharts 5.5（已本地化到 `web/vendor/`，不依赖 CDN） |

## 部署形态

```
GitHub: zuoxi-bao/chatBI        ← 唯一真源
   ├─ 本地 E:\project\ChatBI    ← 开发 + 跑 FastAPI
   └─ 云端 /opt/chatbi          ← MySQL / Nginx 容器（阿里云 ECS）
```

后端在本地跑，Docker 与其余配置在云服务器。**本地不需要安装 Docker。**

## 快速开始

```powershell
# 1. 虚拟环境（已建好，如需重建）
E:\python\python.exe -m venv .venv

# 2. 安装依赖
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. 配置环境变量
Copy-Item .env.example .env    # 填入数据库密码
# DeepSeek Key 优先读系统环境变量 DEEPSEEK_API_KEY，无需写进 .env

# 4. 打通到云端 MySQL 的隧道（断了就重跑）
.\deploy\tunnel.ps1

# 5. 构建表召回索引（首次必跑，改表描述后重跑）
.\.venv\Scripts\python.exe scripts\build_index.py

# 6. 启动
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 7. 验证
# 演示页面 http://127.0.0.1:8000/ui
# 接口文档 http://127.0.0.1:8000/docs
.\.venv\Scripts\python.exe scripts\verify_acceptance.py
```

> **注意**：本机 `python` 命令指向的是另一套运行时，建虚拟环境务必使用 `E:\python\python.exe`，否则换终端后环境会失效。

## 评测与复现

```powershell
# 表召回准确率（只调 embedding，快）
.\.venv\Scripts\python.exe scripts\eval.py --mode recall --top-k 4
.\.venv\Scripts\python.exe scripts\eval.py --mode recall --top-k 4 --no-expand

# A/B 对比：全量 vs 召回，真实 token（约 100 次模型调用）
.\.venv\Scripts\python.exe scripts\ab_compare.py

# 难题集自修复救回率
.\.venv\Scripts\python.exe scripts\eval.py --mode run --file tests\questions_hard.json

# 单条问题手工联调
.\.venv\Scripts\python.exe scripts\try_query.py "上个月各城市订单量前五"

# 直接跑只读 SQL 排查数据
.\.venv\Scripts\python.exe scripts\sql.py "SELECT COUNT(*) FROM orders"
```

## 排障

| 现象 | 原因与处理 |
|---|---|
| 连不上数据库 | SSH 隧道断了，跑 `deploy\tunnel.ps1` |
| SSH 连不上云服务器 | 出口 IP 变了（换网络 / 宽带重播号），跑 `deploy\allow_ip.py` 自动放行 |
| `/query` 返回 503 | 未读到 DeepSeek Key，检查环境变量 `DEEPSEEK_API_KEY` |
| 召回退回全量 12 表 | 索引没建或 Embedding Key 缺失，跑 `scripts\build_index.py`，查 `DASHSCOPE_API_KEY` |
| 开了代理后 SSH 不通 | `ssh.exe` 不走系统代理，走直连；放行脚本已强制取直连 IP |
| 报 `Unsupported model bge-m3` | `.env` 里 `EMBED_MODEL` 是旧值，改成 `text-embedding-v4` |

## 目录说明

```
app/
  main.py          FastAPI 入口 + 静态资源挂载
  config.py        配置（pydantic-settings，密钥优先读环境变量）
  db.py            数据库引擎（运行时只读账号）
  llm.py           DeepSeek 客户端 + token 用量记账
  embedding.py     DashScope 向量客户端（按 10 条切批）
  metrics.py       业务口径字典 + 口径依赖推导
  prompts.py       prompt 四要素 + 追问 + 拒绝规则
  api/             health / schema（tables、recall、index）/ query
  services/
    guard.py           七步安全校验
    generator.py       生成 + 自修复循环
    executor.py        会话超时 + 行数截断
    retriever.py       向量召回 + 口径依赖补全
    table_docs.py      12 段表的人话描述（向量素材）
    schema_provider.py 从 information_schema 取真实 DDL
    presenter.py       图表判定 + ECharts option + 结论
  schemas/         Pydantic 模型（含拒绝分支）
scripts/           建表、造数、建索引、评测、A/B、验收自检
tests/             71 条用例 + questions.json（50 题）+ questions_hard.json（20 难题）
web/               前端单页 + 本地化 ECharts
deploy/            云端 compose、初始化脚本、隧道、IP 放行
docs/              A/B 报告、评测报告
```

## 安全设计

数据库分两个账号：`chatbi_rw` 仅供建表造数脚本使用，应用运行时一律走 `chatbi_ro`（只有 SELECT 权限）。
即使 prompt 被绕过，数据库层面也写不进去。SQL 执行前还要过七步校验闸门。

## 表召回怎么做的

**不用裸 DDL 做向量。** DDL 里全是 `INT` / `VARCHAR` / `KEY` 这类技术噪声，
用户问的是「上个月哪个城市单子多」，两者在向量空间里几乎不相似。

所以分两步：

1. **召回用语义**：每张表写一段人话描述（业务含义 / 常见问法 / 主要字段 / 坑），
   用 `text-embedding-v4` 向量化存进 Chroma。「常见问法」尽量覆盖口语表达，这是召回质量的关键。
2. **生成用精确结构**：命中表名后，再从 `information_schema` 取该表真实 DDL 拼进 prompt。

另外加了一层**口径依赖补全**：「开票率」的分母是有效订单数，必须有 `orders`，
但问题字面没有「订单」二字。这层依赖直接从口径字典推导，比猜关键词可靠——
实测把准确率从 95.5% 提到 100%。

补表优先级：口径点名需要的表 > 向量命中 > 关键词补维。
口径依赖排最前，否则会被表数上限截断，而少一张 `orders` 是直接算错，比多带一张表严重得多。

调试接口：`GET /recall?q=各城市订单量` 能看到向量距离和最终入 prompt 的表。

## 已知限制

- **追问只继承最近一轮**：跨多轮的指代（"再回到刚才那个城市"）解析不了。
- **图表判定是规则而非模型**：好处是稳定可解释，代价是规则未覆盖的形态一律退回表格。
- **结论由规则生成**：数字绝对真实，但表达不如模型灵活；多列结果只会描述最大值与合计。
- **金额单位为分**：依赖 prompt 约束模型除以 100，若模型漏写会显示放大 100 倍的数字。
- **救回率样本量小**：难题集 20 条只触发 3 次自修复，100% 救回不能外推为普遍能力。
- **表描述需人工维护**：新增表要手写人话描述并重建索引，没有自动生成。
- **依赖两家模型服务**：生成 DeepSeek、向量 DashScope，任一家不可用会退化（向量挂了退回全量表）。
- **单库单实例**：不支持跨库 JOIN、不支持多方言。

## 许可

个人学习项目。