import { useEffect, useState } from "react";
import { money, type Contact } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { RecentlyViewed } from "./RecentlyViewed";
import { EmptyState } from "../../ui/States";
import { Pagination, pillGroup, pillItem } from "../../ui/Tabs";
import { CatalogState, useCatalog, type Product } from "./catalog";

const filters = ["全部", "数码配件", "日常随行", "居家用品"];
const initialParams = new URLSearchParams(location.search);
const storeId = location.pathname.startsWith("/shops/") ? location.pathname.split("/")[2] : "";
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

function MarketStage({ contact }: { contact: Contact }) {
  return <div className="market-stage">
    <nav className="market-dept-panel" aria-label="商城分类">
      <h2>商品分类</h2>
      {["数码配件", "日常随行", "居家用品"].map((name) => (
        <a key={name} href={categoryUrl(name)}>{name}<span aria-hidden="true">›</span></a>
      ))}
      <a href="/categories">全部商品<span aria-hidden="true">›</span></a>
    </nav>
    <section className="market-feature" aria-label="数码配件">
      <div className="market-feature-copy">
        <h1>选好数码，<br />带进日常</h1>
        <p>耳机、键鼠和充电配件</p>
        <a className="market-feature-link" href={categoryUrl("数码配件")}>浏览数码配件 <span aria-hidden="true">→</span></a>
      </div>
      <div className="market-feature-image"><Art name="无线耳机" /></div>
    </section>
    <aside className="market-shortcut-panel" aria-label="购物服务">
      <h2>购物服务</h2>
      <a href="/orders"><Icon name="orders" /> 我的订单</a>
      <a href="/returns"><Icon name="bag" /> 退货售后</a>
      <button type="button" onClick={() => contact()}><Icon name="help" /> 联系客服</button>
    </aside>
  </div>;
}

function ProductCard({ p, contact }: { p: Product; contact: Contact }) {
  return <article className="market-product">
    <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="flex-1">
      <div className="market-product-image"><Art name={p.name} src={p.image_url} /></div>
      <div className="market-product-info">
        <span className="market-product-meta">{p.category}</span>
        <h3 className="market-product-title">{p.name}</h3>
          {p.summary && <p className="market-product-spec">{p.summary}</p>}
        <strong className="market-price tabular">{money(p.price_cents)}</strong>
      </div>
    </a>
    <div className="market-product-footer">
      {p.seller ? <a href={"/shops/" + p.seller.id} title={p.seller.name}>{p.seller.name} ›</a> : <span>拾物自营</span>}
      <button className="market-product-help" type="button" aria-label={"咨询" + p.name}
        onClick={() => contact({ name: p.name, productId: p.id })}>问客服</button>
    </div>
  </article>;
}

export function Store({ contact }: { contact: Contact }) {
  const [category, C] = useState(initialParams.get("category") || "全部"),
    [query, Q] = useState(initialParams.get("q") || ""),
    [sort, S] = useState("featured");
  const [page, setPage] = useState(1),
    [search, setSearch] = useState(query);
  useEffect(() => {
    const timer = setTimeout(() => {
      setSearch(query);
      setPage(1);
    }, 250);
    return () => clearTimeout(timer);
  }, [query]);
  const {
    data: result,
    error,
    retry,
  } = useCatalog<{
    items: Product[];
    total: number;
    page: number;
    page_size: number;
    seller?: { id: string; name: string };
  }>(
    "/browse?" +
      new URLSearchParams({
        keyword: search,
        category,
        sort,
        page: String(page),
        ...(storeId ? { store: storeId } : {}),
      }),
  );
  const products = result?.items;
  const visible = products || [];
  const isHome = !initialParams.has("q") && location.pathname === "/";
  const turn = (next: number) => {
    setPage(next);
    document.getElementById("collection")?.scrollIntoView();
  };
  return (
    <main className={cx("market-store store page-container space-y-5 pt-4 pb-24 lg:pb-16", isHome && "market-home")}>
      {isHome && <MarketStage contact={contact} />}
      {storeId && <section className="market-shop-banner">
        <a href="/categories">全部商品</a>
        <h1>{result?.seller?.name || "店铺商品"}</h1>
      </section>}
      <section className="market-results space-y-4">
        <div
          id="collection"
          className="collection-head flex scroll-mt-24 flex-col gap-3 md:flex-row md:items-end md:justify-between"
        >
          <div>
            <small className="text-sm font-medium text-ink-muted">
              {storeId ? "店内商品 · 体验价" : "商品价格为体验价"}
            </small>
            <h2 className="market-result-title">
              {query ? "搜索结果" : category === "全部" ? "精选好物" : category}
            </h2>
          </div>
          <div className="browse-tools flex gap-2">
            {!isHome && <input
              className={cx(inputClass, "min-w-0 flex-1 md:w-56 md:flex-none")}
              type="search"
              aria-label="搜索商品"
              placeholder={storeId ? "搜索本店商品" : "在商品中搜索"}
              value={query}
              onChange={(e) => Q(e.target.value)}
            />}
            <select
              className={cx(selectClass, "w-36! shrink-0")}
              aria-label="排序"
              value={sort}
              onChange={(e) => {
                S(e.target.value);
                setPage(1);
              }}
            >
              <option value="featured">最新上架</option>
              <option value="low">价格从低到高</option>
              <option value="high">价格从高到低</option>
            </select>
          </div>
        </div>
        <div className="catalog-bar flex items-center justify-between gap-3">
          <div className={cx(pillGroup, "category-bar")}>
            {filters.map((c) => (
              <button
                key={c}
                className={pillItem}
                aria-pressed={category === c}
                onClick={() => {
                  C(c);
                  setPage(1);
                }}
              >
                {c}
              </button>
            ))}
          </div>
          <small className="tabular hidden shrink-0 text-xs text-ink-muted sm:block">
            {result ? result.total.toLocaleString() + " 件商品" : "正在查询…"}
          </small>
        </div>
        {!products ? (
          <CatalogState error={error} retry={retry} />
        ) : !visible.length ? (
          <div className="empty-bag rounded-lg bg-surface">
            <EmptyState
              icon="search"
              title="没有找到匹配的商品"
              action={
                <Button
                  onClick={() => {
                    C("全部");
                    Q("");
                  }}
                >
                  查看全部商品
                </Button>
              }
            />
          </div>
        ) : (
          <div className="product-grid grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-5">
            {visible.map((p) => (
              <ProductCard key={p.id} p={p} contact={contact} />
            ))}
          </div>
        )}
        {result && result.total > 24 && (
          <Pagination
            className="pt-2"
            summary={
              page +
              " / " +
              Math.ceil(result.total / 24) +
              " 页 · 共 " +
              result.total.toLocaleString() +
              " 件"
            }
            canPrev={page !== 1}
            canNext={page * 24 < result.total}
            onPrev={() => turn(page - 1)}
            onNext={() => turn(page + 1)}
          />
        )}
      </section>
      {isHome && <RecentlyViewed />}
      {location.pathname === "/categories" && (
        <LinkButton variant="ghost" href="/">
          返回商城首页
        </LinkButton>
      )}
    </main>
  );
}
