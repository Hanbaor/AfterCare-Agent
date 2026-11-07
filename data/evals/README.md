# 对话修复开发集

conversation-repair-v1.json 是围绕已观察失败建立的 26 个开发场景，不是隐藏保留集，也不能替代原任务书 48 个正式任务。每个场景包含多轮输入、商城前置状态及可检查断言。购物车数据均为新建隔离会员。

10 个场景的最后一句来自实际获取的公开文本：7 个 Chinese-Ambiguous-Reference 摘句与 3 个 JDDC 摘句。source 记录零起始原始行/记录、片段及列；只移除顾客标签与包围引号，添加的本商城上下文均为人工编写。其余 16 个为用户失败复现与主动编写的边界用例，不伪称真实顾客日志。

许可与来源：
- [Chinese-Ambiguous-Reference](https://github.com/ygan/Chinese-Ambiguous-Reference/tree/3fe3a42233571914ee4a5ccaec3f3af97966d9c9)，MIT，见 licenses/CAR-MIT.txt。
- [DialogueCSE JDDC](https://github.com/wangruicn/DialogueCSE/tree/108da244237dad65b7acf86dbef2b62ad290c7f1/datasets/jddc)，Apache-2.0，见 licenses/JDDC-Apache-2.0.txt。只使用上下文短句，不把响应候选当新会话。
- 下载校验脚本 scripts/import-dialogue-research.py；大文件保留 .cache，不入 Git。

运行：uv run --locked python scripts/eval-conversation-repair.py。使用真实 Agent、MCP 和商城；仅对触发模型路由的轮次调用已配置模型。调用次数、tokens 及 estimated 标记逐场景保留，额外每次运行最多 36 次模型调用，沿用项目共享预算不重置。

初轮客观断言 25/26 通过并不代表 25 次业务办结。复核发现两个客观断言过松的回答：取消订单咨询没有先说明能力边界，维修预约回答对空服务记录作了推测，并暗示能修改预约。原轨迹保留，后续加强判据并修复，不用宽松断言掩盖问题。此复核由开发 Agent 完成，不冒称真实用户评分。



v2 在 v1 失败复核后加强能力边界判据，并增加拒绝推荐/改换类别，现为 28 场景（10 个含公开摘句，18 个编写），默认运行 v2。结果 28 个客观断言通过，其中只有一个场景调用真实模型（1 次 / 6,322 token）；其余为真实系统的确定性路径。完整失败初轮仍保留，不能把开发集通过率写成模型泛化、真人满意度或全部售后成功率。
