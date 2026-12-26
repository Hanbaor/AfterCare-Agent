# AfterCare Agent

[![CI](https://github.com/Hanbaor/AfterCare-Agent/actions/workflows/ci.yml/badge.svg)](https://github.com/Hanbaor/AfterCare-Agent/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![React 19](https://img.shields.io/badge/React-19%20%2B%20TypeScript-61DAFB?logo=react&logoColor=black)
![MCP v2](https://img.shields.io/badge/MCP-Python%20SDK%20v2.3-111111)
![LangGraph](https://img.shields.io/badge/LangGraph-PostgreSQL%20Checkpoint-1C3C3C)
![Docker Compose](https://img.shields.io/badge/Docker%20Compose-Ubuntu%20%2F%20WSL2-2496ED?logo=docker&logoColor=white)

一个面向**真实业务写操作安全性与可恢复性**设计的电商售后 Agent 系统。

顾客用中文说明问题，Agent 通过官方 **MCP** 工具核对本人订单、商品资格与混合检索政策（词法 + 本地 BGE ONNX 向量 RRF），生成整项退货方案；顾客在独立确认页核对版本、金额和有效期并本人批准后，执行服务以固定操作编号与 MySQL 事务落库，并在 HTTP 回执丢失或进程崩溃后按原操作精确对账恢复。

<p align="center">
  <img src="docs/assets/walkthrough.gif" alt="AfterCare Agent 端到端流程演示" width="840" />
</p>

## 核心工程设计

- **可信确认与权限隔离**：模型只能生成方案（`prepare`），MCP 层**不暴露批准工具**；本人确认绑定所有者、方案版本、内容 SHA-256 与有效期，提交时后端二次核验资格、数量与金额（[`aftercare/actions.py`](aftercare/actions.py) · [`ReturnConfirmation.tsx`](apps/web/src/features/aftersales/ReturnConfirmation.tsx)）。
- **分布式幂等与崩溃恢复**：LangGraph PostgreSQL checkpoint（图状态）、PostgreSQL 行动账本（授权与租约）与 Java/MySQL 事务操作表（商城写入事实）三层分离；经真实 HTTP 断连与进程终止注入测试，回执丢失重启后仍找回原申请且零重复写入（[`integrations/mall/bridge.patch`](integrations/mall/bridge.patch) · [`tests/test_recovery.py`](tests/test_recovery.py) · [`tests/test_crash_windows.py`](tests/test_crash_windows.py)）。
- **模块化 Agent 编排与答复护栏**：编排层拆分为五个职责边界清晰的模块——[`agent.py`](aftercare/agent.py)（图装配与状态）、[`agent_llm.py`](aftercare/agent_llm.py)（模型调用、预算账本与 429 冷却）、[`agent_grounding.py`](aftercare/agent_grounding.py)（权威工具事实投影）、[`agent_context.py`](aftercare/agent_context.py)（确定性入口护栏与确认续办）、[`agent_loop.py`](aftercare/agent_loop.py)（决策循环、写权限校验与答复核对）。
- **MCP 跨 Host 与双后端复用**：同一套 27 工具 MCP 服务（[`aftercare/mcp_service.py`](aftercare/mcp_service.py)）同时接入自建 LangGraph Agent 与官方 **DeepSeek Harness（DSH）**，底层通过统一连接器适配 Java `mall` 与独立参考商店（[`scripts/verify_dsh.py`](scripts/verify_dsh.py)）。
- **可观测性、政策 RAG 透视与交互式故障演练**：无需模型 Key 即可在线体验 **混合政策检索实验室**（`/policy` · Jieba 词法 + 本地 512 维 BGE ONNX 余弦 + RRF 得分条，[`aftercare/policy.py`](aftercare/policy.py)）、**运行监控与行动账本**（`/console` · PostgreSQL 行动分布、MCP 均值/P95 延迟、`model_context` 压缩率与会话 Trace，[`aftercare/observability.py`](aftercare/observability.py)）以及 **交互式故障恢复实验室**（在隔离 `QA` 订单上现场复现回执丢失找回、指纹篡改拦截与并发幂等锁，[`aftercare/recovery_lab.py`](aftercare/recovery_lab.py)）。

```mermaid
flowchart LR
    Customer["顾客浏览器"] --> Web["React 19 工作区 · 政策实验室 · 可信确认页 · FastAPI"]
    Web --> Worker["LangGraph Worker · PostgreSQL Checkpoint"]
    Worker --> MCP["MCP 执行服务 · 27 Tools"]
    DSH["DeepSeek Harness Host"] --> MCP
    Web --> Ledger[("PostgreSQL 行动账本 · pgvector 政策检索")]
    MCP --> Ledger
    MCP --> Mall["Java Bridge + MySQL 事务 · mall-portal/admin"]
    MCP --> Reference["独立参考商店 · SQLite 契约后端"]
```

## 界面实拍

| 售后政策混合检索实验室（`/policy` · BGE + Jieba + RRF） | 交互式故障恢复实验室（`/console` · 回执丢失对账恢复实跑） |
| :---: | :---: |
| ![政策混合检索实验室](docs/assets/policy_explorer.png) | ![交互式故障恢复实验室](docs/assets/recovery_lab.png) |

| 操作员运行监控（MCP 延迟 / 上下文压缩 / 行动分布） | PostgreSQL 行动状态机账本与链路进度 |
| :---: | :---: |
| ![运行监控](docs/assets/observability.png) | ![行动账本](docs/assets/action_ledger.png) |

| 售后工作区与政策证据 | 本人可信确认页（版本 / 指纹 / 有效期绑定） |
| :---: | :---: |
| ![售后工作区](docs/assets/workspace.png) | ![本人确认页](docs/assets/confirmation.png) |

| 商城登记回执（区分登记与退款到账） | 首页交互式 Agent 工作流演示 |
| :---: | :---: |
| ![登记回执](docs/assets/receipt.png) | ![交互式工作流演示](docs/assets/store_showcase.png) |

## 在云端开发

在 GitHub 上选择商城分支并创建 Codespace。开发容器会运行 [启动脚本](scripts/start-marketplace.sh)，首次构建 Java 商城和前端，初始化 PostgreSQL 和 MySQL。启动完成后，在「端口」中打开私有端口 8780，选择「会员登录 → 注册会员」。容器停止后，预览同步停止。继续使用同一个 Codespace 和数据库卷可以保留订单与账号。

部署时使用同一个启动脚本可进行首次初始化和重启。已存在的数据库会执行迁移，保留业务数据。若只有一种数据库保留了旧数据，脚本会中止并提示核对备份。

## 快速启动（Ubuntu / WSL2）

支持**普通 Ubuntu（Docker Engine + Docker Compose 插件）**与 **Windows WSL2 Ubuntu（Docker Desktop WSL2 集成）**。默认仅使用合成数据，**无需配置付费模型 API Key** 即可启动完整商城、体验全流程并运行工程验证套件：

```bash
uv sync --locked

# 首次初始化（生成本地随机 .env，LLM_API_KEY 默认留空；若云端遇 Maven Central 429 可设置 AFTERCARE_MAVEN_MIRROR）
uv run --locked aftercare bootstrap

# 启动完整商城后端（含 PostgreSQL / MySQL / Redis / Mongo / RabbitMQ / Java portal & admin + 4 个 Python 服务）
# 如需轻量启动，可改为：uv run --locked aftercare up --backend reference
uv run --locked aftercare up --backend mall

# 写入合成演示数据并核验
uv run --locked aftercare seed --scenario demo --verify

# 运行诊断与关键工程测试套件（160+ 用例，覆盖权限、事务、回执丢失恢复、MCP 与护栏）
uv run --locked aftercare doctor
uv run --locked aftercare verify --suite critical
```

打开 [拾物商城](http://localhost:8780/) 后，点击「会员登录 → 注册会员」即可创建可重复登录的买家账号。使用本机体验环境时也可选择「一键体验商城」。种子账号与操作员取用见 [`docs/WSL_DEMO.md`](docs/WSL_DEMO.md)。

在 [商家中心](http://localhost:8780/merchant) 提交入驻申请。操作员可为不同商家开通独立店铺，已有自营目录需要单独绑定。商家可建档商品、按规格维护售价和库存、查询本店订单、审核退货并确认收到退货，也可申请并调整售后 Agent 权限。买家可在售后详情查看处理进度和商家说明。公开型号、规格和图片出处保存在 [商品资料](data/catalog/marketplace_reference.json)，订单、价格、库存和结算用于演示。

在「商品与库存」中打开「管理图片」，可为每个商品上传最多 5 张图片、设置主图或移除图片。单张限 3 MB，支持 JPG、PNG 和 WebP。图片在数据库中保存，使用 WebP 大图和缩略图。待上架和下架商品的图片仅店铺账户可访问。

跨店自提订单按店铺显示商品、备货进度和提货说明。商家在商城订单中打开本店明细并标记备货，买家可在所有独立店铺备齐后确认提货。

从订单商品的「售后咨询」进入，Agent 按所选商品查询售后进度。店铺撤回提交权限后，尚未向商城提交的 Agent 方案停止办理，买家可从原商品进入自助申请。

其他常用命令：

```bash
# 跨 Host MCP 互操作验收（官方 DSH runProfile，无需模型 Key）
uv run --locked python scripts/verify_dsh.py

# 浏览器端到端录屏与截图（WSL2 自动挂载 Windows 字体；Ubuntu 默认使用系统 CJK 字体，支持 AFTERCARE_FONT_DIR）
(cd apps/web && npx playwright install chromium)
bash scripts/run-browser-demo.sh manual

# 停机并保留数据卷
uv run --locked aftercare down
```

如需接入真实模型，在本地 `.env` 填入 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL` 后执行 `uv run --locked aftercare preflight`。

## 对照评测与边界

所有真实模型评测均在冻结场景集上进行**完整 Agent vs 工具调用基线**配对运行，并以数据库实际副作用与逐轮回复复核作为判定依据：

| 模型与冻结集 | 完整 Agent | 工具调用基线 |
| --- | ---: | ---: |
| Qwen3-8B · v1 历史评测 | 25/48（52.1%） | 7/48（14.6%） |
| DeepSeek-V3.2 · v2 回复复核后 | **30/48（62.5%）** | **14/48（29.2%）** |

两套成绩各自绑定代码提交、模型与任务版本；v2 目标为 85%（41/48），当前仍存在人工交接建单缺失、部分规格遗漏等待改进项，详见 [`docs/EVALUATION.md`](docs/EVALUATION.md)。

## 文档导航

| 类别 | 入口 |
| --- | --- |
| 架构与源码导读 | [`docs/ENGINEERING.md`](docs/ENGINEERING.md) · [`docs/SPEC.md`](docs/SPEC.md) |
| 核心设计深挖（面试向） | [`01 确认绑定`](docs/study/01-confirmation-binding.md) · [`02 提交与故障恢复`](docs/study/02-commit-and-recovery.md) · [`03 Agent 决策边界`](docs/study/03-agent-decision.md) |
| 评测、验收与简历事实 | [`docs/EVALUATION.md`](docs/EVALUATION.md) · [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md) · [`docs/RESUME.md`](docs/RESUME.md) |
| 运维与演示复现 | [`docs/RUNBOOK.md`](docs/RUNBOOK.md) · [`docs/WSL_DEMO.md`](docs/WSL_DEMO.md) · [`artifacts/DEMO.md`](artifacts/DEMO.md) |
| 历史阶段报告归档 | [`docs/archive/README.md`](docs/archive/README.md) |

演示订单、商品与评测任务均为合成数据。上游商城源码（`macrozheng/mall`）与第三方组件适用各自许可证，详见 [`docs/ENGINEERING.md`](docs/ENGINEERING.md#复用与来源)。
