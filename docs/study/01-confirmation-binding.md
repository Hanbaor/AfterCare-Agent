# 精读一：确认与版本绑定

一句话：Agent 只能生成方案，写入商城前必须有顾客在可信网页上对**这一版内容**的批准，内容一变，批准就作废。

## 时序

```mermaid
sequenceDiagram
    participant C as 顾客浏览器
    participant A as Agent (worker)
    participant M as MCP 服务
    participant P as PostgreSQL 行动账本
    participant S as 商城

    C->>A: "这副耳机右边没声音，帮我退了"
    A->>M: prepare_return_application(item, reason)
    M->>P: 锁 guard(shop, member, item)
    M->>S: quote(item) 取资格、数量、金额
    M->>P: 写 action：version, hash, WAITING_APPROVAL, 15 分钟有效
    M-->>A: action_ref, confirmation_url
    A-->>C: 方案卡（只读，不能批准）
    C->>M: GET /api/confirm/{ref}（服务端重读方案）
    C->>M: POST /api/confirm/{ref} {version, hash, approve}
    M->>P: 比对 hash 与 version，写 approved_by/hash/version
    C->>M: commit_return_application(ref)
    M->>P: 再次比对 (owner, hash, version)
    M->>S: 重新核验后提交
```

## 关键代码

| 位置 | 作用 |
|---|---|
| `aftercare/actions.py:56` `prepare` | 在 `guard` 行上加锁，串行化同一会员同一商品的方案生成 |
| `aftercare/actions.py:98` | 对完整方案（含政策来源）做 SHA-256，得到内容哈希 |
| `aftercare/actions.py:104-109` | 内容相同且未过期就复用原方案，否则旧版置为 `SUPERSEDED` |
| `aftercare/actions.py:120` `decide` | 批准时比对客户端带回的 `hash` 和 `version`，记录批准人与批准内容 |
| `aftercare/actions.py:184-189` | 提交时比对 `(approved_by, approved_hash, approved_version)` 与当前行 |
| `aftercare/actions.py:42-47` | 读取时把已过期的方案标成 `EXPIRED` |
| `aftercare/mcp_service.py` | 27 个工具里没有"批准"工具，模型没有批准的手段 |
| `apps/web/src/features/aftersales/ReturnConfirmation.tsx` | 可信确认页，从服务端读方案，不信任聊天内容 |

## 状态机

`WAITING_APPROVAL` → `APPROVED` → `SUBMITTING` → `SUCCEEDED`。分支：`SUPERSEDED`（被新版替代）、`EXPIRED`（超时）、`CANCELLED`（顾客撤销）、`REJECTED`（提交前复核未通过）、`UNKNOWN` 和 `NEEDS_REVIEW`（结果未知，见精读二）。

## 面试可能的追问

**1. 为什么要内容哈希，有 version 不够吗？**
version 只说明第几版，不说明内容是什么。哈希把批准和具体内容绑死：页面打开后方案若被替换，客户端带回的旧哈希对不上，`decide` 直接拒绝。提交时再比一次，防止批准之后行内容被改。

**2. 顾客在聊天里说"我同意"，为什么不算批准？**
批准只有一个入口：带登录态和 CSRF 的 `POST /api/confirm/{ref}`。MCP 工具集里没有批准工具，所以模型即使被提示注入，也没有调用路径。`commit` 在状态不是 `APPROVED` 时返回 `APPROVAL_REQUIRED`。

**3. 批准之后商城价格变了怎么办？**
批准不等于最终放行。提交前 `validate_sources` 用实时 quote 重新核对规则和来源，Java 侧事务里还会再查资格、数量和金额。不一致时状态变为 `REJECTED`，不写入商城，顾客需要重新确认新方案。评测里的 `change_price`、`change_rule` 故障专门覆盖这条路径。

**4. 两个请求同时生成方案，会产生两个有效方案吗？**
不会。`prepare` 先 `INSERT ... ON CONFLICT DO NOTHING` 占位 `guard`，再 `SELECT ... FOR UPDATE`，同一 `(shop, member, item)` 的请求串行执行。后到的请求读到前一个结果，内容相同就直接复用。代价是同一会员同一商品的并发度为 1，这里优先保证一致性。

**5. 为什么 15 分钟过期？过期后会发生什么？**
方案里的金额和资格是时点事实，放太久就不可信了。过期在读取时惰性标记（`owned` 加锁读取时写 `EXPIRED`），不需要定时任务。过期后 `commit` 返回 `APPROVAL_EXPIRED`，只能重新生成一版并重新确认。
