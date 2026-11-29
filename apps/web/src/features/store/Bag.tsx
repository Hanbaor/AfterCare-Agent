import { useEffect, useRef, useState } from "react";
import { getAppPath, getAppSearch, navigateApp } from "../../lib/sandbox";
import { money, type Api } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, buttonClass } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState, Notice } from "../../ui/States";
import { Stepper } from "../../ui/Stepper";
import { useCatalog, type Product } from "./catalog";
import { QuantityStepper } from "./ProductPage";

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

/** An empty bag is a moment to keep shopping, so it shows real catalog items. */
function EmptyBagPicks() {
  const { data } = useCatalog<{ items: Product[] }>(
    "/browse?" + new URLSearchParams({ keyword: "", category: "全部", sort: "featured", page: "1" }),
  );
  if (!data) return null;
  return (
    <section className="mt-6">
      <h2 className="mb-3 text-card">先看看这些</h2>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {data.items.slice(0, 4).map((p) => (
          <a
            key={p.id}
            href={"/products/" + p.id}
            aria-label={"查看" + p.name}
            className="group overflow-hidden rounded-lg bg-surface transition duration-300 hover:-translate-y-1 hover:shadow-overlay"
          >
            <div className="overflow-hidden">
              <Art name={p.name} className="rounded-none transition-transform duration-500 group-hover:scale-[1.08]" />
            </div>
            <div className="p-3">
              <b className="block truncate text-sm font-medium">{p.name}</b>
              <span className="tabular text-sm font-semibold">{money(p.price_cents)}</span>
            </div>
          </a>
        ))}
      </div>
    </section>
  );
}

export function Bag({ api, owner }: { api: Api; owner: string }) {
  const params = new URLSearchParams(getAppSearch()),
    direct = getAppPath() === "/checkout",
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
    window.dispatchEvent(new Event("bag-change"));
    navigateApp("/orders?number=" + encodeURIComponent(receipt.order_sn));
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
  const reviewing = review || !!pending;
  const summaryRow = "flex items-center justify-between gap-3 text-sm max-lg:hidden";
  return (
    <main
      className={cx(
        "retail-page basket-page page-container pt-6 pb-64 md:pt-10 lg:pb-16",
        direct && "checkout-page",
      )}
    >
      <div className="basket-breadcrumb mb-3 flex items-center gap-1.5 text-xs text-ink-muted">
        <a className="hover:text-ink" href="/">
          商城首页
        </a>
        <Icon name="chevronRight" className="size-3" />
        {review ? "核对订单" : "购物车"}
      </div>
      <div className="basket-heading mb-6 flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-headline md:text-title">{reviewing ? "核对订单" : "我的购物车"}</h1>
        <Stepper
          className="w-full max-w-md"
          steps={["选择商品", "核对订单", "查看订单"]}
          current={reviewing ? 1 : 0}
        />
      </div>
      {pending && (
        <Notice tone="warning" className="basket-pending mb-4">
          上次下单结果尚待核对，请先恢复原操作，再开始新的结算。
        </Notice>
      )}
      <div className="bag-columns grid grid-cols-1 items-start gap-4 lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-6">
        <div className="min-w-0 space-y-3">
          {error && (
            <ErrorState
              className="care-error"
              message={error}
              retry={() => refresh((v) => v + 1)}
              retryLabel="刷新信息"
            />
          )}
          {!bag && !error && !pending && <LoadingState>正在核对商品与价格…</LoadingState>}
          {!review && !pending && bag && bag.lines.length > 0 && (
            <div className="basket-select-all flex items-center gap-3 rounded-lg bg-surface px-4 py-3 text-sm">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  aria-label="全选商品"
                  disabled={busy}
                  checked={all.length > 0 && all.every((l) => selected.includes(l.sku))}
                  onChange={(e) => setSelected(e.target.checked ? all.map((l) => l.sku) : [])}
                />
                全选
              </label>
              <b className="font-medium">拾物自营</b>
              <span className="tabular ml-auto text-xs text-ink-muted">已选 {selected.length} 项商品</span>
            </div>
          )}
          {bag && !bag.lines.length && !pending && (
            <div className={cx(cardClass, "empty-bag")}>
              <EmptyState
                icon="cart"
                title="购物车还是空的"
                description="挑几件喜欢的好物，放进购物车吧。"
                action={
                  <LinkButton className="care-primary" href="/">
                    去逛逛商品
                  </LinkButton>
                }
              />
            </div>
          )}
          {bag && !bag.lines.length && !pending && <EmptyBagPicks />}
          {visible.map((l) => (
            <article
              className={cx(
                cardClass,
                "bag-line flex items-start gap-3 p-4 md:gap-4",
                !review && !pending && "selectable",
              )}
              key={l.sku}
            >
              {!review && !pending && (
                <label className="basket-checkbox self-center">
                  <input
                    type="checkbox"
                    aria-label={"选择" + l.name + " " + (l.variant_label || l.sku)}
                    checked={selected.includes(l.sku)}
                    disabled={busy || l.stock < l.quantity}
                    onChange={(e) =>
                      setSelected((v) =>
                        e.target.checked ? [...v, l.sku] : v.filter((k) => k !== l.sku),
                      )
                    }
                  />
                </label>
              )}
              <a href={"/products/" + l.product_id} className="shrink-0">
                <Art name={l.name} className="size-20 md:size-24" />
              </a>
              <div className="basket-description min-w-0 flex-1">
                <h3 className="truncate text-sm font-medium md:text-base">
                  <a className="hover:underline" href={"/products/" + l.product_id}>
                    {l.name}
                  </a>
                </h3>
                <small className="mt-0.5 block text-xs text-ink-muted">{l.variant_label || l.sku}</small>
                <p className="tabular mt-0.5 text-xs text-ink-muted">{money(l.price_cents)} / 件</p>
                {l.stock < l.quantity && !pending && (
                  <small className="basket-stock-warning mt-1 block text-xs text-warning">
                    库存不足，还可购买 {l.stock} 件
                  </small>
                )}
                {!review && !pending ? (
                  <div className="mt-2">
                    <QuantityStepper
                      value={l.quantity}
                      max={Math.min(99, l.stock)}
                      disabled={busy}
                      decreaseLabel={"减少" + l.name}
                      increaseLabel={"增加" + l.name}
                      onChange={(next) => change(l, next)}
                    />
                  </div>
                ) : (
                  <small className="tabular mt-1 block text-xs text-ink-muted">数量 {l.quantity}</small>
                )}
              </div>
              <div className="bag-end flex shrink-0 flex-col items-end gap-2 self-stretch">
                <strong className="tabular font-semibold">{money(l.price_cents * l.quantity)}</strong>
                {!review && !pending && (
                  <Button
                    size="sm"
                    variant="ghost"
                    className="plain mt-auto -mr-2"
                    disabled={busy}
                    onClick={() => change(l, 0)}
                  >
                    移除
                  </Button>
                )}
              </div>
            </article>
          ))}
          {review && (
            <section className={cx(cardClass, "checkout-delivery p-5")}>
              <h2 className="text-base">交付方式</h2>
              <div className="mt-3 flex items-center justify-between rounded-md bg-canvas px-4 py-3 text-sm">
                <b className="font-medium">到店自提</b>
                <span className="text-ink-muted">免运费</span>
              </div>
              <p className="mt-2 text-xs text-ink-muted">
                本机体验店使用模拟结算，不会产生实际扣款。下单后在订单页确认提货，售后按订单中的商品和数量办理。
              </p>
            </section>
          )}
        </div>
        <aside
          className={cx(
            "bag-summary z-20 space-y-3 border-hairline-soft bg-surface p-4",
            "max-lg:fixed max-lg:inset-x-0 max-lg:bottom-16 max-lg:border-t md:max-lg:bottom-0",
            "lg:sticky lg:top-24 lg:rounded-lg lg:border lg:p-5",
          )}
        >
          <small className="block text-xs text-ink-muted max-lg:hidden">
            {review ? "结算信息" : "已选商品"}
          </small>
          <h2 className="text-card max-lg:hidden">订单明细</h2>
          <div className={summaryRow}>
            <span className="text-ink-muted">商品数量</span>
            <b className="tabular font-medium">{count} 件</b>
          </div>
          <div className={summaryRow}>
            <span className="text-ink-muted">交付方式</span>
            <b className="font-medium">到店自提</b>
          </div>
          <div className={summaryRow}>
            <span className="text-ink-muted">运费</span>
            <b className="tabular font-medium">¥0.00</b>
          </div>
          <div className="bag-total flex items-baseline justify-between gap-3 lg:border-t lg:border-hairline-soft lg:pt-3">
            <span className="text-sm">合计</span>
            <b className="tabular text-card font-semibold">{bag || pending ? money(total) : "—"}</b>
          </div>
          <p className="text-xs text-ink-muted max-lg:hidden">
            {direct
              ? "本次仅购买当前选定的商品，不会改动购物车。"
              : "仅结算勾选的商品，其他商品会继续保留在购物车。"}
          </p>
          {reviewing ? (
            <div className="space-y-2">
              <Button className="w-full" disabled={busy || (!bag && !pending)} onClick={submit}>
                {busy ? "正在核对…" : pending ? "核对上次提交结果" : "确认模拟下单"}
              </Button>
              {!pending &&
                (direct ? (
                  <a
                    className={buttonClass("ghost", "md", "basket-back w-full")}
                    href={bag?.lines[0] ? "/products/" + bag.lines[0].product_id : "/"}
                  >
                    返回商品
                  </a>
                ) : (
                  <Button variant="ghost" className="plain w-full" onClick={() => setReview(false)}>
                    返回购物车
                  </Button>
                ))}
            </div>
          ) : (
            <Button
              className="w-full"
              disabled={!count || busy || selectedLines.some((l) => l.quantity > l.stock)}
              onClick={() => setReview(true)}
            >
              去结算（{count}）
            </Button>
          )}
        </aside>
      </div>
    </main>
  );
}
