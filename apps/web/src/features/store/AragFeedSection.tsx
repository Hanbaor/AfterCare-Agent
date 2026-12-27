import { useEffect, useState } from "react";

import { authFetch } from "../../lib/nativeAuth";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";

interface AragItem {
  id: number;
  name: string;
  brand: string;
  category: string;
  price_cents: number;
  image_url: string;
  product_url: string;
  source: string;
  reason: string;
}

interface AragFeedResponse {
  personalized: boolean;
  chips: string[];
  elapsed_ms?: number;
  items: AragItem[];
}

export function AragFeedSection() {
  const [data, setData] = useState<AragFeedResponse | null>(null);

  useEffect(() => {
    let active = true;
    authFetch("/api/agent/arag-feed?limit=8", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d: AragFeedResponse | null) => {
        if (active && d?.personalized && d.items?.length >= 2) {
          setData(d);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, []);

  if (!data || !data.personalized || data.items.length < 2) return null;

  return (
    <section className="border-t border-[#e8e5de] bg-[#faf9f6] py-12" aria-label="为你精选">
      <div className="page-container">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-ink-muted">
              ARAG × CoALA · 个性化甄选
            </p>
            <h2 className="mt-1 text-xl font-semibold tracking-tight text-ink sm:text-2xl">
              为你匹配
            </h2>
          </div>
          {data.chips.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5">
              {data.chips.slice(0, 3).map((chip) => (
                <span
                  key={chip}
                  className="rounded-full border border-[#e4e0d8] bg-white px-2.5 py-0.5 text-[11px] text-ink-2"
                >
                  {chip}
                </span>
              ))}
              <a
                href="/account"
                className="ml-1 text-xs font-medium text-ink-muted hover:text-ink"
              >
                调整偏好 ›
              </a>
            </div>
          )}
        </div>

        <div className="grid grid-cols-2 gap-3.5 sm:gap-5 lg:grid-cols-4">
          {data.items.slice(0, 8).map((item) => (
            <a
              key={item.id}
              href={item.product_url}
              className="group flex flex-col overflow-hidden rounded-xl border border-[#ece9e2] bg-white transition-all hover:border-ink/40 hover:shadow-sm"
            >
              <div className="relative aspect-square w-full overflow-hidden bg-[#f4f1eb]">
                <Art
                  name={item.name}
                  src={item.image_url || undefined}
                  className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.03]"
                />
                <span className="absolute left-2.5 top-2.5 max-w-[calc(100%-1.25rem)] truncate rounded-full bg-white/92 px-2 py-0.5 text-[10px] font-medium text-ink shadow-xs backdrop-blur-xs">
                  {item.reason}
                </span>
              </div>
              <div className="flex flex-1 flex-col p-3.5">
                <p className="text-[11px] font-medium text-ink-muted">{item.brand}</p>
                <h3 className="mt-0.5 line-clamp-2 text-sm font-medium leading-snug text-ink">
                  {item.name}
                </h3>
                <p className="mt-auto pt-2.5 tabular text-sm font-semibold text-ink">
                  {money(item.price_cents)}
                </p>
              </div>
            </a>
          ))}
        </div>
      </div>
    </section>
  );
}
