import { useEffect, useState } from "react";
import { INSTRUMENT_CATEGORIES } from "../../app/SiteChrome";
import { money, type Contact } from "../../lib/types";
import { Art, heroAtelier } from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState } from "../../ui/States";
import { Pagination, pillGroup, pillItem } from "../../ui/Tabs";
import { RecentlyViewed } from "./RecentlyViewed";
import { CatalogState, useCatalog, type Product, type ShopSummary } from "./catalog";

const filters = ["全部", ...INSTRUMENT_CATEGORIES];
const initialParams = new URLSearchParams(location.search);
const storeId = location.pathname.startsWith("/shops/") ? location.pathname.split("/")[2] : "";
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

const PRICE_RANGES: { id: string; label: string; min?: number; max?: number }[] = [
  { id: "", label: "全部价位" },
  { id: "0-500", label: "¥500 以下", min: 0, max: 50000 },
  { id: "500-3000", label: "¥500 – ¥3,000", min: 50000, max: 300000 },
  { id: "3000-8000", label: "¥3,000 – ¥8,000", min: 300000, max: 800000 },
  { id: "8000+", label: "¥8,000 以上", min: 800000 },
];

function MarketStage({ contact }: { contact: Contact }) {
  return (
    <div className="market-stage">
      <nav className="market-dept-panel" aria-label="器乐分类">
        <h2>器乐分类</h2>
        {INSTRUMENT_CATEGORIES.map((name) => (
          <a key={name} href={categoryUrl(name)}>
            {name}
            <span aria-hidden="true">›</span>
          </a>
        ))}
        <a href="/categories">
          浏览全部乐器
          <span aria-hidden="true">›</span>
        </a>
      </nav>
      <section className="market-feature market-feature-atelier" aria-label="CC Shop 精选乐器馆">
        <img
          src={heroAtelier}
          alt="CC Shop 精品器乐与音频工作室"
          className="market-feature-bg"
          loading="eager"
          decoding="async"
        />
        <div className="market-feature-scrim" aria-hidden="true" />
        <div className="market-feature-copy">
          <span className="market-hero-eyebrow">CC SHOP · 认证乐器行直供</span>
          <h1>
            好声音，<br />
            从一把好琴开始
          </h1>
          <p>原声吉他、模拟合成器与录音室参考监听 · 发货前技师调校质检</p>
          <div className="market-hero-actions">
            <a className="market-feature-link" href={categoryUrl("吉他与贝斯")}>
              探索吉他与贝斯 <span aria-hidden="true">→</span>
            </a>
            <a className="market-feature-link-ghost" href="/categories">
              全部乐器
            </a>
          </div>
        </div>
      </section>
      <aside className="market-shortcut-panel" aria-label="乐手服务">
        <h2>乐手服务</h2>
        <a href="/orders">
          <Icon name="orders" /> 我的订单与提货
        </a>
        <a href="/returns">
          <Icon name="bag" /> 7 天试音售后
        </a>
        <a href="/policy">
          <Icon name="search" /> 售后政策条款
        </a>
        <a href="/merchant">
          <Icon name="spark" /> 乐器行商家入驻
        </a>
        <button type="button" onClick={() => contact()}>
          <Icon name="help" /> 联系乐器客服
        </button>
      </aside>
    </div>
  );
}

function SpecialtyShopsStrip() {
  const { data } = useCatalog<{ items: ShopSummary[] }>("/shops");
  const shops = data?.items || [];
  if (!shops.length) return null;
  return (
    <section className="cc-shops-strip" aria-label="认证合作乐器行">
      <div className="cc-section-head">
        <div>
          <span className="cc-eyebrow">VERIFIED ATELIERS</span>
          <h2>认证合作乐器行</h2>
        </div>
        <a href="/merchant" className="text-xs font-medium text-ink-muted hover:text-ink">
          申请乐器行入驻 →
        </a>
      </div>
      <div className="cc-shops-grid">
        {shops.map((shop) => (
          <a key={shop.id} href={"/shops/" + shop.id} className="cc-shop-card">
            <div className="cc-shop-card-top">
              <h3>{shop.name}</h3>
              {shop.agent_enabled && <span className="cc-agent-pill">AI 售后协同</span>}
            </div>
            <p>{shop.note}</p>
            <div className="cc-shop-card-foot">
              <span>在售 {shop.product_count} 款</span>
              <span className="cc-shop-enter">进店逛逛 ›</span>
            </div>
          </a>
        ))}
      </div>
    </section>
  );
}

function ProductCard({ p, contact }: { p: Product; contact: Contact }) {
  const stock = p.stock_total;
  const stockLabel =
    stock == null
      ? null
      : stock <= 0
        ? { text: "暂时缺货", tone: "out" }
        : stock <= 5
          ? { text: `仅剩 ${stock} 件`, tone: "low" }
          : { text: "现货", tone: "ok" };

  return (
    <article className="market-product">
      <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="flex-1">
        <div className="market-product-image">
          <Art name={p.name} src={p.image_url} />
          {stockLabel && (
            <span className="cc-stock-badge" data-tone={stockLabel.tone}>
              {stockLabel.text}
            </span>
          )}
        </div>
        <div className="market-product-info">
          <span className="market-product-meta">
            {p.brand ? `${p.brand} · ${p.category}` : p.category}
          </span>
          <h3 className="market-product-title">{p.name}</h3>
          {p.summary && <p className="market-product-spec">{p.summary}</p>}
          <strong className="market-price tabular">{money(p.price_cents)}</strong>
        </div>
      </a>
      <div className="market-product-footer">
        {p.seller ? (
          <a href={"/shops/" + p.seller.id} title={p.seller.name}>
            {p.seller.name} ›
          </a>
        ) : (
          <span>CC Shop 自营</span>
        )}
        <button
          className="market-product-help"
          type="button"
          aria-label={"咨询" + p.name}
          onClick={() => contact({ name: p.name, productId: p.id })}
        >
          问客服
        </button>
      </div>
    </article>
  );
}

export function Store({ contact }: { contact: Contact }) {
  const [category, C] = useState(initialParams.get("category") || "全部");
  const [query, Q] = useState(initialParams.get("q") || "");
  const [brand, setBrand] = useState(initialParams.get("brand") || "");
  const [priceRange, setPriceRange] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [sort, S] = useState("featured");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(query);

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(query);
      setPage(1);
    }, 220);
    return () => clearTimeout(timer);
  }, [query]);

  const rangeSpec = PRICE_RANGES.find((r) => r.id === priceRange);
  const queryParams = new URLSearchParams({
    keyword: search,
    category,
    sort,
    page: String(page),
    ...(storeId ? { store: storeId } : {}),
    ...(brand ? { brand } : {}),
    ...(rangeSpec?.min != null ? { min_price: String(rangeSpec.min) } : {}),
    ...(rangeSpec?.max != null ? { max_price: String(rangeSpec.max) } : {}),
    ...(inStockOnly ? { in_stock: "true" } : {}),
  });

  const { data: result, error, retry } = useCatalog<{
    items: Product[];
    total: number;
    page: number;
    page_size: number;
    seller?: { id: string; name: string; note?: string; agent_enabled?: boolean };
    facets?: { categories: string[]; brands: string[] };
  }>("/browse?" + queryParams);

  const products = result?.items;
  const visible = products || [];
  const brands = result?.facets?.brands || [];
  const isHome = !initialParams.has("q") && location.pathname === "/";
  const hasFilters = Boolean(
    search || category !== "全部" || brand || priceRange || inStockOnly,
  );

  const resetFilters = () => {
    C("全部");
    Q("");
    setSearch("");
    setBrand("");
    setPriceRange("");
    setInStockOnly(false);
    S("featured");
    setPage(1);
  };

  const turn = (next: number) => {
    setPage(next);
    document.getElementById("collection")?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <main
      className={cx(
        "market-store store page-container space-y-6 pt-4 pb-24 lg:pb-16",
        isHome && "market-home",
      )}
    >
      {isHome && <MarketStage contact={contact} />}
      {isHome && <SpecialtyShopsStrip />}
      {storeId && (
        <section className="market-shop-banner">
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
            <a href="/categories" className="hover:text-ink">
              全部乐器
            </a>
            <span>/</span>
            <span>认证店铺</span>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-2.5">
            <h1>{result?.seller?.name || "乐器行专营店"}</h1>
            {result?.seller?.agent_enabled && (
              <span className="cc-agent-pill">支持店铺 AI 售后协同</span>
            )}
          </div>
          {result?.seller?.note && (
            <p className="mt-1 text-sm text-ink-muted">{result.seller.note}</p>
          )}
        </section>
      )}
      <section className="market-results space-y-4">
        <div
          id="collection"
          className="collection-head flex scroll-mt-24 flex-col gap-3 md:flex-row md:items-end md:justify-between"
        >
          <div>
            <span className="cc-eyebrow">
              {storeId ? "SHOP CATALOG" : isHome ? "CURATED INSTRUMENTS" : "CATALOG"}
            </span>
            <h2 className="text-xl font-bold tracking-tight">
              {storeId
                ? "本店在售乐器"
                : category === "全部"
                  ? "精选器乐与音频设备"
                  : category}
            </h2>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              aria-label="筛选乐器关键词"
              type="search"
              className={cx(inputClass, "w-44 md:w-56")}
              placeholder="搜索型号、品牌或品名…"
              value={query}
              onChange={(e) => Q(e.target.value)}
            />
            <select
              aria-label="品牌筛选"
              className={cx(selectClass, "w-auto min-w-28")}
              value={brand}
              onChange={(e) => {
                setBrand(e.target.value);
                setPage(1);
              }}
            >
              <option value="">全部品牌</option>
              {brands.map((b) => (
                <option key={b} value={b}>
                  {b}
                </option>
              ))}
            </select>
            <select
              aria-label="价格区间"
              className={cx(selectClass, "w-auto min-w-28")}
              value={priceRange}
              onChange={(e) => {
                setPriceRange(e.target.value);
                setPage(1);
              }}
            >
              {PRICE_RANGES.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.label}
                </option>
              ))}
            </select>
            <select
              aria-label="排序方式"
              className={cx(selectClass, "w-auto min-w-28")}
              value={sort}
              onChange={(e) => {
                S(e.target.value);
                setPage(1);
              }}
            >
              <option value="featured">精选推荐</option>
              <option value="low">价格从低到高</option>
              <option value="high">价格从高到低</option>
            </select>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className={cx(pillGroup, "flex-wrap")} role="group" aria-label="乐器分类筛选">
            {filters.map((name) => (
              <button
                key={name}
                type="button"
                className={pillItem}
                aria-current={category === name ? "page" : undefined}
                onClick={() => {
                  C(name);
                  setPage(1);
                }}
              >
                {name}
              </button>
            ))}
          </div>
          <div className="flex items-center gap-3 text-xs text-ink-muted">
            <label className="inline-flex cursor-pointer items-center gap-1.5 select-none">
              <input
                type="checkbox"
                checked={inStockOnly}
                onChange={(e) => {
                  setInStockOnly(e.target.checked);
                  setPage(1);
                }}
              />
              仅看现货
            </label>
            {result && <span className="tabular">共 {result.total} 款</span>}
            {hasFilters && (
              <button
                type="button"
                onClick={resetFilters}
                className="font-medium text-ink underline-offset-2 hover:underline"
              >
                重置筛选
              </button>
            )}
          </div>
        </div>

        {!result ? (
          <CatalogState error={error} retry={retry} />
        ) : visible.length ? (
          <div className="market-grid">
            {visible.map((p) => (
              <ProductCard key={p.id} p={p} contact={contact} />
            ))}
          </div>
        ) : (
          <EmptyState
            icon="search"
            title="未找到符合条件的乐器"
            description="可以尝试放宽价格区间、切换品牌或重置筛选条件。"
            action={
              hasFilters ? (
                <Button variant="secondary" size="sm" onClick={resetFilters}>
                  查看全部乐器
                </Button>
              ) : (
                <LinkButton variant="secondary" size="sm" href="/categories">
                  浏览全部商品
                </LinkButton>
              )
            }
          />
        )}

        {result && result.total > result.page_size && (
          <Pagination
            summary={`第 ${result.page} / ${Math.ceil(result.total / result.page_size)} 页 · 共 ${result.total} 款`}
            canPrev={result.page > 1}
            canNext={result.page * result.page_size < result.total}
            onPrev={() => turn(result.page - 1)}
            onNext={() => turn(result.page + 1)}
          />
        )}
      </section>
      <RecentlyViewed />
    </main>
  );
}
