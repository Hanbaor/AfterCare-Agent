import { useEffect, useState } from "react";

import { getAppPlatform } from "../lib/nativeBridge";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

const DISMISS_KEY = "cc-shop-install-banner-dismissed-v1";

export function AppInstallBanner() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null);
  const [iosHint, setIosHint] = useState(false);
  const [dismissed, setDismissed] = useState(true);

  useEffect(() => {
    if (getAppPlatform() !== "web") return;
    try {
      const ts = Number(localStorage.getItem(DISMISS_KEY) || "0");
      if (ts && Date.now() - ts < 30 * 86400 * 1000) return;
    } catch {
      // ignore storage errors
    }

    const ua = navigator.userAgent || "";
    const isIosSafari =
      /iPad|iPhone|iPod/.test(ua) && /Safari/.test(ua) && !/CriOS|FxiOS|EdgiOS/.test(ua);
    if (isIosSafari) {
      setIosHint(true);
      setDismissed(false);
    }

    function onBeforeInstall(e: Event) {
      e.preventDefault();
      setDeferred(e as BeforeInstallPromptEvent);
      setDismissed(false);
    }
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    return () => window.removeEventListener("beforeinstallprompt", onBeforeInstall);
  }, []);

  if (dismissed || (!deferred && !iosHint)) return null;

  function dismiss() {
    setDismissed(true);
    try {
      localStorage.setItem(DISMISS_KEY, String(Date.now()));
    } catch {
      // ignore
    }
  }

  async function install() {
    if (!deferred) return;
    try {
      await deferred.prompt();
      await deferred.userChoice;
    } finally {
      setDeferred(null);
      dismiss();
    }
  }

  return (
    <div
      role="region"
      aria-label="安装 CC Shop 应用"
      className="border-b border-hairline-soft bg-[#f4f1eb] px-3 py-2 text-xs text-ink md:hidden"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="min-w-0">
          <strong className="font-semibold">CC Shop App</strong>
          <span className="ml-1.5 text-ink-muted">
            {deferred ? "添加到主屏幕，享全屏原生购物体验" : "点击底部分享 →「添加到主屏幕」"}
          </span>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {deferred && (
            <button
              type="button"
              onClick={() => void install()}
              className="rounded-full bg-ink px-2.5 py-1 text-[11px] font-medium text-white"
            >
              安装
            </button>
          )}
          <button
            type="button"
            onClick={dismiss}
            aria-label="关闭安装提示"
            className="px-1.5 py-1 text-ink-muted hover:text-ink"
          >
            ✕
          </button>
        </div>
      </div>
    </div>
  );
}
