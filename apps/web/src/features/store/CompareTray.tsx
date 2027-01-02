import { useEffect, useState } from "react";
import { authFetch } from "../../lib/nativeAuth";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { toast } from "../../ui/Toast";

const KEY = "cc-compare-ids";
const EVT = "cc-compare-changed";

interface CompareResult {
  items: Array<{
    id: number;
    name: string;
    brand: string;
    category: string;
    price_cents: number;
    image_url: string;
    product_url: string;
    review_count: number;
    review_avg: number;
    specs: Record<string, string>;
  }>;
  spec_keys: string[];
  memory_applied: string[];
  verdict: string;
  highlights: {
    best_value_id: number;
    flagship_id: number;
    top_rated_id: number;
  };
}

export function readCompareIds(): number[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((x) => typeof x === "number").slice(0, 3) : [];
  } catch {
    return [];
  }
}

export function toggleCompareId(id: number): boolean {
  const cur = readCompareIds();
  let next: number[];
  let added = false;
  if (cur.includes(id)) {
    next = cur.filter((x) => x !== id);
  } else if (cur.length >= 3) {
    toast("最多同时对比 3 款乐器");
    return false;
  } else {
    next = [...cur, id];
    added = true;
  }
  localStorage.setItem(KEY, JSON.stringify(next));
  window.dispatchEvent(new Event(EVT));
  return added;
}

export function clearCompareIds() {
  localStorage.removeItem(KEY);
  window.dispatchEvent(new Event(EVT));
}

export function useCompareIds() {
  const [ids, setIds] = useState<number[]>(() => readCompareIds());
  useEffect(() => {
    const sync = () => setIds(readCompareIds());
    window.addEventListener(EVT, sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener(EVT, sync);
      window.removeEventListener("storage", sync);
    };
  }, []);
  return ids;
}

export function CompareTray({ path = "/" }: { path?: string }) {
  const ids = useCompareIds();
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<CompareResult | null>(null);
  const [err, setErr] = useState("");

  async function openCompare() {
    if (ids.length < 2) return;
    setOpen(true);
    setLoading(true);
    setErr("");
    try {
      const r = await authFetch(`/api/agent/compare?ids=${encodeURIComponent(ids.join(","))}`, {
        credentials: "same-origin",
      });
      if (!r.ok) throw new Error("对比数据加载失败");
      setData((await r.json()) as CompareResult);
    } catch (e) {
      setErr((e as Error).message || "对比加载失败");
    } finally {
      setLoading(false);
    }
  }

  if (ids.length === 0) return null;

  return (
    <>
      {!open && <div className={`fixed bottom-[calc(4.75rem+env(safe-area-inset-bottom,0px))] left-4 z-40 items-center gap-2 rounded-full border border-[#e6e3dc] bg-white/95 py-1.5 pr-2 pl-3.5 text-xs shadow-lg backdrop-blur md:bottom-5 ${path.startsWith("/products/") || path.startsWith("/shops/") || path.startsWith("/categories") ? "md:left-1/2 md:-translate-x-1/2" : "md:left-4"} ${path === "/categories" ? "flex" : "hidden md:flex"}`}>
        <span className="font-medium text-ink">对比清单 ({ids.length}/3)</span>
        <button
          type="button"
          disabled={ids.length < 2}
          onClick={() => void openCompare()}
          className="rounded-full bg-ink px-3 py-1 text-[11px] font-semibold text-white disabled:opacity-40"
        >
          {ids.length < 2 ? "再选 1 款对比" : "立即对比 ›"}
        </button>
        <button
          type="button"
          aria-label="清空对比清单"
          onClick={() => {
            clearCompareIds();
            setOpen(false);
          }}
          className="px-1.5 text-ink-muted hover:text-ink"
        >
          ×
        </button>
      </div>}

      {open && (
        <div
          className="fixed inset-0 z-[70] flex items-center justify-center bg-black/45 p-3 sm:p-6"
          role="dialog"
          aria-modal="true"
          aria-label="乐器参数与 AI 选琴对比"
          onClick={(e) => {
            if (e.target === e.currentTarget) setOpen(false);
          }}
        >
          <div className="max-h-[88vh] w-full max-w-4xl overflow-y-auto rounded-2xl border border-[#e6e3dc] bg-white p-5 shadow-2xl sm:p-6">
            <div className="flex items-center justify-between gap-3 border-b border-[#f0ede6] pb-3">
              <div>
                <h2 className="text-base font-semibold text-ink">商品横向参数对比</h2>
                <p className="text-xs text-ink-muted">实时核验在售价、核心参数、乐手口碑与个人偏好匹配</p>
              </div>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => {
                    clearCompareIds();
                    setOpen(false);
                  }}
                >
                  清空
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setOpen(false)}>
                  关闭
                </Button>
              </div>
            </div>

            {loading && <p className="py-10 text-center text-sm text-ink-muted">正在生成实时参数对比…</p>}
            {err && <p className="py-6 text-center text-sm text-danger">{err}</p>}

            {data && !loading && (
              <div className="mt-4 space-y-5">
                <div className="rounded-xl border border-[#e6e3dc] bg-[#faf8f4] p-4 text-xs leading-relaxed text-ink-2">
                  <span className="mr-2 rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold text-white">
                    智能选购结论
                  </span>
                  {data.verdict.replace(/\*\*/g, "")}
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full min-w-[520px] border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-[#ece9e2]">
                        <th className="w-28 py-3 pr-3 font-medium text-ink-muted">对比维度</th>
                        {data.items.map((it) => (
                          <th key={it.id} className="p-3 align-top">
                            <a href={it.product_url} className="group block space-y-2">
                              <div className="aspect-square w-28 overflow-hidden rounded-lg bg-[#f4f1eb]">
                                <Art
                                  name={it.name}
                                  src={it.image_url || undefined}
                                  className="h-full w-full object-cover transition-transform group-hover:scale-105"
                                />
                              </div>
                              <div className="flex flex-wrap gap-1">
                                {data.highlights.best_value_id === it.id && (
                                  <span className="rounded bg-[#f4f1eb] px-1.5 py-0.5 text-[10px] font-semibold text-ink">
                                    性价比优选
                                  </span>
                                )}
                                {data.highlights.flagship_id === it.id && (
                                  <span className="rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold text-white">
                                    旗舰配置
                                  </span>
                                )}
                              </div>
                              <p className="line-clamp-2 font-semibold text-ink group-hover:underline">
                                {it.name}
                              </p>
                            </a>
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#f2efe8]">
                      <tr>
                        <td className="py-2.5 pr-3 text-ink-muted">在售价</td>
                        {data.items.map((it) => (
                          <td key={it.id} className="tabular p-2.5 text-sm font-semibold text-ink">
                            {money(it.price_cents)}
                          </td>
                        ))}
                      </tr>
                      <tr>
                        <td className="py-2.5 pr-3 text-ink-muted">品牌 / 类目</td>
                        {data.items.map((it) => (
                          <td key={it.id} className="p-2.5 text-ink-2">
                            {it.brand} · {it.category}
                          </td>
                        ))}
                      </tr>
                      <tr>
                        <td className="py-2.5 pr-3 text-ink-muted">已购口碑</td>
                        {data.items.map((it) => (
                          <td key={it.id} className="tabular p-2.5 text-ink-2">
                            {it.review_count > 0 ? `${it.review_avg} ★ (${it.review_count} 条实评)` : "新品上架"}
                          </td>
                        ))}
                      </tr>
                      {data.spec_keys.map((k) => (
                        <tr key={k}>
                          <td className="py-2.5 pr-3 text-ink-muted">{k}</td>
                          {data.items.map((it) => (
                            <td key={it.id} className="p-2.5 text-ink-2">
                              {it.specs[k] || "—"}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
