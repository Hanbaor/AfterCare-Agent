import { useEffect, useState } from "react";
import { Art } from "./Art";
import { money, type Api } from "./retail-types";
export type Line = {
  product_id: number;
  name: string;
  sku: string;
  quantity: number;
  price_cents: number;
  stock: number;
};
export type Basket = { lines: Line[]; total_cents: number; version: string };
export function Bag({ api, owner }: { api: Api; owner: string }) {
  const [bag, set] = useState<Basket>(),
    [busy, lock] = useState(false),
    [error, fail] = useState(""),
    [review, reviewing] = useState(false),
    [refresh, reload] = useState(0);
  const slot = "pickup-checkout:" + owner;
  type Intent = { operation: string; version: string };
  const [pending, remember] = useState<Intent | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(slot) || "null");
    } catch {
      return null;
    }
  });
  useEffect(() => {
    let active = true;
    api("shopping/cart")
      .then((v) => {
        if (active) set(v);
      })
      .catch((e) => {
        if (active) fail(e.message);
      });
    return () => {
      active = false;
    };
  }, [refresh]);
  async function change(line: Line, quantity: number) {
    lock(true);
    fail("");
    try {
      set(
        await api("shopping/cart", {
          sku: line.sku,
          quantity,
          previous: line.quantity,
        }),
      );
      window.dispatchEvent(new Event("bag-change"));
      reviewing(false);
    } catch (e) {
      fail((e as Error).message);
      reload((n) => n + 1);
    } finally {
      lock(false);
    }
  }
  async function submit() {
    if (!bag || busy) return;
    lock(true);
    fail("");
    const request = pending || {
      operation: crypto.randomUUID(),
      version: bag.version,
    };
    remember(request);
    sessionStorage.setItem(slot, JSON.stringify(request));
    try {
      const receipt = await api("shopping/checkout", request);
      sessionStorage.removeItem(slot);
      location.assign("/orders?number=" + encodeURIComponent(receipt.order_sn));
    } catch (e) {
      fail((e as Error).message);
      if ((e as Error & { status?: number }).status === 409) {
        remember(null);
        sessionStorage.removeItem(slot);
        reviewing(false);
        reload((n) => n + 1);
      }
    } finally {
      lock(false);
    }
  }
  const count = bag?.lines.reduce((n, l) => n + l.quantity, 0) || 0;
  return (
    <main className="retail-page">
      <div className="eyebrow">拾物商城 / 购物车</div>
      <h1>{review ? "核对订单" : "我的购物车"}</h1>
      <div className="bag-columns">
        <div>
          {error && (
            <p role="alert">
              {error}{" "}
              <button className="plain" onClick={() => reload((n) => n + 1)}>
                重新读取
              </button>
            </p>
          )}
          {!bag && !error && <p>正在打开购物车…</p>}
          {bag && !count && (
            <div className="empty-bag">
              <span>◌</span>
              <h2>购物车还是空的</h2>
              <a className="button" href="/">
                去逛逛商品
              </a>
            </div>
          )}
          {bag?.lines.map((l) => (
            <article className="bag-line" key={l.sku}>
              <a href={"/products/" + l.product_id}>
                <Art name={l.name} />
              </a>
              <div>
                <small>{l.sku}</small>
                <h3>{l.name}</h3>
                <p>{money(l.price_cents)} / 件</p>
                {l.stock < l.quantity && (
                  <small role="status">
                    还可购买 {l.stock} 件，请调整数量后再结算。
                  </small>
                )}
                {!review && !pending && (
                  <div className="qty">
                    <button
                      disabled={busy || l.quantity <= 1}
                      aria-label={"减少" + l.name}
                      onClick={() => change(l, l.quantity - 1)}
                    >
                      −
                    </button>
                    <b>{l.quantity}</b>
                    <button
                      disabled={busy || l.quantity >= Math.min(99, l.stock)}
                      aria-label={"增加" + l.name}
                      onClick={() => change(l, l.quantity + 1)}
                    >
                      ＋
                    </button>
                  </div>
                )}
                {review && <small>数量 {l.quantity}</small>}
              </div>
              <div className="bag-end">
                <strong>{money(l.quantity * l.price_cents)}</strong>
                {!review && !pending && (
                  <button
                    className="plain"
                    disabled={busy}
                    onClick={() => change(l, 0)}
                  >
                    移除
                  </button>
                )}
              </div>
            </article>
          ))}
        </div>
        <aside className="bag-summary">
          <small>结算信息</small>
          <h2>订单明细</h2>
          <div>
            <span>商品数量</span>
            <b>{count} 件</b>
          </div>
          <div>
            <span>配送方式</span>
            <b>到店自提</b>
          </div>
          <div>
            <span>运费</span>
            <b>¥0.00</b>
          </div>
          <div className="bag-total">
            <span>合计</span>
            <b>{bag ? money(bag.total_cents) : "—"}</b>
          </div>
          <p>
            本机体验店采用模拟结算。提交后可在订单中确认提货，再咨询已购商品。
          </p>
          {review || pending ? (
            <>
              <button disabled={busy || !bag} onClick={submit}>
                {busy
                  ? "正在核对…"
                  : pending
                    ? "核对上次提交结果"
                    : "确认模拟下单"}
              </button>
              {!pending && (
                <button className="plain" onClick={() => reviewing(false)}>
                  返回购物车
                </button>
              )}
            </>
          ) : (
            <button
              disabled={
                !count || busy || bag?.lines.some((l) => l.quantity > l.stock)
              }
              onClick={() => reviewing(true)}
            >
              去结算 →
            </button>
          )}
        </aside>
      </div>
    </main>
  );
}
