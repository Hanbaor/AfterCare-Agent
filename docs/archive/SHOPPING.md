# 拾物商城 · 购物与客服演示

最新商城导航、手机适配、规模数据与验收结果见[大规模数据交付](DATA_SCALE.md)。

打开[拾物商城](http://localhost:8780/)。访客可以逛选物目录、搜索、按品类或价格整理商品，在详情页切换规格和数量，并点「联系客服」问当前售价和现货。商品导购用公开目录回答常见问题；涉及本人订单时，从「咨询售后客服」进入会员会话。

1. 在[无线耳机](http://localhost:8780/products/83000)切到 AC-SKU-01，数量选 2，点「加入购物袋」。登录框中的「一键体验商城」会新建独立体验会员，并继续刚才的加购。已有账号也可按原方式登录。体验会员从空订单开始，浏览器会话有效期为八小时，退出后再点体验会新建账号；希望多次登录同一账号时使用命名演示账号。
2. 打开[购物袋](http://localhost:8780/bag)，检查两个商品单位合计 102 元。核对后点「确认模拟下单」。这是到店自提体验单，商城实际写入订单并扣减库存，没有资金扣款。购物袋版本或库存改变时需重新核对，网络中断后可以使用原操作编号恢复结果。
3. 在[我的订单](http://localhost:8780/orders)找到刚才的订单，点「确认提货」。选中明细后点「问这件商品」，直接输入“右耳没有声音，帮我把这副耳机整项退了”。系统读取这笔订单的资格和条款，从顾客的话中提取原因，生成可核对的方案。
4. 核对实际规格、两件商品的整项参考金额和原因，再批准。本次验收从一条顾客消息生成方案，批准后回查申请 **700155**，状态为「待商家审核」。刷新后可从[售后记录](http://localhost:8780/returns)回查。原有 demo1 的 AC900100 则可用来演示已购商品的纯咨询。
5. 已购商品会话能查询本人进度或请求人工。如果查询商城连续遇到两次可重试的读取错误，会生成带核验轨迹的真实工单；同一会话再次请求人工会复用仍在处理的工单。操作员使用命名账号 operator 打开[客服控制台](http://localhost:8780/console)。

首页的「产品全貌 / 材质近景」切换两幅不同构图。商品详情还有微距图。手机采用独立裁图，系统启用减少动态效果时关闭动效。素材是演示商品的生成视觉，不代表实物摄影或厂商规格。

遇到模型限流，也可以从订单明细的聊天窗口点「申请整项退货」，选原因类型、填写说明后生成方案，再由本人核对批准。本机实际登记申请 700197，模型 HTTP 尝试为 0。[独立表单与商城回执](../../artifacts/retail/explicit-form.json)

## 实际验证

| 项目 | 结果 | 证据 |
| --- | --- | --- |
| 商城购买至售后 | passed | [真实 Qwen 对话、MCP 调用与商城记录](../../artifacts/retail/shopping.json)，[深色首页](../../artifacts/screens/studio/home.png)、[材质近景](../../artifacts/screens/studio/material.png)、[结算](../../artifacts/screens/studio/checkout.png)、[订单客服](../../artifacts/screens/studio/support.png) |
| 只咨询资格 | passed | [顾客一条问题，两个只读工具](../../artifacts/retail/consultation.json)。同名耳机的不同 SKU 独立办理 |
| WSL 回归 | passed | [32 个测试](../../artifacts/retail/studio-suite.txt)。购物车竞争、跨会员提货、重复下单和两次读取故障后的真实交接另有[测试源码](../../tests/test_shopping.py)；故障用例的模型决策为脚本，HTTP 故障、工具及工单是真的 |
| 双端界面 | passed | Windows 客户端已打开首页并加载 12 件商品。Ubuntu Chromium 在桌面和 390px 宽度完成走查，浏览器测试未捕捉到页面运行异常。[手机首页](../../artifacts/screens/studio/mobile.png) |

最终界面的浏览器验证覆盖桌面、390px 手机、产品视图切换、匿名商品询价、登录恢复既有售后和无页面脚本异常。深色界面测试使用历史申请回放，订单表单路径另行实际创建申请。[界面测试](../../artifacts/retail/studio-browser.txt) · [导购界面](../../artifacts/screens/studio/guide.png)

| 其他验收 | 状态 | 范围 |
| --- | --- | --- |
| 新版 WSL 独立检出 | passed | 从锁定提交安装 uv/npm 依赖、构建前端、编译并检查 mall JAR，在隔离空 PostgreSQL 迁移到 005。[重建记录](../../artifacts/retail/studio-rebuild.txt)。本轮新版本未再用全套空商城卷跑完整浏览器回归。 |
| DSH 官方 Host | passed / blocked | 官方 Host 脚本通过同一个 MCP 准备和回查了申请 700166。[工具轨迹](../../artifacts/retail/dsh-scripted.json)。[本次原生模型重演](../../artifacts/retail/dsh-model-status.json)被供应商 HTTP 429 阻塞。 |
| 新版与基线的配对效果 | blocked | 首次两组各执行了 48 次，94 次直接记录 HTTP 429，未得到有效的总体比较。加入共享限流等待、改用串行后，预检通过，完整版在第 5 个场景再次被限流并停止。此次串行基线 not_run。历史版本仍为完整 Agent 25/48、基线 7/48，85% 门槛 failed。[两轮原始数据](../../artifacts/retail/evaluation/) |

## 实现和复现

指定项目在 WSL2 Ubuntu 的 `/mnt/d/AfterCare-Agent`，对应 Windows 的 `D:\AfterCare-Agent`。仓库保留原有发布标签，当前开发分支为 `feat/retail-shopping`。常用命令在项目根的 Ubuntu shell 执行。

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
uv sync --locked
uv run --locked aftercare bootstrap
uv run --locked aftercare up --backend mall
uv run --locked aftercare seed --scenario demo --verify
uv run --locked aftercare doctor

# 使用新的独立体验会员和订单。--live 会调用配置的模型并登记一笔演示退货。
node apps/web/tests/shopping.mjs --live
# 同一套真实购物、确认、提交与回查流程，顾客用表单表达意图
node apps/web/tests/shopping.mjs --form
uv run --locked pytest -q tests
uv run --locked aftercare down
```

原有部署更新本增量时，要把新增的 Java 购物接口编译进 portal JAR，并重建该容器才能启用。完整 bootstrap 已包含复制补充 Java 源码和构建。已有容器可先执行 `uv run --locked aftercare down`，按上述顺序启动。购物使用 oms_cart_item、oms_order、oms_order_item 和 pms_sku_stock，用户、价格、库存、订单归属均由服务确定。Web 通过用途独立的购物密钥访问购物接口，售后仍由 MCP 服务和受控 Java Bridge 办理。只有设置 `LOCAL_SHOP_DEMO=1` 且从本机商城来源访问，才可一键创建体验会员。正式账号和操作员仍使用密码。

商品页采用为此演示生成的视觉素材，图片呈现外观，实际在售规格、库存与价格来自 mall。购物和售后分属两个入口，商品详情提供快捷导购，订单客服通过 LangGraph 将自然语言转成可验证的办理步骤。没有接入支付渠道、真实物流或真人在线即时聊天，人工交接通过持久化工单和控制台完成。

页面和服务分工参考 [Medusa DTC 商城](https://github.com/medusajs/dtc-starter)、[Apple 从订单发起退货](https://www.apple.com.cn/shop/help/returns_refund) 和 [LangGraph 客服示例](https://github.com/langchain-ai/docs/blob/main/src/oss/langgraph/thinking-in-langgraph.mdx)。界面、购物接口、售后编排、商品视觉和测试在本仓库实现。
