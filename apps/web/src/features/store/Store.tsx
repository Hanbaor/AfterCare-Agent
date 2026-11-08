import { useEffect, useState } from "react";
import listening from "../../media/listening.webp";
import { money, type Contact } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, buttonClass, LinkButton } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { AgentMark, Icon } from "../../ui/Icon";
import { EmptyState } from "../../ui/States";
import { Pagination, pillGroup, pillItem } from "../../ui/Tabs";
import { CatalogState, useCatalog, type Product } from "./catalog";

const filters = ["全部", "数码配件", "日常随行", "居家用品"];
const initialParams = new URLSearchParams(location.search);
const categoryUrl = (c: string) => "/categories?category=" + encodeURIComponent(c);

function Hero() {
  return (
    <section className="market-hero grid grid-cols-1 overflow-hidden rounded-xl bg-black text-white md:grid-cols-[minmax(0,5fr)_minmax(0,7fr)]">
      <a
        href="/products/83000"
        className="market-banner flex flex-col justify-end p-6 md:order-none md:p-10 lg:p-14"
        aria-label="去选购 无线耳机系列"
      >
        <small className="text-sm text-inverse-muted">拾物数码 · 音频系列</small>
        <h1 className="mt-2 text-title md:text-display">无线耳机</h1>
        <p className="mt-2 text-inverse-muted md:text-lead">选好规格，轻松下单</p>
        <span className={buttonClass("secondary", "md", "banner-buy mt-5 self-start border-transparent md:mt-8")}>
          去选购
          <Icon name="arrowRight" className="size-4" />
        </span>
      </a>
      <div
        aria-hidden="true"
        className="relative order-first min-h-48 bg-cover bg-[position:70%_center] md:order-none md:min-h-[26rem]"
        style={{ backgroundImage: "url(" + listening + ")" }}
      >
        <i className="absolute inset-0 bg-gradient-to-t from-black to-transparent to-40% md:bg-gradient-to-r" />
      </div>
    </section>
  );
}

function CategoryTiles({ contact }: { contact: Contact }) {
  const tile =
    "category-tile flex items-center gap-3 rounded-lg border border-hairline-soft bg-surface p-3 text-left transition-colors hover:border-ink";
  const sub = "block text-xs font-normal text-ink-muted";
  return (
    <nav
      className="category-shortcuts grid grid-cols-2 gap-3 lg:grid-cols-5"
      aria-label="快捷分类"
    >
      {[
        ["数码配件", "无线耳机", "耳机 / 键盘 / 音箱"],
        ["日常随行", "书包", "通勤 / 文具 / 出行"],
        ["居家用品", "台灯", "照明 / 收纳 / 织物"],
      ].map(([c, n, desc]) => (
        <a key={c} href={categoryUrl(c)} className={tile}>
          <Art name={n} className="size-12 shrink-0" />
          <span className="min-w-0 text-sm font-medium">
            {c}
            <small className={cx(sub, "truncate")}>{desc}</small>
          </span>
        </a>
      ))}
      <a href="/orders" className={tile}>
        <span className="grid size-12 shrink-0 place-items-center rounded-md bg-canvas">
          <Icon name="orders" />
        </span>
        <span className="min-w-0 text-sm font-medium">
          我的订单
          <small className={sub}>查订单、申请售后</small>
        </span>
      </a>
      <button onClick={() => contact()} className={cx(tile, "max-lg:col-span-2")}>
        <span className="grid size-12 shrink-0 place-items-center rounded-md bg-agent-soft">
          <AgentMark />
        </span>
        <span className="min-w-0 text-sm font-medium">
          在线客服
          <small className={sub}>智能客服，随时可问</small>
        </span>
      </button>
    </nav>
  );
}

function AgentPromise({ contact }: { contact: Contact }) {
  const steps = [
    ["orders", "定位订单", "从你的账号里找到这件商品"],
    ["shield", "核验资格", "按商家政策核对期限与金额"],
    ["lock", "由你确认", "看过方案、点了批准才会提交"],
  ];
  return (
    <section className="grid grid-cols-1 items-center gap-6 rounded-xl border border-hairline-soft bg-surface p-6 md:grid-cols-[minmax(0,4fr)_minmax(0,7fr)] md:p-8">
      <div>
        <AgentMark className="size-9 [&_svg]:size-5" />
        <h2 className="mt-3 text-card md:text-headline">售后，直接说就行</h2>
        <p className="mt-1.5 text-sm text-ink-muted">
          用一句话描述问题，智能客服会查订单、核资格、拟好方案。没有你的批准，它不会动你的订单。
        </p>
        <Button variant="secondary" className="mt-4" onClick={() => contact()}>
          联系客服
        </Button>
      </div>
      <ol className="grid gap-3 sm:grid-cols-3">
        {steps.map(([icon, title, desc], i) => (
          <li key={title} className="rounded-lg bg-canvas p-4">
            <div className="flex items-center justify-between text-ink-muted">
              <Icon name={icon} />
              <span className="tabular text-xs">0{i + 1}</span>
            </div>
            <b className="mt-5 block text-sm font-semibold">{title}</b>
            <p className="mt-0.5 text-xs text-ink-muted">{desc}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function ProductCard({ p, contact }: { p: Product; contact: Contact }) {
  return (
    <article className="group relative flex flex-col overflow-hidden rounded-lg bg-surface transition-colors">
      <a href={"/products/" + p.id} aria-label={"查看" + p.name} className="flex-1">
        <div className="overflow-hidden">
          <Art
            name={p.name}
            className="rounded-none transition-transform duration-300 group-hover:scale-[1.03]"
          />
        </div>
        <div className="product-info p-3 md:p-4">
          <small className="block text-xs text-ink-muted">{p.category}</small>
          <h3 className="mt-0.5 truncate text-sm font-medium">{p.name}</h3>
          <strong className="tabular mt-1.5 block text-base font-semibold">
            {money(p.price_cents)}{" "}
            <small className="text-xs font-normal text-ink-muted">起</small>
          </strong>
        </div>
      </a>
      <button
        className="product-help absolute right-1.5 bottom-2 h-7 rounded-xs px-2 text-xs text-ink-muted transition-colors hover:bg-canvas hover:text-ink md:right-2.5 md:bottom-3"
        aria-label={"咨询" + p.name}
        onClick={() => contact({ name: p.name, productId: p.id })}
      >
        问客服
      </button>
    </article>
  );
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
  }>(
    "/browse?" +
      new URLSearchParams({
        keyword: search,
        category,
        sort,
        page: String(page),
      }),
  );
  const products = result?.items;
  const visible = products || [];
  const isHome = !initialParams.has("q") && location.pathname !== "/categories";
  const turn = (next: number) => {
    setPage(next);
    document.getElementById("collection")?.scrollIntoView();
  };
  return (
    <main className="store page-container space-y-8 pt-4 pb-24 md:space-y-10 md:pt-6 lg:pb-16">
      {isHome && <Hero />}
      <CategoryTiles contact={contact} />
      {isHome && <AgentPromise contact={contact} />}
      <section className="space-y-4">
        <div
          id="collection"
          className="collection-head flex scroll-mt-24 flex-col gap-3 md:flex-row md:items-end md:justify-between"
        >
          <div>
            <small className="text-sm font-medium text-ink-muted">
              {location.pathname === "/categories" ? "商品分类" : "为你推荐"}
            </small>
            <h2 className="mt-0.5 text-headline">
              {query ? "搜索结果" : category === "全部" ? "精选好物" : category}
            </h2>
          </div>
          <div className="browse-tools flex gap-2">
            <input
              className={cx(inputClass, "min-w-0 flex-1 md:w-56 md:flex-none")}
              type="search"
              aria-label="搜索商品"
              placeholder="在商品中搜索"
              value={query}
              onChange={(e) => Q(e.target.value)}
            />
            <select
              className={cx(selectClass, "w-36! shrink-0")}
              aria-label="排序"
              value={sort}
              onChange={(e) => {
                S(e.target.value);
                setPage(1);
              }}
            >
              <option value="featured">精选排序</option>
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
          <div className="product-grid grid grid-cols-2 gap-3 md:grid-cols-3 md:gap-4 lg:grid-cols-4 xl:grid-cols-5">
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
      {location.pathname === "/categories" && (
        <LinkButton variant="ghost" href="/">
          返回商城首页
        </LinkButton>
      )}
    </main>
  );
}
