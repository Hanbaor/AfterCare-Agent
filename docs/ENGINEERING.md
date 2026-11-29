# 一次退货如何流转

## 服务入口

| 进程 | 默认入口 | 权限与责任 |
| --- | --- | --- |
| 顾客与确认 Web | localhost:8780 | React 静态资源、FastAPI 登录与 CSRF、归属过滤、任务入队、操作员 API。无需启动模型即可批准 DSH 提出的方案。 |
| Agent worker | localhost:18782/health | 领取数据库租约，调用 LangGraph。面向商城的工具调用通过官方 MCP Client 发送。 |
| MCP 执行服务 | 127.0.0.1:18781/mcp | 每次请求验证 audience、签名、有效期与会员绑定，按请求保存可信范围，处理行动账本和恢复。 |
| 商城 Bridge | 127.0.0.1:18785/agent-bridge/v1 | 验证内部凭据和有效会员，构造权威金额并写入 MySQL。mall-admin 监听 18780。 |
| 参考商店 | 127.0.0.1:18786 | 独立 SQLite 库、客户编号、收据编号、行项编码、申请状态和 HTTP 凭据。 |
| 主持久化 | 127.0.0.1:15442 | PostgreSQL、pgvector、Alembic 应用表及 LangGraph checkpointer。商城测试库监听 13386。 |

## 源码阅读顺序

1. 从 apps/web/src/app/App.tsx 的页面路由、features/store/Store.tsx、features/chat/Chat.tsx 和 features/aftersales/ReturnConfirmation.tsx 开始。设计令牌在 styles/index.css，通用组件在 ui/，Agent 过程由 features/chat/agentSteps.ts 从持久化事件和方案权威状态推导。顾客从本人会话获取数据，前端不保存授权会员编号。确认页从服务端重读方案。退出及切换账号使旧请求失效。
2. aftercare/web.py 与 auth.py 处理网页 cookie、CSRF、角色与所有权。db.py 中的 binding 表把用户和商店映射为后端会员。CLI 受控种子使用不同数据库凭据，worker 不加载商城执行凭据。
3. 消息写入 chat、job 与 event。worker.py 领取持久化工作，编排入口拆分在五个职责清晰的模块：`agent.py`（State、RunContext 与七节点 LangGraph 装配）、`agent_llm.py`（模型客户端、PostgreSQL 预算账本与 429 冷却门控）、`agent_grounding.py`（工具证据裁剪与权威回复投影）、`agent_context.py`（确定性入口护栏、商品上下文与确认回执续办）、`agent_loop.py`（模型决策循环、工具写权限护栏与答复核对修复）。图实例按会话读 PostgreSQL checkpoint，相同 job 的重投会读取已有 checkpoint；client.py 用官方 Client 协商 Streamable HTTP。
4. mcp_service.py 注册 27 个业务工具。inspect 的参数白名单与官方 SDK 的类型校验共同拒绝注入身份、金额或任意地址。结构化结果具有 trace_id、业务数据或错误代码。工具层不 import Agent 图。
5. commerce.py 根据已验证的商店选择 HTTP 适配，保留原始状态，未知状态返回需核查。mall 使用数字订单和明细，参考商店使用 BUY、L 前缀及单独的申请状态。商店端核算整项金额，Python 传递整数分。
6. policy.py 先按商店、版本、日期及范围过滤。中文词项交集与余弦向量各取前八条，RRF 使用 1/(60+rank) 融合，返回三条来源。词法词序未作 BM25 加权。BGE 中文 small v1.5 使用固定的 Xenova 量化 ONNX 导出，校验 tokenizer 和模型 SHA-256，取 CLS 并归一化。
7. actions.py 中 prepare 锁定商品 guard，原内容匹配则复用，变化则创建新版本。decide 锁 action 并核验内容哈希，按 owner 记录决定与唤醒事件。当外部评测驱动拥有会话时，它负责推进两个对照版本，避免额外唤醒导致不公平调用。
8. commit 在 PostgreSQL 领取执行权后才访问商城。READ_COMMITTED 的 Java 事务锁会员与商品项，回放同键同内容、拒绝同键不同内容。重新检查当前资格、截止时间、SKU、整项数量、折后金额和规则版本。申请、精确商品映射和操作结果一次提交。MySQL 检查约束故障用于验证事务回滚。
9. HTTP 回执丢失会留下 UNKNOWN。重启后执行服务先按原 operation 查商城。未找到时仅可用原请求重试。多次不能确定时持久化工单并保留占用。商家申请的“拒绝”与执行行动的 REJECTED 属于两个状态机。
10. evals 由独立测试用户和数据库 oracle 组成。真实模型和脚本测试结果分开。DSH 的第二个进程复用数据库内的行动与结果。不同 Host 各自维护会话。

## 取舍与边界

- 客户端确认哈希不能授予批准。后端还检查已登录批准人与原所有者、批准版本、截止时间、实际业务条件。
- checkpoint 解决“图运行到哪一步”。行动账本解决“哪项写入已获授权、可能已发出”。商城操作表解决“事务是否实际创建过申请”。响应丢失时三者可能暂时不同步。
- 恢复队列使用 PostgreSQL 锁与租约，省去另一个队列服务。按单会员串行化商城写入会牺牲同一会员的并发吞吐。本版优先验证跨入口幂等性。
- 演示时钟用于收货窗口，真实 UTC 墙钟用于批准期限。演示商店规则不能当作法律政策。拒绝后的再次申请、无商品映射的历史记录走人工复核。
- 本机部署仅绑定 loopback。未建设面向公共 Host 的 OAuth 自动发现、分布式多节点运维、生产级限流或真实支付退款。Agent 不办理真实物流、换货、资金打款或已提交申请的取消。

## 复用与来源

上游 mall 及其 mall-admin、portal、MySQL 表与配套服务沿用 Apache-2.0 代码及许可证。项目交付的差异在 integrations/mall/bridge.patch 和 bridge.sql。构建按固定 SHA 获取并验证补丁。SDK、模型、前端库、DSH 均使用各自的许可证。原始参考链接见任务书第二十一节。

商城视觉使用 David Haz 的 React Bits 组件，保存在 `apps/web/src/ui/reactbits/`，各文件保留作者标注。[React Bits 上游许可证](https://github.com/DavidHDev/react-bits/blob/main/LICENSE.md)

前端 Live2D 虚拟客服基于 MIT 许可的 `l2d` 运行时（`apps/web/src/features/live2d/`）驱动，内置 Live2D 官方免费示例模型 `Haru` 与 `Hiyori`（自托管于 `apps/web/public/live2d/`，遵守 `apps/web/public/live2d/LIVE2D_LICENSE.md` 免费素材非商用学习/演示许可）。

[mall 固定提交](https://github.com/macrozheng/mall/commit/dcaa93b3150352e5044708d7211b5bed0af4509f) · [官方 MCP Python SDK v2](https://py.sdk.modelcontextprotocol.io/whats-new/) · [LangGraph 持久化](https://docs.langchain.com/oss/python/langgraph/persistence) · [DSH 官方实现](https://github.com/deepseek-ai/deepseek-harness) · [BGE 中文模型](https://huggingface.co/BAAI/bge-small-zh-v1.5) · [固定 ONNX 导出](https://huggingface.co/Xenova/bge-small-zh-v1.5/tree/75c43b069aac4d136ba6bc1122f995fedcfd2781)

## 当前客服扩展的阅读入口

- product_context.py/product_dialogue.py：推荐列表与当前商品分别保存，使用实际目录解析序号、规格和追问。product_context 图节点将商品页的上下文通过 MCP 核验后交给会话。
- assistant_tasks.py/tracking_dialogue.py/cart_dialogue.py：受控的常用业务入口。顾客选择只是提示，工具服务仍核验商店、会员和操作条件；不能把这些确定性流程当成模型正确率。
- features/chat/ChatServiceCase.tsx/service_cases.py：工单最近消息、历史分页、独立最新人工回复和版本更新。主输入框的人工留言调用受身份保护的原文消息接口；它不是模型工具执行，不进行订单或购物车操作。
- features/chat/Chat.tsx：Agent 输入与人工留言的接收方显式区分。待确认的人工留言保存原消息 ID，用户重试同一操作不会重复落库。商品页、订单页与商城导航共用同一真实 Agent 入口。
- 政策的品类、业务时钟、必要来源和提交前复核已更新，具体实现及当前证据见 POLICY_SCOPE.md。上述早期流转说明中的三条来源是普通检索路径，准备申请时另附必要的窗口、数量、金额和适用类别条款。

- ticket_inbox.py：按服务单创建时间与 UUID 分页，服务端状态统计、类型/正文检索和每次查询的主体隔离。页面使用新 inbox 接口，Agent 可使用 search_service_requests；旧数组列表仅用于兼容。详见 SERVICE_INBOX.md。

- model_context.py：只投影模型输入，保留原 MCP 事件；区分历史记忆与本轮读取。服务回复核对逻辑见 MODEL_RESPONSE_GROUNDING.md。item_request.py 仅将不相关字段的 null 归入默认值，办理相关枚举仍严格校验。当前模型配置与验证见 MODEL_QWEN35_SWITCH.md。

- after_sales_query.py / features/aftersales/SalesList.tsx / tracking_dialogue.py：分别分页查询商城申请与 PostgreSQL 办理任务，过期归类、同名商品核对及部分失败提示；通过 MCP 对接 Java /returns/page 与独立参考 /claim-window。迁移 018、商城索引和补丁升级见 AFTER_SALES_PAGINATION.md。

- service_dialogue.py：只解析完整的列表请求、列表序号和已选记录的简短追问；新商品与新问题回到 Agent 定位。service_choices / service_selected 分开保存，补充消息只用当前明确选择，不能由更早的 append 工具结果抢占。详见 SERVICE_CONTEXT.md。

- 可观测性、政策混合检索透视与交互式故障演练：
  - `policy.search_explained` 与 `GET /api/policy-explorer` / 前端 `/policy`（`PolicyExplorer.tsx`）：公开实时透视中文 Jieba 词项交集、本地 512 维 BGE ONNX 余弦相似度、RRF（k=60）融合得分、条款内容 SHA-256 与单次检索耗时。
  - `observability.py` 与 `GET /api/ops/{metrics,actions,traces/{chat}}` / `POST /api/ops/reconcile` / 前端 `/console`「运行监控」「行动账本」：直接聚合 PostgreSQL 行动账本状态分布、MCP 工具调用均值/P95 延迟与成功率、`model_context` 裁剪字节压缩率、共享模型预算，以及 DeepSeek-V3.2 v2 配对复核汇总，并支持按行动反查会话执行 Trace 与按需对账扫描。
  - `recovery_lab.py` 与 `POST /api/ops/recovery-lab/{scenario}` / 前端 `/console`「故障演练」：仅在操作员登录且 `LOCAL_SHOP_DEMO=1` 时启用，通过独立受控子进程（不放宽 `ROLE_KEYS["web"]` 凭据隔离边界）在隔离的 `QA` 合成订单上现场复现「回执丢失对账恢复」「内容指纹篡改/越权提交拦截」「双线程并发提交幂等锁」三类工程不变量。

