# 模型上下文与服务答复核对（2026-11-07）

## 改动

model_context.py 只处理发给模型的视图，MCP 原始结果、数据库、事件账本和网页证据保留原样。

- 同一结果在工具消息中已经出现时，不再复制到系统记忆；结果身份按内容规范化，不能只按工具名去重。
- 去除 trace_id、内容哈希、重复审计步骤等模型无需使用的字段；条款正文、版本、金额、资格、业务引用、状态继续保留。JSON Schema 的字段名和约束不删除，仅去除展示标题和 examples。
- 服务消息使用最近六条窗口，另外保留独立查询到的最新客服回复，并标记不是完整历史。旧回合结果明确标为需要重新核对；过大的记忆只能作为定位引用，不能当作当前业务事实。
- 记录每次实际构造的请求字节数和去重数量。full_result_request_bytes 是“完整记录重复放入请求”的对照体积，不是旧版本实际 token 消耗，不能据此报告真实 token 节省率。

服务查询为空时，完整 Agent 最多额外读取一次本人近期候选，并记录原条件和放宽过程。候选不等于满足原条件；不会扩大会员或商店权限。

对已经取得服务候选或当前工单上下文的回答，增加发布前核对：模型明确提到某个已知工单引用时，先通过 MCP 读取该记录的公开回复；缺少详情则最多请求模型补一次读取，仍未定位时交给顾客选择。顾客在聊天卡中点“查看回复”直接读取本人记录，不需要填写内部 UUID。已读取的服务回复由可信结果生成，模型文字不会覆盖该工单的实际公开回复。

这项保护不证明模型总能选对工单，也不覆盖所有自由表达。不存在候选、多个事项同时处理、缺失资料等仍需要继续改进和正式评测。

## 本次实际发现与处理

| 实际记录 | 结果 | 说明 |
| --- | --- | --- |
| [首次真实开发对话](../../artifacts/model-context/service-probe-20261107T132633Z.json) | failed | Qwen3-8B 把长句当关键词，且错误指定 COMPLAINT；空结果后直接答没有记录，后续触发 TPM 限流 |
| [查询修复后的对话](../../artifacts/model-context/service-probe-20261107T133350Z.json) | failed | 找到记录但不读取详情，且将耳机处理建议用于台灯；保留原始回复 |
| [发布前核对后的对话](../../artifacts/model-context/service-probe-20261107T134005Z.json) | failed / 部分完成 | 第一轮已通过实际详情读取正确答复；第二轮被本地等待边界拦截，第三轮未运行 |
| [继续未完成部分](../../artifacts/model-context/service-resume-20261107T134924Z.json) | failed | 真实供应商 TPM 限流，停止该批次 |
| [模型切换未完成时误启动的旧模型验证](../../artifacts/model-context/service-probe-20261107T140942Z.json) | failed | 错误在依赖步骤完成前启动，仍用了 Qwen3-8B；2 次供应商尝试（1 次成功、1 次限流），未删除用量 |
| [受控工程回放](../../artifacts/model-context/grounding-replay.json) | passed | 两段记录下来的模型回复，加一段合成的“已免费修好”断言；用真实 MCP 回查对应记录，未将错误文本发布为工单答复。0 次模型调用 |
| [聊天候选卡与选择](../../artifacts/model-context/service-ui.json) | passed | 初始列表事件是实际 MCP 查询结果的 UI 回放，点击后由真实 worker/MCP 读选中的记录。0 次模型调用 |
| [上下文保护检查](../../artifacts/model-context/projection-checks.txt) | passed | 三项针对性检查：事实与条款保留、精确结果去重、Schema 字段/约束保留 |

首个页面验证遇到 Web 工具入口未允许 search_service_requests（MCP Server 已有该工具），已补齐允许列表后通过。初次页面结果保留为 service-ui-initial.json。

本地请求间隔由 8 秒调整到 30 秒，单次队列可等待 35 秒，避免约 30.2 秒的等待被旧 30 秒边界误判。上下文太大现在单独报告 MODEL_CONTEXT_LIMIT，不再等同于累计预算耗尽。间隔不代表供应商一定不会限流。

供应商说明限流定义在账户层面；用户确认另一个项目也在使用该账号，随后明确要求本项目暂用 Qwen3.5-4B。没有调整其他项目，也没有提高、重置本项目 2,200 次 / 6,000,000 token 的累计预算。[供应商限流说明](https://docs.siliconflow.cn/docs/userguide/faqs/rate-limit-and-upgradation)

## 使用及后续

真实开发脚本现在必须显式指定期望模型，配置不符时在发请求前退出：

```bash
uv run --locked python scripts/probe-live-service-dialogue.py --expect-model Qwen/Qwen3.5-4B
# 继续已有未完成记录时也必须指定模型；不自动反复重跑
uv run --locked python scripts/resume-live-service-dialogue.py artifacts/model-context/service-probe-20261107T134005Z.json --expect-model Qwen/Qwen3.5-4B
```

首个脚本最多 12 次模型调用，续验最多 6 次，且共同受原项目预算约束。正式新冻结集、同条件基线、当前模型 DSH 自主对话仍未完成。这些开发记录不替代旧 25/48，也不是新的 85% 成绩。当前模型切换的具体证据见 MODEL_QWEN35_SWITCH.md。

