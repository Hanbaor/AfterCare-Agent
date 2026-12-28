import { useEffect, useRef, useState } from "react";

import { authFetch } from "../lib/nativeAuth";

interface NotifItem {
  id: string;
  category: string;
  title: string;
  body: string;
  link_url: string;
  read: boolean;
  created_at: string;
}

const CATEGORY_LABEL: Record<string, string> = {
  a2a_update: "A2A 协商",
  price_alert: "价格/库存",
  order_care: "履约关怀",
  return_update: "售后进展",
  memory_insight: "AI 记忆",
};

export function NotificationBell({
  signedIn,
  contextTag,
  csrf,
}: {
  signedIn: boolean;
  contextTag?: string;
  csrf?: string;
}) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotifItem[]>([]);
  const [unread, setUnread] = useState(0);
  const [loading, setLoading] = useState(false);
  const wrapRef = useRef<HTMLDivElement>(null);
  const ctxHeaders: Record<string, string> = {};
  if (contextTag) ctxHeaders["X-AfterCare-Context"] = contextTag;
  if (csrf) ctxHeaders["X-CSRF"] = csrf;

  async function refresh() {
    if (!signedIn) return;
    setLoading(true);
    try {
      const r = await authFetch("/api/notifications", { credentials: "same-origin" });
      if (!r.ok) return;
      const res = (await r.json()) as { unread_count: number; items: NotifItem[] };
      setItems(res.items || []);
      setUnread(res.unread_count || 0);
    } catch {
      // Optional header notification indicator
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!signedIn) {
      setItems([]);
      setUnread(0);
      return;
    }
    void refresh();
  }, [signedIn]);

  useEffect(() => {
    if (!open) return;
    function onClickOutside(e: MouseEvent) {
      if (wrapRef.current && !wrapRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onClickOutside);
    return () => document.removeEventListener("mousedown", onClickOutside);
  }, [open]);

  if (!signedIn) return null;

  async function openNotif(item: NotifItem) {
    if (!item.read) {
      try {
        await authFetch(`/api/notifications/${item.id}/read`, {
          method: "POST",
          credentials: "same-origin",
          headers: ctxHeaders,
        });
        setItems((prev) => prev.map((x) => (x.id === item.id ? { ...x, read: true } : x)));
        setUnread((n) => Math.max(0, n - 1));
      } catch {
        // ignore
      }
    }
    setOpen(false);
    if (item.link_url) {
      window.location.href = item.link_url;
    }
  }

  async function markAllRead() {
    try {
      await authFetch("/api/notifications/read-all", {
        method: "POST",
        credentials: "same-origin",
        headers: ctxHeaders,
      });
      setItems((prev) => prev.map((x) => ({ ...x, read: true })));
      setUnread(0);
    } catch {
      // ignore
    }
  }

  return (
    <div ref={wrapRef} className="relative">
      <button
        type="button"
        aria-label="智能消息通知"
        aria-expanded={open}
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) void refresh();
        }}
        className="cc-icon-link cc-hide-mobile relative"
        title="智能消息与降价提醒"
      >
        <svg
          className="size-[18px]"
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        >
          <path d="M18 8A6 6 0 0 0 6 8c0 7-3 9-3 9h18s-3-2-3-9" />
          <path d="M13.73 21a2 2 0 0 1-3.46 0" />
        </svg>
        {unread > 0 && (
          <b className="tabular absolute -top-0.5 right-0 grid min-w-4 place-items-center rounded-full bg-ink px-1 text-[10px] text-white">
            {unread > 9 ? "9+" : unread}
          </b>
        )}
      </button>

      {open && (
        <div className="absolute right-0 top-full z-50 mt-2 w-80 max-w-[calc(100vw-24px)] overflow-hidden rounded-xl border border-[#e6e3dc] bg-white shadow-xl">
          <div className="flex items-center justify-between border-b border-[#f0ede6] px-4 py-2.5">
            <span className="text-xs font-semibold text-ink">智能提醒 · {unread} 条未读</span>
            {unread > 0 && (
              <button
                type="button"
                onClick={() => void markAllRead()}
                className="text-[11px] text-ink-muted transition-colors hover:text-ink"
              >
                全部已读
              </button>
            )}
          </div>

          <div className="max-h-80 divide-y divide-[#f4f1eb] overflow-y-auto">
            {loading && items.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-ink-muted">正在加载…</p>
            ) : items.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-ink-muted">
                暂无新提醒，可在商品页开启降价 / 到货提醒
              </p>
            ) : (
              items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => void openNotif(item)}
                  className="flex w-full flex-col gap-1 px-4 py-3 text-left transition-colors hover:bg-[#faf8f4]"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded bg-[#f4f1eb] px-1.5 py-0.5 text-[10px] font-medium text-ink-2">
                      {CATEGORY_LABEL[item.category] || "商城提醒"}
                    </span>
                    {!item.read && <span className="size-1.5 rounded-full bg-ink" />}
                  </div>
                  <p className="text-xs font-semibold text-ink">{item.title}</p>
                  {item.body && (
                    <p className="line-clamp-2 text-[11px] leading-relaxed text-ink-muted">
                      {item.body}
                    </p>
                  )}
                </button>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
