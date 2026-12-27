# CC Shop 桌面软件与手机 App 打包指南

本项目已完整具备 **PWA 直接安装**、**桌面客户端（Tauri 2，已含完整 Rust 工程与图标）** 与 **iOS/Android 原生 App（Capacitor 7）** 的全链路前后端底座。

## 已内置前后端能力
- **前端自动识别原生壳环境**（`apps/web/src/lib/nativeAuth.ts`）：
  - 在 Tauri / Capacitor 原生 WebView 中自动切换为 **Bearer JWT 认证**（调用 `/api/v1/auth/token`、401 自动无感轮换 `/api/v1/auth/refresh`、退出自动撤销 `/api/v1/auth/revoke`），免 Cookie 跨域直接访问 `https://aftercare.ccatelier.top`。
  - 在普通浏览器中保持原有 HttpOnly Cookie + CSRF 保护不变。
- **应用商店合规**：
  - `DELETE /api/v1/account` + 个人中心「注销账号」密码确认流程（苹果 App Store / Google Play 强制审核项）。
  - `GET /api/v1/app/version` 版本检查接口。
- **PWA**：已提供 `/manifest.webmanifest`、`/sw.js` 与 `192/512px` 应用图标。

---

## 方式一：零成本安装为桌面 / 手机 App（PWA，立即可用）
- **Windows / macOS (Chrome / Edge)**：打开 `https://aftercare.ccatelier.top`，点击地址栏右侧「安装 CC Shop」。
- **iOS Safari**：分享 → 「添加到主屏幕」。
- **Android Chrome**：右上角菜单 → 「安装应用」。

---

## 方式二：打包 Windows `.exe/.msi` 与 macOS `.dmg`（Tauri 2，开箱即编）
前提：安装 Node.js 22+ 与 Rust 工具链 (`rustup`)。
```bash
cd apps/web && npm ci && VITE_NATIVE_AUTH=1 VITE_API_BASE=https://aftercare.ccatelier.top npm run build
cd ../desktop && npm install
npm run build   # 无需 tauri init，直接产出 Windows .exe/.msi 或 macOS .dmg（约 8-12 MB）
```

---

## 方式三：打包 Android `.apk/.aab` 与 iOS `.ipa`（Capacitor 7）
前提：Android 需安装 Android Studio；iOS 需在 macOS 上安装 Xcode。
```bash
cd apps/web && npm ci && VITE_NATIVE_AUTH=1 VITE_API_BASE=https://aftercare.ccatelier.top npm run build
cd ../mobile && npm install
npx cap add android   # 或 npx cap add ios
npm run sync
npm run android       # 在 Android Studio 中签发 APK / AAB
```
