import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useState } from "react";
import { dateText, type Api, type Contact, type Me } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { EmptyState, ErrorState } from "../../ui/States";
import { Pagination } from "../../ui/Tabs";
import { toast } from "../../ui/Toast";
import { CatalogState, useCatalog, type Product } from "./catalog";
import { ProductCard, shopCover } from "./Store";

type ShopReview = {
  id: string;
  product_id: number;
  product_name: string;
  product_image?: string | null;
  author: string;
  rating: number;
  variant_label?: string;
  comment: string;
  verified_purchase: boolean;
  created_at: string;
};

type ShopProfile = {
  id: string;
  name: string;
  note: string;
  created_at?: string;
  product_count: number;
  category_counts: Record<string, number>;
  brands: string[];
  rating_avg: number | null;
  review_count: number;
  follower_count: number;
  is_followed: boolean;
  pickup: {
    address: string;
    city: string;
    hours: string;
    phone: string;
    amap_nav_url: string;
    location_verified?: boolean;
  };
  reviews: ShopReview[];
};

type ShopTab = "products" | "reviews" | "info";

export function ShopPage({
  storeId,
  contact,
  api,
  me,
  openLogin,
}: {
  storeId: string;
  contact: Contact;
  api?: Api;
  me?: Me | null;
  openLogin?: () => void;
}) {
  const [profile, setProfile] = useState<ShopProfile | null>(null);
  const [profileError, setProfileError] = useState("");
  const [tab, setTab] = useState<ShopTab>("products");
  const [followed, setFollowed] = useState(false);
  const [followerCount, setFollowerCount] = useState(0);
  const [followBusy, setFollowBusy] = useState(false);

  const [category, setCategory] = useState("全部");
  const [brand, setBrand] = useState("");
  const [sort, setSort] = useState("featured");
  const [inStockOnly, setInStockOnly] = useState(false);
  const [query, setQuery] = useState("");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  async function loadProfile() {
    setProfileError("");
    try {
      const res = await authFetch(`/api/catalog/shops/${encodeURIComponent(storeId)}`, {
        credentials: "same-origin",
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "未能加载店铺信息");
      }
      const data: ShopProfile = await res.json();
      setProfile(data);
      setFollowed(Boolean(data.is_followed));
      setFollowerCount(data.follower_count || 0);
    } catch (e) {
      setProfileError((e as Error).message);
    }
  }

  useEffect(() => {
    void loadProfile();
  }, [storeId, me?.owner]);

  useEffect(() => {
    const t = setTimeout(() => {
      setSearch(query.trim());
      setPage(1);
    }, 220);
    return () => clearTimeout(t);
  }, [query]);

  const params = new URLSearchParams({
    store: storeId,
    category,
    sort,
    page: String(page),
  });
  if (search) params.set("keyword", search);
  if (brand) params.set("brand", brand);
  if (inStockOnly) params.set("in_stock", "true");

  const { data: result, error: listError, retry: retryList } = useCatalog<{
    items: Product[];
    total: number;
    page: number;
    page_size: number;
  }>("/browse?" + params.toString());

  async function toggleFollow() {
    if (!me || me.role !== "customer") {
      openLogin?.();
      return;
    }
    if (!api) return;
    setFollowBusy(true);
    try {
      const res = await api("account/favorites", { target_type: "shop", target_id: storeId });
      setFollowed(Boolean(res.saved));
      if (typeof res.follower_count === "number") setFollowerCount(res.follower_count);
      toast(res.saved ? "已关注店铺" : "已取消关注");
    } catch (err) {
      toast((err as Error).message || "操作失败");
    } finally {
      setFollowBusy(false);
    }
  }

  if (profileError) {
    return (
      <main className="page-container py-12">
        <ErrorState message={profileError} retry={() => void loadProfile()} />
      </main>
    );
  }

  const shopName = profile?.name || "正在加载琴行…";
  const shopCategories = Object.entries(profile?.category_counts || {});
  const shopBrands = profile?.brands || [];
  const totalPages = result ? Math.max(1, Math.ceil(result.total / (result.page_size || 24))) : 1;

  return (
    <main className="cc-shop-page pb-16">
      {/* Flagship Shop Header Banner */}
      <section className="cc-shop-flagship">
        <div className="page-container">
          <div className="cc-shop-flagship-card">
            <img
              src={shopCover(shopName)}
              alt=""
              aria-hidden="true"
              className="cc-shop-flagship-bg"
            />
            <div className="cc-shop-flagship-inner">
              <div className="flex min-w-0 items-center gap-4">
                <div className="cc-shop-avatar" aria-hidden="true">
                  <img src={shopCover(shopName)} alt={shopName} />
                </div>
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h1 className="truncate text-xl font-bold text-white md:text-2xl">{shopName}</h1>
                    <span className="cc-shop-cert">认证琴行</span>
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-white/80">
                    <span className="tabular">在售 {profile?.product_count ?? "—"} 款</span>
                    {profile?.rating_avg ? (
                      <span className="tabular">
                        <b className="text-[#fbbf24]">★ {profile.rating_avg.toFixed(1)}</b> ({profile.review_count} 条评价)
                      </span>
                    ) : (
                      <span>暂无评分</span>
                    )}
                    <span className="tabular">关注 {followerCount}</span>
                    {profile?.pickup?.city && <span>{profile.pickup.city}</span>}
                  </div>
                </div>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={followBusy}
                  onClick={() => void toggleFollow()}
                  className={followed ? "cc-shop-btn-followed" : "cc-shop-btn-primary"}
                >
                  {followed ? "已关注" : "+ 关注店铺"}
                </button>
                <button
                  type="button"
                  className="cc-shop-btn-ghost"
                  onClick={() => contact({ name: shopName })}
                >
                  联系客服
                </button>
                {profile?.pickup?.amap_nav_url && (
                  <a
                    href={profile.pickup.amap_nav_url}
                    target="_blank"
                    rel="noreferrer"
                    className="cc-shop-btn-ghost"
                  >
                    到店导航 ↗
                  </a>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Shop Navigation Bar + In-Shop Search */}
      <div className="border-b border-hairline bg-surface">
        <div className="page-container flex flex-wrap items-center justify-between gap-3 py-2.5">
          <nav className="flex items-center gap-1" aria-label="店铺分区">
            {[
              ["products", `全部商品${profile ? ` (${profile.product_count})` : ""}`],
              ["reviews", `乐手评价${profile ? ` (${profile.review_count})` : ""}`],
              ["info", "门店信息"],
            ].map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id as ShopTab)}
                aria-current={tab === id ? "page" : undefined}
                className="cc-shop-tab"
              >
                {label}
              </button>
            ))}
          </nav>

          {tab === "products" && (
            <form
              className="flex w-full items-center gap-2 sm:w-72"
              onSubmit={(e) => {
                e.preventDefault();
                setSearch(query.trim());
                setPage(1);
              }}
            >
              <input
                type="search"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="搜本店商品…"
                aria-label="搜本店商品"
                className="h-9 min-w-0 flex-1 rounded-md border border-hairline bg-canvas px-3 text-xs text-ink focus:border-ink focus:bg-surface focus:outline-none"
              />
              {query && (
                <button
                  type="button"
                  onClick={() => {
                    setQuery("");
                    setSearch("");
                    setPage(1);
                  }}
                  className="text-xs text-ink-muted hover:text-ink"
                >
                  清除
                </button>
              )}
            </form>
          )}
        </div>
      </div>

      {/* Tab Content */}
      <div className="page-container pt-6">
        {tab === "products" && (
          <div className="space-y-4">
            {/* Compact Shop Filter & Sort Bar */}
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-hairline bg-surface px-4 py-3">
              <div className="flex flex-wrap items-center gap-1.5">
                {shopCategories.length > 1 && (
                  <>
                    <button
                      type="button"
                      onClick={() => {
                        setCategory("全部");
                        setPage(1);
                      }}
                      aria-pressed={category === "全部"}
                      className="cc-pill-filter"
                    >
                      全部
                    </button>
                    {shopCategories.map(([cat, cnt]) => (
                      <button
                        key={cat}
                        type="button"
                        onClick={() => {
                          setCategory(cat);
                          setPage(1);
                        }}
                        aria-pressed={category === cat}
                        className="cc-pill-filter"
                      >
                        {cat} <span className="tabular opacity-70">{cnt}</span>
                      </button>
                    ))}
                  </>
                )}
                {shopBrands.length > 1 && (
                  <select
                    aria-label="按品牌筛选"
                    value={brand}
                    onChange={(e) => {
                      setBrand(e.target.value);
                      setPage(1);
                    }}
                    className="ml-1 h-8 rounded-md border border-hairline bg-canvas px-2.5 text-xs text-ink focus:border-ink focus:outline-none"
                  >
                    <option value="">全部品牌 ({shopBrands.length})</option>
                    {shopBrands.map((b) => (
                      <option key={b} value={b}>{b}</option>
                    ))}
                  </select>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2 text-xs">
                <label className="flex cursor-pointer items-center gap-1.5 text-ink-2">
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
                <div className="cc-sort-pills">
                  {[
                    ["featured", "综合"],
                    ["low", "价格 ↑"],
                    ["high", "价格 ↓"],
                  ].map(([val, lbl]) => (
                    <button
                      key={val}
                      type="button"
                      aria-pressed={sort === val}
                      onClick={() => {
                        setSort(val);
                        setPage(1);
                      }}
                    >
                      {lbl}
                    </button>
                  ))}
                </div>
              </div>
            </div>

            {!result ? (
              <CatalogState error={listError} retry={retryList} />
            ) : !result.items.length ? (
              <div className="rounded-lg border border-hairline bg-surface py-12">
                <EmptyState
                  icon="category"
                  title="本店暂无符合条件的商品"
                  description="试试调整关键词或筛选条件。"
                  action={
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        setCategory("全部");
                        setBrand("");
                        setQuery("");
                        setSearch("");
                        setInStockOnly(false);
                        setPage(1);
                      }}
                    >
                      重置筛选
                    </Button>
                  }
                />
              </div>
            ) : (
              <>
                <div className="cc-product-grid">
                  {result.items.map((p) => (
                    <ProductCard key={p.id} p={p} contact={contact} />
                  ))}
                </div>
                {totalPages > 1 && (
                  <Pagination
                    className="pt-4"
                    summary={`第 ${page} / ${totalPages} 页 · 共 ${result.total} 款`}
                    canPrev={page > 1}
                    canNext={page < totalPages}
                    onPrev={() => {
                      setPage(page - 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                    onNext={() => {
                      setPage(page + 1);
                      window.scrollTo({ top: 0, behavior: "smooth" });
                    }}
                  />
                )}
              </>
            )}
          </div>
        )}

        {tab === "reviews" && (
          <section className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-hairline bg-surface px-5 py-4">
              <div className="flex items-baseline gap-3">
                <span className="tabular text-2xl font-bold text-ink">
                  {profile?.rating_avg ? profile.rating_avg.toFixed(1) : "—"}
                </span>
                <div>
                  <div className="text-sm text-[#d97706]">
                    {profile?.rating_avg ? "★".repeat(Math.round(profile.rating_avg)) : "☆☆☆☆☆"}
                  </div>
                  <p className="text-xs text-ink-muted">共 {profile?.review_count ?? 0} 条乐手评价</p>
                </div>
              </div>
            </div>

            {profile?.reviews && profile.reviews.length > 0 ? (
              <div className="divide-y divide-hairline-soft rounded-lg border border-hairline bg-surface">
                {profile.reviews.map((rev) => (
                  <article key={rev.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start">
                    <a
                      href={"/products/" + rev.product_id}
                      className="flex shrink-0 items-center gap-3 sm:w-56"
                    >
                      <Art name={rev.product_name} src={rev.product_image} eager className="size-14 shrink-0 rounded-md" />
                      <div className="min-w-0">
                        <b className="line-clamp-2 text-xs font-medium text-ink hover:underline">
                          {rev.product_name}
                        </b>
                        {rev.variant_label && !rev.product_name.includes(rev.variant_label) && (
                          <span className="mt-0.5 block truncate text-[11px] text-ink-muted">
                            {rev.variant_label}
                          </span>
                        )}
                      </div>
                    </a>
                    <div className="min-w-0 flex-1 space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <div className="flex items-center gap-2">
                          <span className="text-[#d97706]">{"★".repeat(rev.rating)}{"☆".repeat(5 - rev.rating)}</span>
                          <b className="font-medium text-ink">{rev.author}</b>
                          {rev.verified_purchase && (
                            <span className="rounded bg-success-soft px-1.5 py-0.5 text-[11px] font-medium text-success">
                              已购验证
                            </span>
                          )}
                        </div>
                        <time className="text-ink-subtle">{dateText(rev.created_at)}</time>
                      </div>
                      <p className="text-sm leading-relaxed text-ink-2">{rev.comment}</p>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <div className="rounded-lg border border-hairline bg-surface py-12">
                <EmptyState icon="orders" title="暂无乐手评价" description="购买并验琴后可在商品页发表评价。" />
              </div>
            )}
          </section>
        )}

        {tab === "info" && profile && (
          <section className="grid gap-4 md:grid-cols-2">
            <div className="space-y-3 rounded-lg border border-hairline bg-surface p-5">
              <h2 className="text-base font-semibold text-ink">实体门店与自提</h2>
              <dl className="space-y-2.5 text-sm">
                <div className="flex gap-3">
                  <dt className="w-20 shrink-0 text-ink-muted">所在城市</dt>
                  <dd className="text-ink">{profile.pickup.city || "—"}</dd>
                </div>
                <div className="flex gap-3">
                  <dt className="w-20 shrink-0 text-ink-muted">门店地址</dt>
                  <dd className="text-ink">{profile.pickup.address || "未设置"}</dd>
                </div>
                <div className="flex gap-3">
                  <dt className="w-20 shrink-0 text-ink-muted">营业时间</dt>
                  <dd className="text-ink">{profile.pickup.hours || "—"}</dd>
                </div>
                {profile.pickup.phone && (
                  <div className="flex gap-3">
                    <dt className="w-20 shrink-0 text-ink-muted">联系电话</dt>
                    <dd className="tabular text-ink">{profile.pickup.phone}</dd>
                  </div>
                )}
              </dl>
              {profile.pickup.amap_nav_url && (
                <div className="pt-2">
                  <a
                    href={profile.pickup.amap_nav_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex h-9 items-center rounded-md border border-hairline bg-canvas px-3.5 text-xs font-medium text-ink hover:border-ink"
                  >
                    打开高德地图导航 ↗
                  </a>
                </div>
              )}
            </div>

            <div className="space-y-3 rounded-lg border border-hairline bg-surface p-5">
              <h2 className="text-base font-semibold text-ink">店铺简介与服务</h2>
              {profile.note && <p className="text-sm leading-relaxed text-ink-2">{profile.note}</p>}
              <ul className="space-y-2 border-t border-hairline-soft pt-3 text-sm text-ink-muted">
                <li>· 出货前由技师进行基础调校与外观质检</li>
                <li>· 支持顺丰防震专递、大件木架专运或到店试音自提</li>
                <li>· 签收或提货后 7 天内外观及配件完好支持在线退换</li>
              </ul>
              <div className="pt-2">
                <Button size="sm" variant="secondary" onClick={() => contact({ name: profile.name })}>
                  联系店铺客服
                </Button>
              </div>
            </div>
          </section>
        )}
      </div>
    </main>
  );
}
