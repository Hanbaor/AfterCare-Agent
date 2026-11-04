# 阶段记录

| 阶段 | 关键决策与实测 | 接续依据 |
| --- | --- | --- |
| S0 | 读取全部任务书。在本机 Ubuntu 24.04.4 WSL2 核实指定空目录后建立 main 与功能分支。锁定 uv 与 npm 依赖、MCP v2、mall SHA、DSH 与量化 BGE 模型。 | README、artifacts/tool-versions.txt |
| S1 | 从固定 mall 源码核对折后单价语义。Java 受控路由、商品项映射、幂等事务和操作回查接通真实 MySQL。禁用上游 Maven 私网镜像构建目标，使用 WSL 内启动的 JDK 17 Linux 容器。 | integrations/mall、tests/test_bridge.py |
| S2 | Qwen3-8B 真实调用通过预检。修复开发集发现的日期、引用、原因枚举与虚构确认链接问题。自然语言输入至网页批准、真实提交与回查完成。 | artifacts/development-traces.json、artifacts/real-agent-ui.json |
| S3 | 商品项占用、批准版本、并发写入、未知结果和服务恢复已验证。商家审批后从顾客端重新查询到状态变化。 | artifacts/critical-suite.txt、artifacts/merchant-review.txt |
| S4 | 顾客工作区、独立可信页、操作员控制台、参考商店以及两个真实 DSH 会话已运行。切换账号后迟到的旧响应没有显示在新账号页面。 | artifacts/screens、artifacts/dsh-native.json、artifacts/account-switch.txt |
| S5 | 正式计分前固定用例与 oracle。首次实测暴露 SSE 关闭竞态，保留原记录并修复后等条件复测。完整 25/48，基线 7/48，85% 效果门槛 failed。 | docs/EVALUATION.md、artifacts/evals |
| S6 | WSL 独立检出、锁文件同步、补丁重放与 JAR 内检查、空数据卷重建以及演示材料均纳入交付核对。 | docs/ACCEPTANCE.md、artifacts/DEMO.md |

后续优先事项是开发集上的可靠人工交接与超时诊断，再用新保留集验证效果。当前预算账本保留原计数。最后运行证据与具体限制以验收矩阵为准。
