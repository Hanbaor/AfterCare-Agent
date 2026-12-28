import type { CapacitorConfig } from "@capacitor/cli";

const bundledMode = process.env.CAP_BUNDLED === "1";

const config: CapacitorConfig = {
  appId: "top.ccatelier.ccshop",
  appName: "CC Shop",
  webDir: "../web/dist",
  ...(bundledMode
    ? {
        server: {
          androidScheme: "https",
          iosScheme: "https",
        },
      }
    : {
        server: {
          url: process.env.CAP_SERVER_URL || "https://aftercare.ccatelier.top",
          cleartext: false,
          androidScheme: "https",
          iosScheme: "https",
          allowNavigation: ["aftercare.ccatelier.top", "uri.amap.com"],
        },
      }),
  ios: {
    contentInset: "automatic",
    preferredContentMode: "mobile",
    backgroundColor: "#faf9f6",
    allowsLinkPreview: false,
  },
  android: {
    allowMixedContent: false,
    backgroundColor: "#faf9f6",
    captureInput: true,
    webContentsDebuggingEnabled: false,
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 900,
      launchAutoHide: true,
      backgroundColor: "#faf9f6",
      showSpinner: false,
      androidScaleType: "CENTER_INSIDE",
      splashFullScreen: false,
      splashImmersive: false,
    },
    StatusBar: {
      style: "LIGHT",
      backgroundColor: "#faf9f6",
      overlaysWebView: false,
    },
    Keyboard: {
      resize: "body",
      resizeOnFullScreen: true,
    },
  },
};

export default config;
