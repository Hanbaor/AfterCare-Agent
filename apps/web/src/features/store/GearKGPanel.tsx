import { useEffect, useState } from "react";

import { authFetch } from "../../lib/nativeAuth";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";
import { toggleCompareId } from "./CompareTray";
import { toast } from "../../ui/Toast";

interface KGCompanion {
  id: number;
  name: string;
  brand: string;
  category: string;
  price_cents: number;
  image_url: string;
  product_url: string;
  relation: string;
  relation_badge: string;
  target_role_label: string;
  rationale: string;
  hop_path: string;
  ppr_score: number;
}

interface KGResponse {
  product_id: number;
  role: string;
  role_label: string;
  algorithm: string;
  elapsed_ms: number;
  companions: KGCompanion[];
  alternatives: Array<{
    id: number;
    name: string;
    brand: string;
    price_cents: number;
    image_url: string;
    product_url: string;
    tag: string;
  }>;
}

export function GearKGPanel({ productId }: { productId: number }) {
  const [data, setData] = useState<KGResponse | null>(null);

  useEffect(() => {
    let active = true;
    authFetch(`/api/kg/product/${productId}`, { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (active && d) setData(d as KGResponse);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [productId]);

  if (!data || !data.companions?.length) return null;

  return (
    <section
      className="mt-10 border-t border-hairline pt-8"
      aria-label="图谱智能搭配推荐"
    >
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold tracking-wider text-ink-muted uppercase">
            HippoRAG 2 知识图谱多跳兼容推理 · {data.role_label}
          </p>
          <h2 className="mt-0.5 text-lg font-bold text-ink">信号链智能搭配</h2>
        </div>
        <span className="tabular text-xs text-ink-muted">
          PPR 推理 {data.elapsed_ms} ms
        </span>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {data.companions.map((item) => (
          <article
            key={item.id}
            className="group flex flex-col overflow-hidden rounded-xl border border-[#ece9e2] bg-white transition-colors hover:border-ink"
          >
            <a href={item.product_url} className="block">
              <div className="relative aspect-square overflow-hidden bg-[#f4f1eb]">
                <Art
                  name={item.name}
                  src={item.image_url || undefined}
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                />
                <span className="absolute top-2.5 left-2.5 rounded-full bg-white/95 px-2 py-0.5 text-[10px] font-semibold text-ink shadow-xs">
                  {item.relation_badge} · {item.target_role_label}
                </span>
              </div>
              <div className="p-3 pb-2">
                <p className="text-[11px] text-ink-muted">{item.brand}</p>
                <h3 className="mt-0.5 line-clamp-2 text-xs font-semibold text-ink">
                  {item.name}
                </h3>
                <p className="mt-1 line-clamp-2 text-[11px] leading-relaxed text-ink-muted">
                  {item.rationale}
                </p>
              </div>
            </a>
            <div className="mt-auto flex items-center justify-between gap-2 border-t border-[#f4f1eb] px-3 py-2">
              <strong className="tabular text-sm font-semibold text-ink">
                {money(item.price_cents)}
              </strong>
              <button
                type="button"
                onClick={() => {
                  const added = toggleCompareId(item.id);
                  if (added) toast("已加入对比清单");
                }}
                className="text-[11px] font-medium text-ink-muted hover:text-ink"
              >
                + 对比
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
