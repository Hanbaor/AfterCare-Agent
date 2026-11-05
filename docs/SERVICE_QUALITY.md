# 服务质量修复与服务范围扩展

2026-11-05，基于顾客实际反馈。本批次验证结束。通过项和仍未达到的条件见下表；不宣称项目已经完美或可直接公开上线。

## 事故核查

会话记录显示：鼠标订单查询返回空列表，后续模型请求失败（旧 Worker 仅记录 ExceptionGroup）；顾客看到笼统失败。耳机的申请 9000010020 已落入 mall，回查原始状态 0，即待商家审核。网页批准发生在提交之前，没有证据表明绕过确认；最终聊天却使用旧方案状态再次要求提交。保留原记录，不擅自更改商城申请。

## 官方资料与产品决策

- [小米申请售后](https://www.mi.com/service/salesupport/apply)：区分申请、商家审核、商品返回及后续处理；本项目显式说明登记不等于退款。
- [京东帮助中心](https://help.jd.com/user/issue/942-4605.html)：分别组织订单、配送、发票、退换修及服务单查询。借鉴入口和服务记录结构，未复制其业务代码。
- [消费者权益保护法](https://www.samr.gov.cn/zw/zfxxgk/fdzdgknr/fgs/art/2023/art_0a323e046fba43f0b6e9e977f1e8d5fc.html)第 25 条：无理由退货有适用范围及商品完好要求。“不想要了”不是自动拒绝理由。本项目规则仍是版本化演示商家规则；明确不诚实表述触发人工核查，不构成欺诈认定。

范围：增加维修、换货、订单、配送、发票咨询及投诉的真实服务工单、顾客补充、客服公开回复与并发控制。没有外部系统支撑的换货出库、修理、开票、快递轨迹和资金退款不可报告已执行。既有退货申请仍由 MCP + Bridge 创建。

## 实施顺序

1. 可信状态回答、失败分类与持续人工核查约束。
2. 服务工单双向会话、类型与处理结论。
3. 商城/聊天入口、手机适配、操作员处理界面。
4. 隔离集成、真实模型小场景、页面与重启恢复验证；记录代码提交和实际结果。

关键词升级核查只是可解释的最低限度保护，不能宣称已具备生产反欺诈。上线前仍需商家审核制度、真实支付/物流对账、身份运营、安全测试及负载/运维验证。

首次核心回归：18 passed（23.67 秒），日志 artifacts/service-core-tests.txt。包含真实 MCP/数据库与两种后端；图测试的模型决策使用脚本，不记为真实模型验证。

前端：五个宽度（360/390/430/768/1366）的溢出检查、真实 API 创建与补充、操作员回复、刷新恢复、内部备注隔离、发送失败保留输入及重试已通过。证据 artifacts/service-ui/result.json 与截图。仅手机浏览器模拟，未测试物理手机。

真实模型首轮：维修、退货确认及提交后追问通过；风险门控由确定性程序和 MCP 实现并通过。空结果用例失败：模型把不存在的长名称提炼为“鼠标”，实际有匹配订单，随后又错误说未找到。保留 artifacts/service-live-first。改进搜索结果回答与参数审计；空结果复测明确完整关键词，断言仍要求空结果且零申请。

## 本批次最终验收

业务代码提交：`e0dc59fd1164e9a2da7710549cdd4fdb2e42afc0`。诊断工具随后修复了历史“必须恰好 11 个工具”的检查，改为核对 14 个必要工具是否齐全。依赖、政策和 QA 生成器哈希见 [运行清单](../artifacts/service-manifest.json)。原任务书与仓库 SPEC 的 SHA-256 一致，已完整阅读；新增服务范围依据后续用户指示，保留原整项退货与可信确认规则。

| 项目 | 状态 | 实际证据与范围 |
| --- | --- | --- |
| WSL、锁文件同步、迁移、服务健康 | passed | 本机 Ubuntu WSL2，迁移 009，14 个必要工具，`uv sync --locked`。[环境](../artifacts/service-environment.json)、[同步](../artifacts/service-sync.txt)、[doctor](../artifacts/service-doctor.txt) |
| 后端完整回归 | passed | **50 passed / 208.30 秒**；含两后端归属、批准、并发、响应丢失、重启恢复及新服务工单。[完整结果](../artifacts/service-regression.txt) |
| 服务质量专项 | passed | 21 passed，明确风险、否认/普通不喜欢反例、旧批准失效、换原因仍受核查约束、已提交后不声称阻止提交、工单双向消息与版本冲突。[结果](../artifacts/service-core-tests.txt)、[用例](../tests/test_service_quality.py) |
| 真实模型定向场景 | passed | 维修受理、正常退货及提交后追问、无匹配查询三类使用真实 Qwen；风险入口另由程序门控与真实 MCP 验证。合计 4 个定向场景通过，**不是 48 任务评测**。[报告](../artifacts/service-live/report.json)、[实际轨迹](../artifacts/service-live/) |
| 顾客与客服页面 | passed | 创建、补充、操作员公开回复、内部备注隔离、刷新、发送失败保留输入与重试；五种宽度无横向溢出；旧表单风险场景不崩溃、不提供确认链接。[浏览器证据](../artifacts/service-ui/result.json)、[顾客手机页](../artifacts/service-ui/customer-reply-mobile.png)、[客服页](../artifacts/service-ui/operator-desktop.png) |
| 新工单重启恢复 | passed | 4 条消息与已登记申请重启前后可见内容完全一致；保留规范化快照哈希。[重启证据](../artifacts/service-restart.json) |
| 前端生产构建 | passed | TypeScript 与 Vite 构建成功，Node/npm 全部在 WSL 执行。[构建日志](../artifacts/service-web-build.txt) |
| 官方 DSH 脚本互操作 | passed | 发现 14 工具，旧版本/未批准拒绝、可信批准、商城提交、新 Host 回查、投诉服务单。脚本选择工具，没有模型调用。[DSH 结果](../artifacts/service-dsh-scripted.json) |
| DSH 真实模型、有人辅助 | passed | 申请 `9000010045` 已登记并回查为待商家审核；当前成功样本用了 **2 次额外续办提示**。MySQL 仅一条申请，查询参数和最终答复与商城一致。[真实会话](../artifacts/service-dsh-native.json)、[独立回查](../artifacts/service-dsh-receipt-audit.json) |
| DSH 本轮自主办结 | failed | 模型多次只说“将办理”，未直接执行。三次前序失败分别保留：[首轮](../artifacts/service-dsh-native-first.json)、[第二轮](../artifacts/service-dsh-native-second.json)、[第三轮](../artifacts/service-dsh-native-third.json)。有人续办成功不能冲抵这一失败。 |
| 当前代码完整 48 任务、两组配对评测 | not_run | 历史成绩与失败保留于既有报告；本次小样本不能证明达到 85%。下一轮应另设未用于调试的保留集。 |
| 物理手机、当前版本完整 Windows 浏览器回归 | not_run | 手机为 WSL Chromium 模拟；Windows 仅额外核验 localhost 页面的 HTTP 200。 |
| 真实换修履约、支付退款、发票与快递接口 | not_run | 本轮只完成这些诉求的真实受理、沟通和状态记录，未接入对应履约服务。 |
| 生产安全、容量、运营与公开上线验收 | not_run | 当前是本机演示工程，不具备生产上线完成结论。 |

DSH 锁定依赖进入 WSL Linux 缓存后，本次两个脚本 Host 的工具发现耗时为 995 ms、780 ms。这是本机温启动测量，不是互联网延迟、吞吐或模型办理耗时。

真实模型定向场景本轮总账本由 1271/4160749 增至 1275/4166617（attempts/tokens）；全程沿用 project-v1，未重置或自动扩大额度。DSH 的请求另计入同一个总账本。诊断曾因旧的 11 工具断言误报失败，修复前输出保留于 [诊断首次结果](../artifacts/service-doctor-first.txt)。

## 下一步与未解决问题

优先解决 DSH 的跨步骤执行和整个 Agent 的超时、澄清与新保留集效果；不能用工单全转人工来抬高业务办成率。服务产品还需要附件证据、客服指派与通知、可审计的商家规则/人工核查制度，以及换修、发票、支付和物流的真实对接。关键词升级规则覆盖有限，不保证识别所有不诚实意图。规模数据仍不等于真实生产流量或生产验收。

运行、账号获取、逐步演示和代码导读见 [服务演示指南](SERVICE_GUIDE.md)。本次没有推送远程或发布公网服务，没有建立“全部验收完成”的版本标签。
