import { useEffect, useState } from "react";

import { authFetch } from "../lib/nativeAuth";
import { Art } from "../ui/Art";
import { Button } from "../ui/Button";

const COMPARE_KEY = "ccshop:compare:v1";

interface CompareEntry {
  id: number;
  name: string;
}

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

const money = (cents: number) =>
  "¥" +
  (cents / 100).toLocaleString("zh-CN", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });

export function readCompareList(): CompareEntry[] {
  try {
    const raw = window.localStorage.getItem(COMPARE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed.slice(0, 3) : [];
  } catch {
    return [];
  }
}

export function toggleCompareItem(entry: CompareEntry): { added: boolean; count: number } {
  const list = readCompareList();
  const exists = list.some((x) => x.id === entry.id);
  let next: CompareEntry[];
  let added = false;
  if (exists) {
    next = list.filter((x) => x.id !== entry.id);
  } else {
    next = [...list.slice(-2), entry];
    added = true;
  }
  try {
    window.localStorage.setItem(COMPARE_KEY, JSON.stringify(next));
  } catch {
    // ignore storage quota
  }
  window.dispatchEvent(new CustomEvent("ccshop-compare-change"));
  return { added, count: next.length };
}

export function CompareTray() {
  const [list, setList] = useState<CompareEntry[]>(() => readCompareList());
  const [open, setOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<CompareResult | null>(null);
  const [err, setErr] = useState("");

  useEffect(() => {
    const sync = () => setList(readCompareList());
    window.addEventListener("ccshop-compare-change", sync);
    window.addEventListener("storage", sync);
    return () => {
      window.removeEventListener("ccshop-compare-change", sync);
      window.removeEventListener("storage", sync);
    };
  }, []);

  async function openModal() {
    if (list.length < 2) return;
    setOpen(true);
    setLoading(true);
    setErr("");
    try {
      const ids = list.map((x) => x.id).join(",");
      const r = await authFetch(`/api/agent/compare?ids=${encodeURIComponent(ids)}`, {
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

  function clearAll() {
    try {
      window.localStorage.removeItem(COMPARE_KEY);
    } catch {
      // ignore
    }
    setList([]);
    setData(null);
    setOpen(false);
    window.dispatchEvent(new CustomEvent("ccshop-compare-change"));
  }

  if (list.length === 0) return null;

  return (
    <>
      <div className="fixed bottom-20 left-4 z-40 flex items-center gap-2 rounded-full border border-[#e6e3dc] bg-white/95 py-1.5 pr-2 pl-3.5 text-xs shadow-lg backdrop-blur md:bottom-5">
        <span className="font-medium text-ink">对比清单 ({list.length}/3)</span>
        <button
          type="button"
          disabled={list.length < 2}
          onClick={() => void openModal()}
          className="rounded-full bg-ink px-3 py-1 text-[11px] font-semibold text-white disabled:opacity-40"
        >
          {list.length < 2 ? "再选 1 款对比" : "立即对比 ›"}
        </button>
        <button
          type="button"
          aria-label="清空对比清单"
          onClick={clearAll}
          className="px-1.5 text-ink-muted hover:text-ink"
        >
          ×
        </button>
      </div>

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
                <h2 className="text-base font-semibold text-ink">乐器横向参数对比</h2>
                <p className="text-xs text-ink-muted">实时核验在售价、核心参数、乐手口碑与 CoALA 偏好匹配</p>
              </div>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="ghost" onClick={clearAll}>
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
                    AI 选琴结论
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
