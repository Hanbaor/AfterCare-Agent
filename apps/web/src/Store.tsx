import { ShopIcon } from "./ShopNav";
import { useState, useEffect } from "react";
import { type Basket } from "./Bag";
import { Art, range, captions } from "./Art";
import {
  money,
  type Api,
  type Row,
  type Contact,
  type Enquiry,
  type Me,
} from "./retail-types";

type Product = {
  id: number;
  name: string;
  category: string;
  brand?: string;
  specifications?: { name: string; value: string }[];
  price_cents: number | null;
  variants?: {
    sku: string;
    label?: string;
    price_cents: number | null;
    stock: number;
  }[];
};
function useCatalog<T>(path: string) {
  const [data, setData] = useState<T>(),
    [error, setError] = useState(""),
    [n, retry] = useState(0);
  useEffect(() => {
    const abort = new AbortController();
    setError("");
    setData(undefined);
    fetch("/api/catalog" + path, { signal: abort.signal })
      .then(async (r) => {
        if (!r.ok) throw Error((await r.json()).detail);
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
function CatalogState({ error, retry }: { error: string; retry: () => void }) {
  return (
    <section role="status">
      {error ? (
        <>
          {error}{" "}
          <button className="quiet" onClick={retry}>
            重新加载
          </button>
        </>
      ) : (
        "正在读取商品…"
      )}
    </section>
  );
}
const filters = ["全部", "数码配件", "日常随行", "居家用品"];
const initialParams = new URLSearchParams(location.search);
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
  return (
    <main className="store magazine">
      <div className="shop-channel">
        <a href="/categories">全部商品分类</a>
        <a href="/">商城首页</a>
        {filters.slice(1).map((c) => (
          <a key={c} href={"/categories?category=" + encodeURIComponent(c)}>
            {c}
          </a>
        ))}
        <a href="/orders">我的订单</a>
      </div>
      {!initialParams.has("q") && location.pathname !== "/categories" && (
        <div className="market-hero">
          <aside className="category-menu">
            <h2>选购分类</h2>
            {filters.slice(1).map((c, i) => (
              <a key={c} href={"/categories?category=" + encodeURIComponent(c)}>
                <ShopIcon name={["category", "cart", "home"][i]} />
                <span>
                  {c}
                  <small>
                    {
                      [
                        "耳机 / 键盘 / 音箱",
                        "通勤 / 文具 / 出行",
                        "照明 / 收纳 / 织物",
                      ][i]
                    }
                  </small>
                </span>
                <b>›</b>
              </a>
            ))}
          </aside>
          <a href="/products/83000" className="market-banner">
            <div>
              <small>拾物数码 · 音频系列</small>
              <h1>无线耳机</h1>
              <p>选好规格，轻松下单</p>
              <span className="banner-buy">去选购　›</span>
            </div>
          </a>
          <aside className="shop-services">
            <ShopIcon name="user" />
            <b>欢迎来到拾物商城</b>
            <a href="/account" className="button">
              进入我的商城
            </a>
            <div>
              <a href="/orders">
                <ShopIcon name="orders" />
                查订单
              </a>
              <a href="/returns">
                <ShopIcon name="return" />
                查售后
              </a>
            </div>
          </aside>
        </div>
      )}
      <nav className="category-shortcuts" aria-label="快捷分类">
        {[
          ["数码配件", "无线耳机"],
          ["日常随行", "书包"],
          ["居家用品", "台灯"],
        ].map(([c, n]) => (
          <a key={c} href={"/categories?category=" + encodeURIComponent(c)}>
            <Art name={n} />
            <span>{c}</span>
          </a>
        ))}
        <a href="/orders">
          <ShopIcon name="orders" />
          <span>我的订单</span>
        </a>
        <button onClick={() => contact()}>
          <ShopIcon name="help" />
          <span>在线客服</span>
        </button>
      </nav>
      <div id="collection" className="collection-head">
        <div>
          <small>
            {location.pathname === "/categories" ? "商品分类" : "为你推荐"}
          </small>
          <h2>
            {query ? "搜索结果" : category === "全部" ? "精选好物" : category}
          </h2>
        </div>
        <div className="browse-tools">
          <input
            type="search"
            aria-label="搜索商品"
            placeholder="在商品中搜索"
            value={query}
            onChange={(e) => Q(e.target.value)}
          />
          <select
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
      <div className="catalog-bar">
        <div className="category-bar">
          {filters.map((c) => (
            <button
              key={c}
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
        <small>
          {result ? result.total.toLocaleString() + " 件商品" : "正在查询…"}
        </small>
      </div>
      {!products ? (
        <CatalogState error={error} retry={retry} />
      ) : !visible.length ? (
        <div className="empty-bag">
          <h2>没有找到匹配的商品</h2>
          <button
            onClick={() => {
              C("全部");
              Q("");
            }}
          >
            查看全部商品
          </button>
        </div>
      ) : (
        <div className="product-grid">
          {visible.map((p) => (
            <article key={p.id}>
              <a href={"/products/" + p.id} aria-label={"查看" + p.name}>
                <Art name={p.name} />
                <div className="product-info">
                  <small>{p.category}</small>
                  <h3>{p.name}</h3>
                  <strong>
                    {money(p.price_cents)} <small>起</small>
                  </strong>
                </div>
              </a>
              <button
                className="product-help"
                aria-label={"咨询" + p.name}
                onClick={() => contact({ name: p.name, productId: p.id })}
              >
                问客服
              </button>
            </article>
          ))}
        </div>
      )}
      {result && result.total > 24 && (
        <div className="pagination">
          <button
            disabled={page === 1}
            onClick={() => {
              setPage(page - 1);
              document.getElementById("collection")?.scrollIntoView();
            }}
          >
            上一页
          </button>
          <span>
            {page} / {Math.ceil(result.total / 24)} 页 · 共{" "}
            {result.total.toLocaleString()} 件
          </span>
          <button
            disabled={page * 24 >= result.total}
            onClick={() => {
              setPage(page + 1);
              document.getElementById("collection")?.scrollIntoView();
            }}
          >
            下一页
          </button>
        </div>
      )}
    </main>
  );
}
export function ProductPage({
  id,
  contact,
  onSelection,
  api,
  me,
  openLogin,
  loginOpen,
}: {
  id: string;
  contact: Contact;
  onSelection: (value?: Enquiry) => void;
  api: Api;
  me: Me | null;
  openLogin: () => void;
  loginOpen: boolean;
}) {
  const { data: p, error, retry } = useCatalog<Product>("/" + id);
  const [selected, S] = useState(0),
    [qty, setQty] = useState(1),
    [notice, N] = useState(""),
    [pending, B] = useState(false),
    [picture, P] = useState(0),
    [choice, choose] = useState<"" | "add" | "buy">("");
  const v = p?.variants?.[selected];
  useEffect(() => {
    onSelection(
      p
        ? { name: p.name, sku: v?.sku, variantLabel: v?.label, productId: p.id }
        : undefined,
    );
    return () => onSelection(undefined);
  }, [p, v, onSelection]);
  async function add(mode: "add" | "buy") {
    if (!me) {
      choose(mode);
      openLogin();
      return;
    }
    if (!v || !p) return;
    if (mode === "buy") {
      location.assign(
        "/checkout?" +
          new URLSearchParams({ sku: v.sku, quantity: String(qty) }),
      );
      return;
    }
    B(true);
    N("");
    try {
      const bag: Basket = await api("shopping/cart");
      const prior = bag.lines.find((x) => x.sku === v.sku)?.quantity || 0;
      await api("shopping/cart", {
        sku: v.sku,
        previous: prior,
        quantity: prior + qty,
      });
      window.dispatchEvent(new Event("bag-change"));
      N("已加入购物车");
    } catch (e) {
      N((e as Error).message);
    } finally {
      B(false);
    }
  }
  useEffect(() => {
    if (!me && !loginOpen) choose("");
  }, [loginOpen, me]);
  useEffect(() => {
    if (me && choice) {
      const m = choice;
      choose("");
      void add(m);
    }
  }, [me, choice]);
  if (!p)
    return (
      <main>
        <CatalogState error={error} retry={retry} />
        <a href="/">返回商城</a>
      </main>
    );
  const idx = range.indexOf(p.name);
  return (
    <main className="store pdp">
      <div className="bread">
        <a href="/">商城首页</a>　/　
        <a href={"/?category=" + encodeURIComponent(p.category)}>
          {p.category}
        </a>
        　/　{p.name}
      </div>
      <section className="product-detail">
        <div className="gallery">
          <div
            key={picture}
            className={
              "gallery-main" +
              (picture === 1
                ? " editorial-image"
                : picture === 2
                  ? " material-image"
                  : "")
            }
            role="img"
            aria-label={
              p.name +
              (picture === 2 ? "材质近景" : picture ? "场景图" : "商品展示图")
            }
          >
            {!picture && <Art name={p.name} large />}
            <span>
              {picture + 1} / {idx === 0 ? 3 : 1}
            </span>
          </div>
          <div className="thumbs">
            <button
              aria-pressed={!picture}
              onClick={() => P(0)}
              aria-label="商品主图"
            >
              <Art name={p.name} />
            </button>
            {!idx && (
              <button
                aria-pressed={picture === 1}
                className="editorial-image"
                aria-label="场景图"
                onClick={() => P(1)}
              />
            )}
            {!idx && (
              <button
                aria-pressed={picture === 2}
                className="material-image"
                aria-label="材质近景"
                onClick={() => P(2)}
              />
            )}
            <small>
              {picture === 2
                ? "材质近景"
                : picture === 1
                  ? "场景图"
                  : "系列示意图，具体以所选规格为准"}
            </small>
          </div>
        </div>
        <div className="pdp-copy">
          <small className="eyebrow">拾物自营 · {p.category}</small>
          <h1>{p.name}</h1>
          <p className="pdp-caption">{captions[idx] || p.category}</p>
          <h2>{money(v?.price_cents ?? p.price_cents)}</h2>
          <hr />
          <label>选择规格</label>
          <div className="category-bar">
            {p.variants?.map((variant, i) => (
              <button
                aria-pressed={selected === i}
                key={variant.sku}
                aria-label={variant.label || variant.sku}
                onClick={() => {
                  S(i);
                  setQty(1);
                  N("");
                }}
              >
                {variant.label || variant.sku}
              </button>
            ))}
          </div>
          <label>数量</label>
          <div className="amount-row">
            <div className="qty">
              <button
                aria-label="减少数量"
                disabled={qty <= 1}
                onClick={() => setQty(qty - 1)}
              >
                −
              </button>
              <b>{qty}</b>
              <button
                aria-label="增加数量"
                disabled={qty >= Math.min(v?.stock || 0, 99)}
                onClick={() => setQty(qty + 1)}
              >
                ＋
              </button>
            </div>
            <small>当前规格库存 {v?.stock ?? 0} 件</small>
          </div>
          <div className="purchase-cta">
            <a className="mobile-action-link" href="/bag">
              <ShopIcon name="cart" />
              购物车
            </a>
            <button
              className="mobile-action-link"
              onClick={() =>
                contact({
                  name: p.name,
                  sku: v?.sku,
                  variantLabel: v?.label,
                  productId: p.id,
                })
              }
            >
              <ShopIcon name="help" />
              客服
            </button>
            <button disabled={pending || !v?.stock} onClick={() => add("add")}>
              加入购物车
            </button>
            <button disabled={pending || !v?.stock} onClick={() => add("buy")}>
              立即购买 →
            </button>
          </div>
          {notice && (
            <p className="bag-notice" role="status">
              {notice}　<a href="/bag">查看购物车 →</a>
            </p>
          )}
          <div className="product-actions">
            <button
              onClick={() =>
                contact({
                  name: p.name,
                  sku: v?.sku,
                  variantLabel: v?.label,
                  productId: p.id,
                })
              }
            >
              联系客服
            </button>
            <a href="/orders">已买过？查看我的订单 →</a>
          </div>
          <details className="shop-info product-specifications" open>
            <summary>商品信息</summary>
            <dl>
              {p.brand && (
                <>
                  <dt>品牌</dt>
                  <dd>{p.brand}</dd>
                </>
              )}
              <dt>类别</dt>
              <dd>{p.category}</dd>
              <dt>规格</dt>
              <dd>{p.variants?.map((v) => v.label || v.sku).join(" / ")}</dd>
              {(p.specifications || []).map((spec) => (
                <div key={spec.name}>
                  <dt>{spec.name}</dt>
                  <dd>{spec.value}</dd>
                </div>
              ))}
            </dl>
          </details>
          <details className="shop-info" open>
            <summary>交付方式</summary>
            <p>
              本机体验店支持模拟下单、到店自提。订单信息保存在你的会员账号下。
            </p>
          </details>
          <details className="shop-info">
            <summary>退货与售后</summary>
            <p>
              从已购商品联系拾物客服，可以核对退货期限、整项数量和参考金额。
            </p>
          </details>
        </div>
      </section>
      <div className="collection-head">
        <div>
          <small>MORE OBJECTS</small>
          <h2>也可以看看</h2>
        </div>
        <a href="/#collection">全部商品 →</a>
      </div>
      <div className="dept-strip">
        {[1, 2, 3].map((n) => {
          const i = (Math.max(0, idx) + n) % range.length;
          return (
            <a key={i} href={"/products/" + (83000 + i)}>
              <Art name={range[i]} />
              <span>{range[i]}</span>
              <i>↗</i>
            </a>
          );
        })}
      </div>
    </main>
  );
}

export function Orders({
  api,
  contact,
  shop,
}: {
  api: Api;
  contact: Contact;
  shop: string;
}) {
  const [orders, setOrders] = useState<Row[]>(),
    [total, setTotal] = useState(0),
    [page, setPage] = useState(1);
  const [query, setQuery] = useState(initialParams.get("number") || ""),
    [keyword, setKeyword] = useState(query);
  const [status, setStatus] = useState(
    ["pickup", "completed"].includes(initialParams.get("status") || "")
      ? initialParams.get("status")!
      : "all",
  );
  const [error, setError] = useState(""),
    [revision, refresh] = useState(0),
    [working, setWorking] = useState("");
  useEffect(() => {
    let active = true;
    setError("");
    setOrders(undefined);
    async function read() {
      try {
        if (shop === "mall") {
          const result = await api(
            "shopping/orders?" +
              new URLSearchParams({
                keyword,
                page: String(page),
                state: status,
              }),
          );
          if (active) {
            setOrders(result.items);
            setTotal(result.total);
          }
        } else {
          const rows = await api("tools/search_orders", { keyword, page });
          const details = await Promise.all(
            rows.map((o: Row) =>
              api("tools/get_order", { order_ref: o.order_ref }),
            ),
          );
          if (active) {
            setOrders(details);
            setTotal(
              rows.length === 10
                ? page * 10 + 1
                : (page - 1) * 10 + rows.length,
            );
          }
        }
      } catch (e) {
        if (active) setError((e as Error).message);
      }
    }
    void read();
    return () => {
      active = false;
    };
  }, [keyword, page, status, revision, shop]);
  return (
    <main className="store order-list">
      <div className="collection-head">
        <h1>我的订单</h1>
        <a href="/returns">退货 / 售后 ›</a>
      </div>
      {shop === "mall" && (
        <nav className="order-tabs" aria-label="订单状态">
          {[
            ["all", "全部订单"],
            ["pickup", "待自提"],
            ["completed", "已完成"],
          ].map(([value, label]) => (
            <button
              key={value}
              aria-pressed={status === value}
              onClick={() => {
                setStatus(value);
                setPage(1);
              }}
            >
              {label}
            </button>
          ))}
        </nav>
      )}
      <form
        className="order-search"
        onSubmit={(e) => {
          e.preventDefault();
          setPage(1);
          setKeyword(query.trim());
          refresh((n) => n + 1);
        }}
      >
        <input
          aria-label="查找订单"
          maxLength={80}
          placeholder="商品名称 / 订单号"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button>查询</button>
      </form>
      {error ? (
        <CatalogState error={error} retry={() => refresh((n) => n + 1)} />
      ) : !orders ? (
        <p role="status">正在查询本人订单…</p>
      ) : !orders.length ? (
        <div className="empty-bag">
          <h2>这里还没有订单</h2>
          <a className="button" href="/">
            去逛商城
          </a>
        </div>
      ) : (
        orders.map((o) => (
          <article className="purchase" key={o.order_ref}>
            <div className="purchase-top">
              <div>
                <small>
                  {o.create_time
                    ? new Date(o.create_time).toLocaleDateString("zh-CN")
                    : "时间待核实"}
                </small>
                <b title={o.order_sn}>订单 {o.order_sn}</b>
              </div>
              <span>{o.status}</span>
            </div>
            {(o.items || []).map((line: Row) => (
              <div className="purchase-line" key={line.order_item_ref}>
                <Art name={line.title} />
                <div className="purchase-description">
                  <b>{line.title}</b>
                  <small>规格 {line.variant_label || line.sku}</small>
                  <span>数量 {line.quantity}</span>
                </div>
                <div className="purchase-line-end">
                  {typeof line.amount_cents === "number" && (
                    <b>{money(line.amount_cents)}</b>
                  )}
                  <a
                    className="care-outline"
                    href={
                      "/returns?apply=" +
                      encodeURIComponent(line.order_item_ref)
                    }
                  >
                    申请售后
                  </a>
                  <button
                    className="quiet"
                    onClick={() =>
                      contact({
                        name: line.title,
                        sku: line.sku,
                        variantLabel: line.variant_label,
                        order: o.order_sn,
                        item: line.order_item_ref,
                      })
                    }
                  >
                    问这件商品
                  </button>
                </div>
              </div>
            ))}
            <div className="purchase-total">
              共{" "}
              {(o.items || []).reduce(
                (n: number, line: Row) => n + line.quantity,
                0,
              )}{" "}
              件商品{" "}
              {typeof o.amount_cents === "number" && (
                <>
                  　合计 <strong>{money(o.amount_cents)}</strong>
                </>
              )}
            </div>
            <div className="purchase-bottom">
              <button
                className="quiet"
                onClick={() => contact({ name: "订单咨询", order: o.order_sn })}
              >
                联系订单客服
              </button>
              {o.order_sn.startsWith("SW") && o.status === "待自提" && (
                <button
                  disabled={!!working}
                  onClick={async () => {
                    setWorking(o.order_ref);
                    try {
                      await api("shopping/pickup/" + o.order_ref, {});
                      refresh((n) => n + 1);
                    } catch (e) {
                      setError((e as Error).message);
                    } finally {
                      setWorking("");
                    }
                  }}
                >
                  {working === o.order_ref ? "正在确认…" : "确认提货"}
                </button>
              )}
            </div>
          </article>
        ))
      )}
      <div className="pagination">
        <button disabled={page === 1} onClick={() => setPage(page - 1)}>
          上一页
        </button>
        <span>
          第 {page} 页 · 共 {total} 笔
        </span>
        <button disabled={page * 10 >= total} onClick={() => setPage(page + 1)}>
          下一页
        </button>
      </div>
    </main>
  );
}
