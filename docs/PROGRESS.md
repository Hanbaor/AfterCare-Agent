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

## 商城与页内客服

在 feat/storefront-service 从公开商品目录开始重新组织顾客入口，保留原有数据卷、仓库与确认机制。实测发现并修复明细资格漏查和整项金额重复乘数量。新会话保存选中的明细引用，每次通过会员范围重新查证。本轮查到真实申请 700142 和一条商城记录，29 项回归通过。真实咨询、办理、未复跑的项目、遗留交互及复现命令见[新版验收](STOREFRONT.md)。后续优先降低明确退货意图被重复询问的频率，通过开发集验证后再使用新的冻结集计分。

## 深色商城与购物闭环

新增独立购物凭据、购物袋、模拟结算及提货。已选商品的顾客请求先分为咨询、办理、进度、部分退货或交接，再由受控工具获取事实。单轮语音风格的文字请求实测登记 700155，模型不可用时的独立表单登记 700197。深色前端已在桌面、手机和 Windows 浏览器检查。模型复测受到 429 阻塞，已保留原始批次和改为串行时的停止位置。下一步是在供应商能够持续处理请求后，以新代码和未参与优化的案例重复两组评测。[记录、证据和限制](SHOPPING.md)
