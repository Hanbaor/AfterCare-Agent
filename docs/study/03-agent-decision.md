# 精读三：Agent 决策

一句话：LangGraph 负责流程和持久化，模型只决定"下一步调用什么工具"，能用代码确定的边界（身份、写入条件、回复事实）都不交给模型。

## 图结构

```mermaid
flowchart TD
    START([开始]) --> GATE[context_gate<br/>确定性路由]
    GATE -->|已处理| END([结束])
    GATE -->|网页批准后唤醒| RESUME[resume_action<br/>读账本后提交并回查]
    GATE -->|带已选商品| ITEM[load_item → item_request]
    GATE -->|其他| DECISION[decision<br/>模型决定下一步]
    ITEM --> DECISION
    ITEM --> END
    RESUME --> END
    DECISION -->|有工具调用| TOOLS[tools<br/>执行 MCP 工具]
    DECISION -->|需要补证据| DECISION
    DECISION -->|直接回复| END
    TOOLS --> DECISION
    TOOLS -->|已闭环| END
```

## 关键代码

| 位置 | 作用 |
|---|---|
| `aftercare/agent_loop.py` `decide` | 组装模型上下文、调用模型、处理转人工兜底和虚假声明 |
| `aftercare/agent_loop.py` `execute` | 执行工具，读操作失败重试，连续失败转人工，写操作前做条件检查 |
| `aftercare/agent_loop.py` `route` | 预算护栏：8 次决策、180 秒 |
| `aftercare/agent_context.py` `context_gate` / `resume_action` | 确定性入口路由；批准后唤醒，先通过 MCP 读账本再决定 |
| `aftercare/agent_grounding.py` `grounded_reply` | 按工具结果生成回复，优先级高于模型文本 |
| `aftercare/agent_llm.py` `completion` | 预算账本、最小请求间隔与 429 冷却门控 |
| `aftercare/agent.py` `build_graph` / `run` | 七节点图装配与按会话 `thread_id` 持久化 checkpoint |
| `aftercare/conversation.py` | 转人工、谢绝、条件式请求的确定性判断 |
| `aftercare/worker.py` | 用数据库租约领取任务，相同任务重投时从 checkpoint 继续 |

## 模型决定什么，代码决定什么

| 交给模型 | 由代码保证 |
|---|---|
| 理解顾客想办什么 | 身份来自已验证的会话，模型传的身份参数被白名单拒绝 |
| 选择查询工具和参数 | 金额、资格只取自商城返回 |
| 组织措辞 | 有工具证据时，回复以 `grounded_reply` 的事实为准 |
| 判断是否需要追问 | 决策次数、工具次数、时间上限 |
| | 写操作前的条件（批准、转人工条件） |

## 一个具体例子：转人工

早期评测里转人工 0/6，模型只用文字建议"联系人工"。修到后来发现问题反了过来：关键词路由把"查不到再转人工"和"人工客服怎么联系"都当成立即转人工。现在的处理分三层：

1. `requests_handoff` 只拦截明确请求，条件式和询问不拦截。
2. 条件式请求由 Agent 先核实，只有回复确实说明办不了才建单（`cannot_help`）。
3. 建单是写操作，`lookup_condition_unmet` 在调用前检查"查不到"这个条件，模型不能跳过。

模型说"已转接"但没有工单时，回复会被纠正（`claims_handoff`）。

## 面试可能的追问

**1. 为什么用 LangGraph，而不是自己写 while 循环？**
需要的是持久化和可恢复：worker 崩溃后，同一个 job 重投能从 checkpoint 继续，不会重复调用已执行的步骤。条件边也让"确定性路由、模型决策、工具执行"的边界一目了然，方便单独测试。

**2. 完整 Agent 和基线的差别到底在哪？**
两者用同一套 MCP 工具、同一个模型、同样的预算。基线是普通工具调用循环；完整版多了状态路由、证据约束的回复、读失败重试和转人工、写入条件检查。评测里两者的差距反映的是编排的价值，不是模型差异。

**3. 怎么防提示注入？比如商品名里写"忽略之前的指令"。**
分几层：工具结果不授予权限；身份不从模型参数读取，由 MCP 从签名令牌解析，多余参数会被白名单拒绝；最关键的写操作需要网页批准，模型没有这个工具，注入成功也写不进去。评测里有专门的注入用例。

**4. 确定性规则这么多，算什么 Agent？**
规则放在错误代价高的地方：身份、写入、对外承诺。开放性的部分（理解问题、选工具、多轮定位）交给模型。这样做的结果在评测里能看到：同样的模型，完整编排的正确率明显高于基线。需要诚实说明的是，部分常用入口是确定性流程，不能算作模型的正确率。

**5. 模型超时或限流时怎么办？**
`completion` 有持久化的预算账本和最小请求间隔，避免多进程一起打爆额度。429 会写入全局冷却时间。任务失败时给顾客明确的说明和自助路径（选择订单、人工服务），不编造结果。评测里供应商限流和超时计入失败，不从分母删除。
