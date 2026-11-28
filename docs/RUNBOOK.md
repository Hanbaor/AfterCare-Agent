# 运行与排查

## 系统连接

普通 Ubuntu（含云端 Linux）安装 uv、Node/npm、Docker Engine 及 Docker Compose 插件后，直接在项目根目录运行所有命令即可。WSL2 环境下，Windows 路径 D:\AfterCare-Agent 映射至 /mnt/d/AfterCare-Agent，使用 wsl.exe -d Ubuntu 登录；Git、uv、构建、服务和测试都在 Ubuntu 或由 Ubuntu 启动的 Linux 容器中运行，Windows 仅打开页面，切勿用 Windows 原生 npm 处理该工作区的 node_modules。

启动数据库、服务与种子见 README。重新加载 .env 后用 aftercare down 再 up。依赖与模型配置更改后必须重新 preflight。云端凭据仅存本地 .env。DSH 原生模型入口的本地适配器将推理请求记入同一限额，DSH 进程本身只接触临时令牌。

## 模型与预算

硅基流动的 LLM_BASE_URL 配为 https://api.siliconflow.cn/v1，LLM_MODEL 为 Qwen/Qwen3-8B，LLM_ENABLE_THINKING 为 false。实际预检包含 schema 约束的工具调用，收到 usage 才使用供应商 token 数。HTTP 尝试发出前先事务预留，失败或缺 usage 时保留保守估算。预算包括开发、DSH 预检及对照执行，共用 model_budget 的 project-v1 行。默认预算为 1,000 次请求、2,000,000 总 token，.env 可用 MODEL_ATTEMPTS 和 MODEL_TOKENS 配置。此次获得新的用量授权后，本机账本累计阈值设为 2,200 次和 6,000,000 token。不要清理账本以继续评测。

## 常见现象

- doctor 返回非零时，逐条读取项目诊断。网页可访问、工具可发现与模型能办理退货是三个独立结果。
- 提示“请重新登录”时重新登录原账号和原商店。“账号尚未绑定”说明不存在可信会员映射。订单号和姓名不能建立映射。
- 等待本人确认时，从当前商店登录确认页，核对版本、截止时间和金额。若显示 SUPERSEDED，回查最新行动。对 SUBMITTING、UNKNOWN 或 NEEDS_REVIEW，应核对原行动和商城记录。
- 运行状态保存在 .runtime 下的各服务日志、PostgreSQL 行动和事件，以及商城事务中。使用 action_id、application_id、trace_id 找同一次操作。
- 通过项目启动命令管理进程。停止会等待 SSE 与旧进程退出。启动对四个端口执行 HTTP 探针。端口被其他项目占用时不要结束陌生进程。临时重建实例需用独立的 Compose 项目名与数据卷。
- 为了保留基线数据，seed 不删除既有订单。评测每个任务生成新的会员和初态，不在未指定的 MySQL 或 PG schema 上进行重置。

## 接续开发

先核对当前分支、HEAD 和工作区状态。开发集用于查错。若已利用冻结结果改进模型或业务策略，应将旧题标明为回归集并制作新的保留集。采用独立用户确认、版本化业务 oracle 和数据库副作用断言，避免把回答流畅度当作办理成功。

[硅基流动 Chat Completions 接口](https://docs.siliconflow.cn/docs/api/chat-completions-post)

## 商城入口

首页和商品详情可匿名浏览。访问「我的订单」或发送咨询时登录。订单商品旁的客服按钮会固定该明细，确认页完成后可返回原对话。更新已有实例时在 WSL 中重新构建前端，执行 `uv run --locked alembic upgrade head` 并重启服务。旧数据卷还需运行 `uv run --locked aftercare seed --scenario demo --verify` 以补全示例商品的上架信息。详细步骤见[商城演示](archive/STOREFRONT.md)。

供应商返回 429 后，模型入口共享 PostgreSQL 中的重试时间，评测停止领取后续任务。EVAL_PARALLELISM=1 使用串行任务。在原订单客服点「申请整项退货」可通过表单继续办理，本人确认仍然必需。[当前演示](archive/SHOPPING.md)

新增服务工单、操作员公开回复、人工核查及命令去重由迁移 008/009 管理；旧的无版本工单写入口返回 VERSION_REQUIRED，使用带版本的 ops/ticket 接口。见 [服务演示](archive/SERVICE_GUIDE.md)。
