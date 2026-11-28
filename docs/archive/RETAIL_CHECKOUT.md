# 购物链路与商品规格核验（2026-11-05）

实际环境：Ubuntu WSL2，工程 /mnt/d/AfterCare-Agent。使用既有 mall Java 服务、MySQL 和 Python 网关；未调用模型。仍是本机模拟结算与到店自提，没有真实支付或配送。

## 行为

- 购物车按勾选商品结算，服务端校验当前会员、购物车版本、价格、库存和选择范围。未选商品保留。
- 商品页“立即购买”进入独立核对页。已有购物车不改变，即使包含相同 SKU。
- 前端先保存本人的原始操作标识与核对内容。响应丢失后按原标识回查。刷新或重试沿用该标识，不自动重新生成。
- 新订单保存 SKU 属性快照；售后从订单快照获取规格。历史缺少属性的数据保持缺失，不根据当前商品填造。
- 新购物订单使用真实 UTC 时间；固定评测样本保持既有场景时间。完整 Agent 和基线共享同一可信评测时间上下文。

## 数据来源

catalog-attributes-v1 是本项目编写的合成商品规格，适用于既有 AC/SC1 合成商品，非企业真实商品事实。本次为 30,024 条空属性 SKU 填入颜色或纸张类型；重复执行更改 0 条。未改历史订单、金额和库存。商品图仍为同系列示意图，未声称各颜色都有对应实拍。

版本和规则摘要见 data/manifests/catalog-attributes-v1.json。通过 uv run --locked aftercare seed 或规模生成入口复用同一逻辑；已有数据可执行 uv run --locked python -m aftercare.catalog_attributes。

## 实测证据

- artifacts/checkout-selection-tests.txt：7 个真实接口测试通过，包括选择结算、单独购买、跨账号拒绝、金额篡改拒绝和订单规格快照。
- artifacts/retail-checkout/result.json、artifacts/selected-checkout-ui.txt：真实浏览器从商品页购买、拦截已经完成的商城响应、找回原订单，再按购物车勾选结算；订单各 1 份，未选商品留存。桌面/手机商城、分类、购物车、账号、客服无横向溢出及浏览器错误。
- artifacts/retail-checkout/：实际页面截图。
- artifacts/retail-contract-build.txt、artifacts/bridge-display-patch.txt：Java 构建与固定上游补丁检查通过。
- artifacts/checkout-cwd-retry.txt：保留 WSL 挂载目录在容器重建后需要重新 cd 的失败记录；新 shell 中复测通过。

以上不是模型评测，也不涵盖真实支付、物流、生产压测或所有崩溃时序。原始完整评测目标尚未达成，继续按 docs/CONTINUOUS_QUALITY.md 推进。

静态检查：Ruff F/E9 检查通过；扩展规则检查仍有 90 项风格/维护性提示（含旧有导入顺序、FastAPI Depends 默认参数规则等），保留 artifacts/retail-lint-backlog.txt，未将该项记为 passed。
