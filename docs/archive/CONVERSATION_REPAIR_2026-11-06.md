# 购物咨询与购物车对话修复（11 月 7 日补充环境恢复验证）

## 问题与范围

顾客提供了真实失败：把“买点东西”当商品名；加入成功后仍声称未修改；要求移除却只查询购物车。这是意图、状态同步与事务回执缺失，不以工具调用成功或 job=DONE 视为业务完成。

本轮在原 WSL2 Ubuntu /mnt/d/AfterCare-Agent、codex/service-quality 工作，保留顾客购物车及现有数据；测试创建独立体验会员。Python 使用 uv run --locked，前端及 Git、Java 构建均在 WSL。

## 实现

- 模糊购买意愿进入分类选购，用实际商城三个分类的在售 SKU 示例辅助追问。商品名、预算、用途独立保存，支持中文预算及改换类别；不能把形容词、礼物用途或“东西”当成商品实体。
- 明确移除、改数量、加减数量、清空调用真实商城。多个规格先澄清，否定、咨询和没有匹配商品不写入；混合多目标先澄清。客服不是已经下单或付款。
- Java 在会员锁和数据库事务内写购物车与 ai_cart_command 回执。操作标识与请求绑定；CAS 保护新数量；同标识重试返回旧回执和当前车，不重新执行。旧 cart API 保持兼容。
- PostgreSQL 固定顾客授权的命令、会话与商品卡来源。工具只能消费已授权的命令；Agent 模型不能自行执行或复用旧修改。身份与商店隔离，原卡只能执行一次加入。
- 网页确认后从服务端恢复操作记录。响应丢失查询原操作，不能凭“数量恰好相同”断言成功。旧加入卡随后续购物车操作重新核对，已移除时不继续显示为当前已加入。
- 确定冲突保留为拒绝状态；未知结果保持待核对。未确认结果不能说已完成。

## 可复现与证据

运行前升级现有数据库：uv run --locked alembic upgrade head；uv run --locked python scripts/install-cart-schema.py。空 MySQL 初始化同时包含购物车命令表，aftercare up 自动执行幂等升级。Java 源更新后需复制 canonical AfterCareShop.java 至 .runtime/mall-src 对应 controller 路径、运行 scripts/build-mall.sh，并重建 portal 容器；不能只重启 Python。

- [修复前路由证据](../../artifacts/conversation-repair/baseline-routing.json)
- [专项测试](../../artifacts/conversation-repair/cart-tests.txt)
- [原有商品/服务专项](../../artifacts/conversation-repair/existing-focused.txt)
- [真实浏览器报告与轨迹](../../artifacts/conversation-repair/browser/result.json)
- [浏览器测试源码](../../apps/web/tests/cart-dialogue-repair.mjs)
- [Java 构建记录](../../artifacts/conversation-repair/java-build.txt)：Maven 成功后原脚本遇 WSL 绑定目录句柄失效；在新 WSL 进程执行 check-jar.py 已确认桥接类，再实际重建 portal 并运行商城事务测试。
- [生产前端构建](../../artifacts/conversation-repair/web-build.txt)

手机结果是 WSL Chromium 的 390×844 视口，不是物理手机。正常购物车演示、双击、响应丢失、清空浏览器会话存储后恢复、聊天移除和回查均已实际执行。完整工程回归、公开语言评估、当前代码绑定在后续证据中补充，不能把本页解释为全项目上线验收。

## 公开对话研究

已实际拉取、逐文件 Git blob SHA-1 校验，并生成 SHA-256：
[来源清单和实测文件规模](../../artifacts/conversation-repair/dialogue-sources.json)；
[复现下载脚本](../../scripts/import-dialogue-research.py)。

1. [DialogueCSE 的 JDDC 样本](https://github.com/wangruicn/DialogueCSE)：固定 108da244237dad65b7acf86dbef2b62ad290c7f1，Apache-2.0。下载 train_data.txt.sample **1,000 行训练样本**，不是 1,000 个独立顾客，也不是取得完整 JDDC。每行包含上下文、标签及候选等多列，不把候选数当对话数。
2. [Chinese-Ambiguous-Reference](https://github.com/ygan/Chinese-Ambiguous-Reference)：固定 3fe3a42233571914ee4a5ccaec3f3af97966d9c9，MIT。实际 JSON **1,104 段记录、9,769 个 total_split 片段**。保留来源原注释，不伪装成商城业务成功标签。
3. [澄清策略论文](https://aclanthology.org/2024.sigdial-1.25/)比较直接追问与列出选项再追问。本轮采用真实候选辅助澄清；这是实现选择，不代表已经复制论文指标。
4. [JDDC 2.1](https://github.com/hrlinlp/jddc2.1)完整集需申请，未获取；不计入下载规模，也未擅自向作者发送申请。
5. ECD 原作者库已调研，但再分发许可未明确，本轮不纳入分发数据或声称已完成其评测。

原始外部数据位于忽略的 .cache/dialogue-corpora，不能作为商城库存、用户身份或本人的交易。仅选取无身份信息的短句并记录源索引；商城适配后的任务明确标为改写。真实模型运行、确定性路由/工程回归和公开原始数据规模分开报告。

## 接续

继续补新语言评估和失败轨迹，确认 API 新工具白名单与 DSH 发现一致，跑完整工程回归。已发现的测试问题（新 MCP 工具未同步网页白名单）已定位并修复，不以路由 404 当作权限校验通过。仍需保留原始失败、明确不支持的真实履约，不声称“完美”或达到 85%。


## 已执行验收与范围（2026-11-07 更新）

| 项目 | 状态 | 证据及实际范围 |
| --- | --- | --- |
| 全套工程回归 | passed | [103 项 / 295.30 秒](../../artifacts/conversation-repair/full-regression.txt)，开始于 7fa63c9 版本；不是模型准确率 |
| 最后增量专项 | passed | [37 项 / 74.52 秒](../../artifacts/conversation-repair/final-focused.txt)，3c58eeb；覆盖购物改口、旧意图隔离、工具授权及原有商品/服务接口 |
| 开发场景 v1 | failed | [原始结果](../../artifacts/conversation-repair/live/result.json)：26 场景中客观断言 25 通过、1 失败；复核另发现两条判据过松的回复，已加强 v2 判据 |
| 开发场景 v2 | passed | [28 场景](../../artifacts/conversation-repair/live-v2/result.json)，3c58eeb；其中 10 个含公开数据摘句，18 个主动编写。27 场景零模型调用，1 场景真实模型调用一次 / 6,322 token。不是完整模型评测，不把澄清或能力说明算成业务办结 |
| 手机视口与桌面浏览器 | passed | [报告](../../artifacts/conversation-repair/browser/result.json)、[完整轨迹](../../artifacts/conversation-repair/browser/trace.json)：实际加入 3 件，丢失回执、清理浏览器会话存储、恢复、聊天移除、回问与刷新。没有新订单；未测试物理手机 |
| DSH 互操作 | passed | [报告](../../artifacts/conversation-repair/dsh-interop.json)，9fcb97e；25 个已发现工具、24 次脚本选择调用，含预期权限/版本拒绝。未将脚本互操作计为 DSH 自主对话 |
| Java 最终重建 | passed | [最终日志](../../artifacts/conversation-repair/java-build-final.txt)：Maven 编译成功，刷新 WSL 目录句柄后 check-jar.py 成功；Java 单测被上游构建选项跳过，事务行为另经真实商城集成测试 |
| 锁文件、工具环境与页面健康 | passed | [最新 doctor](../../artifacts/conversation-repair/doctor-current.txt)、[uv sync --locked](../../artifacts/conversation-repair/uv-sync.txt)、[Windows HTTP 检查](../../artifacts/conversation-repair/windows-access-current.json)。Python 3.12.3 / uv 0.13.5 / Node 24.21.0 / npm 11.19.0 / Git 2.43.0，均为 Ubuntu WSL2 路径 |
| 新完整 48 任务配对模型评测 | not_run | 本轮开发场景不替代原冻结集/基线；历史 85% 目标仍未达到 |
| DSH 当前版本自主多轮办结 | not_run | 新工具仅完成脚本互操作，不沿用旧辅助续办样本当自主成功 |
| 真实支付、快递及自动换修履约 | blocked | 无生产系统接入，本地购物为模拟结算，退货申请为实际本地商城登记 |
| 上线安全审计、压力、物理手机 | not_run | 本轮没有这些实测，不能声称可直接上线或已达到真人客服质量 |

公开数据与评测并未用于训练或微调模型。本轮改的是路由、状态、事务、UI 和受控工具调用。原始外部语料仅作研究，实际用户、商品与交易事实仍来自本人账号绑定的商城服务。

### 当前体验与复现

Windows 浏览器入口 http://localhost:8780/ 。刷新页面后打开客服，可依次试“我想买点东西”→“预算两百以内”→“鼠标”→从商品卡选择规格并确认加入→“我又不想要了，给我移出购物车吧”→“删了吗？”；有多个规格时应先选择，不默认删除。不会自动清理原顾客的购物车。

在 PowerShell 进入 WSL：

    wsl.exe -d Ubuntu --cd /mnt/d/AfterCare-Agent

随后在 WSL：

    export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
    uv sync --locked
    uv run --locked aftercare up --backend mall
    uv run --locked aftercare doctor
    uv run --locked python scripts/demo-user.py demo1
    uv run --locked aftercare down

demo1 密码只在本地命令读取，也可在登录页点“一键体验商城”新建个人体验账号。停止保留数据库；不需要重新 seed。前端重建用 cd apps/web && npm ci && npm run build。

Java 构建替换 JAR 后不能只 docker restart 旧容器：旧文件绑定可能失效。须从 WSL 执行 docker compose --profile mall up -d --no-deps --force-recreate --wait portal admin，再从新 WSL 命令启动 scripts/services.sh start。11 月 7 日真实遇到的旧挂载故障及恢复保存在 [重启步骤](../../artifacts/conversation-repair/restart-steps.txt)，不删除数据卷解决。

### 后续工作

尚未覆盖所有自然语言表达，商品性能参数、复杂多意图、完整冻结集、公平基线与生产履约仍需继续推进。此轮不能以测试数量代替用户体验认可。之前请求“移除”却未执行的顾客历史记录未伪造改写；新请求会读取真实当前购物车。


## 重启收尾结果

2026-11-07 已从停止的 WSL/Docker 环境重新启动并验证。实际流程为：商城完成购物车写入、故意不保存协调端回执、停止 Python 服务、重建并启动 Java 容器、启动 Python 服务、通过 MCP 查询原操作并重放。原回执一致，购物车仍为 2 件，没有重复增加。[恢复结果](../../artifacts/conversation-repair/restart.json) / [包含首次挂载失败的完整步骤](../../artifacts/conversation-repair/restart-steps.txt)。

首次恢复曾因 Docker Desktop 的旧 JAR 绑定失效失败；最终重新创建 portal/admin 容器后成功，数据卷和原仓库均保留。最终服务与 Windows 页面访问已确认，不将失败日志删除或改写为成功。报告中“正常启动命令”指已安装 Docker Desktop 且 WSL2 集成可用；Docker Desktop 停止时需先打开它。

这次增量含持续 Git 提交 c2714fd、ed73f8a、7fa63c9、5df66c8、a4ff8d0、3c58eeb、9fcb97e，随后提交验收文档与证据；没有远程推送、重写旧历史或公开密钥。
