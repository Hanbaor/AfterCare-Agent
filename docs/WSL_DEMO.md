# WSL 演示与故障复现

本页保留 2026 年 11 月售后服务分支的操作路径与证据。当前公开入口见 [README](../README.md)。

当前临时模型：**Qwen/Qwen3.5-4B**（按用户要求切换）。真实 worker 咨询与兼容性证据见 [模型切换](archive/MODEL_QWEN35_SWITCH.md)；此前准确率与失败报告仍属于其原模型。

当前新增能力：[服务记录连续追问与切换](archive/SERVICE_CONTEXT.md) · [商城申请与办理任务全量查询](archive/AFTER_SALES_PAGINATION.md) · [服务记录全量搜索与分页](archive/SERVICE_INBOX.md) · [连续商品咨询与规格衔接](archive/PRODUCT_CONVERSATION.md) · [统一客服入口、人工留言与自动回复更新](archive/UNIFIED_CUSTOMER_SERVICE.md) · [客服内查询售后、人工跟进与补充图片](archive/CUSTOMER_TRACKING.md) · [按品类、日期和版本核对政策](archive/POLICY_SCOPE.md)。

当前体验与验收入口：[国内商城流程改造与运行说明](archive/CURRENT_STATUS.md) · [官方页面调研](archive/DOMESTIC_COMMERCE_RESEARCH.md) · [持续改进记录](archive/CONTINUOUS_QUALITY.md)。当前工程分支为 codex/service-quality。历史报告按各自提交保存，不代表当前版本整体成绩。

拾物商城提供分类导航、分页商品目录、购物袋、模拟下单、自提和页内售后。顾客在订单商品旁点「问这件商品」，可以直接用中文咨询或办理售后。一次申请对应一个订单明细及该明细的全部购买数量。在本机 WSL2 上，网页登录、订单核验、政策检索、批准、mall 落库与回查可以直接演示。硅基流动 Qwen/Qwen3-8B 的真实对话已跑通。此前发布版两轮配对评测中，完整 Agent 正确处理 25/48，基线 7/48，85% 效果目标未达到。[验收矩阵](ACCEPTANCE.md) · [评测报告](EVALUATION.md)

![商城首页](../artifacts/retail-checkout/desktop-home.png)

[当前购物与客服演示](archive/CURRENT_STATUS.md) · [商城首页](http://localhost:8780/) · [我的订单](http://localhost:8780/orders) · [退货记录](http://localhost:8780/returns) · [客户服务](http://localhost:8780/support) · [客服控制台](http://localhost:8780/console)

## 在这台机器上启动

先从 PowerShell 进入现有 Ubuntu。以下工程命令均在 Ubuntu shell 中执行。

```powershell
wsl.exe -d Ubuntu --cd /mnt/d/AfterCare-Agent
```

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
uv run --locked aftercare up --backend mall
uv run --locked aftercare doctor
```

Windows 浏览器打开 [http://localhost:8780](http://localhost:8780)。已有数据卷可以直接使用。主工程使用 Docker Desktop 的 WSL2 集成，Compose 仅发布 loopback 端口。doctor 的模型缺项会返回非零，分别查看各行结果。

点击「会员登录 → 一键体验商城」可创建独立体验会员。使用种子订单时，顾客使用 demo1 至 demo6，操作员使用 operator，未绑定账号为 unbound。密码由首次 seed 随机生成。只在本地读取所需账号，例如：

```bash
uv run --locked python scripts/demo-user.py demo1
uv run --locked python scripts/demo-user.py operator
```

停止服务并保留数据卷：

```bash
uv run --locked aftercare down
```

## 从干净检出重建

1. 使用 WSL2 Ubuntu、Linux Git、uv、Node/npm 以及已连通的 Docker Desktop Linux 引擎。本机版本见[环境证据](../artifacts/environment.txt)。检查 `type -a git uv node npm docker`，Node 和 npm 应优先解析到 WSL 的 Volta。
2. 在项目根执行以下命令。bootstrap 创建本地 .env，拉取固定 mall 提交、应用补丁、检查 JAR，下载固定 revision 的 BGE ONNX，安装 npm 锁文件并构建。第一次构建需要能够从 WSL 访问 GitHub、PyPI、Hugging Face、npm、Maven Central 和容器镜像源。本次下载时曾利用机器已有的代理解决 GitHub 直连不稳。
3. seed 创建应用账号、会员映射、两种后端的合成业务数据以及政策索引，回读商城专用 schema 输出清单。不同目的的数据分别使用 AC、QA 和 EV 订单号。重复 seed 保留已经办理的记录。

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
uv run --locked aftercare bootstrap
uv run --locked aftercare up --backend mall
uv run --locked aftercare seed --scenario demo --verify
uv run --locked aftercare doctor
```

独立参考商店使用 `uv run --locked aftercare up --backend reference`，首次启动后同样运行 seed。登录时选择“独立参考商店”。嵌入下载和编译缓存位于 .cache、.runtime 和 Docker 构建缓存，数据库卷及 .env、账号文件仅存在本机。Python 依赖调整使用 uv add/remove，再提交 pyproject.toml 与 uv.lock。

## 四条演示路径

| 路径 | 操作与可核对结果 |
| --- | --- |
| 商城咨询 | 打开首页，选「无线耳机」，切换规格，点「联系客服」。从商品页发起的咨询保留当前规格。已购买的商品进入「我的订单」，以 demo1 登录，找到 AC900100，点对应规格旁的「问这件商品」。 |
| 对话办理 | 在订单聊天中描述故障并明确要求退货，打开方案卡片，在本人确认页核对并批准。点「返回客服对话」查看申请编号，也可到「售后记录」刷新进度。命令 `bash scripts/run-browser-demo.sh agent` 使用独立 QA 订单并产生实际商城记录。 |
| 重启与对账 | `uv run --locked pytest -q -s tests/test_recovery.py` 会在本项目测试库创建一笔新订单，实际断开已成功的 HTTP 响应，重启项目服务，查询原申请及 MySQL 记录数。运行该用例时工作区会短时离线。 |
| 替换 Host | `uv run --locked python scripts/verify_dsh.py` 启动两个官方 DSH profile 进程，以同一顾客范围对同一 MCP 服务进行真实调用，浏览器角色由独立 HTTP 测试用户承担。输出含申请编号和 trace_id。人工操作见[DSH 说明](../integrations/dsh/README.md)。 |

```bash
uv run --locked aftercare verify --suite critical
uv run --locked aftercare preflight
uv run --locked aftercare eval --split holdout --variant full --repeat 2
uv run --locked aftercare eval --split holdout --variant baseline --repeat 2
uv run --locked aftercare report
```

正式评测要求工作区干净、已 seed、模型预检通过。尝试数与 token 配额由 PostgreSQL 持久化，多个版本共用同一本预算账。每次评测使用新业务初态。结果保存在 .runtime/eval-*.json，report 汇总到 artifacts/eval-results.json。整体状态以实际运行记录为准。

## 交接导航

- [验收状态与证据](ACCEPTANCE.md) · [阶段记录](archive/PROGRESS.md)
- [架构、代码导读与设计取舍](ENGINEERING.md) · [简历事实表](RESUME.md)
- [操作与排查](RUNBOOK.md) · [真实评测与失败分析](EVALUATION.md)
- [数据卡](../data/DATASET_CARD.md) · [种子清单](../data/manifests/demo.json) · [任务书](SPEC.md)
- [运行截图](../artifacts/screens/) · [DSH 轨迹](../artifacts/dsh-interoperability.json) · [演示文件说明](../artifacts/DEMO.md)

[Git 交付清单与证据版本](archive/DELIVERY.md)
