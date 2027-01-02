import { AddressSuggestInput } from "./AddressSuggestInput";
import { Field, inputClass } from "../../ui/Field";
import { useEffect, useRef, useState } from "react";
import { money, type Api } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, buttonClass, textLink } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState, Notice } from "../../ui/States";
import { Stepper } from "../../ui/Stepper";
import { useCatalog, type Product } from "./catalog";
import { QuantityStepper } from "./QuantityStepper";

export type Line = {
  product_id: number;
  name: string;
  sku: string;
  variant_label?: string;
  quantity: number;
  price_cents: number;
  stock: number;
  attributes?: string | null;
  seller?: Product["seller"];
  image_url?: Product["image_url"];
};
export type Basket = { lines: Line[]; total_cents: number; version: string; seller_details_unavailable?: boolean };
type Intent = {
  operation: string;
  version: string;
  kind?: "cart" | "buy";
  skus?: string[];
  sku?: string;
  quantity?: number;
  lines?: Line[];
};

function basketGroups(lines: Line[]) {
  const groups = new Map<string, { id?: string; name: string; lines: Line[] }>();
  for (const line of lines) {
    const seller = line.seller;
    const key = seller?.id ?? (seller === undefined ? "unknown" : "platform");
    const group = groups.get(key);
    if (group) {
      group.lines.push(line);
    } else {
      groups.set(key, {
        id: seller?.id,
        name: seller?.name ?? (seller === undefined ? "店铺待核对" : "CC Shop 自营"),
        lines: [line],
      });
    }
  }
  return Array.from(groups.entries());
}

function BasketCheck({ label, codes, selected, disabled, setChecked }: {
  label: string;
  codes: string[];
  selected: string[];
  disabled: boolean;
  setChecked: (codes: string[], checked: boolean) => void;
}) {
  const input = useRef<HTMLInputElement>(null);
  const count = codes.filter((code) => selected.includes(code)).length;
  useEffect(() => {
    if (input.current) input.current.indeterminate = count > 0 && count < codes.length;
  }, [count, codes.length]);
  return <input ref={input} type="checkbox" aria-label={label} disabled={disabled || !codes.length}
    checked={codes.length > 0 && count === codes.length}
    onChange={(event) => setChecked(codes, event.target.checked)} />;
}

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
              <Art name={p.name} src={p.image_url} className="rounded-none transition-transform duration-500 group-hover:scale-[1.08]" />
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
  const [quoteConflict, setQuoteConflict] = useState<{ lines: Line[]; checking: boolean }>();
  type SavedAddress = {
    id: string;
    label: string;
    receiver_name: string;
    receiver_phone: string;
    province: string;
    city: string;
    district: string;
    detail: string;
    full_address: string;
    is_default: boolean;
  };
  type ShipOption = {
    id: "standard_express" | "pro_wooden_crate" | "pickup";
    mode: "shipping" | "pickup";
    name: string;
    fee_cents: number;
    eta: string;
    note: string;
  };
  const [shippingMethod, setShippingMethod] = useState<"standard_express" | "pro_wooden_crate" | "pickup">("standard_express");
  const fulfillmentMode: "pickup" | "shipping" = shippingMethod === "pickup" ? "pickup" : "shipping";
  const [shipOptions, setShipOptions] = useState<ShipOption[]>([]);
  const [addresses, setAddresses] = useState<SavedAddress[]>([]);
  const [selectedAddrId, setSelectedAddrId] = useState<string>("");
  const [addingAddr, setAddingAddr] = useState(false);
  const [savingAddr, setSavingAddr] = useState(false);
  const [shipName, setShipName] = useState("");
  const [shipPhone, setShipPhone] = useState("");
  const [shipAddress, setShipAddress] = useState("");
  const [shipLabel, setShipLabel] = useState("常用");
  const [shipNote, setShipNote] = useState("");
  type StoreLoc = { store_id: string; name: string; city: string; address: string; hours: string; phone: string; amap_nav_url: string };
  type EtaInfo = { ok: boolean; distance_km?: number; eta_text?: string; estimated_days?: string; origin_city?: string; destination_city?: string; destination_district?: string; weather?: { weather?: string; temperature_c?: string; humidity_pct?: number | null; care_tip?: string } | null };
  type RouteInfo = { ok: boolean; mode?: string; distance_km?: number; duration_min?: number; summary?: string; amap_nav_url?: string };
  const [storeLocs, setStoreLocs] = useState<StoreLoc[]>([]);
  const [etaInfo, setEtaInfo] = useState<EtaInfo | null>(null);
  type PickupRoute = RouteInfo;
  const [pickupRoutes, setPickupRoutes] = useState<Record<string, PickupRoute>>({});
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
  const priceChanges = quoteConflict?.checking ? [] : (quoteConflict?.lines || []).flatMap((old) => {
    const current = bag?.lines.find((line) => line.sku === old.sku);
    return current && current.price_cents !== old.price_cents
      ? [{ old, current }] : [];
  });
  useEffect(() => {
    api("shipping/addresses")
      .then((res: { items: SavedAddress[] }) => {
        const list = res.items || [];
        setAddresses(list);
        const def = list.find((a) => a.is_default) || list[0];
        if (def) {
          setSelectedAddrId(def.id);
          setShipName(def.receiver_name);
          setShipPhone(def.receiver_phone);
          setShipAddress(def.full_address);
        } else {
          setAddingAddr(true);
        }
      })
      .catch(() => setAddingAddr(true));
  }, []);

  useEffect(() => {
    api("shipping/quote?subtotal_cents=" + Math.max(0, total))
      .then((res: { options: ShipOption[] }) => setShipOptions(res.options || []))
      .catch(() => {});
  }, [total]);

  useEffect(() => {
    api("shipping/stores")
      .then((res: { items: StoreLoc[] }) => setStoreLocs(res.items || []))
      .catch(() => {});
  }, []);

  const primaryStoreId = selectedLines.find((l) => l.seller?.id)?.seller?.id || "";

  useEffect(() => {
    const trimmed = shipAddress.trim();
    const hasRegion = /[省市区县]/.test(trimmed);
    if (!review || fulfillmentMode !== "shipping" || trimmed.length < 6 || !hasRegion) {
      setEtaInfo(null);
      return;
    }
    const timer = window.setTimeout(() => {
      const qs = new URLSearchParams({ address: shipAddress.trim(), ...(primaryStoreId ? { store_id: primaryStoreId } : {}) });
      api("shipping/amap/eta?" + qs).then(setEtaInfo).catch(() => setEtaInfo(null));
    }, 450);
    return () => window.clearTimeout(timer);
  }, [review, fulfillmentMode, shipAddress, primaryStoreId]);

  const selectedStoreIdsKey = Array.from(
    new Set(selectedLines.map((l) => l.seller?.id).filter((x): x is string => Boolean(x))),
  ).join(",");

  useEffect(() => {
    const originAddr = shipAddress.trim() || addresses[0]?.full_address || "";
    const storeIds = selectedStoreIdsKey ? selectedStoreIdsKey.split(",") : [];
    if (!review || fulfillmentMode !== "pickup" || originAddr.length < 4 || !storeIds.length) {
      setPickupRoutes({});
      return;
    }
    let alive = true;
    const timer = window.setTimeout(() => {
    Promise.all(
      storeIds.slice(0, 4).map(async (sid) => {
        try {
          const qs = new URLSearchParams({ origin: originAddr, mode: "driving", store_id: sid });
          const res = await api("shipping/amap/route?" + qs);
          return [sid, res] as const;
        } catch {
          return [sid, null] as const;
        }
      }),
    ).then((pairs) => {
      if (!alive) return;
      const next: Record<string, PickupRoute> = {};
      for (const [sid, res] of pairs) {
        if (res?.ok) next[sid] = res;
      }
      setPickupRoutes(next);
    });
    }, 250);
    return () => {
      alive = false;
      window.clearTimeout(timer);
    };
  }, [review, fulfillmentMode, shipAddress, addresses.length, selectedStoreIdsKey]);

  const activeShipOption = shipOptions.find((o) => o.id === shippingMethod);
  const freightCents = activeShipOption
    ? activeShipOption.fee_cents
    : shippingMethod === "pickup"
      ? 0
      : shippingMethod === "pro_wooden_crate"
        ? (total >= 500000 ? 0 : 3800)
        : (total === 0 || total >= 29900 ? 0 : 1500);
  const shipMethodLabel = activeShipOption
    ? activeShipOption.name
    : shippingMethod === "pickup"
      ? "到店自提"
      : shippingMethod === "pro_wooden_crate"
        ? "大件乐器木架专运"
        : "顺丰标准防震专递";

  function pickAddress(addr: SavedAddress) {
    setSelectedAddrId(addr.id);
    setShipName(addr.receiver_name);
    setShipPhone(addr.receiver_phone);
    setShipAddress(addr.full_address);
    setAddingAddr(false);
  }

  async function saveNewAddress() {
    if (!shipName.trim() || !shipPhone.trim() || !shipAddress.trim()) {
      setError("请完整填写收件人、电话和详细地址。");
      return;
    }
    setSavingAddr(true);
    setError("");
    try {
      const created: SavedAddress = await api("shipping/addresses", {
        label: shipLabel || "常用",
        receiver_name: shipName.trim(),
        receiver_phone: shipPhone.trim(),
        detail: shipAddress.trim(),
        is_default: true,
      });
      setAddresses((prev) => [created, ...prev.map((a) => ({ ...a, is_default: false }))]);
      pickAddress(created);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSavingAddr(false);
    }
  }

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
            new URLSearchParams({ sku, quantity: String(directQuantity), with_sellers: "true" })
        : "shopping/cart?with_sellers=true",
    )
      .then((v: Basket) => {
        if (!active) return;
        setBag(v);
        setQuoteConflict((previous) => previous?.checking ? { ...previous, checking: false } : previous);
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
            prev.filter((code) => v.lines.some((l) => l.sku === code && l.stock >= l.quantity)),
          );
      })
      .catch((e) => {
        if (active) setError(e.message);
      });
    return () => {
      active = false;
    };
  }, [revision, direct, sku, directQuantity]);
  async function finish(receipt: { order_sn: string; order_ref?: string }) {
    if (receipt.order_ref) {
      try {
        await api("shopping/orders/" + receipt.order_ref + "/fulfillment", {
          mode: fulfillmentMode,
          shipping_method: shippingMethod,
          receiver_name: shipName.trim(),
          receiver_phone: shipPhone.trim(),
          receiver_address: shipAddress.trim(),
          note: shipNote.trim(),
        });
      } catch {}
    }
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
        await api("shopping/cart?with_sellers=true", {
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
    if (busy || quoteConflict?.checking || (!bag && !pending) || (!count && !pending)) return;
    if (fulfillmentMode === "shipping" && (!shipName.trim() || !shipPhone.trim() || !shipAddress.trim())) {
      setError("选择防震专递配送时，请填写收件人、联系电话和详细收货地址。");
      return;
    }
    setBusy(true);
    setError("");
    setQuoteConflict(undefined);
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
      await finish(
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
          setQuoteConflict({ lines: request.lines || [], checking: true });
          refresh((v) => v + 1);
        }
      }
    } finally {
      setBusy(false);
    }
  }
  const all = (bag?.lines || []).filter((l) => l.stock >= l.quantity);
  const reviewing = review || !!pending;
  function selectCodes(codes: string[], checked: boolean) {
    setSelected((previous) => checked
      ? [...new Set([...previous, ...codes])]
      : previous.filter((sku) => !codes.includes(sku)));
  }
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
      {quoteConflict && (
        <Notice tone="warning" className="basket-pending mb-4">
          <strong>{quoteConflict.checking ? "正在重新核对售价与库存" : "商品信息已变化，请重新核对"}</strong>
          {priceChanges.length > 0 && <span className="mt-2 block space-y-1">
            {priceChanges.map(({ old, current }) => <span key={old.sku} className="block">
              {old.name} {old.variant_label && `· ${old.variant_label}`}：
              <span className="tabular ml-1">上次核对价 {money(old.price_cents)}，当前价 {money(current.price_cents)}</span>
            </span>)}
          </span>}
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
          {bag?.seller_details_unavailable && <Notice tone="warning">店铺信息暂未返回，商品金额仍以结算核对为准。</Notice>}
          {!review && !pending && bag && bag.lines.length > 0 && (
            <div className="basket-select-all flex items-center gap-3 rounded-lg bg-surface px-4 py-3 text-sm">
              <label className="flex items-center gap-2">
                <BasketCheck label="全选可购商品" codes={all.map((line) => line.sku)}
                  selected={selected} disabled={busy} setChecked={selectCodes} />
                全选可购商品
              </label>
              <span className="tabular ml-auto text-xs text-ink-muted">已选 {selected.length} 项商品</span>
            </div>
          )}
          {bag && !bag.lines.length && !pending && (
            <div className={cx(cardClass, "empty-bag")}>
              <EmptyState
                icon="cart"
                title="购物车还是空的"
                description="去逛逛，把喜欢的乐器加入购物车。"
                action={
                  <LinkButton className="care-primary" href="/">
                    去逛逛商品
                  </LinkButton>
                }
              />
            </div>
          )}
          {bag && !bag.lines.length && !pending && <EmptyBagPicks />}
          {basketGroups(visible).map(([key, group]) => (
            <section key={key} className={cx(cardClass, "basket-shop overflow-hidden")} aria-label={group.name}>
              <header className="flex min-w-0 items-center gap-3 border-b border-hairline-soft bg-surface-2 px-4 py-3">
                {!reviewing && <BasketCheck label={"选择" + group.name + "的全部可购商品"}
                  codes={group.lines.filter((line) => line.stock >= line.quantity).map((line) => line.sku)}
                  selected={selected} disabled={busy} setChecked={selectCodes} />}
                <h2 className="min-w-0 flex-1 text-sm font-semibold">
                  {group.id
                    ? <a className={textLink} href={"/shops/" + group.id}>{group.name}</a>
                    : group.name}
                </h2>
                {reviewing && <span className="tabular text-sm font-semibold">
                  {money(group.lines.reduce((sum, line) => sum + line.price_cents * line.quantity, 0))}
                </span>}
              </header>
              {group.lines.map((l) => (
                <article
                  className={cx(
                    "bag-line flex items-start gap-3 border-b border-hairline-soft p-4 last:border-b-0 md:gap-4",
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
                        onChange={(e) => selectCodes([l.sku], e.target.checked)}
                      />
                    </label>
                  )}
                  <a href={"/products/" + l.product_id} className="shrink-0">
                    <Art name={l.name} src={l.image_url} eager className="size-20 md:size-24" />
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
            </section>
          ))}
          {review && (
            <section className={cx(cardClass, "checkout-delivery space-y-4 p-5")}>
              <h2 className="text-base font-semibold">配送方式与收货地址</h2>
              <div className="grid gap-2.5 sm:grid-cols-3">
                {(shipOptions.length
                  ? shipOptions
                  : [
                      { id: "standard_express", mode: "shipping", name: "顺丰标准防震专递", fee_cents: total >= 29900 ? 0 : 1500, eta: "预计 2–3 天", note: "满 ¥299 免运费" },
                      { id: "pro_wooden_crate", mode: "shipping", name: "大件乐器木架专运", fee_cents: total >= 500000 ? 0 : 3800, eta: "预计 2–4 天", note: "满 ¥5,000 免运费" },
                      { id: "pickup", mode: "pickup", name: "合作乐器行到店自提", fee_cents: 0, eta: "备货后可取", note: "免运费" },
                    ] as ShipOption[]
                ).map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    aria-pressed={shippingMethod === opt.id}
                    onClick={() => setShippingMethod(opt.id)}
                    className={cx(
                      "rounded-lg border p-3 text-left transition-colors",
                      shippingMethod === opt.id ? "border-ink bg-canvas ring-1 ring-ink" : "border-hairline hover:border-ink-subtle",
                    )}
                  >
                    <div className="flex items-center justify-between gap-2 text-sm font-semibold">
                      <span className="truncate">{opt.name}</span>
                      <span className="tabular shrink-0 text-xs font-medium text-ink">
                        {opt.fee_cents === 0 ? "免运费" : money(opt.fee_cents)}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">{opt.id === "standard_express" && etaInfo?.ok && etaInfo.estimated_days ? `预计 ${etaInfo.estimated_days}` : opt.eta} · {opt.note}</p>
                  </button>
                ))}
              </div>

              {fulfillmentMode === "shipping" && (
                <div className="space-y-3 border-t border-hairline-soft pt-3">
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-ink">收货地址</span>
                    <button
                      type="button"
                      className="text-xs text-ink-muted hover:text-ink hover:underline"
                      onClick={() => {
                        setAddingAddr((v) => !v);
                        if (!addingAddr) {
                          setSelectedAddrId("");
                          setShipName("");
                          setShipPhone("");
                          setShipAddress("");
                        }
                      }}
                    >
                      {addingAddr ? "使用已保存地址" : "+ 新增收货地址"}
                    </button>
                  </div>

                  {!addingAddr && addresses.length > 0 && (
                    <div className="grid gap-2 sm:grid-cols-2">
                      {addresses.map((addr) => (
                        <button
                          key={addr.id}
                          type="button"
                          aria-pressed={selectedAddrId === addr.id}
                          onClick={() => pickAddress(addr)}
                          className={cx(
                            "rounded-lg border p-3 text-left text-xs transition-colors",
                            selectedAddrId === addr.id ? "border-ink bg-canvas ring-1 ring-ink" : "border-hairline hover:border-ink-subtle",
                          )}
                        >
                          <div className="flex items-center justify-between font-medium text-ink">
                            <span>{addr.receiver_name} · {addr.receiver_phone}</span>
                            <span className="rounded bg-surface-2 px-1.5 py-0.5 text-[11px] text-ink-muted">{addr.label}</span>
                          </div>
                          <p className="mt-1 text-ink-muted">{addr.full_address}</p>
                        </button>
                      ))}
                    </div>
                  )}

                  {(addingAddr || addresses.length === 0) && (
                    <div className="space-y-3 rounded-lg border border-hairline bg-canvas p-3.5">
                      <div className="grid gap-3 sm:grid-cols-2">
                        <Field label="收件人">
                          <input className={inputClass} value={shipName} onChange={(e) => setShipName(e.target.value)} placeholder="姓名" required />
                        </Field>
                        <Field label="手机号">
                          <input className={inputClass} value={shipPhone} onChange={(e) => setShipPhone(e.target.value)} placeholder="联系电话" required />
                        </Field>
                        <Field label="收货地址" className="sm:col-span-2">
                          <AddressSuggestInput value={shipAddress} onChange={setShipAddress} required />
                        </Field>
                        <div className="sm:col-span-2 flex flex-wrap items-center gap-1.5 text-xs">
                          <span className="text-ink-muted mr-1">地址标签：</span>
                          {["常用", "家里", "工作室", "排练房"].map((lbl) => (
                            <button
                              key={lbl}
                              type="button"
                              aria-pressed={shipLabel === lbl}
                              onClick={() => setShipLabel(lbl)}
                              className={cx(
                                "rounded-full border px-2.5 py-0.5 text-xs transition-colors",
                                shipLabel === lbl ? "border-ink bg-ink text-white" : "border-hairline bg-surface text-ink-2 hover:border-ink",
                              )}
                            >
                              {lbl}
                            </button>
                          ))}
                        </div>
                      </div>
                      <div className="flex justify-end">
                        <Button type="button" size="sm" variant="secondary" disabled={savingAddr} onClick={() => void saveNewAddress()}>
                          {savingAddr ? "保存中…" : "保存到地址簿"}
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {fulfillmentMode === "shipping" && etaInfo?.ok && (
                <div className="rounded-lg border border-hairline-soft bg-canvas px-3.5 py-2.5 text-xs text-ink-2 space-y-1">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      高德测距：{etaInfo.origin_city} → {etaInfo.destination_city || "收货地"}{(etaInfo as { destination_district?: string }).destination_district || ""} 约 <b className="tabular text-ink">{etaInfo.distance_km} km</b>
                    </span>
                    <span className="font-medium text-ink">{etaInfo.eta_text}</span>
                  </div>
                  {etaInfo.weather?.humidity_pct != null && (
                    <p className="text-ink-muted">
                      目的地实时天气：{etaInfo.weather.weather} {etaInfo.weather.temperature_c}°C · 湿度 {etaInfo.weather.humidity_pct}%
                      {etaInfo.weather.humidity_pct < 38 ? "（偏干，注意防潮）" : ""}
                    </p>
                  )}
                </div>
              )}

              {fulfillmentMode === "pickup" && (() => {
                const matched = basketGroups(visible)
                  .map(([, g]) => storeLocs.find((s) => s.store_id === g.id || s.name === g.name))
                  .filter((x): x is StoreLoc => Boolean(x));
                const list = matched.length ? matched : storeLocs.slice(0, 1);
                return list.length > 0 ? (
                  <div className="space-y-2 border-t border-hairline-soft pt-3">
                    <span className="text-sm font-medium text-ink">自提门店与导航</span>
                    {list.map((st) => (
                      <div key={st.store_id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-hairline bg-canvas px-3.5 py-2.5 text-xs">
                        <div className="min-w-0 space-y-0.5">
                          <b className="block text-sm font-semibold text-ink">{st.name}</b>
                          <p className="text-ink-2">{st.address}</p>
                          <p className="text-ink-muted">营业时间：{st.hours}{st.phone ? ` · ${st.phone}` : ""}</p>
                          {pickupRoutes[st.store_id]?.ok && (
                            <p className="text-ink">
                              距常用地址驾车约 {pickupRoutes[st.store_id].distance_km} km（预计 {pickupRoutes[st.store_id].duration_min} 分钟）
                            </p>
                          )}
                        </div>
                        {(pickupRoutes[st.store_id]?.amap_nav_url || st.amap_nav_url) && (
                          <a
                            href={pickupRoutes[st.store_id]?.amap_nav_url || st.amap_nav_url}
                            target="_blank"
                            rel="noreferrer"
                            className={buttonClass("secondary", "sm", "shrink-0")}
                          >
                            高德导航 ↗
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                ) : null;
              })()}

              <Field label="订单备注">
                <input className={inputClass} maxLength={32} value={shipNote} onChange={(e) => setShipNote(e.target.value)} placeholder="选填：弦距偏好、收货时间等" />
              </Field>
            </section>
          )}
        </div>
        <aside
          className={cx(
            "bag-summary z-20 space-y-2 border-hairline-soft bg-surface px-4 py-2.5 lg:space-y-3",
            "max-lg:fixed max-lg:inset-x-0 max-lg:bottom-16 max-lg:border-t max-lg:shadow-[0_-6px_20px_rgba(0,0,0,0.06)] md:max-lg:bottom-0",
            "lg:sticky lg:top-24 lg:rounded-lg lg:border lg:p-5",
          )}
        >
          <small className="block text-xs text-ink-muted max-lg:hidden">
            {reviewing ? "结算信息" : "已选商品"}
          </small>
          <h2 className="text-card max-lg:hidden">订单明细</h2>
          <div className={summaryRow}>
            <span className="text-ink-muted">商品数量</span>
            <b className="tabular font-medium">{count} 件</b>
          </div>
          <div className={summaryRow}>
            <span className="text-ink-muted">配送方式</span>
            <b className="font-medium">{shipMethodLabel}</b>
          </div>
          <div className={summaryRow}>
            <span className="text-ink-muted">运费</span>
            <b className="tabular font-medium">{freightCents === 0 ? "免运费" : money(freightCents)}</b>
          </div>
          <div className="bag-total flex items-baseline justify-between gap-3 lg:border-t lg:border-hairline-soft lg:pt-3">
            <span className="text-sm">合计</span>
            <b className="tabular text-card font-semibold">{bag || pending ? money(total + (reviewing ? freightCents : 0)) : "—"}</b>
          </div>

          {reviewing ? (
            <div className="flex flex-row-reverse gap-2 lg:flex-col lg:space-y-2 lg:gap-0">
              <Button className="flex-1 lg:w-full" disabled={busy || quoteConflict?.checking || ((!bag || !count) && !pending)} onClick={submit}>
                {busy ? "正在核对…" : pending ? "核对上次提交结果" : "确认模拟下单"}
              </Button>
              {!pending &&
                (direct ? (
                  <a
                    className={buttonClass("ghost", "md", "basket-back shrink-0 lg:w-full")}
                    href={bag?.lines[0] ? "/products/" + bag.lines[0].product_id : "/"}
                  >
                    返回商品
                  </a>
                ) : (
                  <Button variant="ghost" className="plain shrink-0 lg:w-full" onClick={() => setReview(false)}>
                    返回购物车
                  </Button>
                ))}
            </div>
          ) : (
            <Button
              className="w-full"
              disabled={!count || busy || quoteConflict?.checking || selectedLines.some((l) => l.quantity > l.stock)}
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
