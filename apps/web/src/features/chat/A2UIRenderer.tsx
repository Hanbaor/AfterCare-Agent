import { useEffect, useState } from "react";

import { authFetch } from "../../lib/nativeAuth";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { cx } from "../../ui/cx";

interface RigWidget {
  type: "a2ui.rig_bundle";
  title: string;
  subtitle: string;
  budget_cents: number;
  total_cents: number;
  within_budget: boolean;
  signal_chain_note: string;
  items: Array<{
    slot_title: string;
    product_id: number;
    name: string;
    brand: string;
    price_cents: number;
    image_url: string;
    product_url: string;
  }>;
}

interface ElicitationWidget {
  type: "a2ui.mcp_elicitation";
  title: string;
  protocol: string;
  base_query: string;
  fields: Array<{
    id: string;
    label: string;
    options: string[];
  }>;
}

interface KGWidget {
  type: "a2ui.kg_companions";
  title: string;
  role_label: string;
  elapsed_ms: number;
  companions: Array<{
    id: number;
    name: string;
    brand: string;
    price_cents: number;
    image_url: string;
    product_url: string;
    relation_badge: string;
    rationale: string;
  }>;
}

type A2UIWidget = RigWidget | ElicitationWidget | KGWidget;

export function A2UIRenderer({
  query,
  onRefine,
}: {
  query: string;
  onRefine?: (refinedPrompt: string) => void;
}) {
  const [widget, setWidget] = useState<A2UIWidget | null>(null);
  const [picked, setPicked] = useState<Record<string, string>>({});
  const [adding, setAdding] = useState(false);
  const [addMsg, setAddMsg] = useState("");

  useEffect(() => {
    const clean = (query || "").trim();
    if (clean.length < 2) {
      setWidget(null);
      return;
    }
    let active = true;
    setPicked({});
    setAddMsg("");
    authFetch("/api/agent/a2ui-suggest?" + new URLSearchParams({ q: clean }), {
      credentials: "same-origin",
    })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (active) setWidget((d?.widget as A2UIWidget) || null);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [query]);

  if (!widget) return null;

  async function addRigToCart(w: RigWidget) {
    setAdding(true);
    setAddMsg("");
    let okCount = 0;
    try {
      const mr = await authFetch("/api/me", { credentials: "same-origin" });
      if (!mr.ok) {
        setAddMsg("请先登录后再一键加购");
        return;
      }
      const md = (await mr.json()) as { context_tag?: string; csrf?: string };
      const headers: Record<string, string> = { "Content-Type": "application/json" };
      if (md.context_tag) headers["X-AfterCare-Context"] = md.context_tag;
      if (md.csrf) headers["X-CSRF"] = md.csrf;

      const curCart: Record<string, number> = {};
      const cr = await authFetch("/api/shopping/cart", { credentials: "same-origin" });
      if (cr.ok) {
        const cd = (await cr.json()) as { lines?: Array<{ sku: string; quantity: number }> };
        for (const l of cd.lines || []) curCart[l.sku] = Number(l.quantity || 0);
      }

      for (const it of w.items) {
        const pr = await authFetch(`/api/catalog/${it.product_id}`, { credentials: "same-origin" });
        if (!pr.ok) continue;
        const pd = (await pr.json()) as { variants?: Array<{ sku: string; stock: number }> };
        const sku = (pd.variants || []).find((v) => v.stock > 0)?.sku || pd.variants?.[0]?.sku;
        if (!sku) continue;
        const prev = curCart[sku] || 0;
        const resp = await authFetch("/api/shopping/cart", {
          method: "POST",
          credentials: "same-origin",
          headers,
          body: JSON.stringify({ sku, previous: prev, quantity: Math.min(99, prev + 1) }),
        });
        if (resp.ok) {
          curCart[sku] = prev + 1;
          okCount += 1;
        }
      }
      if (okCount > 0) {
        setAddMsg(`已将 ${okCount} 件套装加入购物车`);
        window.dispatchEvent(new Event("bag-change"));
      }
    } finally {
      setAdding(false);
    }
  }

  if (widget.type === "a2ui.mcp_elicitation") {
    return (
      <div className="mt-3 rounded-xl border border-[#e6e3dc] bg-[#faf8f4] p-3.5 text-xs space-y-3">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-ink">{widget.title}</span>
          <span className="rounded bg-ink px-1.5 py-0.5 text-[10px] font-medium text-white">
            MCP Elicitation
          </span>
        </div>
        {widget.fields.map((f) => (
          <div key={f.id} className="space-y-1.5">
            <p className="text-[11px] font-medium text-ink-muted">{f.label}</p>
            <div className="flex flex-wrap gap-1.5">
              {f.options.map((opt) => (
                <button
                  key={opt}
                  type="button"
                  aria-pressed={picked[f.id] === opt}
                  onClick={() => setPicked((p) => ({ ...p, [f.id]: opt }))}
                  className={cx(
                    "rounded-full border px-2.5 py-1 text-[11px] transition-colors",
                    picked[f.id] === opt
                      ? "border-ink bg-ink text-white"
                      : "border-[#e2dfd8] bg-white text-ink-2 hover:border-ink",
                  )}
                >
                  {opt}
                </button>
              ))}
            </div>
          </div>
        ))}
        {onRefine && (
          <div className="flex justify-end">
            <Button
              size="sm"
              disabled={Object.keys(picked).length === 0}
              onClick={() => {
                const parts = [
                  widget.base_query,
                  picked.budget ? `预算 ${picked.budget}` : "",
                  picked.scene ? `主要用于 ${picked.scene}` : "",
                ].filter(Boolean);
                onRefine(parts.join("，"));
              }}
            >
              按条件精准推荐 ›
            </Button>
          </div>
        )}
      </div>
    );
  }

  if (widget.type === "a2ui.rig_bundle") {
    return (
      <div className="mt-3 rounded-xl border border-[#e6e3dc] bg-[#faf8f4] p-3.5 text-xs space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <span className="rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold text-white">
              A2UI 信号链配单
            </span>
            <h4 className="mt-1 font-semibold text-ink">{widget.title}</h4>
          </div>
          <strong className="tabular text-sm text-ink">{money(widget.total_cents)}</strong>
        </div>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {widget.items.map((it) => (
            <a
              key={it.product_id}
              href={it.product_url}
              className="flex items-center gap-2 rounded-lg border border-[#ece9e2] bg-white p-2 hover:border-ink"
            >
              <div className="size-11 shrink-0 overflow-hidden rounded bg-[#f4f1eb]">
                <Art name={it.name} src={it.image_url || undefined} className="h-full w-full object-cover" />
              </div>
              <div className="min-w-0">
                <p className="text-[10px] text-ink-muted">{it.slot_title}</p>
                <p className="truncate font-medium text-ink">{it.name}</p>
                <p className="tabular text-[11px] font-semibold text-ink">{money(it.price_cents)}</p>
              </div>
            </a>
          ))}
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <span className="text-[11px] text-ink-muted">{addMsg || widget.signal_chain_note}</span>
          <Button size="sm" disabled={adding} onClick={() => void addRigToCart(widget)}>
            {adding ? "加购中…" : "一键整套加购"}
          </Button>
        </div>
      </div>
    );
  }

  if (widget.type === "a2ui.kg_companions") {
    return (
      <div className="mt-3 rounded-xl border border-[#e6e3dc] bg-[#faf8f4] p-3 text-xs space-y-2">
        <div className="flex items-center justify-between gap-2">
          <span className="font-semibold text-ink">{widget.title}</span>
          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] text-ink-muted">
            HippoRAG 2 · {widget.elapsed_ms}ms
          </span>
        </div>
        <div className="grid gap-1.5 sm:grid-cols-3">
          {widget.companions.map((c) => (
            <a
              key={c.id}
              href={c.product_url}
              className="flex items-center gap-2 rounded-lg border border-[#ece9e2] bg-white p-2 hover:border-ink"
            >
              <div className="size-10 shrink-0 overflow-hidden rounded bg-[#f4f1eb]">
                <Art name={c.name} src={c.image_url || undefined} className="h-full w-full object-cover" />
              </div>
              <div className="min-w-0">
                <span className="text-[10px] font-medium text-ink-muted">{c.relation_badge}</span>
                <p className="truncate font-medium text-ink">{c.name}</p>
                <p className="tabular text-[11px] font-semibold text-ink">{money(c.price_cents)}</p>
              </div>
            </a>
          ))}
        </div>
      </div>
    );
  }

  return null;
}
