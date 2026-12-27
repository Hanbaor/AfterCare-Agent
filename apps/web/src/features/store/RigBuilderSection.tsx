import { useEffect, useState } from "react";

import { authFetch } from "../../lib/nativeAuth";
const money = (cents: number) => "¥" + (cents / 100).toLocaleString("zh-CN", { minimumFractionDigits: 0, maximumFractionDigits: 2 });
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { cx } from "../../ui/cx";

interface RigScene {
  id: string;
  title: string;
  subtitle: string;
  default_budget_yuan: number;
  slot_count: number;
}

interface RigItem {
  slot_role: string;
  slot_title: string;
  product_id: number;
  name: string;
  brand: string;
  category: string;
  price_cents: number;
  image_url: string;
  product_url: string;
}

interface RigResult {
  scene: string;
  title: string;
  subtitle: string;
  budget_cents: number;
  total_cents: number;
  saved_cents: number;
  within_budget: boolean;
  utilization_pct: number;
  memory_applied: string[];
  items: RigItem[];
  signal_chain_note: string;
}

export function RigBuilderSection({
  contextTag,
  onBagChanged,
}: {
  contextTag?: string;
  onBagChanged?: () => void;
}) {
  const [scenes, setScenes] = useState<RigScene[]>([]);
  const [scene, setScene] = useState("bedroom_vocal");
  const [budget, setBudget] = useState(8000);
  const [note, setNote] = useState("");
  const [loading, setLoading] = useState(false);
  const [addingAll, setAddingAll] = useState(false);
  const [addedMsg, setAddedMsg] = useState("");
  const [result, setResult] = useState<RigResult | null>(null);

  useEffect(() => {
    authFetch("/api/agent/rig-scenes", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d?.scenes?.length) setScenes(d.scenes);
      })
      .catch(() => {});
  }, []);

  async function runBuild(targetScene = scene, targetBudget = budget) {
    setLoading(true);
    setAddedMsg("");
    try {
      const qs = new URLSearchParams({
        scene: targetScene,
        budget_yuan: String(targetBudget),
        ...(note.trim() ? { custom_note: note.trim() } : {}),
      });
      const r = await authFetch(`/api/agent/rig-builder?${qs.toString()}`, {
        credentials: "same-origin",
      });
      if (r.ok) {
        setResult((await r.json()) as RigResult);
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void runBuild("bedroom_vocal", 8000);
  }, []);

  async function addEntireRigToBag() {
    if (!result?.items.length) return;
    setAddingAll(true);
    setAddedMsg("");
    let okCount = 0;
    try {
      const mr = await authFetch("/api/me", { credentials: "same-origin" });
      if (!mr.ok) {
        setAddedMsg("请先登录后再一键加入购物车");
        return;
      }
      const md = (await mr.json()) as { context_tag?: string; csrf?: string };
      const ctx = contextTag || md.context_tag || "";
      const csrf = md.csrf || "";
      const mutHeaders: Record<string, string> = { "Content-Type": "application/json" };
      if (ctx) mutHeaders["X-AfterCare-Context"] = ctx;
      if (csrf) mutHeaders["X-CSRF"] = csrf;

      const curCart: Record<string, number> = {};
      const cartResp = await authFetch("/api/shopping/cart", { credentials: "same-origin" });
      if (cartResp.ok) {
        const cartData = (await cartResp.json()) as { lines?: Array<{ sku: string; quantity: number }> };
        for (const line of cartData.lines || []) {
          curCart[line.sku] = Number(line.quantity || 0);
        }
      }

      for (const item of result.items) {
        const pr = await authFetch(`/api/catalog/${item.product_id}`, { credentials: "same-origin" });
        if (!pr.ok) continue;
        const pdata = (await pr.json()) as { variants?: Array<{ sku: string; stock: number }> };
        const sku = (pdata.variants || []).find((v) => v.stock > 0)?.sku || pdata.variants?.[0]?.sku;
        if (!sku) continue;
        const prev = curCart[sku] || 0;
        const cr = await authFetch("/api/shopping/cart", {
          method: "POST",
          credentials: "same-origin",
          headers: mutHeaders,
          body: JSON.stringify({ sku, previous: prev, quantity: Math.min(99, prev + 1) }),
        });
        if (cr.ok) {
          curCart[sku] = prev + 1;
          okCount += 1;
        }
      }
      if (okCount > 0) {
        setAddedMsg(`已将 ${okCount} 件套装商品一键加入购物车`);
        window.dispatchEvent(new Event("bag-change"));
        onBagChanged?.();
      } else {
        setAddedMsg("加购未成功，请点击商品详情单独加入购物车");
      }
    } finally {
      setAddingAll(false);
    }
  }

  return (
    <section className="cc-home-section">
      <div className="page-container">
        <div className="rounded-2xl border border-[#e6e3dc] bg-white p-5 sm:p-7">
          <div className="flex flex-wrap items-end justify-between gap-4 border-b border-[#f0ede6] pb-4">
            <div>
              <p className="text-[11px] font-semibold tracking-wider text-ink-muted uppercase">
                AI 信号链配单引擎 · pgvector + CoALA
              </p>
              <h2 className="mt-1 text-lg font-semibold tracking-tight text-ink sm:text-xl">
                按预算一键搭整套设备
              </h2>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-ink-muted">总预算</span>
              <input
                type="range"
                min={3000}
                max={40000}
                step={1000}
                value={budget}
                onChange={(e) => setBudget(Number(e.target.value))}
                className="w-28 accent-ink sm:w-36"
                aria-label="套装总预算"
              />
              <span className="tabular min-w-20 text-sm font-semibold text-ink">
                ¥{budget.toLocaleString()}
              </span>
              <Button size="sm" disabled={loading} onClick={() => void runBuild(scene, budget)}>
                {loading ? "配单中…" : "重新配单"}
              </Button>
            </div>
          </div>

          {/* Scene pills */}
          <div className="mt-4 flex flex-wrap gap-2">
            {(scenes.length
              ? scenes
              : [
                  { id: "bedroom_vocal", title: "卧室翻唱录音棚", subtitle: "", default_budget_yuan: 8000, slot_count: 4 },
                  { id: "stage_guitar", title: "摇滚电吉他舞台", subtitle: "", default_budget_yuan: 18000, slot_count: 4 },
                  { id: "quiet_practice", title: "深夜静音练琴", subtitle: "", default_budget_yuan: 7500, slot_count: 3 },
                  { id: "chinese_folk", title: "国风民乐艺考", subtitle: "", default_budget_yuan: 9000, slot_count: 3 },
                  { id: "live_band_pa", title: "乐队现场扩声", subtitle: "", default_budget_yuan: 16000, slot_count: 3 },
                  { id: "electronic_dj", title: "电子与黑胶 DJ", subtitle: "", default_budget_yuan: 15000, slot_count: 3 },
                ]
            ).map((sc) => (
              <button
                key={sc.id}
                type="button"
                aria-pressed={scene === sc.id}
                onClick={() => {
                  setScene(sc.id);
                  setBudget(sc.default_budget_yuan);
                  void runBuild(sc.id, sc.default_budget_yuan);
                }}
                className={cx(
                  "rounded-full border px-3 py-1.5 text-xs font-medium transition-colors",
                  scene === sc.id
                    ? "border-ink bg-ink text-white"
                    : "border-[#e6e3dc] bg-[#faf8f4] text-ink-2 hover:border-ink",
                )}
              >
                {sc.title}
              </button>
            ))}
          </div>

          <div className="mt-3 flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="可选偏好：如 喜欢 Fender / 偏好便携 / 女声录音…"
              className="h-8 flex-1 min-w-48 rounded-lg border border-[#e6e3dc] bg-[#faf8f4] px-3 text-xs text-ink placeholder:text-ink-muted focus:border-ink focus:outline-none"
            />
          </div>

          {result && (
            <div className="mt-5 space-y-4">
              {result.memory_applied.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 rounded-lg bg-[#faf8f4] px-3 py-2 text-xs text-ink-2">
                  <span className="rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold text-white">
                    CoALA 记忆已融合
                  </span>
                  <span className="truncate">{result.memory_applied.slice(0, 2).join(" · ")}</span>
                </div>
              )}

              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {result.items.map((item, idx) => (
                  <a
                    key={item.product_id}
                    href={item.product_url}
                    className="group flex flex-col overflow-hidden rounded-xl border border-[#ece9e2] bg-[#faf8f4] transition-colors hover:border-ink"
                  >
                    <div className="relative aspect-square overflow-hidden bg-[#f4f1eb]">
                      <Art
                        name={item.name}
                        src={item.image_url || undefined}
                        className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                      />
                      <span className="absolute top-2.5 left-2.5 rounded-full bg-white/92 px-2 py-0.5 text-[10px] font-semibold text-ink shadow-xs">
                        {idx + 1}. {item.slot_title}
                      </span>
                    </div>
                    <div className="flex flex-1 flex-col justify-between p-3">
                      <div>
                        <p className="text-[11px] text-ink-muted">{item.brand}</p>
                        <p className="mt-0.5 line-clamp-2 text-xs font-medium text-ink">
                          {item.name}
                        </p>
                      </div>
                      <p className="tabular mt-2 text-sm font-semibold text-ink">
                        {money(item.price_cents)}
                      </p>
                    </div>
                  </a>
                ))}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-[#f4f1eb] px-4 py-3">
                <div className="text-xs text-ink-2">
                  <span className="font-semibold text-ink">整套合计 {money(result.total_cents)}</span>
                  <span className="mx-2 text-ink-muted">·</span>
                  <span>{result.signal_chain_note}</span>
                </div>
                <div className="flex items-center gap-3">
                  {addedMsg && <span className="text-xs font-medium text-ink">{addedMsg}</span>}
                  <Button
                    size="sm"
                    disabled={addingAll || !result.items.length}
                    onClick={() => void addEntireRigToBag()}
                  >
                    {addingAll ? "正在加入…" : "一键整套加入购物车"}
                  </Button>
                </div>
              </div>
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
