# 临时切换 Qwen3.5-4B（2026-11-07）

用户确认另一个项目正在使用硅基流动账号，并明确要求本项目先用 qwen3.5-4b。通过当前凭据调用 /models，实际返回的名称为 Qwen/Qwen3.5-4B。本工程 .env 与 .env.example 已改为该名称；仅修改 /mnt/d/AfterCare-Agent，未改其他项目。

保持原 LLM_BASE_URL、API key、2,200 次 / 6,000,000 token 累计预算和历史账本。MODEL_MIN_INTERVAL 当前为 30 秒。该设置只是本项目的排队间隔，不能承诺账号不会再限流；本次没有购买或增加额度。

## 兼容性处理

真实 Function Calling 预检通过：[结果](../../artifacts/model-context/qwen35-preflight.json)。

首次 JSON 对话得到结构化内容，但不使用的 service_category 为 null，旧 ItemRequest 校验报错。现在仅对不相关字段的 null 使用原默认值；intent=service 时 category 仍必须有效，intent=draft 时 reason_code 仍必须有效。未提供原因时保留空值，仍会要求补充，不自动代填原因。

[两个针对性校验](../../artifacts/model-context/qwen35-nullable-checks.txt) 与 [修复后的真实 JSON 模式](../../artifacts/model-context/qwen35-json-fixed.json) 通过。后者正确识别“先不要办理，只了解条件”为 consult。

初次 JSON 校验失败导致切换步骤尚未执行，随后误启动了一次预期用于新模型的开发脚本；实际仍用了 Qwen3-8B，产生 2 次供应商尝试并遇到限流。记录保留在 MODEL_RESPONSE_GROUNDING.md，未删除或重置用量。付费开发脚本现要求 --expect-model，配置不符会在任何请求前退出。

## 真实运行结果

服务重载后，使用新体验会员模拟购买一件鼠标并提货，通过 /api/messages 入队到实际运行中的 worker，问“这件商品能退吗？只核对条件，不要生成申请”。

[worker 结果](../../artifacts/model-context/qwen35-worker.json)、[完整事件](../../artifacts/model-context/qwen35-worker-trace.json)：

- 实际供应商模型为 Qwen/Qwen3.5-4B，1 次模型请求，供应商返回 351 token。
- 通过 MCP 调用了 check_return_eligibility 与 search_after_sales_policy。
- 回复使用商城查得的规格、1 件、68.00 元参考金额和政策引用。
- 新退货方案数为 0，符合只咨询的请求。
- 购物是本机模拟结算；本次没有申请退货、商家审批或资金退款。

这是一条实际工作队列的咨询核验，不是新模型的完整 Agent 准确率。旧 25/48、26/48、DSH 对话及基线报告保留其原模型与提交。当前 Qwen3.5-4B 的新冻结集、同条件配对与 DSH 模型驱动复验均 not_run。

## 启停与复现

WSL2 Ubuntu，项目 /mnt/d/AfterCare-Agent。Windows 浏览器入口 http://localhost:8780/。

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
uv run --locked aftercare up --backend mall
# 可选：单条真实模型咨询；会消耗现有模型预算并创建隔离体验会员和模拟订单
uv run --locked python scripts/verify-model-worker.py
# 停止并保留数据
uv run --locked aftercare down
```

脚本显式检查模型名称，配置不符就退出。当前库版本、工具数量与此前 WSL 工具版本保持不变；本轮没有升级 Python/npm 依赖。


## 后续实际开发场景

在源码 81f1b04 上完成三轮服务对话：7 次 Qwen/Qwen3.5-4B 调用，39,317 token；耳机原回复、费用追问和改问台灯均读取正确记录。见 [服务上下文](SERVICE_CONTEXT.md) 和原始事件。该结果不替代新冻结集或基线，原预算保持不变。
