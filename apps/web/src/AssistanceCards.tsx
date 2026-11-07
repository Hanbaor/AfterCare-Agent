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
              {data.items.map((p: Row, i: number) => (
                <th key={p.id}>
                  <small>第 {i + 1} 款</small>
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
  const [sku, S] = useState(
      p.variants.some((v: Row) => v.sku === data.suggested_sku)
        ? data.suggested_sku
        : p.variants.length === 1
          ? p.variants[0].sku
          : "",
    ),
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
  const [checking, setChecking] = useState(true);
  function accept(outcome: Row, intent?: Row) {
    if (outcome.state !== "APPLIED") return false;
    const edit = outcome.receipt.changes[0];
    const current =
      outcome.cart.lines.find((l: Row) => l.sku === edit.sku)?.quantity || 0;
    persist({
      ...intent,
      state: "done",
      operation: outcome.receipt.operation,
      receipt: outcome.receipt,
    });
    E("");
    N(
      "商城已确认此前的加入操作（加入后 " +
        edit.quantity +
        " 件）。本次核对该规格" +
        (current ? "为 " + current + " 件。" : "已不在购物车中。"),
    );
    return true;
  }
  async function recover(intent?: Row) {
    const outcome = await api("shopping/cart-commands/event/" + eventId);
    if (accept(outcome, intent)) return;
    if (outcome.state === "CONFLICT") {
      persist({ state: "conflict", operation: outcome.operation });
      N(outcome.message);
      return;
    }
    if (outcome.state === "UNCONFIRMED" && !intent) {
      // Legacy browser receipts are not merchant transaction evidence.
      if (saved) {
        N("这是一张旧版操作卡，未保存商城事务回执。请打开购物车核对当前内容。");
      }
      return;
    }
    if (outcome.state === "PENDING")
      persist({ ...intent, operation: outcome.operation, state: "pending" });
    N("原操作尚未取得成功回执，请稍后再核对。不要重复添加。");
  }
  useEffect(() => {
    void recover()
      .catch(() => E("暂时无法读取原操作记录，请重新查询后再操作。"))
      .finally(() => setChecking(false));
    const refresh = () => {
      void recover().catch(() => E("暂时无法核对最新购物车，请稍后重试。"));
    };
    window.addEventListener("bag-change", refresh);
    return () => window.removeEventListener("bag-change", refresh);
  }, []);
  async function prepare() {
    if (busyRef.current || checking) return;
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
    const intent: Row = {
      ...review,
      operation: crypto.randomUUID(),
      state: "pending",
    };
    persist(intent);
    try {
      const outcome = await api("shopping/cart-commands", {
        operation: intent.operation,
        source_event: eventId,
        sku: intent.sku,
        previous: intent.previous,
        quantity: intent.target,
      });
      if (!accept(outcome, intent)) await recover(intent);
      window.dispatchEvent(new Event("bag-change"));
    } catch (e) {
      E((e as Error).message);
      if ([409, 422].includes((e as any).status)) {
        persist({ ...intent, state: "conflict" });
        N("原数量或库存已变化，请重新打开一张商品核对卡。");
        return;
      }
      try {
        await recover(intent);
        window.dispatchEvent(new Event("bag-change"));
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
      {!saved && !review && data.variant_hint && (
        <small className="cart-variant-hint">
          {data.suggested_sku
            ? "已带入刚才咨询的规格，请核对后确认。"
            : "刚才的规格描述未对应唯一选项，请在下方选择。"}
        </small>
      )}
      {checking ? (
        <p role="status">正在读取原操作记录…</p>
      ) : saved ? (
        <div>
          <p role="status">
            {notice ||
              (saved.state === "done"
                ? "此前操作有本地记录，正在查询商城回执。"
                : "正在核对上次加入结果…")}
          </p>
          {saved.state === "pending" && (
            <button
              disabled={busy}
              onClick={() =>
                void recover(saved).catch(() => N("暂时无法查询，请稍后再试。"))
              }
            >
              查询原操作结果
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

export function CartCommandResult({ data }: { data: Row }) {
  if (data.state !== "APPLIED")
    return (
      <div className="assistance-card" role="status">
        原操作结果待核对，请勿重复修改。
      </div>
    );
  return (
    <div className="assistance-card">
      <small>
        商城操作回执 ·{" "}
        {new Date(data.receipt.applied_at).toLocaleTimeString("zh-CN")}
      </small>
      <h3>购物车已更新</h3>
      {data.receipt.changes.map((l: Row) => (
        <p key={l.sku}>
          <b>
            {l.name} · {l.variant_label}
          </b>
          <span>
            {l.quantity === 0
              ? "已移除"
              : l.previous + " 件 → " + l.quantity + " 件"}
          </span>
        </p>
      ))}
      <span>
        本次操作后共{" "}
        {data.cart.lines.reduce((n: number, l: Row) => n + l.quantity, 0)} 件
      </span>
      <a href="/bag" className="care-primary">
        查看当前购物车
      </a>
    </div>
  );
}
