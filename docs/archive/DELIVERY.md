# 本地交付清单

2026-11-05 当前入口：[最新体验、验收矩阵和接续点](CURRENT_STATUS.md)。下面保留各历史增量的说明，数据和测试成绩以其对应代码提交为准。

最新购物、客服和限流复测记录见[深色商城交付](SHOPPING.md)。

历史商城增量分支为 `feat/storefront-service`；当前分支为 `codex/service-quality`。[新版商城演示与证据](STOREFRONT.md) 涵盖商品浏览、页内咨询和订单办理。以下清单记录原标签版本。

- 项目目录为 Windows 的 D:\AfterCare-Agent，对应 WSL2 Ubuntu 的 /mnt/d/AfterCare-Agent。
- 交付分支为 feat/aftercare-v1。开发版标签为 v0.1.0-demo.1，可用 git rev-parse 'v0.1.0-demo.1^{commit}' 解析交付提交。main 保留项目初始化提交。
- 主要证据提交 evidence_commit 为 292fd6ecc1f3009ca15c326c3fd2261a11beba58。
- 模型配对评测 evaluated_code_commit 为 23309a9276d929eaa3f0f8219b74f0e8e1b558ec。最终清洁环境工程验证使用 9eefcec89712f2ec41c3c7a1159d3b6f8b6954d6。
- LangGraph worker 停止后独立验证 DSH 的运行提交为 4ec1b34084a4011a4d45f6d1cca633641a401723。
- 仓库未设置远程，交付使用本地历史。主工程与原数据卷已恢复运行。清洁重建所用的独立测试 Compose 环境已停止。

## 复核入口

```bash
git status --short --branch
git log --oneline --reverse
git show --stat v0.1.0-demo.1
uv sync --locked
uv run --locked aftercare doctor
uv run --locked aftercare report
sha256sum -c artifacts/video-sha256.txt
```

| 增量 | 提交 | 证据 |
| --- | --- | --- |
| 初始化 | 47af586 | 固定任务书、WSL 指定目录与 Git 忽略规则 |
| 商城桥接 | da608bd | 固定上游、事务插入、归属和幂等 |
| 政策检索 | 67dd9f4 | 中文词法、量化 BGE 与 RRF |
| 行动账本 | d218dc0 | 版本化批准、执行与核对 |
| 故障注入 | 67f539d | 提交响应丢失及服务重启 |
| 模型续办 | 73b761d | 可信网页批准后按原行动继续 |
| 配对评测 | 23309a9 | 重启就绪修复、同条件两轮结果 |
| 清洁复验 | 9eefcec | 独立空卷上重建并跑 26 项工程测试 |
| 独立 Host | 4ec1b34 | 仅启动 MCP 与可信网页也能办理 |
| 交付证据 | 292fd6e | 验收矩阵、视频校验、效果分析及简历事实 |

[验收矩阵](../ACCEPTANCE.md) · [启动与停机](../../README.md) · [模型效果](../EVALUATION.md) · [演示文件](../../artifacts/DEMO.md)
