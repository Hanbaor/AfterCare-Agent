import { useEffect, useRef, useState } from "react";
import { money, type Api, type Row, type Me } from "../../lib/types";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { assistCard } from "./cards";

const lineRow = "mt-2 flex flex-wrap items-baseline justify-between gap-x-3 [&>b]:font-medium [&>span]:tabular [&>span]:text-ink-muted";

export function ComparisonCard({ data }: { data: Row }) {
  return (
    <div className="compare-card my-3 animate-rise rounded-lg border border-hairline-soft bg-surface p-4 text-sm">
      <h3 className="text-base">商品对比</h3>
      <div
        className="compare-scroll mt-3 overflow-x-auto"
        data-columns={data.items.length}
        tabIndex={0}
        aria-label="商品对比表"
      >
        <table className={"w-full border-collapse text-left text-xs [&_td]:py-2 [&_td]:pr-3 [&_th]:py-2 [&_th]:pr-3 [&_th]:font-medium [&_tr]:border-b [&_tr]:border-hairline-soft" + (data.items.length > 2 ? " min-w-[26rem]" : "")}>
          <thead>
            <tr>
              <th>比较项</th>
              {data.items.map((p: Row, i: number) => (
                <th key={p.id}>
                  <small className="block font-normal text-ink-subtle">第 {i + 1} 款</small>
                  <a className="underline-offset-2 hover:underline" href={p.url}>
                    {p.name}
                  </a>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {data.rows.map((r: Row) => (
              <tr key={r.label}>
                <th className="text-ink-muted">{r.label}</th>
                {r.values.map((v: any, i: number) => (
                  <td key={i} className="tabular">
                    {r.kind === "money" ? money(v) : String(v ?? "未提供")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <small className="compare-hint mt-2 block text-xs text-ink-subtle">
        {data.items.length > 2 ? "左右滑动查看全部商品" : "点击商品名可查看详情"}
      </small>
      <p className="mt-2 text-ink-muted">{data.note}</p>
    </div>
  );
}

export function CartSummary({ data }: { data: Row }) {
  return (
    <div className={assistCard}>
      <h3>我的购物车</h3>
      {data.lines.length ? (
        data.lines.map((l: Row) => (
          <p key={l.sku} className={lineRow}>
            <b>
              {l.name} · {l.variant_label || l.sku}
            </b>
            <span>
              {l.quantity} 件 × {money(l.price_cents)}
            </span>
            {l.stock < l.quantity && (
              <small className="w-full text-xs text-warning">库存不足，结算前请调整数量</small>
            )}
          </p>
        ))
      ) : (
        <p className="mt-2 text-ink-muted">购物车还是空的</p>
      )}
      <strong className="tabular mt-3 block font-semibold">商品合计 {money(data.total_cents)}</strong>
      <LinkButton size="sm" className="care-primary mt-3" href="/bag">
        打开购物车
      </LinkButton>
    </div>
  );
}

export function OrderServiceCard({ data }: { data: Row }) {
  const events: Row[] = Array.isArray(data.tracking_events) ? data.tracking_events.slice(0, 3) : [];
  return (
    <div className={assistCard}>
      <small>本次订单核对</small>
      <h3 className="mt-1">{data.status}</h3>
      <p className="mt-1 text-ink-muted">订单 {data.order_sn}</p>
      <p className="mt-1 text-ink-muted">{data.fulfillment}</p>
      {data.tracking_no && (
        <p className="tabular mt-1 text-xs font-medium text-ink">运单号：{data.tracking_no}</p>
      )}
      {events.length > 0 ? (
        <ul className="mt-2 space-y-1.5 border-t border-hairline-soft pt-2 text-xs">
          {events.map((ev, idx) => (
            <li key={idx} className={idx === 0 ? "text-ink" : "text-ink-muted"}>
              <span className="font-medium">{ev.stage_label || ev.stage}</span>
              {ev.location ? ` · ${ev.location}` : ""}：{ev.description}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 text-ink-muted">{data.tracking_note}</p>
      )}
      <a className={textLink + " mt-2"} href={data.url}>
        查看订单详情 →
      </a>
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
    <div className="cart-assistance my-3 animate-rise rounded-lg border border-hairline-soft bg-surface p-4 text-sm">
      <h3 className="text-base">加入购物车</h3>
      <b className="mt-0.5 block font-medium">{p.name}</b>
      {!saved && !review && data.variant_hint && (
        <small className="cart-variant-hint mt-1 block text-xs text-ink-muted">
          {data.suggested_sku
            ? "已带入刚才咨询的规格，请核对后确认。"
            : "刚才的规格描述未对应唯一选项，请在下方选择。"}
        </small>
      )}
      {checking ? (
        <p role="status" className="mt-2 text-ink-muted">
          正在读取原操作记录…
        </p>
      ) : saved ? (
        <div className="mt-2">
          <p role="status" className="text-ink-muted">
            {notice ||
              (saved.state === "done"
                ? "此前操作有本地记录，正在查询商城回执。"
                : "正在核对上次加入结果…")}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {saved.state === "pending" && (
              <Button
                size="sm"
                variant="secondary"
                disabled={busy}
                onClick={() =>
                  void recover(saved).catch(() => N("暂时无法查询，请稍后再试。"))
                }
              >
                查询原操作结果
              </Button>
            )}
            <LinkButton size="sm" className="care-primary" href="/bag">
              查看购物车
            </LinkButton>
          </div>
        </div>
      ) : review ? (
        <div className="mt-2">
          <p>
            {review.label} · 加入 {review.quantity} 件
          </p>
          <p className="tabular mt-1">
            单价 {money(review.price_cents)} · 本次商品金额{" "}
            {money(review.quantity * review.price_cents)}
          </p>
          <small className="mt-1 block text-xs text-ink-muted">
            购物车已有 {review.previous} 件，加入后共 {review.target}{" "}
            件；此操作不会下单。
          </small>
          <div className="assistance-actions mt-3 flex flex-wrap gap-2">
            <Button size="sm" disabled={busy} onClick={() => void confirm()}>
              确认加入购物车
            </Button>
            <Button
              size="sm"
              variant="secondary"
              disabled={busy}
              onClick={() => R(undefined)}
            >
              重新选择
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_7rem]">
          <Field label="商品规格">
            <select className={selectClass} value={sku} onChange={(e) => S(e.target.value)}>
              <option value="">请选择规格</option>
              {p.variants.map((v: Row) => (
                <option key={v.sku} value={v.sku} disabled={v.stock <= 0}>
                  {v.label} · {money(v.price_cents)}
                  {v.stock <= 0 ? " · 缺货" : ""}
                </option>
              ))}
            </select>
          </Field>
          <Field label="加入数量">
            <input
              className={inputClass}
              type="number"
              min={1}
              max={99}
              value={qty}
              onChange={(e) => Q(Number(e.target.value))}
            />
          </Field>
          <Button
            size="sm"
            className="sm:col-span-2 sm:justify-self-start"
            disabled={busy || !variant}
            onClick={() => void prepare()}
          >
            核对后加入
          </Button>
        </div>
      )}
      {error && (
        <p role="alert" className="mt-2 text-danger">
          {error}
        </p>
      )}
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
    <div className="service-options my-3 animate-rise rounded-lg border border-hairline-soft bg-surface p-4 text-sm">
      <h3 className="text-base">可以为你办理的服务</h3>
      <div className="mt-3 grid gap-2 sm:grid-cols-2">
        {(data.services || []).map((service: Row) => (
          <button
            key={service.code}
            onClick={() => onAsk(service.example)}
            className="rounded-md border border-hairline-soft p-3 text-left transition-colors hover:border-ink"
          >
            <b className="block font-medium">{service.label}</b>
            <small className="mt-0.5 block text-xs text-ink-muted">
              {service.mode === "staff_case"
                ? "人工受理与跟进"
                : service.mode === "confirmation"
                  ? "本人核对后办理"
                  : "自助查询"}
            </small>
          </button>
        ))}
      </div>
      <Disclosure className="mt-3" summary="当前尚未接入的服务">
        <p>{(data.unavailable || []).join("、")}</p>
      </Disclosure>
    </div>
  );
}

export function CartCommandResult({ data }: { data: Row }) {
  if (data.state !== "APPLIED")
    return (
      <div className={assistCard} role="status">
        原操作结果待核对，请勿重复修改。
      </div>
    );
  return (
    <div className={assistCard}>
      <small>
        商城操作回执 · {new Date(data.receipt.applied_at).toLocaleTimeString("zh-CN")}
      </small>
      <h3 className="mt-1">购物车已更新</h3>
      {data.receipt.changes.map((l: Row) => (
        <p key={l.sku} className={lineRow}>
          <b>
            {l.name} · {l.variant_label}
          </b>
          <span>
            {l.quantity === 0 ? "已移除" : l.previous + " 件 → " + l.quantity + " 件"}
          </span>
        </p>
      ))}
      <span className="mt-2 block text-ink-muted">
        本次操作后共 {data.cart.lines.reduce((n: number, l: Row) => n + l.quantity, 0)} 件
      </span>
      <LinkButton size="sm" href="/bag" className="care-primary mt-3">
        查看当前购物车
      </LinkButton>
    </div>
  );
}
