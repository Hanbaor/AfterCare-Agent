# Cloudflare Pages 独立子域名部署指南

本文档说明如何将 `AfterCare-Agent` 作为完全独立的项目部署到 Cloudflare Pages（例如 `https://aftercare.ccatelier.top`），与个人主站（如 `https://ccatelier.top`）保持 **仓库独立、部署独立、路由零冲突**，并支持后续租用云服务器后零代码切换至真实后端。

## 阶段一：零服务器先上线完整 Live2D 交互前端（Cloudflare Pages 免费）

1. 登录 [Cloudflare Dashboard](https://dash.cloudflare.com/) → 左侧菜单 **Workers & Pages** → 点击 **Create** → 选择 **Pages** → **Connect to Git**。
2. 授权并选择仓库 **`Hanbaor/AfterCare-Agent`**（Cloudflare Pages 免费支持私有仓库）。
3. 填写构建配置：
   - **Project name**：`aftercare-agent`
   - **Production branch**：先选 `feat/live2d-virtual-agent-ui`（合并进 `main` 后可切回 `main`）
   - **Root directory**：`apps/web`
   - **Build command**：`npm run build:pages`
   - **Build output directory**：`dist`
   - **Environment variables**：无需额外填写（`build:pages` 已内置 `VITE_DEMO_SANDBOX=1`）；若构建环境 Node 版本过低，可添加 `NODE_VERSION=22`。
4. 点击 **Save and Deploy**，约 1 分钟即可获得 `https://aftercare-agent.pages.dev` 预览地址。
5. 绑定自定义子域名：
   - 进入该项目 **Custom domains** → **Set up a custom domain** → 输入 `aftercare.ccatelier.top`。
   - 因 `ccatelier.top` 已托管在 Cloudflare，点击确认后会自动写入 DNS CNAME 并签发免费 HTTPS 证书。
6. 在你的主站 `ccatelier.top` 项目页添加外链指向 `https://aftercare.ccatelier.top` 即可，两个项目完全解耦。

## 阶段二：后续租用后端服务器后一键切换真后端

当你将 FastAPI + PostgreSQL + MySQL 部署到云服务器并绑定后端域名（例如 `https://api.aftercare.ccatelier.top`）后，无需改动前端代码：

1. **云端后端 `.env`** 增加两行 CORS / 来源白名单：
   ```bash
   PUBLIC_ORIGIN=https://aftercare.ccatelier.top
   AFTERCARE_CORS_ORIGINS=https://aftercare.ccatelier.top
   ```
2. **Cloudflare Pages 构建设置** 修改为：
   - **Build command**：`npm run build`
   - **Environment variables**：新增 `VITE_API_BASE=https://api.aftercare.ccatelier.top`
3. 触发一次 Redeploy，前端即自动从静态沙盒切换为直连真实后端服务。
