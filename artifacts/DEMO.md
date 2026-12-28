# 本机演示材料

最新购物、客服和限流复测记录见[深色商城交付](../docs/archive/SHOPPING.md)。

当前顾客入口、实测截图及新版录像见[商城演示](../docs/archive/STOREFRONT.md)。下列五分钟影片和编号 700110 的录像属于 v0.1.0-demo.1。

| 文件 | 内容 |
| --- | --- |
| [5 分钟主演示视频](../.runtime/videos/AfterCare-demo.mp4) | 300.00 秒，1280×720，中文字幕。包含实际模型驱动的顾客屏幕录像、真实确认页、Java 掉回执与恢复记录、DSH 跨会话证据，以及实测成绩。 |
| [真实顾客对话原始录像](../.runtime/live-chat/natural-language.webm) | WSL Playwright 驱动浏览器，输入自然语言，等待实际模型与后端，顾客独立确认，回到会话查看真实编号。 |
| [确认截图](screens/verified.png) · [申请回查](screens/real-agent-receipt.png) | 对应申请 700110。演示商品的申请参考金额为 147.00 元。 |
| [恢复日志](critical-suite.txt) · [checkpoint 故障](checkpoint-crash.txt) | 真实进程和网络故障，最后直接检查商城库。 |
| [DSH 模型会话](dsh-native.json) · [独立互操作测试](dsh-interoperability.json) | headless 使用真实 Qwen。另一份轨迹使用测试驱动选择工具，覆盖旧方案、新会话和回查。 |

视频位于本机项目的 .runtime 目录，不随 Git 分发。此版本本机文件的 SHA-256 如下。

```text
e02f9207aec567afab0d7919961cb7e4847e5368d6786d33fe0c427031d46bf0  .runtime/videos/AfterCare-demo.mp4
d9c66cd7f0e38c27df69b9d9583ce06ab7995648c62c3fe5ed29e37a0a21be63  .runtime/live-chat/natural-language.webm
```

在干净检出上重新录制会产生新的真实申请、编号和文件哈希。先完成 README 中的构建、启动、种子与模型预检，并在 WSL 内执行：

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
(cd apps/web && npx --no-install playwright install chromium --only-shell)
bash scripts/run-browser-demo.sh agent
export FONTCONFIG_FILE="$PWD/.runtime/fontconfig/fonts.conf"
uv run --locked python scripts/make-film.py
```

模型录制会使用同一个持久化预算。手动办理路径可运行 bash scripts/run-browser-demo.sh manual。录制期间请避免并发执行主动重启服务的故障套件。
