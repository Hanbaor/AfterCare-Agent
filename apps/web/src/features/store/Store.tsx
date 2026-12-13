import { useEffect, useState } from "react";
import { INSTRUMENT_CATEGORIES } from "../../app/SiteChrome";
import { money, type Contact } from "../../lib/types";
import {
  Art,
  acousticGuitar,
  analogSynth,
  audioInterface,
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
const storeId = location.pathname.startsWith("/shops/") ? location.pathname.split("/")[2] : "";
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

const CATEGORY_TILES = [
  {
    name: "吉他与贝斯",
    sub: "民谣单板 · 电吉他 · 爵士贝斯 · 古典",
    img: acousticGuitar,
  },
  {
    name: "键盘与合成器",
    sub: "88键重锤电钢 · 模拟合成器 · MIDI 键盘",
    img: analogSynth,
  },
  {
    name: "管弦与打击乐",
    sub: "手工虎纹小提琴 · 静音网面电鼓",
    img: violinOutfit,
  },
  {
    name: "音频与效果器",
    sub: "专业录音接口 · 开放式监听 · 空间单块",
    img: audioInterface,
  },
  {
    name: "琴弦与配件",
    sub: "覆膜琴弦 · 变调夹 · 调音表 · 乐器养护",
    img: instrumentAccessories,
  },
];

const FEATURED_BRANDS = [
  "Martin",
  "Fender",
  "Roland",
  "KORG",
  "Sennheiser",
  "Focusrite",
  "Strymon",
  "Eastman",
  "Cordoba",
  "Novation",
  "Elixir",
  "D'Addario",
];

const PRICE_RANGES: { id: string; label: string; min?: number; max?: number }[] = [
  { id: "", label: "全部价位" },
  { id: "0-500", label: "¥500 以下", min: 0, max: 50000 },
  { id: "500-3000", label: "¥500 – ¥3,000", min: 50000, max: 300000 },
  { id: "3000-8000", label: "¥3,000 – ¥8,000", min: 300000, max: 800000 },
  { id: "8000+", label: "¥8,000 以上", min: 800000 },
];

function shopCover(name: string) {
  if (name.includes("吉他")) return acousticGuitar;
  if (name.includes("合成器") || name.includes("音频")) return analogSynth;
  if (name.includes("管弦") || name.includes("打击")) return violinOutfit;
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
  }>("/browse?sort=featured&page=1");
  const { data: shopsData } = useCatalog<{ items: ShopSummary[] }>("/shops");

  const allItems = featuredData?.items || [];
  const flagship = allItems.slice(0, 8);
  const studioAndStage = allItems.slice(8, 12);
  const shops = shopsData?.items || [];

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
            <span className="cc-hero-badge">CC SHOP · 精品器乐与音频选物</span>
            <h1>
              好声音，<br />
              从一把好琴开始
            </h1>
            <p>
              严选原声吉他、复古电声、模拟合成器、重锤电钢与录音室参考监听。每一件出库乐器均由认证乐器行技师完成弦距、八度音准与通电质检。
            </p>
            <div className="cc-hero-ctas">
              <a className="cc-btn-hero-primary" href="/categories">
                浏览全部乐器 <span aria-hidden="true">→</span>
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
            ["02", "原厂防震加固包装", "双层瓦楞护角与恒湿保护运输"],
            ["03", "7 天试音无忧退换", "配件与原箱完整即可在线申请"],
            ["04", "认证乐器行直供", "多店独立备货，支持 AI 售后协同"],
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
              全部品类与筛选 <span aria-hidden="true">→</span>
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
              查看全部 {featuredData?.total ?? 26} 款 <span aria-hidden="true">→</span>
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
          <div className="cc-sec-head" style={{ marginBottom: "16px" }}>
            <div>
              <span className="cc-sec-eyebrow">AUTHORIZED BRANDS</span>
              <h2>合作品牌直达</h2>
            </div>
          </div>
          <div className="cc-brands-row">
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

      {/* 6. Certified Specialty Shops + Merchant Onboarding Band */}
      <section className="cc-band cc-band-stone">
        <div className="page-container">
          <div className="cc-sec-head">
            <div>
              <span className="cc-sec-eyebrow">VERIFIED ATELIERS</span>
              <h2>认证合作乐器行</h2>
            </div>
            <a className="cc-sec-more" href="/merchant">
              乐器行商家中心 <span aria-hidden="true">→</span>
            </a>
          </div>
          <div className="cc-shops-grid">
            {shops.slice(0, 3).map((shop) => (
              <a key={shop.id} href={"/shops/" + shop.id} className="cc-shop-card">
                <div className="cc-shop-cover">
                  <img src={shopCover(shop.name)} alt={shop.name} loading="lazy" />
                </div>
                <div className="cc-shop-body">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h3>{shop.name}</h3>
                    {shop.agent_enabled && <span className="cc-agent-pill">AI 售后协同</span>}
                  </div>
                  <p>{shop.note}</p>
                  <div className="cc-shop-foot">
                    <span>在售 {shop.product_count} 款</span>
                    <span className="cc-shop-enter">进店逛逛 ›</span>
                  </div>
                </div>
              </a>
            ))}
            <div className="cc-shop-join-card">
              <div>
                <span className="cc-sec-eyebrow" style={{ color: "#f2c39d" }}>
                  FOR LUTHIERS &amp; DEALERS
                </span>
                <h3>入驻 CC Shop 乐器行</h3>
                <p>
                  拥有独立店铺主页、自主维护型号库存与 5 图高清画廊、管理调校备货单，并可按需授权 6 项店铺级售后 Agent 工具权限。
                </p>
              </div>
              <a href="/merchant" className="cc-shop-join-cta">
                立即申请入驻 →
              </a>
            </div>
          </div>
        </div>
      </section>

      {/* 7. Stage, Studio & Orchestra Picks (4-Column Row) */}
      {studioAndStage.length > 0 && (
        <section className="cc-band">
          <div className="page-container">
            <div className="cc-sec-head">
              <div>
                <span className="cc-sec-eyebrow">STUDIO &amp; STAGE</span>
                <h2>监听、混响与管弦打击推荐</h2>
              </div>
              <a className="cc-sec-more" href={categoryUrl("音频与效果器")}>
                更多专业音频 <span aria-hidden="true">→</span>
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
  const [query, setQuery] = useState(initialParams.get("q") || "");
  const [brand, setBrand] = useState(initialParams.get("brand") || "");
  const [priceRange, setPriceRange] = useState("");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [sort, setSort] = useState("featured");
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

  const visible = result?.items || [];
  const brands = result?.facets?.brands || [];
  const hasFilters = Boolean(
    search || category !== "全部" || brand || priceRange || inStockOnly,
  );

  const resetFilters = () => {
    setCategory("全部");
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
      {storeId ? (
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
              {["全部", ...INSTRUMENT_CATEGORIES].map((cat) => (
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
                </button>
              ))}
            </div>
          </div>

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
              <h3>品牌筛选</h3>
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
                {brands.map((b) => (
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
              description="可以尝试放宽价位区间、切换品牌或重置筛选条件。"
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
