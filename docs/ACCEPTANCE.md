# AfterCare 验收矩阵

2026-11-05 当前入口：[最新体验、验收矩阵和接续点](archive/CURRENT_STATUS.md)。下面保留各历史增量的说明，数据和测试成绩以其对应代码提交为准。

2026-11-05 服务流程升级：[体验与启动说明](archive/SERVICE_GUIDE.md) · [问题核查、设计与验证](archive/SERVICE_QUALITY.md)。新增维修/换货等人工咨询、双向工单和退货风险核查；历史评测成绩不自动代表当前版本。

最新商城导航、手机适配、规模数据与验收结果见[大规模数据交付](archive/DATA_SCALE.md)。

最新购物、客服和限流复测记录见[深色商城交付](archive/SHOPPING.md)。

当前商城入口和本轮验证见[商城演示与验收](archive/STOREFRONT.md)。下表保留 v0.1.0-demo.1 的历史验收边界。

运行环境为用户本机 Ubuntu WSL2。业务库中的合成订单经过真实 HTTP 接口、Java 事务和数据库回查。结果按实际验收项分别记录。

| 项目 | 状态 | 运行事实与证据 |
| --- | --- | --- |
| 指定目录、WSL 工具及依赖锁 | passed | /mnt/d/AfterCare-Agent。Linux Git、uv、Node/npm、Docker Compose 路径及版本已核实。[工具清单](../artifacts/tool-versions.txt) |
| 固定上游与可重放补丁 | passed | 从 dcaa93b3 的干净源树应用补丁、重新编译，检查 JAR 内实际存在 Bridge 类和授权路由。[补丁验证](../artifacts/clean-patch.txt) · [构建核验代码](../scripts/check-jar.py) |
| 空数据卷与锁定重建 | passed | 独立 WSL 检出与 Compose 项目从 0 个项目卷新建环境。复用已锁定包、模型及镜像缓存。实测记录见下方最终复验。全量首次互联网下载字节数为 not_run。[首次重建](../artifacts/rebuild-first.txt) |
| 初始化数据与规范化内容 | passed | 6 名会员、24 个 SKU、120 笔订单、162 条明细，30 条种子申请。独立校验商城关系与内容指纹。[种子清单](../data/manifests/demo.json) · [数据卡](../data/DATASET_CARD.md) |
| 两种身份与两商店隔离 | passed | 真实登录和退出、未绑定和失效会话、订单和申请归属、方案和工单作用域、会话与 SSE 拒绝跨用户访问。[权限用例](../tests/test_flow.py) · [账户与工单边界](../tests/test_actions.py) |
| 迟到响应与账号切换 | passed | 拦住 A 的真实 HTTP 订单结果，退出 A、登录 B 后放行，页面仍只包含 B 的订单。[浏览器结果](../artifacts/account-switch.txt) |
| 真实模型与顾客浏览器闭环 | passed | Qwen/Qwen3-8B 选择业务工具。顾客补充故障说明、在网页批准，系统自动续办并回查申请 700110。[模型预检](../artifacts/model-preflight.txt) · [实际对话](../artifacts/real-agent-ui.json) · [界面证据](../artifacts/screens/real-agent-receipt.png) |
| 政策 RAG | passed | 12 份演示商家政策、两个版本范围、24 条索引记录。中文词项与固定 BGE 向量双路检索，RRF 融合并返回可核对的条款。[检索输出](../artifacts/policy-smoke.txt) · [条款来源](../data/policies/clauses.json) |
| mall Bridge 事务与真实金额 | passed | 会员范围内读写、按折后单价与整项数量核算、不同操作键竞争、同键不同内容冲突、回查，事务末段失败时三张表无半结果。原生不受控路径已阻断。[Bridge 用例](../tests/test_bridge.py) · [代码补丁](../integrations/mall/bridge.patch) |
| 可信确认、内容版本与过期 | passed | 浏览器 cookie 和 CSRF、所有者、版本、哈希与批准时限参与检查。过期的首次执行被拒，原提交已发生时仍可查询。[双后端用例](../tests/test_flow.py) · [行动竞争](../tests/test_actions.py) |
| guard、并发和结果未知 | passed | 未决状态继续占用原商品项。两 Host 提交和并发改稿不能绕过占用。计划状态及精确的商城申请数量均被检查。[五项 guard 测试](../artifacts/action-guards.txt) |
| Java 已提交但 HTTP 回执丢失 | passed | 代理先看到实际申请编号，再断开客户端。执行服务返回 UNKNOWN。重启后通过原 operation 回查，订单只有一条申请。[实际断连和重启](../artifacts/critical-suite.txt) |
| 进程崩溃窗口 | passed | 在 prepare 已落库、批准已落库和发送 Java 请求前分别终止测试服务。持久化身份保持一致。在 MCP 已收到成功、写入图 checkpoint 前终止 Host 时，恢复也取得原编号。[进程注入](../tests/test_crash_windows.py) · [checkpoint 崩溃结果](../artifacts/checkpoint-crash.txt) |
| 进度跟踪与人工工单 | passed | 经真实 mall-admin 把申请 700118 改为退货中，顾客 MCP 回查到新状态。工单可持久化、受保护地查看和处理。[商家审核证据](../artifacts/merchant-review.txt) · [工单测试](../tests/test_actions.py) |
| 独立参考后端 | passed | 独立 HTTP 鉴权、SQLite 模型和真实提交，使用相同的共用契约用例。参考商店的订单及行引用为字符串，申请窗口独立。[连接器结果](../artifacts/connectors.txt) |
| DSH 官方 Host 互操作 | passed | 发现 11 工具，准备、拒绝旧版本、可信批准、提交及新 Host 回查。脚本工具选择和真实模型两套证据独立保存。真实 headless 会话经原批准提交了申请 700095。[脚本验收](../artifacts/dsh-interoperability.json) · [真实模型会话审计](../artifacts/dsh-native.json) |
| 前端、可信页、运行与工单控制台 | passed | React 生产构建经 WSL Chromium 跑通登录至批准、提交、刷新回查和操作员控制台。Windows 客户端的本地地址另行核验。[页面截图](../artifacts/screens/) · [浏览器流程](../artifacts/browser-flow.json) |
| 48 个任务及真实配对评测 | passed | 开发、冻结各 24，分类各 3。完整 Agent 与基线在同一代码提交各执行 48 次，报告包含超时、错误轨迹、使用量和商城副作用。[配对运行](../artifacts/evals/paired/) · [独立审计](../artifacts/evals/business-audit.json) |
| 冻结任务正确处理率 ≥85% | **failed** | 完整 Agent 25/48，基线 7/48。门槛为 41/48。两组应办成的申请分别办成 9/14、1/14。[效果分析](EVALUATION.md) |
| 模型在故障与交接题正确处理 | **failed** | 两组均为 0/6，没有创建规定的交接工单。人工工单工具与控制台通过了独立工程测试。[分组结果](../artifacts/evals/business-audit.json) |
| 首次对照的环境可用性 | **failed** | 初次运行遇到 SSE 排空竞态，初版基线 48 个任务在登录阶段失败。原始失败留存。正式配对复测使用就绪探测修复后的提交。[首次执行](../artifacts/evals/first-attempt/) |
| 单独的后续 DSH headless 重演 | **failed** | 另一次运行在 170 秒的本地 Host 进程时限内未结束。成功样本的原批准、两个已结束会话和实际商城记录已独立回查。[重演失败记录](../artifacts/dsh-replay-failure.txt) · [成功样本与核对说明](../artifacts/dsh-native.json) |
| 新保留集上的泛化效果 | not_run | 本次只有项目自建的 24 个冻结任务。没有计入企业真实用户、新保留集、生产压测或货币成本。 |

原始模型分数绑定提交 `23309a9276d929eaa3f0f8219b74f0e8e1b558ec`。交付版额外包含工单读取、参考商店能力报告、规则配置共源、回放材料与测试，详情见 Git 记录。交付版工程复验与被测模型分数采用各自的提交标识。

## 最终空卷复验

测试代码提交为 `9eefcec89712f2ec41c3c7a1159d3b6f8b6954d6`，工作区干净，初始项目数据卷数为 0。重新同步锁文件、应用商城补丁、编译并启动后执行 26 项工程测试，26/26 通过，用时 87.49 秒。随后另行运行 DSH、检查实际 JAR 内容，并从 usage_attempt 核对清洁环境中的付费请求数为 0。缓存已预热，启动、迁移、种子和就绪检查合计 99 秒，不含首次依赖下载。

[最终重建日志](../artifacts/final-clean-rebuild.txt) · [该环境的 DSH 业务结果](../artifacts/final-clean-dsh.json) · [前端构建](../artifacts/web-build.txt)

主目录原数据库卷已恢复。Windows 客户端内置浏览器实测打开 http://localhost:8780/，标题为“AfterCare · 售后服务”，默认选择演示商城。另一次独立 Host 测试确认 LangGraph worker 已停止，由 DSH 和可信网页单独完成了申请 700140。[独立启动证据](../artifacts/dsh-without-agent.json)

操作员从有记录的任务页切换到评测页，已在浏览器核对配对运行的 25/48 和 7/48。[控制台截图](../artifacts/screens/06-evaluation.png)
