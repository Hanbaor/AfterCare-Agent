import { useEffect, useState, type FormEvent } from "react";

import { authFetch } from "../../lib/nativeAuth";
import type { Me } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";
import { toast } from "../../ui/Toast";

const TIME_SLOTS = ["10:30–12:00", "14:00–16:00", "16:30–18:30", "19:00–20:30"] as const;

function defaultTomorrow(): string {
  const d = new Date(Date.now() + 86400 * 1000);
  return d.toISOString().slice(0, 10);
}

export function TrialBookingModal({
  open,
  onClose,
  me,
  productId,
  productName,
  storeId,
  storeName,
}: {
  open: boolean;
  onClose: () => void;
  me: Me | null;
  productId: number;
  productName: string;
  storeId?: string;
  storeName?: string;
}) {
  const [date, setDate] = useState(() => defaultTomorrow());
  const [slot, setSlot] = useState<(typeof TIME_SLOTS)[number]>("14:00–16:00");
  const [phone, setPhone] = useState("13800138000");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirmed, setConfirmed] = useState<{
    store_name: string;
    store_address: string;
    amap_nav_url: string;
    preferred_date: string;
    time_slot: string;
  } | null>(null);

  const [storeLoc, setStoreLoc] = useState<{ address?: string; city?: string; hours?: string; phone?: string } | null>(null);

  useEffect(() => {
    if (!open || !storeId) return;
    let alive = true;
    authFetch(`/api/catalog/shops/${encodeURIComponent(storeId)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (alive && d?.pickup) setStoreLoc(d.pickup);
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [open, storeId]);

  if (!open) return null;

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!me) return;
    setBusy(true);
    try {
      const r = await authFetch("/api/trials", {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF": me.csrf,
          "X-AfterCare-Context": me.context_tag,
        },
        body: JSON.stringify({
          product_id: productId,
          product_name: productName,
          store_id: storeId || "",
          preferred_date: date,
          time_slot: slot,
          buyer_phone: phone.trim(),
          note: note.trim(),
        }),
      });
      const d = await r.json();
      if (!r.ok) throw new Error(d?.detail || "预约提交失败");
      setConfirmed(d.booking);
      toast("线下试音预约已确认");
    } catch (err) {
      toast((err as Error).message || "预约提交失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center bg-black/45 p-4"
      role="dialog"
      aria-modal="true"
      aria-label="预约到店试音"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          setConfirmed(null);
          onClose();
        }
      }}
    >
      <div className="w-full max-w-md rounded-2xl border border-[#e6e3dc] bg-white p-5 shadow-2xl sm:p-6">
        <div className="flex items-start justify-between gap-3 border-b border-[#f0ede6] pb-3">
          <div>
            <h2 className="text-base font-semibold text-ink">预约线下门店试音</h2>
            <p className="mt-0.5 line-clamp-1 text-xs text-ink-muted">
              {storeName || "CC Shop 认证琴行"} · {productName}
            </p>
          </div>
          <button
            type="button"
            onClick={() => {
              setConfirmed(null);
              onClose();
            }}
            className="text-sm text-ink-muted hover:text-ink"
            aria-label="关闭"
          >
            ×
          </button>
        </div>

        {confirmed ? (
          <div className="mt-4 space-y-4 text-xs">
            <div className="rounded-xl border border-[#e6e3dc] bg-[#faf8f4] p-4 space-y-1.5">
              <p className="font-semibold text-ink">预约已确认 · {confirmed.store_name}</p>
              <p className="text-ink-2">
                时间：{confirmed.preferred_date} {confirmed.time_slot}
              </p>
              {confirmed.store_address && (
                <p className="text-ink-2">门店：{confirmed.store_address}</p>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-end gap-2">
              {confirmed.amap_nav_url && (
                <a
                  href={confirmed.amap_nav_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-8 items-center rounded-md border border-hairline px-3 text-xs font-medium text-ink hover:border-ink"
                >
                  高德地图导航 ↗
                </a>
              )}
              <Button
                size="sm"
                onClick={() => {
                  setConfirmed(null);
                  onClose();
                }}
              >
                完成
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={(e) => void submit(e)} className="mt-4 space-y-3.5 text-xs">
            {storeLoc?.address && (
              <div className="rounded-xl border border-[#ece9e2] bg-[#faf8f4] px-3.5 py-2.5 text-xs text-ink-2 space-y-0.5">
                <p className="font-medium text-ink">
                  试音门店：{storeLoc.city ? `${storeLoc.city} · ` : ""}{storeLoc.address}
                </p>
                {(storeLoc.hours || storeLoc.phone) && (
                  <p className="text-ink-muted">
                    {[storeLoc.hours ? `营业时间 ${storeLoc.hours}` : "", storeLoc.phone].filter(Boolean).join(" · ")}
                  </p>
                )}
              </div>
            )}
            <div>
              <label className="mb-1 block font-medium text-ink">预约日期</label>
              <input
                type="date"
                className={inputClass}
                value={date}
                onChange={(e) => setDate(e.target.value)}
                required
              />
            </div>

            <div>
              <span className="mb-1.5 block font-medium text-ink">试音时段</span>
              <div className="grid grid-cols-2 gap-2">
                {TIME_SLOTS.map((s) => (
                  <button
                    key={s}
                    type="button"
                    aria-pressed={slot === s}
                    onClick={() => setSlot(s)}
                    className={cx(
                      "rounded-lg border py-2 text-center text-xs transition-colors",
                      slot === s
                        ? "border-ink bg-ink font-medium text-white"
                        : "border-hairline bg-canvas text-ink-2 hover:border-ink",
                    )}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="mb-1 block font-medium text-ink">联系电话</label>
              <input
                type="tel"
                className={inputClass}
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                placeholder="用于门店备琴确认"
                required
              />
            </div>

            <div>
              <label className="mb-1 block font-medium text-ink">试音备注（可选）</label>
              <input
                type="text"
                className={inputClass}
                value={note}
                onChange={(e) => setNote(e.target.value)}
                placeholder="如：想对比同价位另一把型号 / 偏好低弦距"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2">
              <Button type="button" size="sm" variant="ghost" onClick={onClose}>
                取消
              </Button>
              <Button type="submit" size="sm" disabled={busy}>
                {busy ? "提交中…" : "确认预约试音"}
              </Button>
            </div>
          </form>
        )}
      </div>
    </div>
  );
}
