# 售后申请与办理任务的全量查询

2026-11-07，当前分支 codex/service-quality。源码提交 36b0c9e576bedcdd650b75b10472d6e378a6db89；[证据清单](../../artifacts/after-sales-pages/manifest.json) 记录环境、数据与预算快照。本轮只核验新增查询和页面路径，未重新执行整套工程回归或付费模型评测。

## 顾客现在可以做什么

打开 [退款 / 售后](http://localhost:8780/returns)，在「商城申请」查看已经登记的申请，在「办理任务」查看待确认、结果待核对和已结束的方案。「人工服务记录」进入已有的完整服务单列表。

- 商品名称、申请编号、订单号可以检索全部本人记录，支持状态筛选及继续加载；刷新保留查询条件。
- 过期确认归入已结束。UNKNOWN / SUBMITTING / NEEDS_REVIEW 保留原操作并提示核对，不能当成未提交而重新办理。
- 卡片显示真实商品规格、数量、登记时间和订单号。旧申请缺少商品项映射时不编造规格、数量；参考后端没有创建时间，因此该字段为空。
- 聊天中查询售后时，优先展示待确认及未决任务，再展示商城记录；卡片补充规格、数量、申请号和日期，方便区分同名商品。部分读取失败时明确提示，不能把失败说成没有申请。

申请登记、商家处理完成与退款到账仍然是不同阶段。此功能没有新增退款打款、申请撤销或真实物流能力。

## 实现与兼容

新增 MCP 工具 search_after_sales_records，当前同一服务器实际发现 27 个工具；顾客 GET /api/after-sales-page 经身份验证后调用该工具。kind 分为 applications / tasks，status 支持 all / todo / progress / done，limit 为 1—50。

- mall Bridge 的 /returns/page 从订单会员归属过滤，关联受控商品项映射；同一只读 REPEATABLE_READ 事务读取计数与页内容。按申请 ID 倒序键集分页，末页没有游标。Spring 会省略 null 属性，Python 兼容这一实际返回行为。
- 独立参考后端使用 /claim-window、receipt、before_ticket、records、tallies、older_than 等自己的 HTTP 契约，由连接器归一化；不是照搬 Java JSON。SQLite 查询同时限制申请客户和订单客户。
- PostgreSQL 任务查询同时限制 owner、shop、member，按 created + UUID 分页。保留取消、拒绝、过期、未知任务；成功登记在商城申请查看，已被新版本替代的方案不占当前列表，但原账本不删除。
- 游标包含查询与主体的指纹，复制到另一账号或改条件会被拒绝；游标不是授权凭据，查询本身仍强制权限限制。百分号和下划线按文字匹配。
- 任务编号、商品名、内部订单引用优先读本地账本，不依赖商城在线。只有本地所有状态均未命中且关键词像订单号，才尝试查本人外部订单号。
- 原 list_after_sales 保留兼容快照并在描述中注明限制。新页面和客服进度选择用新工具，不再在旧 100 / 50 条片段中假装全量搜索。
- 不跨 MySQL、PostgreSQL、参考库虚构一个统一时间顺序。分页期间其他请求新增或改变记录时，后续页的实时计数可能变化；需要更新顶部最新记录时刷新。

新增迁移 018 的主体/时间索引、幂等安装的 mall 会员/订单索引和参考客户/申请索引。完整 bridge.patch、旧版本升级补丁、bootstrap 与编译后路由检查一并维护。当前数据卷未清空。

## 实际验证与证据

| 项目 | 状态 | 结果 |
| --- | --- | --- |
| 全量后端查询 | passed | [真实 MCP/后端结果](../../artifacts/after-sales-pages/result.json)：demo6 mall 219 条申请 / 5 页、133 条任务 / 3 页；reference 60 条申请 / 2 页、69 条任务 / 2 页，每页最多 50，未重复 |
| 权限、状态和查询 | passed | 同上：跨会员游标拒绝、百分号下划线按字面、服务端状态统计一致、原 WAITING_APPROVAL 过期后显示 EXPIRED |
| 商城断开时查询既有任务 | passed | [进程内注入不可达端点](../../artifacts/after-sales-pages/task-without-merchant.json)，真实 PG 返回原任务；筛选至无结果的状态也不依赖商城 |
| 顾客桌面及手机视口 | passed | [浏览器流程](../../artifacts/after-sales-pages/browser-result.json)：翻页、旧记录搜索、规格数量、过期筛选、刷新恢复、390px 无横向溢出；实际 WSL Chromium，不是物理手机 |
| 客服页内查询 | passed | [实际 worker/MCP 事件](../../artifacts/after-sales-pages/chat-trace.json)：3 次新工具读取，未决任务优先，10 条候选提示更多，0 模型尝试 |
| DSH 互操作 | passed | [同一结果文件中的 dsh](../../artifacts/after-sales-pages/result.json)：官方 runProfile 发现 27 工具，2 次真实只读分页调用；由脚本选择工具，不是模型自主对话 |
| Java / 前端构建与部署 | passed | [Java](../../artifacts/after-sales-pages/java-build.txt)、[前端](../../artifacts/after-sales-pages/web-build.txt)、[更新日志](../../artifacts/after-sales-pages/deploy.txt)，现有服务健康 |
| 固定源码补丁重放 | passed | [重放证据](../../artifacts/after-sales-pages/patch-replay.json)：从固定上游恢复修改文件并应用完整补丁，Bridge 与实际构建源码一致；不等同完整 S6 空环境重建 |
| 新模型完整公平配对 / 自主 DSH | not_run | 本轮没有调用模型，不能更新准确率 |
| 生产压力、物理手机与完整清洁重建 | not_run | 这些数据是既有本地演示/验证记录，不代表企业吞吐或正式生产数据 |

首次后端核验把短编号「1」误当唯一搜索命中；首次浏览器脚本把「27」误当首屏唯一命中。实际是包含该数字的其他订单/申请也匹配，分别修正为遍历过滤后的分页；原始失败保留在 [后端初次结果](../../artifacts/after-sales-pages/initial-probe.txt) 与 [页面初次结果](../../artifacts/after-sales-pages/initial-browser-result.json)。没有通过改窄产品搜索语义来让脚本通过。

![手机查询已过期任务](../../artifacts/after-sales-pages/old-task-mobile.png)

## 复现

在 WSL Ubuntu 的 /mnt/d/AfterCare-Agent 执行：

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
bash scripts/build-mall.sh
(cd apps/web && npm ci && npm run build)
uv run --locked aftercare up --backend mall
# 下列查询核验依赖已有 demo6 历史记录
uv run --locked python scripts/probe-after-sales-pages.py
FONTCONFIG_FILE="$PWD/.runtime/fontconfig/fonts.conf" node apps/web/tests/after-sales-pages-demo.mjs
# 保留数据停止
uv run --locked aftercare down
```

普通体验不需要运行核验脚本，直接登录自己的账号访问 /returns。空账号应显示空记录；demo6 中的大量 QA 记录属于历次本地验证，不应伪装成顾客真实交易。

下一步继续新模型下的通用多轮任务、真实工具决策与新开发/保留任务划分。S5/S6 和用户最终视觉验收仍未完成，整体目标不标完成。

