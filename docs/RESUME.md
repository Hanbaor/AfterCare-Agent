# 简历事实表

最新商城导航、手机适配、规模数据与验收结果见[大规模数据交付](DATA_SCALE.md)。

本项目由项目所有者提供业务目标、任务书、本机环境与获授权模型配置，Codex 在该 WSL2 环境辅助编写、调试和验证。个人简历中应结合自己实际阅读、复现、修改和能讲解的部分描述贡献。

| 可以核对的事实 | 证据 |
| --- | --- |
| 项目自建 Python 售后编排、MCP 业务工具、可信确认、行动账本、恢复、政策检索、独立参考商店、React 工作区及评测驱动。 | [核心代码导读](ENGINEERING.md)、Git 增量历史 |
| Java Bridge 在固定的 mall-portal 上新增归属校验、整项金额、事务幂等和结果回查。原生创建与订单详情入口得到阻断。 | [受控补丁](../integrations/mall/bridge.patch)、[SQL](../integrations/mall/bridge.sql)、[事务测试](../tests/test_bridge.py) |
| Qwen/Qwen3-8B 在真实顾客对话中产生方案。独立顾客通过网页确认后，申请 700110 在 MySQL 中登记，数量 3、参考金额 147.00 元。 | [浏览器与模型闭环](../artifacts/real-agent-ui.json)、[确认页](../artifacts/screens/verified.png) |
| 同一套 11 个 MCP 工具可用于自建 Host 与官方 DSH。DSH headless 的两个真实模型会话分别准备、回查和提交申请 700095。 | [DSH 审计](../artifacts/dsh-native.json)、[跨进程互操作](../artifacts/dsh-interoperability.json) |
| 注入 Java 已提交但 HTTP 回执丢失，并重启服务，按原 operation 找回原申请。测试订单在 MySQL 中只有一条申请。 | [恢复证据](../artifacts/critical-suite.txt)、[checkpoint 前退出证据](../artifacts/checkpoint-crash.txt) |
| 实际生成 6 名测试会员、24 个 SKU、120 笔订单、162 个明细及 30 笔种子售后。12 份原创政策展开为两个商店的 24 条向量与词法索引。 | [数据卡](../data/DATASET_CARD.md)、[种子清单](../data/manifests/demo.json) |
| 48 个自建任务。冻结集每版本两轮共 48 次，完整版本正确处理 25/48，基线 7/48。应产生申请的任务分别办成 9/14、1/14。人工交接类别两组均 0/6。 | [评测报告](EVALUATION.md)、[逐项原始结果](../artifacts/evals/paired/) |

## 可用于面试的表述

在 WSL2 中实现了一个通过 MCP 调用商城售后接口的中文 Agent。顾客必须批准具体版本，执行层再以固定操作编号创建整项退货申请。通过真实断连与重启测试，验证商城提交成功但回执丢失后仍能找回原申请。同一服务还通过了官方 DSH 的跨会话调用和独立参考后端的契约验证。

## 复用边界与讲解题

mall、mall-admin、Spring Boot、LangGraph、官方 MCP SDK、DSH、React、BGE 与数据库均是上游组件。项目改造和评测范围见[来源与设计取舍](ENGINEERING.md)。业务场景全部为合成，没有真实企业交易或支付打款。

可以现场演示一次真实申请，再回答三个问题：为什么 checkpoint 不能替代业务操作表？批准过期后为什么仍能核对原申请？为什么脚本能创建人工工单，而真实模型在交接题仍可能失败？部署规模、真实企业生产流量和 85% 成功率均无本项目证据。

新版另有与 mall 商品目录对接的首页和商品详情，以及订单明细内嵌客服。商品资格、数量和整项金额通过登录会员范围的 MCP 调用回读。[新版验收](STOREFRONT.md)

当前版可展示从真实库存、购物袋、模拟下单、提货到顾客确认退货的过程。单条顾客消息产生 2 件合计 102 元的方案，申请编号 700155。单独的人工填写路径 0 模型调用完成申请 700197。页面实测和限流阻塞按版本记录。[新版事实与边界](SHOPPING.md)
