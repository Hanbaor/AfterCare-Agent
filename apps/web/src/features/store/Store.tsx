import { AragFeedSection } from "./AragFeedSection";
import { VisualSearchModal } from "./VisualSearchModal";
import { RigBuilderSection } from "./RigBuilderSection";
import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useState } from "react";
import { INSTRUMENT_CATEGORIES } from "../../app/SiteChrome";
import { money, type Api, type Contact, type Me } from "../../lib/types";
import {
  Art,
  acousticDrumKit,
  acousticGuitar,
  celloOutfit,
  condenserMicStudio,
  guitarHardcaseStand,
  hollowbodyJazzGuitar,
  lesPaulGoldtop,
  moogMonosynth,
  sslAudioInterface,
  stagePianoRed,
  studioMonitorsPair,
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
  { name: "吉他与贝斯", img: hollowbodyJazzGuitar },
  { name: "键盘与合成器", img: moogMonosynth },
  { name: "管弦与打击乐", img: celloOutfit },
  { name: "音频与效果器", img: condenserMicStudio },
  { name: "琴弦与配件", img: guitarHardcaseStand },
];

const FEATURED_BRANDS = [
  "Gibson",
  "Fender",
  "Martin",
  "Taylor",
  "Nord",
  "Moog",
  "Roland",
  "Yamaha",
  "KORG",
  "Neumann",
  "Universal Audio",
  "Genelec",
  "Neural DSP",
  "Sennheiser",
  "Shure",
  "Strymon",
  "Selmer",
  "Eastman",
  "Ludwig",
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
  if (name.includes("合成器") || name.includes("键盘")) return stagePianoRed;
  if (name.includes("声场") || name.includes("录音") || name.includes("效果器")) return studioMonitorsPair;
  if (name.includes("管弦") || name.includes("古典")) return celloOutfit;
  if (name.includes("鼓") || name.includes("打击")) return acousticDrumKit;
  if (name.includes("配件") || name.includes("补给")) return guitarHardcaseStand;
  return studioMonitorsPair;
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
      <div className="cc-card-media">
        <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="block h-full w-full">
          <Art name={p.name} src={p.image_url} />
        </a>
        {stockTag && (
          <span className="cc-stock-badge" data-tone={stockTag.tone}>
            {stockTag.text}
          </span>
        )}
        <div className="cc-card-quick" data-active={inCompare ? "true" : undefined}>
          <button
            className="cc-card-pill-btn"
            type="button"
            aria-pressed={inCompare}
            aria-label={"对比" + p.name}
            onClick={() => toggleCompareId(p.id)}
          >
            {inCompare ? "已对比" : "对比"}
          </button>
          <button
            className="cc-card-pill-btn"
            type="button"
            aria-label={"咨询" + p.name}
            onClick={() => contact({ name: p.name, productId: p.id })}
          >
            咨询
          </button>
        </div>
      </div>

      <div className="cc-card-body">
        <div className="cc-card-kicker">
          {p.brand && <span className="cc-card-brand">{p.brand}</span>}
          {p.seller && (
            <a className="cc-card-shop" href={"/shops/" + p.seller.id} title={p.seller.name}>
              {p.seller.name}
            </a>
          )}
        </div>
        <a href={"/products/" + p.id} className="cc-card-title-link">
          <h3 className="cc-card-title">{p.name}</h3>
        </a>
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
    </article>
  );
}

/** Authentic Flagship Musical Instrument Storefront (Apple / Thomann / SSENSE restraint) */
function MallHome({ contact }: { contact: Contact }) {
  const { data: featuredData, error, retry } = useCatalog<{
    items: Product[];
    total: number;
    facets?: { category_counts?: Record<string, number> };
  }>("/browse?sort=featured&page=1");
  const { data: shopsData } = useCatalog<{ items: ShopSummary[] }>("/shops");
  const { data: newArrivalsData } = useCatalog<{ items: Product[] }>("/browse?sort=newest&page=1");

  const allItems = featuredData?.items || [];
  const flagship = allItems.slice(0, 8);
  const studioPicks = allItems.slice(8, 16);
  const stageClassics = allItems.slice(16, 24);
  const shops = shopsData?.items || [];
  const catCounts = featuredData?.facets?.category_counts || {};
  const newArrivals = (newArrivalsData?.items || []).slice(0, 8);
  const totalCount = featuredData?.total;

  return (
    <main className="cc-home">
      {/* 1. Editorial Flagship Dark Hero Showcase — visual-first, zero promo fluff */}
      <section className="cc-hero-editorial">
        <div className="page-container">
          <div className="cc-hero-grid">
            <div className="cc-hero-copy">
              <h1>CC Shop</h1>
              <p className="cc-hero-sub tabular">
                {totalCount ? `${totalCount} 款在售乐器与音频` : "精选在售乐器与音频"} · {shops.length || 6} 家认证琴行
              </p>
              <div className="cc-hero-actions">
                <a className="cc-hero-btn-primary" href="/categories">
                  浏览全部商品
                </a>
                <a className="cc-hero-btn-ghost" href="#featured-shelf">
                  人气精选
                </a>
              </div>
            </div>
            <div className="cc-hero-stage" aria-hidden="true">
              <a href="/products/84300" className="cc-hero-tile cc-hero-tile-main" tabIndex={-1}>
                <img src={lesPaulGoldtop} alt="CC Shop 旗舰电吉他" loading="eager" decoding="async" />
              </a>
              <a href="/products/84206" className="cc-hero-tile" tabIndex={-1}>
                <img src={stagePianoRed} alt="CC Shop 舞台电钢" loading="eager" decoding="async" />
              </a>
              <a href="/products/84359" className="cc-hero-tile" tabIndex={-1}>
                <img src={sslAudioInterface} alt="CC Shop 专业录音接口" loading="eager" decoding="async" />
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* 2. 5-Column Clean Category Gallery */}
      <section className="cc-band">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>品类</h2>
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
                  <h3>{cat.name}</h3>
                  {catCounts[cat.name] != null && (
                    <span className="tabular text-xs text-ink-muted">{catCounts[cat.name]} 款</span>
                  )}
                </div>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* 3. Flagship Picks (8 unique studio photos) */}
      <section id="featured-shelf" className="cc-band cc-band-soft">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>人气精选</h2>
            <a className="cc-sec-more" href="/categories">
              查看全部 ›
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

      {/* 4. Minimalist Brand Index */}
      <section className="cc-band" style={{ paddingBlock: "28px" }}>
        <div className="page-container">
          <div className="cc-sec-head" style={{ marginBottom: "14px" }}>
            <h2>品牌</h2>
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

      {/* 5. Studio & Stage Gear (8 more unique studio photos) */}
      {studioPicks.length > 0 && (
        <section className="cc-band cc-band-soft">
          <div className="page-container">
            <div className="cc-sec-head">
              <h2>录音室与演出设备</h2>
              <a className="cc-sec-more" href="/categories?category=%E9%9F%B3%E9%A2%91%E4%B8%8E%E6%95%88%E6%9E%9C%E5%99%A8">
                全部 ›
              </a>
            </div>
            <div className="cc-product-grid">
              {studioPicks.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          </div>
        </section>
      )}


      {/* Newest Arrivals Shelf (latest trumpets, clarinets, upright pianos, ribbon mics, DJ, handpans!) */}
      {newArrivals.length > 0 && (
        <section className="cc-band">
          <div className="page-container">
            <div className="cc-sec-head">
              <h2>新品上架</h2>
              <a className="cc-sec-more" href="/categories">
                全部新品 ›
              </a>
            </div>
            <div className="cc-product-grid">
              {newArrivals.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          </div>
        </section>
      )}

      {/* 6. 6 Certified Specialty Shops */}
      <section className="cc-band">
        <div className="page-container">
          <div className="cc-sec-head">
            <h2>合作琴行</h2>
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
                    <span className="tabular shrink-0 whitespace-nowrap text-xs text-ink-muted">
                      {shop.product_count} 款
                    </span>
                  </div>
                  <div className="cc-shop-foot">
                    <span>{shop.city || "认证直营"}</span>
                    <span className="cc-shop-enter">进店 ›</span>
                  </div>
                </div>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* 7. Classic Collection (8 more unique studio photos -> 24 distinct on homepage!) */}
      {stageClassics.length > 0 && (
        <section className="cc-band cc-band-soft">
          <div className="page-container">
            <div className="cc-sec-head">
              <h2>大师典藏</h2>
              <a className="cc-sec-more" href="/categories">
                全部 ›
              </a>
            </div>
            <div className="cc-product-grid">
              {stageClassics.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          </div>
        </section>
      )}

      <div className="page-container py-10">
        <RecentlyViewed />
      </div>
      <AragFeedSection />
      <RigBuilderSection />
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
  const [visualSearchOpen, setVisualSearchOpen] = useState(false);
  const [showAllBrands, setShowAllBrands] = useState(false);
  const [mobileFiltersOpen, setMobileFiltersOpen] = useState(false);
  const [storeLoc, setStoreLoc] = useState<{ address: string; hours: string; phone: string; amap_nav_url: string } | null>(null);
  useEffect(() => {
    if (!routeStoreId) return;
    authFetch("/api/shipping/stores").then((r) => (r.ok ? r.json() : { items: [] })).then((d) => {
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
    facets?: {
      categories: string[];
      category_counts?: Record<string, number>;
      brands?: (string | { name: string; count?: number })[];
    };
  }>(`/browse?${queryParams.toString()}`);

  const visible = result?.items || [];
  const catCounts = result?.facets?.category_counts || {};
  const availableBrands = result?.facets?.brands || [];
  const activeShopName =
    result?.seller?.name || allShops.find((s) => s.id === activeStore)?.name;

  const hasFilters = Boolean(
    (category && category !== "全部") ||
      (!routeStoreId && selectedStore) ||
      brand ||
      priceRange ||
      inStockOnly ||
      search,
  );

  function resetFilters() {
    setCategory("全部");
    if (!routeStoreId) setSelectedStore("");
    setBrand("");
    setPriceRange("");
    setInStockOnly(false);
    setQuery("");
    setSearch("");
    setPage(1);
  }

  function turn(next: number) {
    setPage(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const pageTitle = routeStoreId
    ? result?.seller?.name || "合作乐器行"
    : brand
      ? `${brand} 品牌专区`
      : category !== "全部"
        ? category
        : search
          ? `搜索 “${search}”`
          : "全部乐器与音频设备";

  return (
    <main className="page-container cc-catalog-page">
      <nav aria-label="面包屑导航" className="mb-4 flex items-center gap-2 text-xs text-ink-muted">
        <a href="/" className="hover:text-ink">
          首页
        </a>
        <span>/</span>
        {routeStoreId ? (
          <>
            <a href="/categories" className="hover:text-ink">
              合作琴行
            </a>
            <span>/</span>
            <span className="text-ink">{result?.seller?.name || "店铺"}</span>
          </>
        ) : (
          <span className="text-ink">{pageTitle}</span>
        )}
      </nav>

      {routeStoreId ? (
        <header className="cc-shop-hero-banner">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="max-w-2xl">
              <div className="flex flex-wrap items-center gap-2.5">
                <h1>{result?.seller?.name || "合作乐器行"}</h1>
                {result?.seller?.agent_enabled && (
                  <span className="cc-agent-pill">直营认证</span>
                )}
              </div>
              {result?.seller?.note && (
                <p className="mt-2 text-sm text-ink-2">{result.seller.note}</p>
              )}
              {storeLoc && (
                <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-muted">
                  <span>门店：{storeLoc.address}</span>
                  <span>营业：{storeLoc.hours}</span>
                  {storeLoc.amap_nav_url && (
                    <a
                      href={storeLoc.amap_nav_url}
                      target="_blank"
                      rel="noreferrer"
                      className="font-medium text-ink underline underline-offset-2"
                    >
                      高德导航 ↗
                    </a>
                  )}
                </div>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-2">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => contact({ name: result?.seller?.name || "本店乐器" })}
              >
                咨询客服
              </Button>
            </div>
          </div>
        </header>
      ) : (
        <header className="mb-6 flex flex-wrap items-baseline justify-between gap-3">
          <h1 className="text-2xl font-bold tracking-tight text-ink">{pageTitle}</h1>
          {hasFilters && (
            <button
              type="button"
              onClick={resetFilters}
              className="text-xs font-medium text-ink-muted underline underline-offset-4 hover:text-ink"
            >
              清空筛选
            </button>
          )}
        </header>
      )}

      <div className="cc-catalog-layout">
        <aside
          className="cc-filter-sidebar"
          data-open={mobileFiltersOpen ? "true" : "false"}
          aria-label="筛选条件"
        >
          <div className="cc-filter-sheet">
            <div className="cc-filter-sheet-head">
              <strong>筛选</strong>
              <button
                type="button"
                className="text-xs text-ink-muted hover:text-ink"
                onClick={() => setMobileFiltersOpen(false)}
              >
                完成
              </button>
            </div>

            <div className="cc-filter-group">
              <h3>品类</h3>
              <div className="cc-filter-list">
                {["全部", ...INSTRUMENT_CATEGORIES].map((c) => (
                  <button
                    key={c}
                    type="button"
                    className="cc-filter-btn"
                    aria-current={category === c ? "page" : undefined}
                    onClick={() => {
                      setCategory(c);
                      setPage(1);
                    }}
                  >
                    <span>{c}</span>
                    {c !== "全部" && catCounts[c] != null && (
                      <span className="tabular text-xs opacity-70">{catCounts[c]}</span>
                    )}
                  </button>
                ))}
              </div>
            </div>

            {!routeStoreId && allShops.length > 0 && (
              <div className="cc-filter-group">
                <h3>合作琴行</h3>
                <div className="cc-filter-list">
                  <button
                    type="button"
                    className="cc-filter-btn"
                    aria-current={!selectedStore ? "page" : undefined}
                    onClick={() => {
                      setSelectedStore("");
                      setPage(1);
                    }}
                  >
                    <span>全部店铺</span>
                  </button>
                  {allShops.map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      className="cc-filter-btn"
                      aria-current={selectedStore === s.id ? "page" : undefined}
                      onClick={() => {
                        setSelectedStore(s.id);
                        setPage(1);
                      }}
                    >
                      <span className="truncate">{s.name}</span>
                      <span className="tabular shrink-0 text-xs opacity-70">{s.product_count}</span>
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

            {availableBrands.length > 0 && (
              <div className="cc-filter-group">
                <h3>品牌</h3>
                <div className="cc-brand-chips">
                  {(showAllBrands ? availableBrands : availableBrands.slice(0, 12)).map((rawBrand) => {
                    const bName = typeof rawBrand === "string" ? rawBrand : rawBrand.name;
                    if (!bName) return null;
                    return (
                      <button
                        key={bName}
                        type="button"
                        className="cc-chip-btn"
                        aria-pressed={brand === bName}
                        onClick={() => {
                          setBrand(brand === bName ? "" : bName);
                          setPage(1);
                        }}
                      >
                        {bName}
                      </button>
                    );
                  })}
                </div>
                {availableBrands.length > 12 && (
                  <button
                    type="button"
                    onClick={() => setShowAllBrands((v) => !v)}
                    className="mt-2 text-xs text-ink-muted hover:text-ink"
                  >
                    {showAllBrands ? "收起品牌" : `展开全部 (${availableBrands.length})`}
                  </button>
                )}
              </div>
            )}

            <div className="cc-filter-group">
              <label className="flex cursor-pointer items-center gap-2 text-sm text-ink-2">
                <input
                  type="checkbox"
                  checked={inStockOnly}
                  onChange={(e) => {
                    setInStockOnly(e.target.checked);
                    setPage(1);
                  }}
                />
                <span>仅看有货</span>
              </label>
            </div>

            <div className="cc-filter-sheet-foot">
              <Button variant="secondary" size="sm" onClick={resetFilters}>
                重置
              </Button>
              <Button size="sm" onClick={() => setMobileFiltersOpen(false)}>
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
                placeholder="搜型号"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button
                type="button"
                aria-label="拍照识琴"
                onClick={() => setVisualSearchOpen(true)}
                className="inline-flex h-9 shrink-0 whitespace-nowrap items-center justify-center gap-1.5 rounded-lg border border-hairline bg-surface px-2.5 text-xs font-medium text-ink transition-colors hover:border-ink"
                title="上传乐器照片，智能识别同款与搭配"
              >
                <svg className="size-4 shrink-0" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M14.5 4h-5L7 7H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2h-3l-2.5-3z" />
                  <circle cx="12" cy="13" r="3" />
                </svg>
                <span className="hidden sm:inline">拍照识琴</span>
              </button>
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
                <option value="newest">最新上架</option>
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
      <VisualSearchModal
        open={visualSearchOpen}
        onClose={() => setVisualSearchOpen(false)}
        onApplyKeyword={(kw) => {
          setQuery(kw);
          setSearch(kw);
          setPage(1);
        }}
      />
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
