import { useEffect, useState } from "react";
import { INSTRUMENT_CATEGORIES } from "../../app/SiteChrome";
import { money, type Contact } from "../../lib/types";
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

const initialParams = new URLSearchParams(location.search);
const routeStoreId = location.pathname.startsWith("/shops/") ? location.pathname.split("/")[2] : "";
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

const CATEGORY_TILES = [
  {
    name: "吉他与贝斯",
    sub: "民谣全单 · 复古电声 · 爵士贝斯 · 古典",
    img: acousticGuitar,
  },
  {
    name: "键盘与合成器",
    sub: "88键重锤电钢 · 模拟合成器 · 编曲 MIDI",
    img: analogSynth,
  },
  {
    name: "管弦与打击乐",
    sub: "手工虎纹提琴 · 网面电鼓 · 原声爵士鼓",
    img: violinOutfit,
  },
  {
    name: "音频与效果器",
    sub: "专业录音接口 · 开放监听 · 话筒 · 精品单块",
    img: audioInterface,
  },
  {
    name: "琴弦与配件",
    sub: "覆膜琴弦 · 军工琴包 · 恒湿调湿 · 线材",
    img: instrumentAccessories,
  },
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

function shopCover(name: string) {
  if (name.includes("吉他") || name.includes("贝斯")) return acousticGuitar;
  if (name.includes("合成器") || name.includes("键盘")) return analogSynth;
  if (name.includes("声场") || name.includes("录音") || name.includes("效果器")) return audioInterface;
  if (name.includes("管弦") || name.includes("古典")) return violinOutfit;
  if (name.includes("鼓") || name.includes("打击")) return electronicDrums;
  if (name.includes("配件") || name.includes("补给")) return instrumentAccessories;
  return audioInterface;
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
    <article className="cc-card">
      <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="flex flex-1 flex-col">
        <div className="cc-card-media">
          <Art name={p.name} src={p.image_url} />
          {stockLabel && (
            <span className="cc-stock-badge" data-tone={stockLabel.tone}>
              {stockLabel.text}
            </span>
          )}
        </div>
        <div className="cc-card-body">
          <span className="cc-card-brand">
            {p.brand ? `${p.brand} · ${p.category}` : p.category}
          </span>
          <h3 className="cc-card-title">{p.name}</h3>
          {p.summary && <p className="cc-card-spec">{p.summary}</p>}
          <strong className="cc-card-price">{money(p.price_cents)}</strong>
        </div>
      </a>
      <div className="cc-card-foot">
        {p.seller ? (
          <a href={"/shops/" + p.seller.id} title={p.seller.name}>
            {p.seller.name} ›
          </a>
        ) : (
          <span>CC Shop 自营</span>
        )}
        <button
          className="cc-card-ask"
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

/** Flagship Editorial Homepage (Reverb / Thomann / Fender inspired) */
function FlagshipHome({ contact }: { contact: Contact }) {
  const { data: featuredData, error, retry } = useCatalog<{
    items: Product[];
    total: number;
    facets?: { category_counts?: Record<string, number> };
  }>("/browse?sort=featured&page=1");
  const { data: shopsData } = useCatalog<{ items: ShopSummary[] }>("/shops");

  const allItems = featuredData?.items || [];
  const flagship = allItems.slice(0, 8);
  const studioAndStage = allItems.slice(8, 16);
  const shops = shopsData?.items || [];
  const catCounts = featuredData?.facets?.category_counts || {};
  const totalCount = featuredData?.total ?? 88;

  return (
    <main className="cc-home">
      {/* 1. Full-bleed Editorial Hero Showcase */}
      <section className="cc-hero-wrap" aria-label="CC Shop 精选乐器馆">
        <img
          src={heroAtelier}
          alt="CC Shop 精品器乐与音频工作室"
          className="cc-hero-img"
          loading="eager"
          decoding="async"
        />
        <div className="cc-hero-scrim" aria-hidden="true" />
        <div className="cc-hero-content page-container">
          <div className="cc-hero-box">
            <span className="cc-hero-badge">
              CC SHOP · {totalCount} 款在售精品 · {shops.length || 6} 家认证乐器行
            </span>
            <h1>
              好声音，<br />
              从一把好琴开始
            </h1>
            <p>
              严选 40+ 国际一线器乐与专业音频品牌：全单原声吉他、复古电声、模拟合成器、重锤电钢、手工提琴、网面电鼓与母带级监听。每一件出库乐器均由认证乐器行技师完成弦距、八度音准与通电质检。
            </p>
            <div className="cc-hero-ctas">
              <a className="cc-btn-hero-primary" href="/categories">
                浏览全部 {totalCount} 款乐器 <span aria-hidden="true">→</span>
              </a>
              <a className="cc-btn-hero-ghost" href={categoryUrl("吉他与贝斯")}>
                探索吉他与贝斯
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* 2. 4-Pillar Trust Bar */}
      <section className="cc-trust-bar" aria-label="CC Shop 服务承诺">
        <div className="cc-trust-grid page-container">
          {[
            ["01", "出货前技师调校", "琴颈曲度、弦距与电路逐台核验"],
            ["02", "防震专递 / 到店自提", "双层护角专递或体验馆现场试弹取琴"],
            ["03", "7 天试音无忧退换", "配件与原箱完整即可在线申请售后"],
            ["04", "6 家认证乐器行直供", "多店独立履约，支持买卖双端 AI 协同"],
          ].map(([num, title, desc]) => (
            <div key={num} className="cc-trust-item">
              <span className="cc-trust-dot" aria-hidden="true">{num}</span>
              <div>
                <b>{title}</b>
                <span>{desc}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. 5-Column Visual Instrument Category Showcase */}
      <section className="cc-band">
        <div className="page-container">
          <div className="cc-sec-head">
            <div>
              <span className="cc-sec-eyebrow">SHOP BY CATEGORY</span>
              <h2>按器乐品类探索</h2>
            </div>
            <a className="cc-sec-more" href="/categories">
              全部品类与多维筛选 <span aria-hidden="true">→</span>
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
                      <span className="tabular text-xs font-semibold text-ink-muted">
                        {catCounts[cat.name]} 款
                      </span>
                    )}
                  </div>
                  <p>{cat.sub}</p>
                </div>
              </a>
            ))}
          </div>
        </div>
      </section>

      {/* 4. Flagship Instruments 4x2 Grid */}
      <section className="cc-band cc-band-stone">
        <div className="page-container">
          <div className="cc-sec-head">
            <div>
              <span className="cc-sec-eyebrow">CURATED FLAGSHIPS</span>
              <h2>精选旗舰乐器</h2>
            </div>
            <a className="cc-sec-more" href="/categories">
              查看全部 {totalCount} 款 <span aria-hidden="true">→</span>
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

      {/* 5. Brand Directory Strip */}
      <section className="cc-band" style={{ paddingBlock: "36px" }}>
        <div className="page-container">
          <div className="cc-sec-head" style={{ marginBottom: "18px" }}>
            <div>
              <span className="cc-sec-eyebrow">AUTHORIZED BRANDS</span>
              <h2>合作品牌直达</h2>
            </div>
            <a className="cc-sec-more" href="/categories">
              浏览全部 40+ 品牌 <span aria-hidden="true">→</span>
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

      {/* 6. Certified Specialty Shops 3x2 Matrix + Full-Width Merchant Onboarding Banner */}
      <section className="cc-band cc-band-stone">
        <div className="page-container">
          <div className="cc-sec-head">
            <div>
              <span className="cc-sec-eyebrow">CERTIFIED SPECIALTY SHOPS</span>
              <h2>认证合作乐器行</h2>
            </div>
            <a className="cc-sec-more" href="/merchant">
              商家入驻与经营中心 <span aria-hidden="true">→</span>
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
                    {shop.agent_enabled && <span className="cc-agent-pill">AI 协同</span>}
                  </div>
                  <p>{shop.note}</p>
                  <div className="cc-shop-foot">
                    <span>在售 {shop.product_count} 款</span>
                    <span className="cc-shop-enter">进店逛逛 ›</span>
                  </div>
                </div>
              </a>
            ))}
          </div>
          <div className="cc-shop-join-banner">
            <div>
              <span className="cc-sec-eyebrow" style={{ color: "#f2c39d" }}>
                FOR LUTHIERS &amp; DEALERS
              </span>
              <h3>入驻 CC Shop 认证乐器行</h3>
              <p>
                拥有独立店铺主页与 5 图高清画廊、管理防震发货与到店自提备货单，并配备专属经营 AI 助手（智能审单、卖点润色、工单技师草拟）与 6 项可撤回的买家售后 Agent 授权。
              </p>
            </div>
            <a href="/merchant" className="cc-shop-join-cta shrink-0">
              立即申请入驻 →
            </a>
          </div>
        </div>
      </section>

      {/* 7. Stage, Studio & Orchestra Picks (4x2 Gallery Row) */}
      {studioAndStage.length > 0 && (
        <section className="cc-band">
          <div className="page-container">
            <div className="cc-sec-head">
              <div>
                <span className="cc-sec-eyebrow">STUDIO, STAGE &amp; NEW ARRIVALS</span>
                <h2>录音室、舞台与精选新声</h2>
              </div>
              <a className="cc-sec-more" href="/categories">
                探索全部 {totalCount} 款 <span aria-hidden="true">→</span>
              </a>
            </div>
            <div className="cc-product-grid">
              {studioAndStage.map((p) => (
                <ProductCard key={p.id} p={p} contact={contact} />
              ))}
            </div>
          </div>
        </section>
      )}

      <div className="page-container pb-16">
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
            <a href="/categories" className="hover:text-ink">全部乐器</a>
            <span>/</span>
            <span>认证乐器行</span>
          </div>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1>{result?.seller?.name || "认证乐器行"}</h1>
            {result?.seller?.agent_enabled && (
              <span className="cc-agent-pill">支持店铺 AI 售后协同</span>
            )}
          </div>
          {result?.seller?.note && (
            <p className="mt-2 max-w-2xl text-sm text-ink-muted">{result.seller.note}</p>
          )}
        </section>
      ) : (
        <div className="mb-6">
          <div className="flex items-center gap-1.5 text-xs text-ink-muted">
            <a href="/" className="hover:text-ink">商城首页</a>
            <span>/</span>
            <span className="text-ink">
              {category === "全部" ? (search ? `搜索「${search}」` : "全部乐器与音频") : category}
            </span>
          </div>
          <h1 className="mt-2 text-2xl font-extrabold tracking-tight text-ink md:text-3xl">
            {brand ? `${brand} · ` : ""}
            {category === "全部" ? (search ? `“${search}” 的搜索结果` : "全部乐器与录音设备") : category}
          </h1>
        </div>
      )}

      <div className="cc-catalog-layout">
        {/* Left Sticky Facet Sidebar */}
        <aside className="cc-filter-sidebar" aria-label="商品筛选条件">
          <div className="cc-filter-group">
            <h3>器乐分类</h3>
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
              <h3>认证乐器行</h3>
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
                  <span>全部认证店铺</span>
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
                <h3 style={{ marginBottom: 0 }}>品牌筛选 ({brands.length})</h3>
                {brands.length > 16 && (
                  <button
                    type="button"
                    className="text-xs font-medium text-accent hover:underline"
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
            <h3>库存状态</h3>
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-ink-2 select-none">
              <input
                type="checkbox"
                checked={inStockOnly}
                onChange={(e) => {
                  setInStockOnly(e.target.checked);
                  setPage(1);
                }}
              />
              仅显示现货商品
            </label>
            {hasFilters && (
              <div className="mt-4">
                <Button variant="secondary" size="sm" className="w-full" onClick={resetFilters}>
                  重置全部筛选
                </Button>
              </div>
            )}
          </div>
        </aside>

        {/* Right Main Catalog Grid */}
        <section className="min-w-0">
          <div className="cc-catalog-toolbar">
            <div className="flex flex-wrap items-center gap-2 text-sm text-ink-muted">
              <span className="tabular font-semibold text-ink">
                {result ? `共 ${result.total} 款乐器` : "正在加载…"}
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
              <input
                type="search"
                aria-label="在结果中搜索"
                className="cc-compact-input"
                placeholder="关键词筛选型号…"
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
                <option value="featured">精选推荐</option>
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
              title="未找到符合条件的乐器"
              description="可以尝试放宽价位区间、切换店铺或品牌，或重置筛选条件。"
              action={
                hasFilters ? (
                  <Button variant="secondary" size="sm" onClick={resetFilters}>
                    重置全部筛选
                  </Button>
                ) : (
                  <LinkButton variant="secondary" size="sm" href="/categories">
                    浏览全部乐器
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

export function Store({ contact }: { contact: Contact }) {
  const isFlagshipHome =
    location.pathname === "/" &&
    !initialParams.has("q") &&
    !initialParams.has("category") &&
    !initialParams.has("brand");

  return isFlagshipHome ? (
    <FlagshipHome contact={contact} />
  ) : (
    <FacetedCatalog contact={contact} />
  );
}
