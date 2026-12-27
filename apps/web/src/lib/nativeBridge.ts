/** Runtime bridge for Capacitor 7 (iOS/Android), Tauri 2 (Desktop), and PWA Standalone. */

type CapPluginMap = {
  App?: {
    addListener: (
      event: string,
      cb: (data: { canGoBack?: boolean; url?: string }) => void,
    ) => Promise<{ remove: () => void }>;
    minimizeApp?: () => Promise<void>;
    exitApp?: () => Promise<void>;
  };
  StatusBar?: {
    setStyle?: (opts: { style: string }) => Promise<void>;
    setBackgroundColor?: (opts: { color: string }) => Promise<void>;
  };
  Haptics?: {
    impact?: (opts: { style: "LIGHT" | "MEDIUM" | "HEAVY" }) => Promise<void>;
  };
  Share?: {
    share?: (opts: { title?: string; text?: string; url?: string }) => Promise<void>;
  };
};

interface CapGlobal {
  isNativePlatform?: () => boolean;
  getPlatform?: () => string;
  Plugins?: CapPluginMap;
}

function getCap(): CapGlobal | undefined {
  return (window as unknown as { Capacitor?: CapGlobal }).Capacitor;
}

export function getAppPlatform(): "ios" | "android" | "desktop" | "pwa" | "web" {
  const cap = getCap();
  if (cap?.isNativePlatform?.()) {
    const p = cap.getPlatform?.();
    if (p === "ios") return "ios";
    if (p === "android") return "android";
  }
  if ("__TAURI_INTERNALS__" in window) return "desktop";
  if (
    window.matchMedia?.("(display-mode: standalone)").matches ||
    (window.navigator as unknown as { standalone?: boolean }).standalone === true
  ) {
    return "pwa";
  }
  return "web";
}

export function initNativeBridge(): void {
  const platform = getAppPlatform();
  document.documentElement.dataset.appPlatform = platform;

  const cap = getCap();
  if (!cap?.isNativePlatform?.()) return;
  const plugins = cap.Plugins;
  if (!plugins) return;

  // Style native status bar to match CC Shop warm ivory header
  plugins.StatusBar?.setStyle?.({ style: "LIGHT" }).catch(() => {});
  if (platform === "android") {
    plugins.StatusBar?.setBackgroundColor?.({ color: "#faf9f6" }).catch(() => {});
  }

  // Handle Android hardware back button cleanly inside SPA
  plugins.App?.addListener("backButton", ({ canGoBack }) => {
    if (canGoBack && location.pathname !== "/") {
      history.back();
    } else if (plugins.App?.minimizeApp) {
      plugins.App.minimizeApp().catch(() => {});
    }
  }).catch(() => {});

  // Handle Universal Links / Android App Links (https://aftercare.ccatelier.top/...)
  plugins.App?.addListener("appUrlOpen", ({ url }) => {
    if (!url) return;
    try {
      const parsed = new URL(url);
      if (parsed.hostname === "aftercare.ccatelier.top") {
        const nextPath = parsed.pathname + parsed.search + parsed.hash;
        if (nextPath && nextPath !== location.pathname + location.search) {
          location.assign(nextPath);
        }
      }
    } catch {
      // ignore invalid deep-link URI
    }
  }).catch(() => {});
}

export function hapticTap(style: "LIGHT" | "MEDIUM" = "LIGHT"): void {
  const cap = getCap();
  if (cap?.isNativePlatform?.()) {
    cap.Plugins?.Haptics?.impact?.({ style }).catch(() => {});
  }
}

export async function shareLink(opts: {
  title: string;
  text?: string;
  url: string;
}): Promise<"native" | "clipboard" | "none"> {
  const cap = getCap();
  if (cap?.isNativePlatform?.() && cap.Plugins?.Share?.share) {
    try {
      await cap.Plugins.Share.share(opts);
      return "native";
    } catch {
      // fall through
    }
  }
  if (typeof navigator !== "undefined" && navigator.share) {
    try {
      await navigator.share(opts);
      return "native";
    } catch {
      // user cancelled or unsupported
    }
  }
  try {
    await navigator.clipboard?.writeText(opts.url);
    return "clipboard";
  } catch {
    return "none";
  }
}
