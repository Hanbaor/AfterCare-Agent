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
  price_cents: number | null;
  variants?: { sku: string; price_cents: number | null; stock: number }[];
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
  const { data: products, error, retry } = useCatalog<Product[]>("");
  const [category, C] = useState(initialParams.get("category") || "全部"),
    [query, Q] = useState(initialParams.get("q") || ""),
    [sort, S] = useState("featured");
  const visible = (products || [])
    .filter(
      (p) =>
        (category === "全部" || p.category === category) &&
        p.name.includes(query.trim()),
    )
    .sort((a, b) =>
      sort === "featured"
        ? a.id - b.id
        : (sort === "low" ? 1 : -1) *
          ((a.price_cents ?? 0) - (b.price_cents ?? 0)),
    );
  return (
    <main className="store magazine">
      <div className="store-kicker">
        <span>拾物商店　/　SHIWU SUPPLY</span>
        <span>生活方式选物　·　VOL. 01</span>
      </div>
      {!initialParams.has("q") && !initialParams.has("category") && (
        <div className="campaign-grid">
          <section className="campaign">
            <div>
              <small>THE LISTENING EDIT　/　01</small>
              <h1>
                给日常，
                <br />
                一点好声音。
              </h1>
              <p>拾物音频选物 · 无线耳机</p>
              <a href="/products/83000">
                探索这件商品 <b>↗</b>
              </a>
            </div>
          </section>
          <a className="side-feature" href="/products/83003">
            <Art name="台灯" />
            <div>
              <small>HOME OBJECTS　/　02</small>
              <h2>一盏灯的角落</h2>
              <span>探索居家选物 ↗</span>
            </div>
          </a>
        </div>
      )}
      <div className="dept-strip">
        {[
          ["数码配件", "Digital", "无线耳机"],
          ["日常随行", "Everyday", "书包"],
          ["居家用品", "Living", "收纳盒"],
        ].map(([c, en, n]) => (
          <a
            href={"/?category=" + encodeURIComponent(c) + "#collection"}
            key={c}
          >
            <Art name={n} />
            <span>
              <small>{en.toUpperCase()}</small>
              <b>{c}</b>
            </span>
            <i>↗</i>
          </a>
        ))}
      </div>
      <div id="collection" className="collection-head">
        <div>
          <small>THE COLLECTION</small>
          <h2>
            {query ? "搜索结果" : category === "全部" ? "本期选物" : category}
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
            onChange={(e) => S(e.target.value)}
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
            <button key={c} aria-pressed={category === c} onClick={() => C(c)}>
              {c}
            </button>
          ))}
        </div>
        <small>{visible.length} 件商品</small>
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
                  <small>
                    {p.category}　/　NO.{" "}
                    {String(range.indexOf(p.name) + 1).padStart(2, "0")}
                  </small>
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
                咨询 ↗
              </button>
            </article>
          ))}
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
    onSelection(p ? { name: p.name, sku: v?.sku, productId: p.id } : undefined);
    return () => onSelection(undefined);
  }, [p, v, onSelection]);
  async function add(mode: "add" | "buy") {
    if (!me) {
      choose(mode);
      openLogin();
      return;
    }
    if (!v || !p) return;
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
      if (mode === "buy") location.assign("/bag");
      else N("已加入购物袋");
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
            className={"gallery-main" + (picture ? " editorial-image" : "")}
            role="img"
            aria-label={p.name + (picture ? "场景图" : "商品展示图")}
          >
            {!picture && <Art name={p.name} large />}
            <span>SHIWU　/　OBJECT {String(idx + 1).padStart(2, "0")}</span>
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
                aria-pressed={!!picture}
                className="editorial-image"
                aria-label="场景图"
                onClick={() => P(1)}
              />
            )}
          </div>
        </div>
        <div className="pdp-copy">
          <small className="eyebrow">SHIWU SELECT　/　{p.category}</small>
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
                onClick={() => {
                  S(i);
                  setQty(1);
                  N("");
                }}
              >
                {variant.sku}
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
            <button disabled={pending || !v?.stock} onClick={() => add("add")}>
              加入购物袋
            </button>
            <button disabled={pending || !v?.stock} onClick={() => add("buy")}>
              立即购买 →
            </button>
          </div>
          {notice && (
            <p className="bag-notice" role="status">
              {notice}　<a href="/bag">查看购物袋 →</a>
            </p>
          )}
          <div className="product-actions">
            <button
              onClick={() =>
                contact({ name: p.name, sku: v?.sku, productId: p.id })
              }
            >
              联系客服
            </button>
            <a href="/orders">已买过？查看我的订单 →</a>
          </div>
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

export function Orders({ api, contact }: { api: Api; contact: Contact }) {
  const [rows, rowsTo] = useState<Row[]>(),
    [expanded, X] = useState(""),
    [details, D] = useState<Record<string, Row>>({}),
    [query, Q] = useState(initialParams.get("number") || ""),
    [keyword, K] = useState(initialParams.get("number") || ""),
    [page, P] = useState(1),
    [retry, R] = useState(0),
    [error, E] = useState(""),
    [detailError, F] = useState("");
  useEffect(() => {
    let active = true;
    rowsTo(undefined);
    E("");
    X("");
    D({});
    api("tools/search_orders", { keyword, page })
      .then((rs) => {
        if (active) {
          rowsTo(rs);
          X(rs[0]?.order_ref ?? "");
        }
      })
      .catch((e) => {
        if (active) E(String(e.message));
      });
    return () => {
      active = false;
    };
  }, [keyword, page, retry]);
  useEffect(() => {
    let active = true;
    F("");
    if (expanded && !details[expanded])
      api("tools/get_order", { order_ref: expanded })
        .then((r) => {
          if (active) D((prev) => ({ ...prev, [expanded]: r }));
        })
        .catch((e) => {
          if (active) F(String(e.message));
        });
    return () => {
      active = false;
    };
  }, [expanded, details]);
  return (
    <main className="store order-list">
      <div className="collection-head">
        <div>
          <small>会员中心</small>
          <h1>我的订单</h1>
        </div>
        <a href="/returns">售后记录 →</a>
      </div>
      <form
        className="inline"
        onSubmit={(e) => {
          e.preventDefault();
          P(1);
          K(query.trim());
          R((n) => n + 1);
        }}
      >
        <input
          aria-label="查找订单"
          placeholder="输入商品名称或订单号"
          value={query}
          onChange={(e) => Q(e.target.value)}
        />
        <button>查询</button>
      </form>
      {error ? (
        <CatalogState error={error} retry={() => R((n) => n + 1)} />
      ) : !rows ? (
        <p role="status">正在查询本人订单…</p>
      ) : !rows.length ? (
        <div className="empty-bag">
          <h2>{keyword ? "没有匹配的订单" : "还没有订单"}</h2>
          <p>购买的商品会出现在这里，你可以从每件商品直接联系售后。</p>
          <a className="button" href="/">
            去逛商城
          </a>
        </div>
      ) : (
        rows.map((o) => {
          const detail = details[o.order_ref];
          return (
            <article className="purchase" key={o.order_ref}>
              <div className="purchase-top">
                <div>
                  <small>{String(o.create_time).slice(0, 10)}</small>
                  <b>订单 {o.order_sn}</b>
                </div>
                <span>
                  {o.order_sn.startsWith("SW") && o.status === "已发货"
                    ? "待自提"
                    : o.status}
                </span>
              </div>
              {expanded === o.order_ref &&
                (detail ? (
                  detail.items.map((l: Row) => (
                    <div className="purchase-line" key={l.order_item_ref}>
                      <Art name={l.title} />
                      <div>
                        <b>{l.title}</b>
                        <small>
                          规格 {l.sku} · 数量 {l.quantity}
                        </small>
                      </div>
                      <button
                        className="quiet"
                        onClick={() =>
                          contact({
                            name: l.title,
                            sku: l.sku,
                            order: o.order_sn,
                            item: l.order_item_ref,
                          })
                        }
                      >
                        问这件商品
                      </button>
                    </div>
                  ))
                ) : (
                  <p role="status">{detailError || "正在读取订单商品…"}</p>
                ))}
              <div className="purchase-bottom">
                {o.order_sn.startsWith("SW") && o.status === "已发货" && (
                  <button
                    onClick={async () => {
                      try {
                        await api("shopping/pickup/" + o.order_ref, {});
                        R((n) => n + 1);
                      } catch (e) {
                        E((e as Error).message);
                      }
                    }}
                  >
                    确认提货
                  </button>
                )}
                <button
                  className="plain"
                  aria-expanded={expanded === o.order_ref}
                  onClick={() => X(expanded === o.order_ref ? "" : o.order_ref)}
                >
                  {expanded === o.order_ref ? "收起商品" : "查看商品"}
                </button>
                <button
                  className="quiet"
                  onClick={() =>
                    contact({ name: "订单咨询", order: o.order_sn })
                  }
                >
                  联系订单客服
                </button>
              </div>
            </article>
          );
        })
      )}
      <div className="actions">
        {page > 1 && (
          <button className="quiet" onClick={() => P(page - 1)}>
            上一页
          </button>
        )}
        {rows?.length === 10 && (
          <button className="quiet" onClick={() => P(page + 1)}>
            下一页
          </button>
        )}
      </div>
    </main>
  );
}
