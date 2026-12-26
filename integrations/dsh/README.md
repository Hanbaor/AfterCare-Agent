# DSH 互操作

package-lock.json 固定官方 @deepseek-ai/dsh 0.2.1-rc.5 及相应插件。host.mjs 调用与 CLI 共用的 runProfile 启动器，挂载系统提示、工具注册表与官方 MCP 插件。它从标准输入逐行读取选择的业务工具与参数，经 DSH 的执行管道调用。此入口用于可复跑的 Host 验收，工具选择由脚本或手工完成。正式模型对话另行验收。

```bash
export PATH="$HOME/.local/bin:$HOME/.volta/bin:$PATH"
(cd integrations/dsh && npm ci)
uv run --locked python scripts/verify_dsh.py
```

手工操作可以先取得当前顾客的专属令牌。命令提示输入该顾客的本地演示密码。确认链接在 Windows 浏览器中以同一账号和商店打开。

```bash
export MCP_TOKEN="$(uv run --locked python scripts/dsh-token.py --user demo1 --shop mall)"
node integrations/dsh/host.mjs
```

输入 `{"tool":"search_orders","args":{"keyword":"耳机"}}`。首次进入时输出发现的工具。根据实际订单与明细返回值继续调用 get_order 和 prepare_return_application。浏览器批准后以原 action_ref 调用 commit_return_application。Ctrl-D 退出，随后 `unset MCP_TOKEN`。

[跨进程测试结果](../../artifacts/dsh-interoperability.json)

## 使用真实模型的官方 headless 会话

安装锁定的 DSH 包，启动已 seed 的商城环境并配置硅基流动模型后，从仓库根运行：

```bash
uv run --locked python integrations/dsh/native/demo.py
```

此驱动启动官方 dsh headless 两次。llm-pi-ai 插件通过本地 18891 端口的临时适配器调用真实 Qwen。适配器把供应商 HTTP 请求记入项目原预算，并把结果转给 DSH 的工具循环。发送给模型的 schema 仅限 aftercare 的 MCP 工具。独立测试用户通过真实登录和 CSRF 确认原方案。该路径会消耗模型预算，每次演示还有 12 次请求的局部上限。

运行中请避免同时执行会重启服务的测试。已完成的一次跨会话操作可以在两个持久化 DSH 会话、批准行与 MySQL 中对应到申请 700095。后续一次单独重演在进程超时后停止。[真实模型与业务核对证据](../../artifacts/dsh-native.json)

仅演示 DSH 时，在基础容器与数据已就绪的情况下，可以先运行 bash scripts/services.sh stop，再运行 bash scripts/services.sh start-tools。此模式启动可信网页、MCP 和参考商店。运行 bash scripts/services.sh start 可恢复所有服务。[worker 已停止时的验收结果](../../artifacts/dsh-without-agent.json)

## 2026-11-05 补充

工具现为 14 个，含服务单创建、列表和详情。驱动使用同一 package-lock.json 将 DSH 依赖安装到 WSL Linux 缓存，规范源码、配置与锁文件仍在原工程。首次 materialize 使用 WSL npm ci，后续复用哈希目录。

真实模型驱动最多增加一次原因澄清、一次继续提交和一次回查提示，均恢复实际 DSH Session；不替模型直接选择或调用工具。当前成功样本需要后两次提示，因此是有人辅助的互操作，不是自主办结。局部 12 次请求上限及共享总预算保持不变。[本批次报告](../../docs/archive/SERVICE_QUALITY.md)
