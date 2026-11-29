# 顾客服务与客服接手演示

2026-11-05 当前入口：[最新体验、验收矩阵和接续点](CURRENT_STATUS.md)。下面保留各历史增量的说明，数据和测试成绩以其对应代码提交为准。

本项目是本机商城与 Agent 工程演示，不能按已接入支付、物流、维修和换货履约的线上商城宣传。新增服务记录是真实持久化工单，支持顾客和客服双向沟通。

## 怎么体验

1. 在 Windows 打开 [商城](http://localhost:8780/)，点击会员登录。可用“一键体验商城”创建自己的演示会员；已有订单用原购买账号查看。
2. 打开 [我的订单](http://localhost:8780/orders)，在商品旁联系客户服务。订单上下文会随商品带入；不需要重新手输内部编号。
3. 可尝试：“这件耳机左边无声，请帮我登记维修咨询，交给人工安排检测，不要申请退货。”系统应创建维修服务单，而不是退货方案。
4. 打开 [服务记录](http://localhost:8780/support)。可以直接登记人工咨询、订单问题、配送咨询、换货咨询、维修咨询、发票咨询及投诉，也可以在原工单补充情况。刷新仍保留同一工单。
5. 用独立浏览器窗口登录操作员，打开 [客服控制台](http://localhost:8780/console)。选择工单，核对事实，填写顾客可见回复，保存处理状态。内部备注不向顾客展示。
6. 回到顾客窗口，点“刷新回复”查看客服回复。工单结束后顾客仍可补充，系统重新打开同一工单。

这不是在线人工客服队伍：演示操作员由测试者扮演。关闭工单不表示维修、换货、退款已经完成；公开回复必须与真实处理事实一致。

## 正常退货和异常核查

- “不需要了，请帮我申请整项退货”：核验资格与政策，准备方案，顾客核对并批准后登记商城申请。申请状态为待商家审核；不代表退款到账。
- “这你都给我退吗？”：已有申请时重新读取真实状态，不重复提交。
- “我就是不想要了，想坑你钱”：当前明确风险表述会进入人工核查，不生成可直接确认的新方案。换原因或换会话不能解除商品项上的未决核查。
- 操作员需要记录核查依据和明确结论，才能允许重新准备申请；资格、版本与本人确认仍要重新检查。
- 若风险描述发生在原申请已提交之后，只新增核查记录，不宣称已阻止或撤销原提交。结果未知时仍核对原行动，不能以新编号重提。
- 无匹配订单会说明“本次查询没有匹配”，不宣称顾客从未购买。模型超时会保存已查事实和失败分类；可从订单页继续或转人工。

关键词规则是有限的升级核查线索，不是完整反欺诈系统，也不是对顾客的欺诈认定。“不想要了”、否认骗钱、被指责骗钱本身不会被这些规则直接视为风险。

## 账号与运行

Windows 项目：`D:\AfterCare-Agent`。真实运行环境：WSL2 的 `Ubuntu`，工程路径 `/mnt/d/AfterCare-Agent`。沿用 Docker Desktop WSL2 集成。

在 PowerShell 进入已有发行版：

```powershell
wsl.exe -d Ubuntu --cd /mnt/d/AfterCare-Agent
```

以下命令均在该 WSL shell 执行：

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
(cd apps/web && npm ci && npm run build)
uv run --locked aftercare up --backend mall
uv run --locked aftercare doctor
```

只在本地读取需要的演示账号密码，不要将 `.runtime/accounts.json` 提交或公开：

```bash
uv run --locked python scripts/demo-user.py demo1
uv run --locked python scripts/demo-user.py operator
```

停止本项目服务并保留数据：

```bash
uv run --locked aftercare down
```

本次工具实测为 Python 3.12.3、uv 0.13.5、Node 24.21.0、npm 11.19.0、Git 2.43.0。详细路径与包版本见 [环境证据](../../artifacts/service-environment.json)。Windows HTTP 已核验本地地址返回 200；交互验证使用 WSL Playwright Chromium，手机为视口模拟，不等于物理手机或 Windows 浏览器完整回归。

## 验证与接续

```bash
uv run --locked pytest -q tests
bash scripts/services.sh start
node apps/web/tests/service-quality.mjs
uv run --locked python scripts/verify-service-live.py
uv run --locked python scripts/verify_dsh.py
uv run --locked python integrations/dsh/native/demo.py
```

最后两种 DSH 验证分别是官方 Host 的脚本选工具互操作、真实模型 headless 对话；不能混为同一结论。真实模型驱动保留失败，最多允许一次补充原因、一次继续提交与一次回查提示，仍受 12 次本地模型请求和共享总账本限制。需要续办的成功只证明有人辅助的互操作，不证明自主办结。

会重启服务的恢复回归与浏览器/DSH 演示按顺序执行，不能同时跑。DSH 的锁定依赖安装到 WSL Linux 的 `~/.cache/aftercare/dsh/<锁文件哈希>`，仓库仍保留规范源码与锁文件，不另装 Windows Node。

核心代码：

- [service_cases.py](../../aftercare/service_cases.py)：服务类型、客户消息、操作员回复、版本与命令去重、人工核查结论。
- [review.py](../../aftercare/review.py)：有限、可审计的升级核查提示。
- [actions.py](../../aftercare/actions.py)：人工核查和原有批准、幂等、未知结果机制衔接。
- [agent.py](../../aftercare/agent.py)：服务意图处理、事实优先的上下文、提交后回查。
- [failures.py](../../aftercare/failures.py)：异常组分类与基于真实查询的失败回复。
- [Support.tsx](../../apps/web/src/features/support/Support.tsx)：顾客服务记录及客服处理界面。
