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

输入 `{"tool":"search_orders","args":{"keyword":"耳机"}}`。首次进入时输出发现的工具；根据实际订单与明细返回值继续调用 get_order 和 prepare_return_application；浏览器批准后以原 action_ref 调用 commit_return_application。Ctrl-D 退出，随后 `unset MCP_TOKEN`。

[跨进程测试结果](../../artifacts/dsh-interoperability.json)
