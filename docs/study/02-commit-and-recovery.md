# 精读二：提交与恢复

一句话：Java 事务已提交但 HTTP 回执丢失时，系统不知道结果，所以不能重发新请求，而是**按原 operation 去商城找回原申请**，重启后也能继续。

## 时序：回执丢失

```mermaid
sequenceDiagram
    participant M as MCP 服务
    participant P as PostgreSQL 行动账本
    participant J as Java Bridge
    participant D as MySQL

    M->>P: 领取执行权 SUBMITTING，租约 30 秒，attempts+1
    M->>J: POST /returns (operation_id = action_ref)
    J->>D: 事务：写申请 + 写 operation 记录 + 提交
    J--xM: 回执丢失（连接断开）
    M->>P: 状态记为 UNKNOWN，不声称成功
    Note over M: 进程崩溃或重启也没关系，状态在 PostgreSQL 里
    loop reconcile 循环
        M->>P: 取 SUBMITTING/UNKNOWN 且租约已过期的行动
        M->>J: GET /operations/{operation_id}
        J-->>M: 原申请编号
    end
    M->>J: 回查申请，核对商品项和申请号
    M->>P: SUCCEEDED + 申请编号
```

## 关键代码

| 位置 | 作用 |
|---|---|
| `aftercare/actions.py:159` `commit` | 先在 PostgreSQL 事务里领取执行权，事务提交后才访问商城 |
| `aftercare/actions.py:192-195` | 写 `SUBMITTING` 和 30 秒租约，防止并发重复发送 |
| `aftercare/actions.py:200-205` | 状态未决时先查 `shop.operation(ref)`，查到就不再发送 |
| `aftercare/actions.py:209-210` | 查不到时重新校验，再用**同一个** operation 发送 |
| `aftercare/actions.py:227-233` | 网络和解析异常一律归为 `UNKNOWN` |
| `aftercare/actions.py:238-245` | 尝试 3 次仍未知，转 `NEEDS_REVIEW` 并建人工工单 |
| `aftercare/mcp_service.py:50-67` | 后台 `reconcile` 循环扫描未决行动 |
| `integrations/mall/bridge.patch:192-224` | Java 事务：锁会员和商品项，同键同内容回放，同键不同内容拒绝 |
| `tests/test_recovery.py` | 真实断开 HTTP 响应并重启服务的验收 |

## 三份状态各管什么

| 存储 | 回答的问题 |
|---|---|
| LangGraph checkpoint | 图运行到哪一步 |
| PostgreSQL 行动账本 | 哪项写入已获授权、可能已经发出 |
| MySQL `ai_return_operation` | 商城事务是否真的创建过申请 |

回执丢失时三者会暂时不一致，恢复逻辑以商城记录为准。

## 这个测试为什么可信

`test_response_loss_restart` 没有 mock 商城。它在 MCP 和 Java 之间放了一个真实代理，请求转发成功、拿到真实申请号之后直接关闭连接，然后断言：

1. 提交返回 `UNKNOWN`，不是成功。
2. `receipts` 长度为 1，证明故障确实发生在商城提交之后。
3. worker 进程号变化，证明确实重启过。
4. 重启后状态变为 `SUCCEEDED`，申请号等于被丢弃的那个回执。
5. MySQL 中该订单的申请数量是 1。

## 面试可能的追问

**1. 为什么不直接重试？HTTP 重试加幂等键不就够了？**
幂等键是基础，但还不够。重试前要先查原操作：如果商城已成功，再发一次虽然不会重复写入，但会多走一遍校验，而此时商品状态已经变了（已有申请），校验会失败，结果被误判成失败。所以顺序是先查、查不到才用同一键重发。

**2. 查不到 operation，能说明事务没提交吗？**
不能，事务可能还在进行中。所以代码注释写明缺失可能是在途事务，重发前重新校验，并继续用原键。Java 侧按 operation 锁定和判重，即使两次请求撞在一起，也只会产生一笔申请。

**3. 同一个 operation 两次请求内容不同怎么办？**
Java 比较 `payload_hash`：内容相同回放原申请，不同则拒绝（`PAYLOAD_CONFLICT`）。Python 侧把这个错误归为 `UNKNOWN`，不会当成普通拒绝，因为它意味着有异常情况，要靠回查或人工核对。

**4. 为什么用 PostgreSQL 做锁和队列，不用 Redis 或 MQ？**
行动状态和租约本来就在 PostgreSQL，放一起可以在同一事务里更新，少一个组件也少一种一致性问题。代价是单会员写入串行、吞吐有限，这个项目优先验证的是跨入口幂等，不是高并发。

**5. 租约 30 秒，如果商城调用超过 30 秒呢？**
另一个进程可能接手并再次查询或发送，但因为用同一 operation，Java 不会重复创建申请，最坏情况只是多一次无害的查询或回放。租约的作用是减少重复工作，真正的防重复保证来自 Java 事务。
