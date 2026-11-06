# 购物咨询与购物车对话修复（持续验证中）

## 问题与范围

顾客提供了真实失败：把“买点东西”当商品名；加入成功后仍声称未修改；要求移除却只查询购物车。这是意图、状态同步与事务回执缺失，不以工具调用成功或 job=DONE 视为业务完成。

本轮在原 WSL2 Ubuntu /mnt/d/AfterCare-Agent、codex/service-quality 工作，保留顾客购物车及现有数据；测试创建独立体验会员。Python 使用 uv run --locked，前端及 Git、Java 构建均在 WSL。

## 实现

- 模糊购买意愿进入分类选购，用实际商城三个分类的在售 SKU 示例辅助追问。商品名、预算、用途独立保存，支持中文预算及改换类别；不能把形容词、礼物用途或“东西”当成商品实体。
- 明确移除、改数量、加减数量、清空调用真实商城。多个规格先澄清，否定、咨询和没有匹配商品不写入；混合多目标先澄清。客服不是已经下单或付款。
- Java 在会员锁和数据库事务内写购物车与 ai_cart_command 回执。操作标识与请求绑定；CAS 保护新数量；同标识重试返回旧回执和当前车，不重新执行。旧 cart API 保持兼容。
- PostgreSQL 固定顾客授权的命令、会话与商品卡来源。工具只能消费已授权的命令；Agent 模型不能自行执行或复用旧修改。身份与商店隔离，原卡只能执行一次加入。
- 网页确认后从服务端恢复操作记录。响应丢失查询原操作，不能凭“数量恰好相同”断言成功。旧加入卡随后续购物车操作重新核对，已移除时不继续显示为当前已加入。
- 确定冲突保留为拒绝状态；未知结果保持待核对。未确认结果不能说已完成。

## 可复现与证据

运行前升级现有数据库：uv run --locked alembic upgrade head；uv run --locked python scripts/install-cart-schema.py。空 MySQL 初始化同时包含购物车命令表，aftercare up 自动执行幂等升级。Java 源更新后需复制 canonical AfterCareShop.java 至 .runtime/mall-src 对应 controller 路径、运行 scripts/build-mall.sh，并重建 portal 容器；不能只重启 Python。

- [修复前路由证据](../artifacts/conversation-repair/baseline-routing.json)
- [专项测试](../artifacts/conversation-repair/cart-tests.txt)
- [原有商品/服务专项](../artifacts/conversation-repair/existing-focused.txt)
- [真实浏览器报告与轨迹](../artifacts/conversation-repair/browser/result.json)
- [浏览器测试源码](../apps/web/tests/cart-dialogue-repair.mjs)
- [Java 构建记录](../artifacts/conversation-repair/java-build.txt)：Maven 成功后原脚本遇 WSL 绑定目录句柄失效；在新 WSL 进程执行 check-jar.py 已确认桥接类，再实际重建 portal 并运行商城事务测试。
- [生产前端构建](../artifacts/conversation-repair/web-build.txt)

手机结果是 WSL Chromium 的 390×844 视口，不是物理手机。正常购物车演示、双击、响应丢失、清空浏览器会话存储后恢复、聊天移除和回查均已实际执行。完整工程回归、公开语言评估、当前代码绑定在后续证据中补充，不能把本页解释为全项目上线验收。

## 公开对话研究

已实际拉取、逐文件 Git blob SHA-1 校验，并生成 SHA-256：
[来源清单和实测文件规模](../artifacts/conversation-repair/dialogue-sources.json)；
[复现下载脚本](../scripts/import-dialogue-research.py)。

1. [DialogueCSE 的 JDDC 样本](https://github.com/wangruicn/DialogueCSE)：固定 108da244237dad65b7acf86dbef2b62ad290c7f1，Apache-2.0。下载 train_data.txt.sample **1,000 行训练样本**，不是 1,000 个独立顾客，也不是取得完整 JDDC。每行包含上下文、标签及候选等多列，不把候选数当对话数。
2. [Chinese-Ambiguous-Reference](https://github.com/ygan/Chinese-Ambiguous-Reference)：固定 3fe3a42233571914ee4a5ccaec3f3af97966d9c9，MIT。实际 JSON **1,104 段记录、9,769 个 total_split 片段**。保留来源原注释，不伪装成商城业务成功标签。
3. [澄清策略论文](https://aclanthology.org/2024.sigdial-1.25/)比较直接追问与列出选项再追问。本轮采用真实候选辅助澄清；这是实现选择，不代表已经复制论文指标。
4. [JDDC 2.1](https://github.com/hrlinlp/jddc2.1)完整集需申请，未获取；不计入下载规模，也未擅自向作者发送申请。
5. ECD 原作者库已调研，但再分发许可未明确，本轮不纳入分发数据或声称已完成其评测。

原始外部数据位于忽略的 .cache/dialogue-corpora，不能作为商城库存、用户身份或本人的交易。仅选取无身份信息的短句并记录源索引；商城适配后的任务明确标为改写。真实模型运行、确定性路由/工程回归和公开原始数据规模分开报告。

## 接续

继续补新语言评估和失败轨迹，确认 API 新工具白名单与 DSH 发现一致，跑完整工程回归。已发现的测试问题（新 MCP 工具未同步网页白名单）已定位并修复，不以路由 404 当作权限校验通过。仍需保留原始失败、明确不支持的真实履约，不声称“完美”或达到 85%。

