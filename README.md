# AfterCare Agent

一个基于 MCP 的商城售后智能体。顾客用中文说明问题，Agent 核对本人订单与政策，生成整项退货方案。顾客在网页确认后，执行服务提交商城并回查申请。待商家审核、处理完成和资金到账在界面上分别表达。

- **Agent 编排** · LangGraph 处理多轮澄清、工具调用和接续。界面显示可核对的业务步骤。
- **可信确认** · 本人批准绑定准确方案、版本和有效期。业务服务重新核验资格、数量和金额。
- **可靠执行** · Java Bridge 以固定操作编号和 MySQL 事务登记申请。回执丢失时按原操作核对并恢复。
- **MCP 复用** · 同一工具服务供项目 Agent 与 DeepSeek Harness 调用，连接 Java mall 和独立参考商店。

```mermaid
flowchart LR
    Customer[顾客] --> Web[React 工作区和确认页]
    Web --> Agent[LangGraph Agent]
    Agent --> MCP[MCP 工具服务]
    DSH[DeepSeek Harness] --> MCP
    Web --> Ledger[(PostgreSQL 方案与执行账本)]
    MCP --> Ledger
    MCP --> Mall[Java Bridge 与 MySQL 商城]
    MCP --> Reference[参考商店]
```

## 在 Ubuntu / WSL2 运行

支持普通 Ubuntu（安装 uv、Node/npm、Docker Engine 与 Docker Compose 插件）以及 Windows WSL2 Ubuntu（Docker Desktop 的 WSL2 集成）。首次进入项目根目录执行：

```bash
uv sync --locked
uv run --locked aftercare bootstrap
uv run --locked aftercare up --backend mall
uv run --locked aftercare seed --scenario demo --verify
```

仅使用独立参考商店时，可将 `up` 命令换为 `uv run --locked aftercare up --backend reference`（同样再执行 `seed`）。若云端或网络环境下 Maven Central 限流，可在 `bootstrap` 前设置 `AFTERCARE_MAVEN_MIRROR`（如 `https://maven-central.storage-download.googleapis.com/maven2`）。打开 [拾物商城](http://localhost:8780/) 并选择「会员登录 → 一键体验商城」。已有种子账号和操作员的本地取用方法见 [WSL 演示指南](docs/WSL_DEMO.md)。浏览器录屏脚本 `scripts/run-browser-demo.sh` 在 WSL2 下会自动挂载 `/mnt/c/Windows/Fonts`，在普通 Ubuntu 下默认使用系统字体（建议安装 `fonts-noto-cjk` 或 `fonts-wqy-zenhei`，也可用 `AFTERCARE_FONT_DIR` 指定额外字体目录）。使用真实模型时，在本地 `.env` 配置模型服务凭据并运行 `uv run --locked aftercare preflight`。用 `uv run --locked aftercare down` 停机并保留数据卷。

## 演示与评测

- [正常退货、回执丢失恢复与 MCP 互操作](docs/WSL_DEMO.md#四条演示路径)
- [历史演示文件和复现方式](artifacts/DEMO.md)
- [验收矩阵](docs/ACCEPTANCE.md) · [架构与代码导读](docs/ENGINEERING.md) · [模型评测](docs/EVALUATION.md)

| 模型与冻结集 | 完整 Agent | 工具调用基线 |
| --- | ---: | ---: |
| Qwen3-8B · v1 历史评测 | 25/48 | 7/48 |
| DeepSeek-V3.2 · v2 回复复核后 | **30/48** | **14/48** |

两套成绩各自绑定代码、模型和任务版本。DeepSeek-V3.2 v2 正确处理率为 62.5%，原定目标为 85%。[评测口径与失败分析](docs/EVALUATION.md)

演示订单与评测任务为合成数据。上游商城源码和第三方组件适用各自许可证，详见 [代码来源](docs/ENGINEERING.md#复用与来源)。
