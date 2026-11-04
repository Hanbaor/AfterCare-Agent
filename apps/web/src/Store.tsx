import { useState, useEffect } from "react";
import { Art } from "./Art";
import {
  money,
  type Api,
  type Row,
  type Contact,
  type Enquiry,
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
export function Store({ contact }: { contact: Contact }) {
  const { data: products, error, retry } = useCatalog<Product[]>("");
  const [category, setCategory] = useState("全部"),
    [query, Q] = useState("");
  const featured = products?.[0],
    visible = products?.filter(
      (p) =>
        (category === "全部" || p.category === category) &&
        p.name.includes(query.trim()),
    );
  return (
    <main className="store">
      <section className="shop-hero">
        <div>
          <small>拾物精选 · 生活好物</small>
          <h1>
            日常所需，
            <br />
            慢慢挑。
          </h1>
          <p>数码、随行与居家用品</p>
          <a href="#collection" className="button">
            逛逛全部商品 ↓
          </a>
        </div>
        {featured && (
          <a className="feature-product" href={"/products/" + featured.id}>
            <Art name={featured.name} large />
            <span>{featured.name}　↗</span>
          </a>
        )}
      </section>
      <div id="collection" className="collection-head">
        <div>
          <small>商品目录</small>
          <h2>全部好物</h2>
        </div>
        <input
          type="search"
          aria-label="搜索商品"
          placeholder="搜索商品名称"
          value={query}
          onChange={(e) => Q(e.target.value)}
        />
      </div>
      {products && (
        <div className="category-bar" aria-label="商品分类">
          {["全部", ...new Set(products.map((p) => p.category))].map((c) => (
            <button
              key={c}
              aria-pressed={c === category}
              onClick={() => setCategory(c)}
            >
              {c}
            </button>
          ))}
        </div>
      )}
      {!products ? (
        <CatalogState error={error} retry={retry} />
      ) : !visible?.length ? (
        <p>
          没有找到商品。
          <button
            className="quiet"
            onClick={() => {
              Q("");
              setCategory("全部");
            }}
          >
            查看全部
          </button>
        </p>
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
                onClick={() => contact({ name: p.name })}
              >
                咨询商品 ↗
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
}: {
  id: string;
  contact: Contact;
  onSelection: (value?: Enquiry) => void;
}) {
  const { data: p, error, retry } = useCatalog<Product>("/" + id);
  const [selected, S] = useState(0);
  const v = p?.variants?.[selected];
  useEffect(() => {
    onSelection(p ? { name: p.name, sku: v?.sku } : undefined);
    return () => onSelection(undefined);
  }, [p, v, onSelection]);
  if (!p)
    return (
      <main>
        <CatalogState error={error} retry={retry} />
        <a href="/">返回商城</a>
      </main>
    );
  return (
    <main className="store">
      <a href="/">商城首页</a>
      <span>
        {" "}
        ／ {p.category} ／ {p.name}
      </span>
      <section className="product-detail">
        <Art name={p.name} large />
        <div>
          <small>{p.category}</small>
          <h1>{p.name}</h1>
          <h2>{money(v?.price_cents ?? p.price_cents)}</h2>
          <p>商品规格</p>
          <div className="category-bar">
            {p.variants?.map((v, i) => (
              <button
                key={v.sku}
                aria-pressed={i === selected}
                onClick={() => S(i)}
              >
                {v.sku}
              </button>
            ))}
          </div>
          {v && <small>当前规格库存 {v.stock} 件</small>}
          <div className="product-actions">
            <button onClick={() => contact({ name: p.name, sku: v?.sku })}>
              联系客服
            </button>
            <a href="/orders">查看我的订单 →</a>
          </div>
          <p className="muted">
            已经购买？从订单联系时，会自动带上购买的商品和规格。
          </p>
        </div>
      </section>
    </main>
  );
}
export function Orders({ api, contact }: { api: Api; contact: Contact }) {
  const [rows, rowsTo] = useState<Row[]>(),
    [expanded, X] = useState(""),
    [details, D] = useState<Record<string, Row>>({}),
    [query, Q] = useState(""),
    [keyword, K] = useState(""),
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
        <p>没有匹配的订单。</p>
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
                <span>{o.status}</span>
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
