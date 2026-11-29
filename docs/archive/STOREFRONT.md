# 从商城演示顾客售后

最新购物、客服和限流复测记录见[深色商城交付](SHOPPING.md)。

在 Windows 浏览器打开[拾物商城](http://localhost:8780/)。首页和商品详情可匿名浏览，进入订单或咨询时使用购买账号登录。客服在当前页打开，关闭后仍停留在原商品或订单。

## 两分钟体验

1. 在首页选「无线耳机」，切换规格。页面读取 mall 实际上架数据，AC-SKU-00 标价 50.00 元，AC-SKU-01 标价 51.00 元。点「联系客服」会带上当前商品及规格。
2. 进入[我的订单](http://localhost:8780/orders)，以 demo1 选择演示商城登录。查找 AC900100，点无线耳机 AC-SKU-00 旁的「问这件商品」。也可以直接从页面右下角发起一般咨询。
3. 输入「这副耳机右边没声音，能退吗？我买了几件？我先咨询。」核对商城回执和商家条款。此演示订单该规格共 3 件，整项折后参考金额 147.00 元。另一个规格属于独立明细。
4. 若需要实际办理，在聊天中说明故障并要求整项退货。出现方案卡后点「打开确认页」，核对规格、数量、原因和金额，再选择是否批准。点「返回客服对话」查看结果。[售后记录](http://localhost:8780/returns)可查看已有申请，[客服控制台](http://localhost:8780/console)由 operator 登录。办理同一明细会改变它后续的资格。需要重复演示时使用下面的独立 QA 订单命令。

现有账号密码保存在本机。PowerShell 中运行以下命令，仅查看一个账号。

```powershell
wsl -d Ubuntu --cd /mnt/d/AfterCare-Agent -- /home/lzy/.local/bin/uv run --locked python scripts/demo-user.py demo1
```

## 实测证据

| 项目 | 状态 | 实际结果 |
| --- | --- | --- |
| 商品、游客登录续接及不同屏宽 | passed | mall 返回 12 件商品。切换耳机规格、登录后直接看到对应规格的客服窗口。1366 和 390 像素宽度浏览器走查通过。Windows 客户端也实际打开首页并加载目录。[首页](../../artifacts/screens/storefront/home.png) · [移动端](../../artifacts/screens/storefront/mobile-home.png) |
| 从已购明细发起纯咨询 | passed | Qwen/Qwen3-8B 在真实用户会话中运行。Agent 通过 MCP 查 mall 的选中明细和政策，展示 3 件合计 147.00 元及 P03-1。该商品项商城申请为 0。[订单客服](../../artifacts/screens/storefront/order-chat.png) · [回答](../../artifacts/screens/storefront/answered.png) · [工具轨迹](../../artifacts/storefront-traces.json) |
| 从订单对话发起申请 | passed | demo6 在独立 QA 订单用中文说明右耳无声，第二条消息要求发方案。确认后原会话恢复，mall 回查申请 700142 待商家审核，直接查询该测试订单只有一条申请。[确认截图](../../artifacts/screens/storefront/verified.png) · [回查截图](../../artifacts/screens/storefront/real-agent-receipt.png) · [本机原始录像](../.runtime/storefront-application/natural-language.webm) |
| 刷新恢复与隔离 | passed | 刷新恢复原聊天，从订单进入售后记录查到同一编号和金额。伪造其他顾客商品项时，实际 MCP 拒绝读取，在模型调用前结束。两账号切换且旧请求迟到的浏览器用例也已通过。[售后记录](../../artifacts/screens/storefront/returns.png) · [隔离用例](../../tests/test_storefront.py) |
| 后端回归 | passed | 29 项在 WSL2 已有数据卷执行，包含响应丢失、重启、并发、工作流和新增商城测试。[实测输出](../../artifacts/storefront-suite.txt) · [工具与服务](../../artifacts/storefront-environment.txt) |
| 新版 Agent 冻结集与 DSH 真实模型复测 | not_run | 本轮跑了商城浏览器和同一 MCP 的工程回归。原版完整 Agent 25/48、基线 7/48、85% 门槛 failed；DSH 的历史互操作结果和评测代码版本详见[原验收矩阵](../ACCEPTANCE.md)。 |

本轮测试曾发现模型跳过资格核验以及把整项金额再次乘数量。现在订单明细会话先核验会员归属下的明细，再检索政策，接入客服的购买数量、整项参考金额与资格展示直接使用该次工具回执。对同名不同规格的订单，浏览器保存各自的会话引用。页面内的规格和商品 ID 仅用于定位，最终金额和资格由商城决定。

模型仍可能先回答资格，再在顾客第二次明确请求时出方案，完整对话已保存在工具轨迹。演示数据和政策按任务书的固定基准日工作；商城商品浏览和售后办理使用本机服务，支付结算不在该项目范围内。

## WSL 验证与录制

现有机器使用 Ubuntu WSL2，工程位于 `/mnt/d/AfterCare-Agent`。以下命令在项目根的 Ubuntu shell 执行。依赖首次安装、模型配置与数据初始化见[项目说明](../../README.md)。

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
(cd apps/web && npm ci && npm run build)
uv run --locked aftercare up --backend mall
uv run --locked aftercare seed --scenario demo --verify
uv run --locked aftercare doctor
node apps/web/tests/storefront.mjs
```

`node apps/web/tests/storefront.mjs --live` 会发送一条真实商品咨询。`bash scripts/run-browser-demo.sh agent` 使用新 QA 订单录制一笔真实申请。两种操作共享现有模型预算。对于本次已保存的演示数据，以下命令验证刷新与申请回查，不消耗模型额度。

```bash
node apps/web/tests/storefront-resume.mjs e56e6534-611d-46aa-a7db-bb01ce55f27e 700142
uv run --locked pytest -q tests
uv run --locked aftercare down
```

页面分工参考 mall 的顾客端开源工程与其业务说明。本仓库使用自建的 React 页面与商品插画，目录经 FastAPI 读取 mall-portal 已上架商品，订单与售后继续通过身份范围内的 MCP 工具办理。[mall-app-web](https://github.com/macrozheng/mall-app-web) · [mall 移动端业务](https://www.macrozheng.com/mall/database/mall_business_app_overview.html)
