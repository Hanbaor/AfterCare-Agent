import { useEffect, useRef, useState } from "react";
import { Art } from "./Art";
import { money, type Api } from "./retail-types";
export type Line = {
  product_id: number;
  name: string;
  sku: string;
  variant_label?: string;
  quantity: number;
  price_cents: number;
  stock: number;
  attributes?: string | null;
};
export type Basket = { lines: Line[]; total_cents: number; version: string };
type Intent = {
  operation: string;
  version: string;
  kind?: "cart" | "buy";
  skus?: string[];
  sku?: string;
  quantity?: number;
  lines?: Line[];
};
export function Bag({ api, owner }: { api: Api; owner: string }) {
  const params = new URLSearchParams(location.search),
    direct = location.pathname === "/checkout",
    sku = params.get("sku") || "",
    directQuantity = Number(params.get("quantity") || "1");
  const [bag, setBag] = useState<Basket>(),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [review, setReview] = useState(direct),
    [revision, refresh] = useState(0),
    [selected, setSelected] = useState<string[]>([]);
  const initialized = useRef(false),
    slot = "pickup-checkout:" + owner;
  const [pending, setPending] = useState<Intent | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(slot) || "null");
    } catch {
      return null;
    }
  });
  const selectedLines =
    pending?.lines ||
    (bag?.lines || []).filter((l) => direct || selected.includes(l.sku));
  const count = selectedLines.reduce((n, l) => n + l.quantity, 0),
    total = selectedLines.reduce((n, l) => n + l.quantity * l.price_cents, 0);
  const visible = review || pending ? selectedLines : bag?.lines || [];
  useEffect(() => {
    let active = true;
    setError("");
    if (
      direct &&
      (!/^[A-Za-z0-9-]{1,64}$/.test(sku) ||
        !Number.isInteger(directQuantity) ||
        directQuantity < 1 ||
        directQuantity > 99)
    ) {
      setError("购买信息不完整，请回到商品页重新选择。");
      return;
    }
    api(
      direct
        ? "shopping/preview?" +
            new URLSearchParams({ sku, quantity: String(directQuantity) })
        : "shopping/cart",
    )
      .then((v: Basket) => {
        if (!active) return;
        setBag(v);
        if (!initialized.current) {
          const requested = params.get("select");
          setSelected(
            v.lines
              .filter(
                (l) =>
                  (!requested || l.sku === requested) && l.stock >= l.quantity,
              )
              .map((l) => l.sku),
          );
          initialized.current = true;
        } else
          setSelected((prev) =>
            prev.filter((code) => v.lines.some((l) => l.sku === code)),
          );
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [revision, direct, sku, directQuantity]);
  function finish(receipt: { order_sn: string }) {
    sessionStorage.removeItem(slot);
    location.assign("/orders?number=" + encodeURIComponent(receipt.order_sn));
  }
  async function readOperation(intent: Intent) {
    const receipt = await api("shopping/operations/" + intent.operation);
    finish(receipt);
  }
  useEffect(() => {
    if (pending) void readOperation(pending).catch(() => {});
  }, []);
  async function change(line: Line, quantity: number) {
    if (pending || busy) return;
    setBusy(true);
    setError("");
    try {
      setBag(
        await api("shopping/cart", {
          sku: line.sku,
          previous: line.quantity,
          quantity,
        }),
      );
      setReview(false);
      window.dispatchEvent(new Event("bag-change"));
      if (!quantity) setSelected((v) => v.filter((k) => k !== line.sku));
    } catch (e) {
      setError((e as Error).message);
      refresh((v) => v + 1);
    } finally {
      setBusy(false);
    }
  }
  async function submit() {
    if (busy || (!bag && !pending) || (!count && !pending)) return;
    setBusy(true);
    setError("");
    const hadPending = !!pending;
    const request: Intent = pending || {
      operation: crypto.randomUUID(),
      version: bag!.version,
      kind: direct ? "buy" : "cart",
      ...(direct
        ? { sku, quantity: directQuantity }
        : { skus: selectedLines.map((l) => l.sku).sort() }),
      lines: selectedLines,
    };
    setPending(request);
    sessionStorage.setItem(slot, JSON.stringify(request));
    const kind = request.kind || "cart";
    try {
      const body =
        kind === "buy"
          ? {
              operation: request.operation,
              version: request.version,
              sku: request.sku,
              quantity: request.quantity,
            }
          : {
              operation: request.operation,
              version: request.version,
              ...(request.skus ? { skus: request.skus } : {}),
            };
      finish(
        await api(
          "shopping/" + (kind === "buy" ? "buy-now" : "checkout"),
          body,
        ),
      );
    } catch (e) {
      try {
        await readOperation(request);
      } catch {
        setError((e as Error).message + " 请先核对原操作结果，避免重复下单。");
        if (!hadPending && (e as Error & { status?: number }).status === 409) {
          setPending(null);
          sessionStorage.removeItem(slot);
          setReview(direct);
          refresh((v) => v + 1);
          setError("商品信息或库存已变化，请核对刷新后的内容再提交。");
        }
      }
    } finally {
      setBusy(false);
    }
  }
  const all = (bag?.lines || []).filter((l) => l.stock >= l.quantity);
  return (
    <main
      className={"retail-page basket-page " + (direct ? "checkout-page" : "")}
    >
      <div className="basket-breadcrumb">
        <a href="/">商城首页</a>
        <span>›</span>
        {review ? "核对订单" : "购物车"}
      </div>
      <div className="basket-heading">
        <h1>{review || pending ? "核对订单" : "我的购物车"}</h1>
        <span>
          1 选择商品 <i>—</i> 2 核对订单 <i>—</i> 3 查看订单
        </span>
      </div>
      {pending && (
        <p className="basket-pending" role="status">
          上次下单结果尚待核对，请先恢复原操作，再开始新的结算。
        </p>
      )}
      <div className="bag-columns">
        <div>
          {error && (
            <p className="care-error" role="alert">
              {error}
              <button className="quiet" onClick={() => refresh((v) => v + 1)}>
                刷新信息
              </button>
            </p>
          )}
          {!bag && !error && !pending && (
            <p role="status">正在核对商品与价格…</p>
          )}
          {!review && !pending && bag && bag.lines.length > 0 && (
            <div className="basket-select-all">
              <label>
                <input
                  type="checkbox"
                  aria-label="全选商品"
                  disabled={busy}
                  checked={
                    all.length > 0 && all.every((l) => selected.includes(l.sku))
                  }
                  onChange={(e) =>
                    setSelected(e.target.checked ? all.map((l) => l.sku) : [])
                  }
                />
                全选
              </label>
              <b>拾物自营</b>
              <span>已选 {selected.length} 项商品</span>
            </div>
          )}
          {bag && !bag.lines.length && !pending && (
            <div className="empty-bag">
              <h2>购物车还是空的</h2>
              <p>挑几件喜欢的好物，放进购物车吧。</p>
              <a className="care-primary" href="/">
                去逛逛商品
              </a>
            </div>
          )}
          {visible.map((l) => (
            <article
              className={
                "bag-line " + (!review && !pending ? "selectable" : "")
              }
              key={l.sku}
            >
              {!review && !pending && (
                <label className="basket-checkbox">
                  <input
                    type="checkbox"
                    aria-label={
                      "选择" + l.name + " " + (l.variant_label || l.sku)
                    }
                    checked={selected.includes(l.sku)}
                    disabled={busy || l.stock < l.quantity}
                    onChange={(e) =>
                      setSelected((v) =>
                        e.target.checked
                          ? [...v, l.sku]
                          : v.filter((k) => k !== l.sku),
                      )
                    }
                  />
                </label>
              )}
              <a href={"/products/" + l.product_id}>
                <Art name={l.name} />
              </a>
              <div className="basket-description">
                <h3>
                  <a href={"/products/" + l.product_id}>{l.name}</a>
                </h3>
                <small>{l.variant_label || l.sku}</small>
                <p>{money(l.price_cents)} / 件</p>
                {l.stock < l.quantity && !pending && (
                  <small className="basket-stock-warning">
                    库存不足，还可购买 {l.stock} 件
                  </small>
                )}
                {!review && !pending ? (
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
                ) : (
                  <small>数量 {l.quantity}</small>
                )}
              </div>
              <div className="bag-end">
                <strong>{money(l.price_cents * l.quantity)}</strong>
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
          {review && (
            <section className="checkout-delivery">
              <h2>交付方式</h2>
              <div>
                <b>到店自提</b>
                <span>免运费</span>
              </div>
              <p>
                本机体验店使用模拟结算，不会产生实际扣款。下单后在订单页确认提货，售后按订单中的商品和数量办理。
              </p>
            </section>
          )}
        </div>
        <aside className="bag-summary">
          <small>{review ? "结算信息" : "已选商品"}</small>
          <h2>订单明细</h2>
          <div>
            <span>商品数量</span>
            <b>{count} 件</b>
          </div>
          <div>
            <span>交付方式</span>
            <b>到店自提</b>
          </div>
          <div>
            <span>运费</span>
            <b>¥0.00</b>
          </div>
          <div className="bag-total">
            <span>合计</span>
            <b>{bag || pending ? money(total) : "—"}</b>
          </div>
          <p>
            {direct
              ? "本次仅购买当前选定的商品，不会改动购物车。"
              : "仅结算勾选的商品，其他商品会继续保留在购物车。"}
          </p>
          {review || pending ? (
            <>
              <button disabled={busy || (!bag && !pending)} onClick={submit}>
                {busy
                  ? "正在核对…"
                  : pending
                    ? "核对上次提交结果"
                    : "确认模拟下单"}
              </button>
              {!pending &&
                (direct ? (
                  <a
                    className="basket-back"
                    href={
                      bag?.lines[0]
                        ? "/products/" + bag.lines[0].product_id
                        : "/"
                    }
                  >
                    返回商品
                  </a>
                ) : (
                  <button className="plain" onClick={() => setReview(false)}>
                    返回购物车
                  </button>
                ))}
            </>
          ) : (
            <button
              disabled={
                !count ||
                busy ||
                selectedLines.some((l) => l.quantity > l.stock)
              }
              onClick={() => setReview(true)}
            >
              去结算（{count}）
            </button>
          )}
        </aside>
      </div>
    </main>
  );
}
