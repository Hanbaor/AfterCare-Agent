import { useEffect, useRef, useState } from "react";
import { money, type Api, type Row, type Me } from "./retail-types";
export function ComparisonCard({ data }: { data: Row }) {
  return (
    <div className="compare-card">
      <h3>商品对比</h3>
      <div
        className="compare-scroll"
        data-columns={data.items.length}
        tabIndex={0}
        aria-label="商品对比表"
      >
        <table>
          <thead>
            <tr>
              <th>比较项</th>
              {data.items.map((p: Row) => (
                <th key={p.id}>
                  <a href={p.url}>{p.name}</a>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r: Row) => (
              <tr key={r.label}>
                <th>{r.label}</th>
                {r.values.map((v: any, i: number) => (
                  <td key={i}>
                    {r.kind === "money" ? money(v) : String(v ?? "未提供")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small className="compare-hint">
        {data.items.length > 2
          ? "左右滑动查看全部商品"
          : "点击商品名可查看详情"}
      </small>
      <p>{data.note}</p>
    </div>
  );
}
export function CartSummary({ data }: { data: Row }) {
  return (
    <div className="assistance-card">
      <h3>我的购物车</h3>
      {data.lines.length ? (
        data.lines.map((l: Row) => (
          <p key={l.sku}>
            <b>
              {l.name} · {l.variant_label || l.sku}
            </b>
            <span>
              {l.quantity} 件 × {money(l.price_cents)}
            </span>
            {l.stock < l.quantity && <small>库存不足，结算前请调整数量</small>}
          </p>
        ))
      ) : (
        <p>购物车还是空的</p>
      )}
      <strong>商品合计 {money(data.total_cents)}</strong>
      <a className="care-primary" href="/bag">
        打开购物车
      </a>
    </div>
  );
}
export function OrderServiceCard({ data }: { data: Row }) {
  return (
    <div className="assistance-card">
      <small>本次订单核对</small>
      <h3>{data.status}</h3>
      <p>订单 {data.order_sn}</p>
      <p>{data.fulfillment}</p>
      <p>{data.tracking_note}</p>
      <a href={data.url}>查看订单详情 →</a>
    </div>
  );
}
export function CartAddition({
  data,
  api,
  me,
  eventId,
}: {
  data: Row;
  api: Api;
  me: Me;
  eventId: number;
}) {
  const p = data.product,
    slot = "cart-assistance:" + me.owner + ":" + me.shop + ":" + eventId;
  const [sku, S] = useState(p.variants.length === 1 ? p.variants[0].sku : ""),
    [qty, Q] = useState(data.quantity || 1),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  const busyRef = useRef(false);
  const [saved, save] = useState<Row | null>(() => {
    try {
      return JSON.parse(sessionStorage.getItem(slot) || "null");
    } catch {
      return null;
    }
  });
  const [review, R] = useState<Row>();
  const [notice, N] = useState("");
  const variant = p.variants.find((v: Row) => v.sku === sku);
  function persist(value: Row) {
    sessionStorage.setItem(slot, JSON.stringify(value));
    save(value);
  }
  async function recover(intent: Row) {
    const cart = await api("tools/get_cart", {});
    const actual =
      cart.lines.find((l: Row) => l.sku === intent.sku)?.quantity || 0;
    if (actual === intent.target) {
      persist({ ...intent, state: "done" });
      E("");
      N("购物车已核对，该规格数量为 " + actual + " 件。");
      window.dispatchEvent(new Event("bag-change"));
    } else
      N(
        "当前该规格为 " +
          actual +
          " 件，无法确认刚才的写入结果。请打开购物车核对，避免重复加入。",
      );
  }
  useEffect(() => {
    if (saved?.state === "pending")
      void recover(saved).catch(() => N("暂时无法核对，请稍后查询购物车。"));
  }, []);
  async function prepare() {
    if (busyRef.current) return;
    busyRef.current = true;
    B(true);
    E("");
    try {
      const fresh = await api("tools/get_product", { product_id: p.id });
      const v = fresh.variants.find((v: Row) => v.sku === sku);
      if (!v) throw Error("请先选择商品规格。");
      const cart = await api("tools/get_cart", {});
      const previous =
        cart.lines.find((l: Row) => l.sku === sku)?.quantity || 0;
      if (!Number.isInteger(qty) || qty < 1 || qty > 99 || qty + previous > 99)
        throw Error("请填写 1—99 件，购物车已有数量也计入上限。");
      if (v.stock < qty + previous) throw Error("当前库存不足，请减少数量。");
      R({
        sku,
        previous,
        target: previous + qty,
        quantity: qty,
        price_cents: v.price_cents,
        label: v.label,
        state: "ready",
      });
    } catch (e) {
      E((e as Error).message);
    } finally {
      busyRef.current = false;
      B(false);
    }
  }
  async function confirm() {
    if (!review || busyRef.current) return;
    busyRef.current = true;
    B(true);
    E("");
    const intent: Row = { ...review, state: "pending" };
    persist(intent);
    try {
      const cart = await api("shopping/cart", {
        sku: intent.sku,
        previous: intent.previous,
        quantity: intent.target,
      });
      persist({ ...intent, state: "done" });
      N(
        "已加入购物车，当前该规格共 " +
          (cart.lines.find((l: Row) => l.sku === intent.sku)?.quantity || 0) +
          " 件。",
      );
      window.dispatchEvent(new Event("bag-change"));
    } catch (e) {
      E((e as Error).message);
      if ([409, 422].includes((e as any).status)) {
        sessionStorage.removeItem(slot);
        save(null);
        R(undefined);
        return;
      }
      try {
        await recover(intent);
      } catch {
        N("写入结果暂未确认，请查询原购物车，暂不重复添加。");
      }
    } finally {
      busyRef.current = false;
      B(false);
    }
  }
  return (
    <div className="cart-assistance">
      <h3>加入购物车</h3>
      <b>{p.name}</b>
      {saved ? (
        <div>
          <p role="status">
            {notice ||
              (saved.state === "done"
                ? "此前已完成加入操作，可打开购物车核对。"
                : "正在核对上次加入结果…")}
          </p>
          {saved.state === "pending" && (
            <button
              disabled={busy}
              onClick={() =>
                void recover(saved).catch(() => N("暂时无法查询，请稍后再试。"))
              }
            >
              查询购物车状态
            </button>
          )}
          <a className="care-primary" href="/bag">
            查看购物车
          </a>
        </div>
      ) : review ? (
        <div>
          <p>
            {review.label} · 加入 {review.quantity} 件
          </p>
          <p>
            单价 {money(review.price_cents)} · 本次商品金额{" "}
            {money(review.quantity * review.price_cents)}
          </p>
          <small>
            购物车已有 {review.previous} 件，加入后共 {review.target}{" "}
            件；此操作不会下单。
          </small>
          <div className="assistance-actions">
            <button disabled={busy} onClick={() => void confirm()}>
              确认加入购物车
            </button>
            <button
              className="quiet"
              disabled={busy}
              onClick={() => R(undefined)}
            >
              重新选择
            </button>
          </div>
        </div>
      ) : (
        <div>
          <label>
            商品规格
            <select value={sku} onChange={(e) => S(e.target.value)}>
              <option value="">请选择规格</option>
              {p.variants.map((v: Row) => (
                <option key={v.sku} value={v.sku} disabled={v.stock <= 0}>
                  {v.label} · {money(v.price_cents)}
                  {v.stock <= 0 ? " · 缺货" : ""}
                </option>
              ))}
            </select>
          </label>
          <label>
            加入数量
            <input
              type="number"
              min={1}
              max={99}
              value={qty}
              onChange={(e) => Q(Number(e.target.value))}
            />
          </label>
          <button disabled={busy || !variant} onClick={() => void prepare()}>
            核对后加入
          </button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
    </div>
  );
}

export function ServiceOptions({
  data,
  onAsk,
}: {
  data: Row;
  onAsk: (text: string) => void;
}) {
  return (
    <div className="service-options">
      <h3>可以为你办理的服务</h3>
      <div>
        {(data.services || []).map((service: Row) => (
          <button key={service.code} onClick={() => onAsk(service.example)}>
            <b>{service.label}</b>
            <small>
              {service.mode === "staff_case"
                ? "人工受理与跟进"
                : service.mode === "confirmation"
                  ? "本人核对后办理"
                  : "自助查询"}
            </small>
          </button>
        ))}
      </div>
      <details>
        <summary>当前尚未接入的服务</summary>
        <p>{(data.unavailable || []).join("、")}</p>
      </details>
    </div>
  );
}
