import { useEffect, useState } from "react";
import { INSTRUMENT_CATEGORIES } from "../../app/SiteChrome";
import { money, type Api, type Contact, type Me } from "../../lib/types";
import {
  Art,
  acousticGuitar,
  analogSynth,
  audioInterface,
  electronicDrums,
  heroAtelier,
  instrumentAccessories,
  violinOutfit,
} from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { EmptyState } from "../../ui/States";
import { Pagination } from "../../ui/Tabs";
import { RecentlyViewed } from "./RecentlyViewed";
import { CatalogState, useCatalog, type Product, type ShopSummary } from "./catalog";
import { ShopPage } from "./ShopPage";
import { toggleCompareId, useCompareIds } from "./CompareTray";

const initialParams = new URLSearchParams(location.search);
const routeStoreId = location.pathname.startsWith("/shops/") ? location.pathname.split("/")[2] : "";
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

const CATEGORY_TILES = [
  { name: "吉他与贝斯", sub: "民谣 · 电吉他 · 贝斯 · 古典", img: acousticGuitar },
  { name: "键盘与合成器", sub: "88键电钢 · 合成器 · MIDI", img: analogSynth },
  { name: "管弦与打击乐", sub: "手工提琴 · 电子鼓 · 爵士鼓", img: violinOutfit },
  { name: "音频与效果器", sub: "录音接口 · 监听耳机 · 效果器", img: audioInterface },
  { name: "琴弦与配件", sub: "覆膜琴弦 · 琴包 · 调湿 · 线材", img: instrumentAccessories },
];

const FEATURED_BRANDS = [
  "Martin",
  "Gibson",
  "Fender",
  "Taylor",
  "Roland",
  "Yamaha",
  "Nord",
  "Moog",
  "KORG",
  "Universal Audio",
  "RME",
  "Sennheiser",
  "Neumann",
  "Strymon",
  "Eastman",
  "Zildjian",
];

const PRICE_RANGES: { id: string; label: string; min?: number; max?: number }[] = [
  { id: "", label: "全部价位" },
  { id: "0-500", label: "¥500 以下", min: 0, max: 50000 },
  { id: "500-3000", label: "¥500 – ¥3,000", min: 50000, max: 300000 },
  { id: "3000-8000", label: "¥3,000 – ¥8,000", min: 300000, max: 800000 },
  { id: "8000+", label: "¥8,000 以上", min: 800000 },
];

export function shopCover(name: string) {
  if (name.includes("吉他") || name.includes("贝斯")) return acousticGuitar;
  if (name.includes("合成器") || name.includes("键盘")) return analogSynth;
  if (name.includes("声场") || name.includes("录音") || name.includes("效果器")) return audioInterface;
  if (name.includes("管弦") || name.includes("古典")) return violinOutfit;
  if (name.includes("鼓") || name.includes("打击")) return electronicDrums;
  if (name.includes("配件") || name.includes("补给")) return instrumentAccessories;
  return audioInterface;
}

export function ProductCard({ p, contact }: { p: Product; contact: Contact }) {
  const compareIds = useCompareIds();
  const inCompare = compareIds.includes(p.id);
  const stock = p.stock_total;
  const stockTag =
    stock == null
      ? null
      : stock <= 0
        ? { text: "暂时缺货", tone: "out" }
        : stock <= 5
          ? { text: `余 ${stock} 件`, tone: "low" }
          : null;

  return (
    <article className="cc-card">
      <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="flex flex-1 flex-col">
        <div className="cc-card-media">
          <Art name={p.name} src={p.image_url} />
          {stockTag && (
            <span className="cc-stock-badge" data-tone={stockTag.tone}>
              {stockTag.text}
            </span>
          )}
        </div>
        <div className="cc-card-body">
          {p.brand && <span className="cc-card-brand">{p.brand}</span>}
          <h3 className="cc-card-title">{p.name}</h3>
          <div className="cc-card-price-row">
            <strong className="cc-card-price">{money(p.price_cents)}</strong>
            {p.review_count && p.rating_avg ? (
              <span className="cc-card-rating tabular" aria-label={`评分 ${p.rating_avg} 分，${p.review_count} 条评价`}>
                <span className="cc-star">★</span> {p.rating_avg.toFixed(1)}
                <small>({p.review_count})</small>
              </span>
            ) : null}
          </div>
        </div>
      </a>
      <div className="cc-card-foot">
        {p.seller ? (
          <a href={"/shops/" + p.seller.id} title={p.seller.name}>
            {p.seller.name}
          </a>
        ) : (
          <span>CC Shop 自营</span>
        )}
        <div className="flex shrink-0 items-center gap-1">
          <button
            className="cc-card-ask"
            type="button"
            aria-pressed={inCompare}
            aria-label={"对比" + p.name}
            onClick={() => toggleCompareId(p.id)}
          >
            {inCompare ? "已对比" : "对比"}
          </button>
          <button
            className="cc-card-ask"
            type="button"
            aria-label={"咨询" + p.name}
            onClick={() => contact({ name: p.name, productId: p.id })}
          >
            咨询
          </button>
        </div>
      </div>
    </article>
  );
}

/** Clean, practical e-commerce homepage (Thomann / Sweetwater / JD-inspired restraint) */
function MallHome({ contact }: { contact: Contact }) {
  const { data: featuredData, error, retry } = useCatalog<{
    items: Product[];
    total: number;
    facets?: { category_counts?: Record<string, number> };
  }>("/browse?sort=featured&page=1");
  const { data: shopsData } = useCatalog<{ items: ShopSummary[] }>("/shops");

  const allItems = featuredData?.items || [];
  const flagship = allItems.slice(0, 8);
  const morePicks = allItems.slice(8, 16);
  const shops = shopsData?.items || [];
  const catCounts = featuredData?.facets?.category_counts || {};
  const totalCount = featuredData?.total ?? 88;

  return (
    <main className="cc-home">
      {/* 1. Compact storefront banner (zero filler copy, products right below) */}
      <section className="cc-banner-section">
        <div className="page-container">
          <div className="cc-banner-card">
            <div className="cc-banner-copy">
              <h1>CC Shop 器乐与音频商城</h1>
              <p className="cc-banner-meta">
                {totalCount} 款在售 · {shops.length || 6} 家合作琴行
              </p>
              <div className="cc-banner-actions">
                <a className="cc-btn-solid" href="/categories">
                  全部商品
                </a>
                <a className="cc-btn-outline" href="/orders">
                  物流与订单
                </a>
              </div>
            </div>
            <div className="cc-banner-photo">
              <img
                src={heroAtelier}
                alt="CC Shop 乐器与音频设备"
                loading="eager"
                decoding="async"
              />
            </div>
          </div>
        </div>
      </section>

      {/* 2. 5-Column Category Navigation */}
      <section className="cc-band">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>按分类选购</h2>
            <a className="cc-sec-more" href="/categories">
              全部 ›
            </a>
          </div>
          <div className="cc-cat-grid">
            {CATEGORY_TILES.map((cat) => (
              <a key={cat.name} href={categoryUrl(cat.name)} className="cc-cat-tile">
                <div className="cc-cat-photo">
                  <img src={cat.img} alt={cat.name} loading="lazy" decoding="async" />
                </div>
                <div className="cc-cat-meta">
                  <div className="flex items-baseline justify-between gap-2">
                    <h3>{cat.name}</h3>
                    {catCounts[cat.name] != null && (
                      <span className="tabular shrink-0 whitespace-nowrap text-xs text-ink-muted">
                        {catCounts[cat.name]} 款
                      </span>
                    )}
                  </div>
                </div>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* 3. Main Product Grid (4x2) */}
      <section className="cc-band cc-band-muted">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>热门乐器推荐</h2>
            <a className="cc-sec-more" href="/categories">
              全部 ›
            </a>
          </div>
          {!featuredData ? (
            <CatalogState error={error} retry={retry} />
          ) : (
            <div className="cc-product-grid">
              {flagship.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          )}
        </div>
      </section>

      {/* 4. Brand Directory */}
      <section className="cc-band" style={{ paddingBlock: "28px" }}>
        <div className="page-container">
          <div className="cc-sec-head" style={{ marginBottom: "14px" }}>
            <h2>品牌专区</h2>
            <a className="cc-sec-more" href="/categories">
              全部 ›
            </a>
          </div>
          <div className="cc-brand-strip">
            {FEATURED_BRANDS.map((b) => (
              <a
                key={b}
                href={"/categories?brand=" + encodeURIComponent(b)}
                className="cc-brand-pill"
              >
                {b}
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* 5. 6 Certified Specialty Shops (3x2) + clean onboarding bar */}
      <section className="cc-band cc-band-muted">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>认证合作乐器行</h2>
            <a className="cc-sec-more" href="/merchant">
              商家中心 ›
            </a>
          </div>
          <div className="cc-shops-grid">
            {shops.map((shop) => (
              <a key={shop.id} href={"/shops/" + shop.id} className="cc-shop-card">
                <div className="cc-shop-cover">
                  <img src={shopCover(shop.name)} alt={shop.name} loading="lazy" decoding="async" />
                </div>
                <div className="cc-shop-body">
                  <div className="flex items-center justify-between gap-2">
                    <h3>{shop.name}</h3>
                    <span className="tabular shrink-0 whitespace-nowrap text-xs text-ink-muted">{shop.product_count} 款</span>
                  </div>
                  <div className="cc-shop-foot">
                    <span>{shop.agent_enabled ? "认证直营" : "合作店铺"}</span>
                    <span className="cc-shop-enter">进入店铺 ›</span>
                  </div>
                </div>
              </a>
            ))}
          </div>


        </div>
      </section>

      {/* 6. More Instruments & Studio Gear (4x2) */}
      {morePicks.length > 0 && (
        <section className="cc-band">
          <div className="page-container">
            <div className="cc-sec-head">
              <h2>录音室与舞台精选</h2>
              <a className="cc-sec-more" href="/categories">
                全部 ›
              </a>
            </div>
            <div className="cc-product-grid">
              {morePicks.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          </div>
        </section>
      )}

      <div className="page-container pb-12">
        <RecentlyViewed />
      </div>
    </main>
  );
}

/** Dedicated Faceted Catalog / Category / Search / Specialty Shop View */
function FacetedCatalog({ contact }: { contact: Contact }) {
  const [category, setCategory] = useState(initialParams.get("category") || "全部");
  const [selectedStore, setSelectedStore] = useState(routeStoreId || initialParams.get("store") || "");
  const [query, setQuery] = useState(initialParams.get("q") || "");
  const [brand, setBrand] = useState(initialParams.get("brand") || "");
  const [priceRange, setPriceRange] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [sort, setSort] = useState("featured");
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState(query);
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [storeLoc, setStoreLoc] = useState<{ address: string; hours: string; phone: string; amap_nav_url: string } | null>(null);
  useEffect(() => {
    if (!routeStoreId) return;
    fetch("/api/shipping/stores").then((r) => (r.ok ? r.json() : { items: [] })).then((d) => {
      const found = (d.items || []).find((s: { store_id: string }) => s.store_id === routeStoreId);
      if (found) setStoreLoc(found);
    }).catch(() => {});
  }, []);

  const { data: shopsData } = useCatalog<{ items: ShopSummary[] }>("/shops");
  const allShops = shopsData?.items || [];

  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(query);
      setPage(1);
    }, 220);
    return () => clearTimeout(timer);
  }, [query]);

  const activeStore = routeStoreId || selectedStore;
  const rangeSpec = PRICE_RANGES.find((r) => r.id === priceRange);
  const queryParams = new URLSearchParams({
    keyword: search,
    category,
    sort,
    page: String(page),
    ...(activeStore ? { store: activeStore } : {}),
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
    facets?: { categories: string[]; category_counts?: Record<string, number>; brands: string[] };
  }>("/browse?" + queryParams);

  const visible = result?.items || [];
  const brands = result?.facets?.brands || [];
  const catCounts = result?.facets?.category_counts || {};
  const allCatTotal = Object.values(catCounts).reduce((sum, n) => sum + n, 0);
  const displayedBrands = showAllBrands || brands.length <= 16 ? brands : brands.slice(0, 16);
  const hasFilters = Boolean(
    search || category !== "全部" || brand || priceRange || inStockOnly || (!routeStoreId && selectedStore),
  );
  const activeShopName = allShops.find((s) => s.id === selectedStore)?.name || result?.seller?.name;

  const resetFilters = () => {
    setCategory("全部");
    if (!routeStoreId) setSelectedStore("");
    setQuery("");
    setSearch("");
    setBrand("");
    setPriceRange("");
    setInStockOnly(false);
    setSort("featured");
    setPage(1);
  };

  const turn = (next: number) => {
    setPage(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  return (
    <main className="cc-catalog-page page-container">
      {routeStoreId ? (
        <section className="cc-shop-hero-banner">
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-muted">
            <a href="/" className="hover:text-ink">商城首页</a>
            <span>/</span>
            <a href="/categories" className="hover:text-ink">全部商品</a>
            <span>/</span>
            <span>认证乐器行</span>
          </div>
          <h1 className="mt-2">{result?.seller?.name || "合作琴行"}</h1>
          {storeLoc && (
            <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-ink-2">
              <span>自提：{storeLoc.address}（{storeLoc.hours}）</span>
              {storeLoc.amap_nav_url && (
                <a href={storeLoc.amap_nav_url} target="_blank" rel="noreferrer" className="font-medium text-ink underline underline-offset-2">
                  导航 ↗
                </a>
              )}
            </div>
          )}
        </section>
      ) : (
        <div className="mb-5">
          <div className="flex items-center gap-1.5 text-xs text-ink-muted">
            <a href="/" className="hover:text-ink">商城首页</a>
            <span>/</span>
            <span className="text-ink">
              {category === "全部" ? (search ? `搜索「${search}」` : "全部商品") : category}
            </span>
          </div>
          <h1 className="mt-1.5 text-2xl font-bold text-ink">
            {brand ? `${brand} · ` : ""}
            {category === "全部" ? (search ? `“${search}”` : "全部乐器") : category}
          </h1>
        </div>
      )}

      <div className="cc-catalog-layout">
        <aside className={"cc-filter-sidebar" + (mobileFiltersOpen ? " cc-filter-open" : "")} aria-label="商品筛选条件">
          <div className="cc-filter-group">
            <h3>商品分类</h3>
            <div className="cc-filter-list">
              {["全部", ...INSTRUMENT_CATEGORIES].map((cat) => {
                const cnt = cat === "全部" ? (allCatTotal || result?.total) : catCounts[cat];
                return (
                  <button
                    key={cat}
                    type="button"
                    className="cc-filter-btn"
                    aria-current={category === cat ? "page" : undefined}
                    onClick={() => {
                      setCategory(cat);
                      setPage(1);
                    }}
                  >
                    <span>{cat}</span>
                    {cnt != null && <span className="cc-filter-count tabular">{cnt}</span>}
                  </button>
                );
              })}
            </div>
          </div>

          {!routeStoreId && allShops.length > 0 && (
            <div className="cc-filter-group">
              <h3>合作乐器行</h3>
              <div className="cc-filter-list">
                <button
                  type="button"
                  className="cc-filter-btn"
                  aria-current={selectedStore === "" ? "page" : undefined}
                  onClick={() => {
                    setSelectedStore("");
                    setPage(1);
                  }}
                >
                  <span>全部店铺</span>
                  <span className="cc-filter-count tabular">{allShops.length}</span>
                </button>
                {allShops.map((shop) => (
                  <button
                    key={shop.id}
                    type="button"
                    className="cc-filter-btn"
                    aria-current={selectedStore === shop.id ? "page" : undefined}
                    onClick={() => {
                      setSelectedStore(selectedStore === shop.id ? "" : shop.id);
                      setPage(1);
                    }}
                  >
                    <span className="truncate pr-2">{shop.name}</span>
                    <span className="cc-filter-count tabular">{shop.product_count}</span>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="cc-filter-group">
            <h3>价格区间</h3>
            <div className="cc-filter-list">
              {PRICE_RANGES.map((r) => (
                <button
                  key={r.id || "all"}
                  type="button"
                  className="cc-filter-btn"
                  aria-current={priceRange === r.id ? "page" : undefined}
                  onClick={() => {
                    setPriceRange(r.id);
                    setPage(1);
                  }}
                >
                  <span>{r.label}</span>
                </button>
              ))}
            </div>
          </div>

          {brands.length > 0 && (
            <div className="cc-filter-group">
              <div className="mb-2 flex items-center justify-between">
                <h3 style={{ marginBottom: 0 }}>品牌 ({brands.length})</h3>
                {brands.length > 16 && (
                  <button
                    type="button"
                    className="text-xs text-ink-muted hover:text-ink hover:underline"
                    onClick={() => setShowAllBrands((v) => !v)}
                  >
                    {showAllBrands ? "收起" : "展开全部"}
                  </button>
                )}
              </div>
              <div className="cc-brand-chips">
                <button
                  type="button"
                  className="cc-chip-btn"
                  aria-pressed={brand === ""}
                  onClick={() => {
                    setBrand("");
                    setPage(1);
                  }}
                >
                  全部
                </button>
                {displayedBrands.map((b) => (
                  <button
                    key={b}
                    type="button"
                    className="cc-chip-btn"
                    aria-pressed={brand === b}
                    onClick={() => {
                      setBrand(brand === b ? "" : b);
                      setPage(1);
                    }}
                  >
                    {b}
                  </button>
                ))}
              </div>
            </div>
          )}

          <div className="cc-filter-group">
            <h3>库存</h3>
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-ink-2 select-none">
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
            <div className="mt-4 flex flex-col gap-2">
              {hasFilters && (
                <Button variant="secondary" size="sm" className="w-full" onClick={resetFilters}>
                  重置筛选
                </Button>
              )}
              <Button size="sm" className="cc-mobile-filter-done w-full" onClick={() => setMobileFiltersOpen(false)}>
                查看 {result?.total ?? ""} 款商品
              </Button>
            </div>
          </div>
        </aside>

        <section className="min-w-0">
          <div className="cc-catalog-toolbar">
            <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              <span className="tabular font-semibold text-ink">
                {result ? `共 ${result.total} 款商品` : "正在加载…"}
              </span>
              {!routeStoreId && selectedStore && activeShopName && (
                <button
                  type="button"
                  onClick={() => {
                    setSelectedStore("");
                    setPage(1);
                  }}
                  className="cc-agent-pill"
                >
                  店铺：{activeShopName} ×
                </button>
              )}
              {brand && (
                <button
                  type="button"
                  onClick={() => {
                    setBrand("");
                    setPage(1);
                  }}
                  className="cc-agent-pill"
                >
                  品牌：{brand} ×
                </button>
              )}
              {priceRange && (
                <button
                  type="button"
                  onClick={() => {
                    setPriceRange("");
                    setPage(1);
                  }}
                  className="cc-agent-pill"
                >
                  {PRICE_RANGES.find((r) => r.id === priceRange)?.label} ×
                </button>
              )}
            </div>
            <div className="cc-toolbar-right">
              <button
                type="button"
                className="cc-mobile-filter-btn"
                aria-expanded={mobileFiltersOpen}
                onClick={() => setMobileFiltersOpen((v) => !v)}
              >
                {mobileFiltersOpen ? "收起筛选" : "筛选"}
                {hasFilters ? " · 已选" : ""}
              </button>
              <input
                type="search"
                aria-label="在结果中搜索"
                className="cc-compact-input"
                placeholder="筛选型号关键词…"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <select
                aria-label="排序方式"
                className="cc-compact-select"
                value={sort}
                onChange={(e) => {
                  setSort(e.target.value);
                  setPage(1);
                }}
              >
                <option value="featured">综合排序</option>
                <option value="low">价格从低到高</option>
                <option value="high">价格从高到低</option>
              </select>
            </div>
          </div>

          {!result ? (
            <CatalogState error={error} retry={retry} />
          ) : visible.length ? (
            <div className="cc-catalog-grid">
              {visible.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          ) : (
            <EmptyState
              icon="search"
              title="没有找到符合条件的商品"
              description="试试调整筛选条件。"
              action={
                hasFilters ? (
                  <Button variant="secondary" size="sm" onClick={resetFilters}>
                    重置筛选
                  </Button>
                ) : (
                  <LinkButton variant="secondary" size="sm" href="/categories">
                    查看全部商品
                  </LinkButton>
                )
              }
            />
          )}

          {result && result.total > result.page_size && (
            <div className="mt-8">
              <Pagination
                summary={`第 ${result.page} / ${Math.ceil(result.total / result.page_size)} 页 · 共 ${result.total} 款`}
                canPrev={result.page > 1}
                canNext={result.page * result.page_size < result.total}
                onPrev={() => turn(result.page - 1)}
                onNext={() => turn(result.page + 1)}
              />
            </div>
          )}
        </section>
      </div>
    </main>
  );
}

export function Store({
  contact,
  api,
  me,
  openLogin,
}: {
  contact: Contact;
  api?: Api;
  me?: Me | null;
  openLogin?: () => void;
}) {
  if (routeStoreId) {
    return <ShopPage storeId={routeStoreId} contact={contact} api={api} me={me} openLogin={openLogin} />;
  }
  const isHome =
    location.pathname === "/" &&
    !initialParams.has("q") &&
    !initialParams.has("category") &&
    !initialParams.has("brand");

  return isHome ? (
    <MallHome contact={contact} />
  ) : (
    <FacetedCatalog contact={contact} />
  );
}
