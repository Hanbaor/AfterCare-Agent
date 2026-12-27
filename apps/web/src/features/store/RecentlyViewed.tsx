import { useEffect, useState } from "react";
import { money } from "../../lib/types";
import { Art } from "../../ui/Art";

export type Recent = { id: number; name: string; price_cents: number | null; image_url?: string | null };
const RECENT_KEY = "shiwu:recent";

export function rememberProduct(item: Recent) {
  try {
    const list: Recent[] = JSON.parse(localStorage.getItem(RECENT_KEY) || "[]");
    localStorage.setItem(
      RECENT_KEY,
      JSON.stringify([item, ...list.filter((x) => x.id !== item.id)].slice(0, 8)),
    );
  } catch {}
}

export function RecentlyViewed({ exclude }: { exclude?: number }) {
  const [items, setItems] = useState<Recent[]>([]);
  useEffect(() => {
    try {
      setItems(
        (JSON.parse(localStorage.getItem(RECENT_KEY) || "[]") as Recent[]).filter(
          (x) => x.id !== exclude,
        ),
      );
    } catch {}
  }, [exclude]);
  if (!items.length) return null;
  return (
    <section>
      <h2 className="mb-3 text-card">最近看过</h2>
      <div className="scroll-hidden -mx-4 flex gap-3 overflow-x-auto scroll-hidden max-w-full px-4 md:mx-0 md:px-0">
        {items.map((item) => (
          <a
            key={item.id}
            href={"/products/" + item.id}
            aria-label={"再看看" + item.name}
            className="group flex w-56 shrink-0 items-center gap-3 rounded-lg bg-surface p-2 transition-transform hover:-translate-y-0.5"
          >
            <Art name={item.name} src={item.image_url} className="size-14 rounded-sm" />
            <span className="min-w-0">
              <b className="block truncate text-sm font-medium">{item.name}</b>
              <small className="tabular block text-sm text-ink-muted">{money(item.price_cents)}</small>
            </span>
          </a>
        ))}
      </div>
    </section>
  );
}
