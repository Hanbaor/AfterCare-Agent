import { useState } from "react";
import { money, type Api, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { assistCard } from "./cards";

type RigOption = {
  id: number;
  name: string;
  brand?: string;
  price_cents: number;
  stock_total: number;
  image_url?: string | null;
  sku: string;
  variant_label?: string;
  url: string;
};

type RigSlot = {
  role: string;
  selected_index: number;
  options: RigOption[];
};

export function RigBuilderCard({ data, api }: { data: Row; api: Api }) {
  const slots: RigSlot[] = Array.isArray(data.slots) ? data.slots : [];
  const [choices, setChoices] = useState<number[]>(() => slots.map((s) => s.selected_index || 0));
  const [checked, setChecked] = useState<boolean[]>(() => slots.map(() => true));
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");

  const selectedItems = slots
    .map((slot, idx) => ({
      role: slot.role,
      enabled: checked[idx],
      item: slot.options[choices[idx] || 0] || slot.options[0],
    }))
    .filter((x) => x.item);

  const totalCents = selectedItems
    .filter((x) => x.enabled)
    .reduce((sum, x) => sum + (x.item.price_cents || 0), 0);
  const budgetCents = Number(data.budget_cents || 0);
  const withinBudget = budgetCents <= 0 || totalCents <= budgetCents;

  async function addAllToBag() {
    const active = selectedItems.filter((x) => x.enabled && x.item.sku);
    if (!active.length || busy) return;
    setBusy(true);
    setError("");
    setStatus("");
    try {
      const cart = await api("shopping/cart");
      const qtyBySku: Record<string, number> = {};
      for (const line of cart.lines || []) {
        qtyBySku[line.sku] = Number(line.quantity || 0);
      }
      let added = 0;
      for (const entry of active) {
        const prev = qtyBySku[entry.item.sku] || 0;
        await api("shopping/cart", {
          sku: entry.item.sku,
          quantity: prev + 1,
          previous: prev,
        });
        qtyBySku[entry.item.sku] = prev + 1;
        added += 1;
      }
      setStatus(`已将 ${added} 件乐器与设备加入购物袋。`);
    } catch (e) {
      setError((e as Error).message || "加入购物袋失败");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={assistCard + " space-y-3"}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <small className="text-[11px] font-medium uppercase tracking-wide text-ink-muted">
            AI 智能配单 · {data.ui_protocol || "A2UI/1.0"}
          </small>
          <h3 className="mt-0.5 text-sm font-semibold text-ink">{data.title}</h3>
        </div>
        {budgetCents > 0 && (
          <span
            className={
              "tabular rounded px-2 py-0.5 text-xs font-medium " +
              (withinBudget ? "bg-success-soft text-success" : "bg-warning-soft text-warning")
            }
          >
            预算 {money(budgetCents)} · {withinBudget ? "预算内" : "略超预算"}
          </span>
        )}
      </div>

      <div className="divide-y divide-hairline-soft border-y border-hairline-soft">
        {slots.map((slot, idx) => {
          const opt = slot.options[choices[idx] || 0] || slot.options[0];
          if (!opt) return null;
          return (
            <div key={slot.role + idx} className="flex flex-col gap-2 py-2.5 sm:flex-row sm:items-center">
              <div className="flex min-w-0 flex-1 items-center gap-2.5">
                <input
                  type="checkbox"
                  checked={Boolean(checked[idx])}
                  aria-label={`选择 ${slot.role}`}
                  onChange={(e) =>
                    setChecked((prev) => prev.map((v, i) => (i === idx ? e.target.checked : v)))
                  }
                />
                <Art name={opt.name} src={opt.image_url} className="size-11 shrink-0 rounded" />
                <div className="min-w-0 flex-1">
                  <span className="block text-[11px] text-ink-muted">{slot.role}</span>
                  <a
                    href={opt.url}
                    className="block truncate text-xs font-medium text-ink hover:underline"
                  >
                    {opt.name}
                  </a>
                </div>
              </div>
              <div className="flex items-center justify-between gap-2 sm:justify-end">
                {slot.options.length > 1 && (
                  <select
                    aria-label={`替换 ${slot.role}`}
                    value={choices[idx] || 0}
                    onChange={(e) => {
                      const nextIdx = Number(e.target.value);
                      setChoices((prev) => prev.map((v, i) => (i === idx ? nextIdx : v)));
                    }}
                    className="h-7 max-w-[165px] rounded border border-hairline bg-canvas px-2 text-xs text-ink focus:border-ink focus:outline-none"
                  >
                    {slot.options.map((alt, altIdx) => (
                      <option key={alt.id} value={altIdx}>
                        {alt.brand ? `${alt.brand} ` : ""}{alt.name.slice(0, 14)} · {money(alt.price_cents)}
                      </option>
                    ))}
                  </select>
                )}
                <b className="tabular shrink-0 text-xs font-semibold text-ink">
                  {money(opt.price_cents)}
                </b>
              </div>
            </div>
          );
        })}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs text-ink-muted">
          套装合计 <strong className="tabular text-sm font-bold text-ink">{money(totalCents)}</strong>
        </div>
        <Button size="sm" disabled={busy || !selectedItems.some((x) => x.enabled)} onClick={() => void addAllToBag()}>
          {busy ? "正在加入…" : "一键整套加入购物袋"}
        </Button>
      </div>

      {status && (
        <p role="status" className="rounded bg-success-soft px-3 py-1.5 text-xs text-success">
          {status}{" "}
          <a href="/bag" className="font-medium underline underline-offset-2">
            打开购物袋 →
          </a>
        </p>
      )}
      {error && (
        <p role="alert" className="text-xs text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
