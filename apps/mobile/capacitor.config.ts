import type { CapacitorConfig } from "@capacitor/cli";

const config: CapacitorConfig = {
  appId: "top.ccatelier.ccshop",
  appName: "CC Shop",
  webDir: "../web/dist",
  server: {
    url: process.env.CAP_SERVER_URL || "https://aftercare.ccatelier.top",
    cleartext: false,
    androidScheme: "https",
  },
  ios: {
    contentInset: "automatic",
    preferredContentMode: "mobile",
  },
  android: {
    allowMixedContent: false,
    backgroundColor: "#faf9f6",
  },
};

export default config;
