# CC Shop 桌面软件与手机 App 打包指南

本项目已完整具备 **PWA 直接安装**、**桌面客户端（Tauri 2）** 与 **iOS/Android 原生 App（Capacitor 7）** 的前后端底座。

## 已内置后端能力
- **原生 Bearer JWT 认证**（支持跨域 WebView 无 Cookie 安全登录）：
  - `POST /api/v1/auth/token` — 签发 1 小时 Access JWT + 30 天 Refresh Token
  - `POST /api/v1/auth/refresh` — 刷新并轮换 Refresh Token
  - `POST /api/v1/auth/revoke` — 登出撤销 Refresh Token
  - 所有 `/api/*` 接口均自动支持 `Authorization: Bearer <access_token>`
- **应用商店合规**：
  - `DELETE /api/v1/account` — 密码二次确认自助注销账号（苹果 App Store / Google Play 强制审核项）
  - `GET /api/v1/app/version` — 客户端版本与强更检查
- **PWA**：已提供 `/manifest.webmanifest`、`/sw.js` 与 `192/512px` 应用图标。

---

## 方式一：零成本安装为桌面 / 手机 App（PWA，立即可用）
- **Windows / macOS (Chrome / Edge)**：打开 `https://aftercare.ccatelier.top`，点击地址栏右侧「安装 CC Shop」图标，即可在桌面生成独立窗口应用。
- **iOS Safari**：打开 `https://aftercare.ccatelier.top` → 底部分享按钮 → 「添加到主屏幕」。
- **Android Chrome**：打开 `https://aftercare.ccatelier.top` → 右上角菜单 → 「安装应用」。

---

## 方式二：打包 Windows `.exe/.msi` 与 macOS `.dmg`（Tauri 2）
前提：安装 Node.js 22+ 与 Rust 工具链 (`rustup`)。
```bash
cd apps/web && npm ci && npm run build
cd ../desktop && npm install
npx tauri init --ci   # 首次生成最小 Cargo.toml / src/main.rs 壳代码
npm run build         # 产出安装包（约 8-12 MB）
```

---

## 方式三：打包 Android `.apk/.aab` 与 iOS `.ipa`（Capacitor 7）
前提：Android 需安装 Android Studio；iOS 需在 macOS 上安装 Xcode。
```bash
cd apps/web && npm ci && npm run build
cd ../mobile && npm install
npx cap add android   # 或 npx cap add ios
npm run sync
npm run android       # 在 Android Studio 中签发 APK / AAB
```
