# 实施接续记录
- S0 已在本机 Ubuntu 24.04.4 WSL2 建仓。WSL 的 Volta、uv 和 Docker Desktop 集成已定位，项目保留在指定的 D 盘。MCP 2.3.0 已实测。
- S1 已构建固定 SHA 的 mall-portal 与 mall-admin。初次 Maven 触发上游私网 Docker 插件失败，构建脚本已通过 docker.skip 跳过上游制镜。Compose 中 ISO 时间需显式引号。独立 MySQL 中合成种子已回读，见 data/manifests/demo.json。
- S2 已跑通 MCP、BGE ONNX、pgvector、可信网页和商城写入。模型配置尚待独立验证。
- S3 已实测掉回执后的重启恢复，Java 创建申请 28，重启后按原 operation 找回，MySQL 一行。
- S4 两连接器同样的真实 HTTP 测试已通过。DSH 官方 profile 启动器与商店已可通信；跨会话办理另行记录。
- S5 正在建设评测初态和 oracle。正式模型分数尚未产生。
- S6 Windows 客户端内置浏览器已打开 localhost:8780，显示中文登录工作区。最终状态看 ACCEPTANCE.md。
