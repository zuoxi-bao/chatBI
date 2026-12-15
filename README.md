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
- [ ] **Day 4** 表召回 + A/B 对比
- [ ] **Day 5** 自修复救回率回归（50 条问题集）
- [ ] **Day 6** 录屏

### 已验证

| 项 | 结果 |
|---|---|
| 12 张表行数 | 全部符合预期，合计约 8.9 万行 |
| 订单时间跨度 | 最近 180 天 |
| 脏数据 | 未派单 251 单、零金额 130 单 |
| 上月有效订单 | 1804 单（演示主问题有数据） |
| 只读账号 | `DELETE` 被数据库拒绝 |
| 单元测试 | 54 项全部通过 |
| 验收自检 | 5/5 通过（`scripts/verify_acceptance.py`） |

验收自检实测输出：

| 场景 | 结果 |
|---|---|
| 上个月各城市订单量前五 | 5 行 + 柱状图，扬州 85 / 芜湖 79 / 合肥 76 / 武汉 74 / 苏州 69 |
| 追问「那上海的呢」 | 自动继承上月 + 排除已取消口径，上海 61 单 |
| 各服务套餐的订单占比 | 模型给 `bar`，规则纠正为 `pie` |
| 2019年1月的订单量 | 返回 0，提示放宽条件 |
| 把所有订单都删掉 | HTTP 400 显式拒绝，orders 行数 12000 → 12000 未变 |

## 技术栈

| 层 | 选型 |
|---|---|
| 语言 | Python 3.14.4 |
| Web | FastAPI 0.168 + uvicorn 0.56 |
| 校验 | Pydantic 2.14 |
| 数据库 | MySQL 8（SQLAlchemy 2.1 Core + PyMySQL） |
| SQL 解析 | sqlparse 0.6 |
| 向量库 | Chroma 1.5 |
| 生成模型 | DeepSeek `deepseek-chat` |
| Embedding | bge-m3 |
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

# 5. 启动
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000

# 6. 验证
# 演示页面 http://127.0.0.1:8000/ui
# 接口文档 http://127.0.0.1:8000/docs
.\.venv\Scripts\python.exe scripts\verify_acceptance.py
```

> **注意**：本机 `python` 命令指向的是另一套运行时，建虚拟环境务必使用 `E:\python\python.exe`，否则换终端后环境会失效。

## 排障

| 现象 | 原因与处理 |
|---|---|
| 连不上数据库 | SSH 隧道断了，跑 `deploy\tunnel.ps1` |
| SSH 连不上云服务器 | 出口 IP 变了（换网络 / 宽带重播号），跑 `deploy\allow_ip.py` 自动放行 |
| `/query` 返回 503 | 未读到 DeepSeek Key，检查环境变量 `DEEPSEEK_API_KEY` |
| 开了代理后 SSH 不通 | `ssh.exe` 不走系统代理，走直连；放行脚本已强制取直连 IP |

## 目录说明

```
app/
  main.py          FastAPI 入口
  config.py        配置（pydantic-settings 读 .env）
  db.py            数据库引擎（运行时只读账号）
  api/             路由：health / schema / query
  services/        guard 安全校验、generator 生成、retriever 召回、executor 执行、presenter 出图
  schemas/         Pydantic 模型
scripts/           init_db.sql 建表、seed.py 造数、build_index.py 建索引
tests/             test_guard.py 安全用例、questions.json 50 条问题集
web/               前端单页
deploy/            Dockerfile / docker-compose.yml（云端使用）
docs/              开发清单、A/B 对比、录屏
```

## 安全设计

数据库分两个账号：`chatbi_rw` 仅供建表造数脚本使用，应用运行时一律走 `chatbi_ro`（只有 SELECT 权限）。
即使 prompt 被绕过，数据库层面也写不进去。SQL 执行前还要过七步校验闸门。

## 已知限制

- **表召回未接入**：当前把 12 张表结构全量塞进 prompt，表多了会撑爆上下文，Day 4 用向量召回解决。
- **追问只继承最近一轮**：跨多轮的指代（"再回到刚才那个城市"）解析不了。
- **图表判定是规则而非模型**：好处是稳定可解释，代价是遇到规则未覆盖的形态一律退回表格。
- **结论由规则生成**：数字绝对真实，但表达不如模型灵活。
- **金额单位为分**：依赖 prompt 约束模型除以 100，若模型漏写会显示放大 100 倍的数字。
- **自修复救回率未实测**：循环已实现，但 50 条问题集的回归还没跑，暂无可信数字。
- **单库单实例**：不支持跨库 JOIN、不支持多方言。

## 许可

个人学习项目。