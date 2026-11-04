# AfterCare Agent

面向已登录顾客的中文售后工作区。一次申请对应一个订单明细及该明细的全部购买数量。在本机 WSL2 上，网页登录、订单核验、政策检索、批准、mall 落库与回查可以直接演示。硅基流动 Qwen/Qwen3-8B 的真实对话已跑通。两轮配对评测完整 Agent 正确处理 25/48，基线 7/48，85% 效果目标未达到。[验收矩阵](docs/ACCEPTANCE.md) · [评测报告](docs/EVALUATION.md)

![可信确认页](artifacts/screens/03-confirmation.png)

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

顾客使用 demo1 至 demo6，操作员使用 operator，未绑定账号为 unbound。密码由首次 seed 随机生成。只在本地读取所需账号，例如：

```bash
uv run --locked python scripts/demo-user.py demo1
uv run --locked python scripts/demo-user.py operator
```

停止服务并保留数据卷：

```bash
uv run --locked aftercare down
```

## 从干净检出重建

1. 使用 WSL2 Ubuntu、Linux Git、uv、Node/npm 以及已连通的 Docker Desktop Linux 引擎。本机版本见[环境证据](artifacts/environment.txt)。检查 `type -a git uv node npm docker`，Node 和 npm 应优先解析到 WSL 的 Volta。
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
| 顾客办理 | 用 demo1 选择演示商城，查询“耳机”，展开 AC900100 并核对 SKU。选择符合资格的明细，填写原因，在本人确认页批准，回到“我的售后”提交已批准申请。刷新后查看申请编号、金额及状态。已办理同一商品项时可查询原申请，演示自动化使用独立新订单。 |
| 对话办理 | 在本地 .env 配置 LLM_BASE_URL、LLM_MODEL 和 LLM_API_KEY，重启服务，运行 preflight，再进入“售后对话”。填写兼容 chat/completions 的工具调用端点，base URL 包含供应商所需的 /v1 等前缀。无配置时页面显示缺项，手动业务入口仍可用。 |
| 重启与对账 | `uv run --locked pytest -q -s tests/test_recovery.py` 会在本项目测试库创建一笔新订单，实际断开已成功的 HTTP 响应，重启项目服务，查询原申请及 MySQL 记录数。运行该用例时工作区会短时离线。 |
| 替换 Host | `uv run --locked python scripts/verify_dsh.py` 启动两个官方 DSH profile 进程，以同一顾客范围对同一 MCP 服务进行真实调用，浏览器角色由独立 HTTP 测试用户承担。输出含申请编号和 trace_id。人工操作见[DSH 说明](integrations/dsh/README.md)。 |

```bash
uv run --locked aftercare verify --suite critical
uv run --locked aftercare preflight
uv run --locked aftercare eval --split holdout --variant full --repeat 2
uv run --locked aftercare eval --split holdout --variant baseline --repeat 2
uv run --locked aftercare report
```

正式评测要求工作区干净、已 seed、模型预检通过。尝试数与 token 配额由 PostgreSQL 持久化，多个版本共用同一本预算账。每次评测使用新业务初态。结果保存在 .runtime/eval-*.json，report 汇总到 artifacts/eval-results.json。整体状态以实际运行记录为准。

## 交接导航

- [验收状态与证据](docs/ACCEPTANCE.md) · [阶段记录](docs/PROGRESS.md)
- [架构、代码导读与设计取舍](docs/ENGINEERING.md) · [简历事实表](docs/RESUME.md)
- [操作与排查](docs/RUNBOOK.md) · [真实评测与失败分析](docs/EVALUATION.md)
- [数据卡](data/DATASET_CARD.md) · [种子清单](data/manifests/demo.json) · [任务书](docs/SPEC.md)
- [运行截图](artifacts/screens/) · [DSH 轨迹](artifacts/dsh-interoperability.json) · [演示文件说明](artifacts/DEMO.md)

[Git 交付清单与证据版本](docs/DELIVERY.md)
