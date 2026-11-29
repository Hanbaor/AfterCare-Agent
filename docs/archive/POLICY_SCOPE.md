# 政策适用范围与版本修复（2026-11-07）

对应原计划 S2/S3/S5。此前把商品名称传作 category，且数据全部为通配条款，无法证明类别过滤正确。此前使用 PostgreSQL CURRENT_DATE，与商城演示时钟/实时订单时钟存在边界差异。

## 实现与权威来源

- mall Bridge 从本人订单明细关联商品品类 ID；返回核验当天的业务日期及实际申请窗口。SW 实时体验订单使用实时商家时钟，其余演示记录沿用受控场景时钟；政策日期在 Asia/Shanghai 转为日历日。批准到期仍使用真实 UTC Instant，不能通过演示时钟延长授权。
- Reference 服务有独立 line_taxonomy，返回 assortment、calendar_date、days_allowed；连接器按版本管理的 taxonomy.json 规范化为 digital/daily/home。没有映射时仅查通用条款，不从商品名称或模型输入猜类别。
- 模型不能传 category、version 或 as_of 覆盖适用范围。工具只接受查询与可选本人商品项引用。无商品项的一般政策咨询使用商店当前版本与服务器业务日期。
- 同一次词法、向量与 RRF 检索采用 PostgreSQL REPEATABLE READ 快照。先过滤商店、版本、品类与生效区间，再分别召回并融合。每条返回文档、条款、版本、品类、生效区间、适用日期与内容哈希。
- 缺当前版本索引报 INDEX_UNAVAILABLE；有索引但当前范围/日期没有证据报 POLICY_EVIDENCE_MISSING。构造方案还要求窗口、商品范围、整项数量、金额及对应品类的必要条款，不允许只因某条语义相似就准备方案。
- 同一条款的同一版本不可静默覆写；内容变化必须发布新版本。新版本为 demo-v2 / reference-v2；v1 文本快照与数据库历史记录保留。本次新增三个品类的操作说明，未增加拒绝退货条件，窗口仍分别为 7 / 10 天。
- 首次提交前重核政策内容哈希、必需条款、适用期、品类、商家规则版本与实际窗口。Java 事务再校验已确认的原始品类与业务日期，覆盖检查后属性变化。明确失败原因保存到 action.last_error，网页展示真实原因并提供重新选择入口。
- UNKNOWN/SUBMITTING 先查原操作。已经提交的申请不因新政策或过期证据被当成未提交，更不能换新 key。旧 Bridge 请求指纹不因新增可空元数据字段变化；参考后端保留旧五字段请求回放格式。

## 数据与评测影响

政策文档从 12 增加到 15；每商店各 15 条活动版本索引。旧版本仍单独保留，不混入活动版本召回。向量模型继续使用已锁定、已校验的 BGE 小模型，没有微调或启动新的完整模型评测。审查测试账本时发现旧测试夹具把 READY 任务入队，两轮回归意外触发 4 次供应商请求：2 次返回实际 usage（合计 8,280 token），2 次限流保留估算（合计 35,111 token）。账本增加 43,391 token 已如实保留；修复夹具为外部驱动的终态任务，并增加工程测试默认禁止模型调用的保护，复验检查预算不再增长。

旧 evals/dev.json、holdout.json 均是 demo-v1，且旧冻结题已被用于改进。这些历史文件不原地更改答案；评测入口在付费预检之前拒绝版本不匹配，防止把整套环境不匹配计成模型失败。接续必须发布新开发/保留集并绑定 v2，再完成两组两轮评测；本次不填新的模型正确率。

余弦相似度不是答案可信度。本次抽查发现无关问题和部分口语售后问题的分数存在重叠，不能随意用单一阈值宣称已解决无证据回答。后续另做召回与证据充分性开发评估；本轮解决的是权威适用范围、版本、时间和写入证据约束。

## 升级与复现

所有命令从 WSL2 Ubuntu 的 /mnt/d/AfterCare-Agent 执行。bootstrap 可从原基线直接应用完整 patch，也支持从此前 Bridge 版本按 bridge-policy-upgrade.patch 升级。已有数据卷不清空。

aftercare up 读取规则包、按 JAR SHA 给 Compose 容器标记版本，构建文件更换时自动重建相应容器；重新加载本项目 Python 服务，应用迁移 015、参考后端非破坏性元数据初始化及活动政策入库。原版固定 JAR 绑定失效不再依赖手工猜测是否需要重建。相同条款重复入库只校验，默认不重算嵌入。

    uv sync --locked
    uv run --locked aftercare up --backend mall
    uv run --locked aftercare doctor
    uv run --locked pytest -q tests/test_policy_scope.py tests/test_actions.py tests/test_bridge.py

Java 改动先完成 scripts/build-mall.sh，再执行统一 up；不要一边重建 JAR 一边重启容器。首次环境仍按 README 的 bootstrap、up、seed 执行。

## 证据状态

第一批 22 项品类、日期、来源、确认与真实 Bridge 专项通过：artifacts/policy-scope/focused.txt。清洁补丁重放、Java 构建和前端构建均已实际执行；迁移及最终失败提示、完整回归和页面验证继续追加。本段不表示整个目标完成。

技术依据：BGE 官方模型卡 https://huggingface.co/BAAI/bge-small-zh-v1.5 中的中文检索前缀及相似度说明；PostgreSQL 官方事务隔离说明 https://www.postgresql.org/docs/current/transaction-iso.html 。本机数据库为 pg16，REPEATABLE READ 的快照语义用于避免两路检索看到不同发布内容。



## 本轮最终核验

- 修复日期序列化及故障代理后，[完整工程回归 123 项通过](../../artifacts/policy-scope/full-regression.txt)。
- 进一步修正会入真实 worker 队列的旧测试夹具后，[123 项再次通过](../../artifacts/policy-scope/free-regression.txt)，[共享预算增量为 0](../../artifacts/policy-scope/free-test-budget.json)。初轮 10 项失败保留在 full-regression-initial.txt，不删除失败换分。
- [确认页实际流程](../../artifacts/policy-scope/browser/result.json)：显示 v2 品类和适用日期；核对后商品品类变化时无新申请，具体原因刷新后可见。手机视口与桌面截图均来自 WSL Chromium。
- [DSH 25 工具 / 24 次调用](../../artifacts/policy-scope/dsh-interop.json)完成脚本互操作。不是自主模型对话评测。
- [当前 doctor](../../artifacts/policy-scope/doctor.txt)检查迁移 015、活动 policy demo-v2 的 15 条、锁定 BGE、服务和工具目录。
- 原操作暂未查到结果时，也要重新核验证据后才能发送请求；若不一致，保留 UNKNOWN/未决占用并继续查原 key。已有真实回执则正常恢复，不重新办理。

实际数据清单见 data/manifests/policy-v2.json：每商店 15 条活动版本，合计 30；两商店共 24 条 v1 历史索引仍保留。原 48 任务已使用过且为 v1，不能冒充当前 v2 的新冻结评测。目标保持 active，接续见 AGENT_FAILURE_TRIAGE.md。

本轮后的新功能“客服内售后记录选择、人工跟进及补充图片”按用户要求仅做相关页面流程核验，未以这里的 123 项旧结果声称覆盖全部新增功能。
