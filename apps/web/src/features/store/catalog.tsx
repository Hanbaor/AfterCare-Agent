import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useState } from "react";
import { Button } from "../../ui/Button";
import { Icon } from "../../ui/Icon";

export type ProductImage = { id: string; url: string; thumbnail_url: string; width: number; height: number };

export type ShopSummary = {
  id: string;
  name: string;
  note: string;
  city?: string;
  agent_enabled: boolean;
  permissions_count: number;
  product_count: number;
};

export type Product = {
  id: number;
  name: string;
  category: string;
  summary?: string | null;
  description?: string | null;
  brand?: string;
  stock_total?: number | null;
  source?: string | null;
  market_source?: string | null;
  image_source?: string | null;
  image_url?: string | null;
  images?: ProductImage[];
  seller?: { id: string; name: string; note?: string; agent_enabled?: boolean } | null;
  specifications?: { name: string; value: string }[];
  price_cents: number | null;
  rating_avg?: number | null;
  review_count?: number;
  variants?: {
    sku: string;
    label?: string;
    price_cents: number | null;
    stock: number;
  }[];
};

export function useCatalog<T>(path: string) {
  const [data, setData] = useState<T>(),
    [error, setError] = useState(""),
    [n, retry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    setError("");
    setData(undefined);
    authFetch("/api/catalog" + path, { signal: abort.signal })
      .then(async (r) => {
        if (!r.ok) {
          const body = await r.json().catch(() => ({}));
          const detail = body?.detail;
          const msg =
            typeof detail === "string"
              ? detail
              : Array.isArray(detail)
                ? "请求参数格式有误或目标不存在"
                : "暂时无法读取目录数据";
          throw Error(msg);
        }
        return r.json();
      })
      .then((x) => {
        if (!abort.signal.aborted) setData(x);
      })
      .catch((e) => {
        if (!abort.signal.aborted) setError(String(e.message));
      });
    return () => abort.abort();
  }, [path, n]);
  return { data, error, retry: () => retry((x) => x + 1) };
}

export function CatalogState({
  error,
  retry,
}: {
  error: string;
  retry: () => void;
}) {
  if (error)
    return (
      <section role="status" className="flex flex-col items-center gap-3 py-16 text-center text-sm">
        <Icon name="alert" className="text-danger" />
        <p className="text-ink-muted">{error}</p>
        <Button variant="secondary" size="sm" className="quiet" onClick={retry}>
          重新加载
        </Button>
      </section>
    );
  return (
    <section role="status" aria-label="正在读取乐器目录…">
      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 md:gap-4 lg:grid-cols-4">
        {Array.from({ length: 8 }, (_, i) => (
          <div key={i} className="overflow-hidden rounded-lg bg-surface">
            <div className="skeleton aspect-square" />
            <div className="space-y-2 p-3">
              <div className="skeleton h-3 w-2/3 rounded-xs" />
              <div className="skeleton h-4 w-1/3 rounded-xs" />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
