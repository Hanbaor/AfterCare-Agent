# CC Shop Native Mobile App (Android & iOS · Capacitor 7)

CC Shop 移动客户端基于 **Capacitor 7** 封装，完整复用线上旗舰商城与 2026 智能体能力（拍照识琴 Qwen3-VL、语音提问、A2UI 信号链配单、HippoRAG 2 图谱搭配、CoALA/A-MEM 记忆与 O2O 试音预约），并通过 `apps/web/src/lib/nativeAuth.ts` + `nativeBridge.ts` 接入原生状态栏、硬件返回键、深链路由、触觉反馈、原生分享与 Bearer JWT 令牌续期。

## 1. 即刻体验（无需编译：PWA 安装）
- **iOS Safari**：访问 `https://aftercare.ccatelier.top` → 点击底部分享按钮 → 选择「添加到主屏幕」。
- **Android Chrome / Edge**：访问 `https://aftercare.ccatelier.top` → 点击顶部安装条或浏览器菜单「安装应用」。

## 2. 构建原生 Android App（APK / AAB）
前置依赖：Node.js 22+、JDK 17、Android Studio（含 Android SDK 35）。

```bash
cd apps/mobile
npm install
# 同步最新前端静态资源与 Capacitor 插件（默认直连生产 HTTPS；加 CAP_BUNDLED=1 可离线打包 dist）
npm run sync:android
# 在 Android Studio 打开并签名打包 Release APK / Google Play AAB
npm run android
# 或命令行直接构建 Debug APK：
cd android && ./gradlew assembleDebug
```

已预配置能力（位于 `android/app/src/main/AndroidManifest.xml`）：
- **Android App Links 深链**：自动拦截 `https://aftercare.ccatelier.top/*` 在 App 内直达商品页/订单页；
- **相机与麦克风权限**：支持「拍照识琴（Qwen3-VL）」与「语音提问」；
- **品牌启动图与自适应图标**：全部采用 CC Shop 旗舰暖象牙白视觉体系（`#faf9f6` / `#171513`）。

## 3. 构建原生 iOS App（IPA / TestFlight / App Store）
前置依赖：macOS、Xcode 16+、CocoaPods。

```bash
cd apps/mobile
npm install
npm run sync:ios
npm run ios
```

已预配置能力（位于 `ios/App/App/Info.plist`）：
- `NSCameraUsageDescription` / `NSPhotoLibraryUsageDescription`（拍照识琴与售后验损照片上传）；
- `NSMicrophoneUsageDescription` / `NSSpeechRecognitionUsageDescription`（买家中文语音提问）；
- `viewport-fit=cover` 与 `env(safe-area-inset-*)` 灵动岛/底部安全区全适配。

## 4. 构建桌面端 App（Windows / macOS · Tauri 2）
详见 `apps/desktop/`：

```bash
cd apps/web && npm run build
cd ../desktop && npm install && npm run build
```
