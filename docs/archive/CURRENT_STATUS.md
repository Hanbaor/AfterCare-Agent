# 当前体验与验证状态（2026-11-07）

当前模型已按用户要求临时切到 **Qwen/Qwen3.5-4B**，真实工具预检、JSON 兼容和一次实际 worker 咨询通过；没有生成退货方案。见 [模型切换证据](MODEL_QWEN35_SWITCH.md)。新增 [上下文整理、服务回复核对与候选卡](MODEL_RESPONSE_GROUNDING.md)，真实失败、受限续验和工程回放各自记录；不将回放或旧模型成绩算成新模型准确率。

最新对话功能：[服务记录连续追问与切换](SERVICE_CONTEXT.md)。支持按服务列表序号选择、选中后追问、刷新恢复；修复新问题沿用旧工单及补充说明送错旧记录的路径。新模型三轮开发对话已完成（7 次调用），另有实际页面零模型流程，两类证据分开记录。

最新售后查询：[商城申请与办理任务全量查询](AFTER_SALES_PAGINATION.md)。商城和独立参考商店的真实分页、状态筛选、手机页面以及客服进度候选已验证；27 个 MCP 工具、迁移 018。已查到 demo6 的 219 条商城申请和 133 条任务，未消耗模型调用。原有 QA 记录保留，不当作生产规模成绩。

此前列表功能：[服务记录全量搜索、筛选与分页](SERVICE_INBOX.md)。顾客和客服台可查询 100 条以外的记录、搜索历史沟通，筛选不清空编辑内容；同一 MCP Server 新增本人服务查询工具，实际发现 26 个工具。相关页面与接口核验通过，未执行新全套回归或付费模型评测。

最新客服入口：[商品页统一 Agent 与人工回复自动更新](UNIFIED_CUSTOMER_SERVICE.md)。登录后的商品咨询已接入真实后端，当前规格带入问答；人工回复自动显示且保留未发送文字；人工留言共用主输入框，响应丢失后原消息重试不重复保存。实际产品流程核验通过，不表示整体上线完成。

最新选购功能：[连续商品咨询与规格衔接](PRODUCT_CONVERSATION.md)。可按商品卡序号追问品牌、颜色、价格、库存，保持当前规格并带入购物车核对卡；一次实际页面流程通过，未重新跑全套测试。

最新功能：[客服内查询售后、转人工及补充说明/图片](CUSTOMER_TRACKING.md)。已用实际页面流程核验；按用户最新要求，以实现与体验优化为主，只核验受影响的关键路径。

原计划整体完成度：[S0—S6 缺口审计](PLAN_GAP_AUDIT_2026-11-07.md)。S5 完整模型效果、新保留集与 S6 最终交付仍未收口。审计发现的 RAG 品类/日期问题已修复并通过相关核验，见 [政策适用范围](POLICY_SCOPE.md)；语义证据充分性与整体模型效果仍需继续评估。

2026-11-07 服务已恢复，商城入口 http://localhost:8780/，今日 Windows HTTP 与真实商城重启回执恢复均通过。

最新修复：[购物咨询、购物车真实操作与公开对话测试](CONVERSATION_REPAIR_2026-11-06.md)。支持泛泛选购引导、中文预算与改口、移除/改数量/清空、歧义追问及事务回执恢复。MCP 25 工具；103 项全套工程回归、后续 37 项专项、28 个开发场景和真实浏览器有独立证据。开发场景多数为确定性路由，不是模型正确率；全项目上线与真人客服质量仍未验收。
最新增量：[商城客服功能拓展与体验步骤](CUSTOMER_ASSISTANCE_EXPANSION.md)。新增商品对比、聊天内购物车核对与本人确认、订单服务状态、原工单补充、顾客反馈及客服台查看。MCP 22 工具；84 项完整工程回归及后续专项、真实浏览器、单次模型工具选择和 DSH 脚本互操作均有独立证据。下面为此前各版本快照。

2026-11-06 售前客服扩展：[商品咨询与话题切换](SHOPPING_CONSULTATION.md)。现在可查询本店在售商品、价格、库存及规格，按预算列出可核对候选；取消退货与选购话题分开处理。完整回归 75 项、最终专项 10 项通过，另有真实浏览器、一次真实模型场景和 DSH 脚本互操作证据。游戏性能参数仍不足，不编造专业性能推荐。

2026-11-06 限流提示修复：[故障原因与实际修复](INCIDENT_2026-11-06.md)。工程回归更新为 68 项通过；普通退货入口可在模型不可用时继续，浏览器零模型调用完成真实测试申请。下文保留 11 月 5 日改造的验收快照。

本页是当前入口，历史交付和模型成绩保留在原文档。用户要求继续改进，以下专项通过不表示“所有功能已完善”或用户已认可视觉设计。

## 本次实际改动

参考京东、天猫、拼多多、小米官方公开页面，重做订单内售后入口、商品级申请、本人核对后提交、申请详情与客服窗口。来源和限制见 [调研记录](DOMESTIC_COMMERCE_RESEARCH.md)。未访问这些平台登录后的当前私有订单页，未复制其品牌资产。

- 顾客从订单商品直接申请售后；页面显示真实数量、规格、参考金额、原因及当前状态。
- 可信确认后自动登记原申请；状态未知时继续核对原操作，双击不会创建两份。
- 客服窗口直接搜索和选择本人订单商品；支持中文咨询、政策证据、历史会话、人工服务入口和安全排版。手机端适配可视区域，向上阅读时不会被新回复强行拉回底部。
- 维修、换货、发票、配送、投诉等通过真实持久化服务单受理，支持顾客补充和客服回复；凭证图片仅本人及授权客服可见。
- 购物车按勾选结算；立即购买独立核对商品；响应丢失后回查原订单。商品规格从商城读取，新订单保存快照。
- 多标签页切换账号时清空旧私有页面和对话，拒绝旧身份的请求及延迟结果。

新增规格为合成数据：30,024 条 SKU 属性，重复执行更改 0 条，不是企业真实交易数据。整体数据规模与外部研究数据各自来源见 [DATA_SCALE.md](DATA_SCALE.md)。

## 可以直接体验

Windows 浏览器打开 [商城](http://localhost:8780/)：

1. 点会员登录，再点“一键体验商城”，创建自己的体验会员。新账号订单为空。
2. 选择商品与规格，点“立即购买”→“确认模拟下单”，到订单中“确认提货”。这一步是本机模拟结算。
3. 在订单商品旁点“申请售后”，或点“问这件商品”。也可以打开客服后点“选择订单”，不用手抄编号。
4. 先问“这件商品能退吗？先查条件，不要提交”。需要办理时再说明原因，在确认页核对并确认。
5. 去“退款 / 售后”查看商城状态；维修、换货等咨询和图片材料在“我的客服”处理。
6. 操作员请用独立浏览器配置或无痕窗口登录 /console。普通标签页共享同一登录身份；这时换号会同步到其他普通标签页。

已有账号 demo1—demo6 和 operator 的密码只在本地读取，见下方命令。不要公开 .runtime/accounts.json 或 .env。

## 实际运行环境与命令

发行版 Ubuntu，WSL2 Linux 内核。项目绝对路径 /mnt/d/AfterCare-Agent，对应 Windows D:\AfterCare-Agent，保留既有仓库与数据卷。当前分支 codex/service-quality，未推送远程。

实测版本：Python 3.12.3、uv 0.13.5、Node 24.21.0、npm 11.19.0、Git 2.43.0、Docker 28.2.2、Compose v2.37.1-desktop.1；MCP 2.3.0、LangGraph 1.2.19、FastAPI 0.162.0。[完整检查](../../artifacts/domestic-doctor.txt)

先在 PowerShell 进入已有 WSL：

```powershell
wsl.exe -d Ubuntu --cd /mnt/d/AfterCare-Agent
```

随后在 WSL 执行：

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
(cd apps/web && npm ci && npm run build)
uv run --locked aftercare up --backend mall
uv run --locked aftercare doctor
uv run --locked python scripts/demo-user.py demo1
# 需要演示客服处理时，只在本地读取该账号
uv run --locked python scripts/demo-user.py operator
# 停止并保留数据
uv run --locked aftercare down
```

依赖变更使用 uv；pyproject.toml、uv.lock、.python-version 纳入 Git，.venv 不提交。Java 补丁或购物接口源码变更需执行 scripts/build-mall.sh 并重建 portal 容器，详见 RETAIL_CHECKOUT.md。首次空环境重建步骤见 README。

## 本次验收

| 验收项 | 状态 | 实际证据与界限 |
| --- | --- | --- |
| WSL 运行、锁文件同步、Linux 工具路径 | passed | [doctor](../../artifacts/domestic-doctor.txt)、[uv sync --locked](../../artifacts/current-lock-sync.txt) |
| npm ci 与生产构建 | passed | [安装](../../artifacts/domestic-npm-ci.txt)、[构建](../../artifacts/domestic-final-build.txt) |
| 整套工程回归 | passed | [57 项、215.04 秒](../../artifacts/domestic-full-regression.txt)，包含模拟模型的确定性测试，不能当作真实模型正确率 |
| 售后申请、确认、重复点击、刷新、图片权限 | passed | [真实浏览器结果](../../artifacts/domestic-ux/result.json)，新申请 9000010068，商城待审核 |
| 选择结算、独立购买、回执丢失后找回原订单 | passed | [真实商城结果](../../artifacts/retail-checkout/result.json)、[7 项接口回归](../../artifacts/checkout-selection-tests.txt) |
| 多标签页身份切换及延迟响应 | passed | [浏览器结果](../../artifacts/session-isolation/result.json)、[2 项接口回归](../../artifacts/session-context-tests.txt) |
| 客服选择订单与真实模型咨询 | passed | [真实模型结果](../../artifacts/customer-chat-live/result.json)、[工具轨迹](../../artifacts/customer-chat-live/trace.json)。实查规格、资格、政策，遵守“不提交”，新申请数为 0；仅一个专项场景 |
| 排版安全与聊天阅读位置 | passed | [脚本渲染测试](../../artifacts/chat-formatting/result.json)，不计为模型实测 |
| Windows 本机页面访问 | passed | [6 个页面 HTTP 200](../../artifacts/domestic-windows-access.json)，交互测试实际在 WSL Chromium |
| 当前代码新的完整模型配对评测 | not_run | 本次没有以这一个模型样本替代冻结/回归集 |
| 原正式模型评测的 85% 目标 | failed | 历史完整 Agent 25/48、基线 7/48，见 [原报告](../EVALUATION.md)，不是当前代码成绩 |
| 当前代码 DSH 真实对话复测 | not_run | 上版证据仍保留；[最近原生 DSH](../../artifacts/service-dsh-native.json)需要两次续办提示，automatic_completion=false |
| 扩展静态风格规则 | failed | [90 项提示](../../artifacts/retail-lint-backlog.txt)保留，F/E9 检查通过 |
| 物理手机、生产压力、安全审计 | not_run | 浏览器视口模拟不能代替这些验收 |
| 真实支付、物流及换货维修履约接入 | blocked | 尚无实际商家执行系统与生产接入配置；现在只有模拟购物、真实本地退货登记及服务工单受理 |

## 接续点

完整模型可靠性、新保留集、DSH 自主续办仍需推进。售后列表当前读取最近 100 条商城申请、最多 50 个未完行动，筛选是已加载范围；下一步要补服务端全量检索与分页。历史缺失规格的数据不填造。样式还有遗留层，需要继续整合；商品有多个合成系列，但图像仍以同系列示意图复用。

核心代码导读见 ENGINEERING.md；本次增量见 RETAIL_CHECKOUT.md、CUSTOMER_CHAT.md、CONTINUOUS_QUALITY.md。验收与简历只使用已经发生的结果。
