# 服务记录全量查询（2026-11-07）

## 顾客和客服现在可以做什么

“我的客服”和客服控制台不再依赖最近 100 条的列表。可以按工单编号（含页面显示的前八位）、问题描述、公开历史沟通内容搜索，再按服务类型和处理状态过滤。控制台还可选择商店。状态标签的数量来自同一次服务端查询，而不是当前已加载的一页。

列表每次显示 20 条，可继续加载旧记录。选择记录或修改筛选不会清空右侧正在编辑的回复。手机端直接打开 /support 会先显示本人服务记录；发起咨询仍有独立按钮。查询条件写入页面地址，刷新后保留。

排序使用不可变的 created 和 UUID，新增留言不会把工单移到另一页。状态和总数仍按每次查询的当前状态计算，这不是跨多个请求冻结的数据库快照；有新记录或状态变化时可刷新列表。

## 接口与权限

- GET /api/ticket-inbox：当前登录顾客、当前商店。keyword、status、category、cursor、limit。
- GET /api/ops/ticket-inbox：受操作员角色保护，另有 shop、owner 过滤。当前操作员是已有的跨店运营角色。
- 新 MCP 工具 search_service_requests：同一个 Server 提供本人范围的全量查询；默认 10 条，最多 50 条，next_cursor 用于续查。工具数为 26。
- 返回 items、counts、total、next_cursor。每项带最近一条公开消息的 140 字摘要；需要完整内容时读取原服务单。既有 list_service_requests 保留最近 100 条的兼容返回类型，提示使用新工具查询完整记录。

游标记录创建时间、UUID 和查询范围指纹。查询条件或用户/商店改变时拒绝复用。指纹用于检测混用，不是身份凭证；身份权限始终来自已验证会话，SQL 必须带该范围。消息搜索不读取操作员内部备注。百分号和下划线按字面字符处理，不接受任意通配查询。

单次请求使用只读 REPEATABLE READ，保持该响应的统计与数据一致。设置 5 秒单语句超时，长查询提示缩小范围。迁移 017 为范围/时间排序和文本查询增加索引。pg_trgm 支持 LIKE/ILIKE 的 GIN 索引；短到无法提取 trigram 的查询仍可能扫描索引，不承诺任意关键词均为常数耗时。[PostgreSQL 官方说明](https://www.postgresql.org/docs/current/pgtrgm.html)

## 实际核验

[结果](../../artifacts/service-inbox/result.json)、[构建](../../artifacts/service-inbox/build.txt)、[顾客桌面](../../artifacts/service-inbox/customer-desktop.png)、[手机](../../artifacts/service-inbox/customer-mobile.png)、[客服筛选](../../artifacts/service-inbox/operator-filter.png)。

实际使用本机 demo6 现有的 107 条服务记录，全部分页加载且无重复；搜索最旧记录，查询时保留未发送回复。控制台读取到参考商店 95 条记录。新体验会员的一条独立服务单用于历史正文、字面特殊字符和跨会员隔离核验。没有修改 demo6 的业务记录。

同一次验证通过官方 MCP Client 发现 26 个工具，调用新接口连续读取两页且无交集。数据库实测 PostgreSQL 16.12、迁移 017。另经 DSH 官方 runProfile 实际发现 26 个工具，并对新接口执行两次只读分页调用，结果无重复，[DSH 轨迹](../../artifacts/service-inbox/dsh.json)。这是 MCP 协议与产品流程验证，不是 DSH 自主对话、模型效果评测或生产负载成绩。

运行入口：

```bash
# WSL Ubuntu，/mnt/d/AfterCare-Agent；运行中的现有商城环境
uv run --locked alembic upgrade head
(cd apps/web && npm run build)
bash scripts/services.sh stop
bash scripts/services.sh start
node apps/web/tests/service-inbox-demo.mjs
```

这个只读分页演示依赖本机现有 demo6 的 100 条以上工单；空环境不能把它当成独立的数据生成器或清洁重建验收。结果中的 107/95 是实际查询数量，不是预置规模指标。完整回归和付费模型评测本轮未重跑；正式新冻结集、当前 DSH 模型复演和完整清洁重建仍未完成。商城退货申请列表的 Java 接口分页仍待补齐，本次完成的是服务工单列表。


核验后仅调整了手机端头部密度、客服台的消息角色称谓及创建时间标注；最终生产构建和手机/客服截图已更新。此次未做整个应用的再验收。
