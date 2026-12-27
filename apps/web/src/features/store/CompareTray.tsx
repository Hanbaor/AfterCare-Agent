import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useState } from "react";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { Modal } from "../../ui/Modal";
import { toast } from "../../ui/Toast";
import type { Product } from "./catalog";

const KEY = "cc-compare-ids";
const EVT = "cc-compare-changed";

export function readCompareIds(): number[] {
  try {
    const raw = JSON.parse(localStorage.getItem(KEY) || "[]");
    return Array.isArray(raw) ? raw.filter((x) => typeof x === "number").slice(0, 4) : [];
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
  } else if (cur.length >= 4) {
    toast("最多同时对比 4 款乐器");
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

export function CompareTray() {
  const ids = useCompareIds();
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Product[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open || !ids.length) return;
    setLoading(true);
    Promise.all(
      ids.map((id) =>
        authFetch(`/api/catalog/${id}`)
          .then((r) => (r.ok ? r.json() : null))
          .catch(() => null),
      ),
    )
      .then((res) => setItems(res.filter(Boolean) as Product[]))
      .finally(() => setLoading(false));
  }, [open, ids.join(",")]);

  if (!ids.length) return null;

  const allSpecNames = Array.from(
    new Set(items.flatMap((p) => (p.specifications || []).map((s) => s.name))),
  ).filter((n) => n !== "品牌" && n !== "乐器品类").slice(0, 8);

  return (
    <>
      <div className="fixed bottom-20 left-3 z-30 flex items-center gap-2 rounded-full border border-hairline bg-surface px-3.5 py-2 text-xs shadow-overlay md:bottom-6 md:left-6">
        <span className="font-medium text-ink">对比栏 ({ids.length}/4)</span>
        <Button size="sm" onClick={() => setOpen(true)} disabled={ids.length < 2}>
          {ids.length < 2 ? "再选 1 款" : "开始对比"}
        </Button>
        <button type="button" className="text-ink-muted hover:text-ink" onClick={clearCompareIds}>
          清空
        </button>
      </div>

      {open && (
        <Modal name="乐器参数对比" wide subtitle="并排核对价格、品牌与配置参数" onClose={() => setOpen(false)}>
          <div className="max-h-[75vh] overflow-auto p-4 md:p-6">
            {loading ? (
              <p className="py-8 text-center text-sm text-ink-muted">正在读取乐器参数…</p>
            ) : (
              <table className="w-full min-w-[520px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-hairline">
                    <th className="w-24 py-2 pr-3 font-medium text-ink-muted">对比项</th>
                    {items.map((p) => (
                      <th key={p.id} className="min-w-[140px] py-2 px-2 align-top">
                        <a href={"/products/" + p.id} className="block space-y-2 hover:underline">
                          <Art name={p.name} src={p.image_url || p.images?.[0]?.thumbnail_url} className="size-16 rounded-md" />
                          <span className="line-clamp-2 font-semibold text-ink">{p.name}</span>
                        </a>
                        <div className="mt-2 flex items-center gap-3 text-[11px] font-normal">
                          <a href={"/products/" + p.id} className="font-medium text-ink underline underline-offset-2">
                            查看详情
                          </a>
                          <button
                            type="button"
                            onClick={() => toggleCompareId(p.id)}
                            className="text-ink-muted hover:text-danger"
                          >
                            移出
                          </button>
                        </div>
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline-soft">
                  <tr>
                    <td className="py-2.5 pr-3 text-ink-muted">售价</td>
                    {items.map((p) => (
                      <td key={p.id} className="tabular py-2.5 px-2 font-bold text-ink">{money(p.price_cents)}</td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-3 text-ink-muted">品牌 / 类目</td>
                    {items.map((p) => (
                      <td key={p.id} className="py-2.5 px-2 text-ink-2">{p.brand || "—"} · {p.category}</td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-2.5 pr-3 text-ink-muted">在售琴行</td>
                    {items.map((p) => (
                      <td key={p.id} className="py-2.5 px-2 text-ink-2">{p.seller?.name || "CC Shop"}</td>
                    ))}
                  </tr>
                  {allSpecNames.map((name) => (
                    <tr key={name}>
                      <td className="py-2.5 pr-3 text-ink-muted">{name}</td>
                      {items.map((p) => {
                        const found = (p.specifications || []).find((s) => s.name === name);
                        return (
                          <td key={p.id} className="py-2.5 px-2 text-ink-2">{found?.value || "—"}</td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </Modal>
      )}
    </>
  );
}
