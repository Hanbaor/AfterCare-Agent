import { useEffect, useState } from "react";
import listening from "../../media/listening.webp";
import material from "../../media/material.webp";
import { type Basket } from "./Bag";
import { navigateApp } from "../../lib/sandbox";
import { money, type Api, type Contact, type Enquiry, type Me } from "../../lib/types";
import { Art, captions, range } from "../../ui/Art";
import ClickSpark from "../../ui/reactbits/ClickSpark";
import { toast } from "../../ui/Toast";
import { rememberProduct, RecentlyViewed } from "./Showcase";
import { Button, textLink } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { labelClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { CatalogState, useCatalog, type Product } from "./catalog";

export function QuantityStepper({
  value,
  onChange,
  max,
  decreaseLabel = "减少数量",
  increaseLabel = "增加数量",
  disabled,
}: {
  value: number;
  onChange: (next: number) => void;
  max: number;
  decreaseLabel?: string;
  increaseLabel?: string;
  disabled?: boolean;
}) {
  const step =
    "grid size-9 place-items-center text-ink-muted transition-colors hover:text-ink disabled:opacity-30";
  return (
    <div className="qty inline-flex items-center rounded-md border border-hairline bg-surface">
      <button
        className={step}
        aria-label={decreaseLabel}
        disabled={disabled || value <= 1}
        onClick={() => onChange(value - 1)}
      >
        <Icon name="minus" className="size-4" />
      </button>
      <b className="tabular w-9 text-center text-sm font-medium">{value}</b>
      <button
        className={step}
        aria-label={increaseLabel}
        disabled={disabled || value >= max}
        onClick={() => onChange(value + 1)}
      >
        <Icon name="plus" className="size-4" />
      </button>
    </div>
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
      navigateApp(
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
      toast("已加入购物车", { href: "/bag", action: "查看购物车" });
    } catch (e) {
      N((e as Error).message);
    } finally {
      B(false);
    }
  }
  useEffect(() => {
    if (p) rememberProduct({ id: p.id, name: p.name, price_cents: p.price_cents });
  }, [p]);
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
      <main className="page-container space-y-4 pt-6 pb-24">
        <CatalogState error={error} retry={retry} />
        <a className={textLink} href="/">
          返回商城
        </a>
      </main>
    );
  const idx = range.indexOf(p.name);
  const scenes = [listening, material];
  const consult = () =>
    contact({
      name: p.name,
      sku: v?.sku,
      variantLabel: v?.label,
      productId: p.id,
    });
  const thumb =
    "size-16 overflow-hidden rounded-md border-2 border-transparent bg-cover bg-center transition-colors aria-pressed:border-ink";
  const cta = "h-12 flex-1 md:h-12";
  return (
    <main className="store pdp page-container pt-4 pb-28 md:pt-6 md:pb-16">
      <div className="bread mb-4 flex flex-wrap items-center gap-1.5 text-xs text-ink-muted">
        <a className="hover:text-ink" href="/">
          商城首页
        </a>
        <span>/</span>
        <a className="hover:text-ink" href={"/?category=" + encodeURIComponent(p.category)}>
          {p.category}
        </a>
        <span>/</span>
        <span className="text-ink">{p.name}</span>
      </div>
      <section className="product-detail grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-12">
        <div className="gallery md:sticky md:top-24">
          <div
            key={picture}
            className="gallery-main group relative overflow-hidden rounded-xl bg-inverse"
            onPointerMove={(event) => {
              const box = event.currentTarget.getBoundingClientRect();
              event.currentTarget.style.setProperty("--zoom-x", ((event.clientX - box.left) / box.width) * 100 + "%");
              event.currentTarget.style.setProperty("--zoom-y", ((event.clientY - box.top) / box.height) * 100 + "%");
            }}
            role="img"
            aria-label={p.name + (picture === 2 ? "材质近景" : picture ? "场景图" : "商品展示图")}
          >
            {picture ? (
              <div
                className="aspect-square origin-[var(--zoom-x,50%)_var(--zoom-y,50%)] bg-cover bg-center transition-transform duration-300 group-hover:scale-150"
                style={{ backgroundImage: "url(" + scenes[picture - 1] + ")" }}
              />
            ) : (
              <Art
                name={p.name}
                className="origin-[var(--zoom-x,50%)_var(--zoom-y,50%)] rounded-none transition-transform duration-300 group-hover:scale-150"
              />
            )}
            <span className="tabular absolute right-3 bottom-3 rounded-xs bg-scrim px-2 py-0.5 text-xs text-white">
              {picture + 1} / {idx === 0 ? 3 : 1}
            </span>
          </div>
          <div className="thumbs mt-3 flex items-center gap-2">
            <button className={thumb} aria-pressed={!picture} onClick={() => P(0)} aria-label="商品主图">
              <Art name={p.name} className="rounded-none" />
            </button>
            {!idx && (
              <button
                aria-pressed={picture === 1}
                className={thumb}
                style={{ backgroundImage: "url(" + listening + ")" }}
                aria-label="场景图"
                onClick={() => P(1)}
              />
            )}
            {!idx && (
              <button
                aria-pressed={picture === 2}
                className={thumb}
                style={{ backgroundImage: "url(" + material + ")" }}
                aria-label="材质近景"
                onClick={() => P(2)}
              />
            )}
            <small className="ml-2 text-xs text-ink-muted">
              {picture === 2 ? "材质近景" : picture === 1 ? "场景图" : "系列示意图，具体以所选规格为准"}
            </small>
          </div>
        </div>
        <div className="pdp-copy">
          <small className="eyebrow text-sm font-medium text-ink-muted">拾物自营 · {p.category}</small>
          <h1 className="mt-1 text-headline md:text-title">{p.name}</h1>
          <p className="pdp-caption mt-1 text-sm text-ink-muted">{captions[idx] || p.category}</p>
          <h2 className="tabular mt-4 text-headline font-semibold">
            {money(v?.price_cents ?? p.price_cents)}
          </h2>
          <hr className="my-5 border-hairline" />
          <p className={labelClass}>选择规格</p>
          <div className="category-bar mt-2 flex flex-wrap gap-2">
            {p.variants?.map((variant, i) => (
              <button
                aria-pressed={selected === i}
                key={variant.sku}
                aria-label={variant.label || variant.sku}
                className="h-10 rounded-md border border-hairline bg-surface px-3.5 text-sm transition-colors hover:border-ink-subtle aria-pressed:border-ink aria-pressed:font-medium aria-pressed:ring-1 aria-pressed:ring-ink"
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
          <p className={cx(labelClass, "mt-5")}>数量</p>
          <div className="amount-row mt-2 flex items-center gap-3">
            <QuantityStepper value={qty} onChange={setQty} max={Math.min(v?.stock || 0, 99)} />
            <small className="tabular text-xs text-ink-muted">当前规格库存 {v?.stock ?? 0} 件</small>
          </div>
          <div className="purchase-cta fixed inset-x-0 bottom-0 z-30 flex items-center gap-2 border-t border-hairline-soft bg-surface p-3 md:static md:mt-6 md:border-0 md:bg-transparent md:p-0">
            <a
              className="mobile-action-link flex w-11 shrink-0 flex-col items-center text-[11px] text-ink-muted md:hidden"
              href="/bag"
            >
              <Icon name="cart" />
              购物车
            </a>
            <button
              className="mobile-action-link flex w-11 shrink-0 flex-col items-center text-[11px] text-ink-muted md:hidden"
              onClick={consult}
            >
              <Icon name="help" />
              客服
            </button>
            <ClickSpark sparkColor="#ff5600" sparkSize={9} sparkRadius={22} sparkCount={9} className="flex flex-1">
              <Button
                variant="secondary"
                className={cta}
                disabled={pending || !v?.stock}
                onClick={() => add("add")}
              >
                加入购物车
              </Button>
            </ClickSpark>
            <Button className={cta} disabled={pending || !v?.stock} onClick={() => add("buy")}>
              立即购买 →
            </Button>
          </div>
          {notice && (
            <p className="bag-notice mt-3 rounded-md bg-success-soft px-3 py-2 text-sm text-success" role="status">
              {notice}
              <a className="font-medium underline-offset-4 hover:underline" href="/bag">
                查看购物车 →
              </a>
            </p>
          )}
          <div className="product-actions mt-4 flex flex-wrap items-center gap-4">
            <Button variant="ghost" size="sm" className="-ml-3" onClick={consult}>
              <Icon name="help" className="size-4" />
              联系客服
            </Button>
            <a className={cx(textLink, "font-normal text-ink-muted")} href="/orders">
              已买过？查看我的订单 →
            </a>
          </div>
          <div className="mt-6 divide-y divide-hairline-soft rounded-lg border border-hairline-soft bg-surface px-4 md:px-5 [&>details]:py-3.5">
            <Disclosure className="shop-info product-specifications" summary="商品信息" open>
              <dl className="grid grid-cols-[5rem_minmax(0,1fr)] gap-x-3 gap-y-2 [&_dd]:text-ink [&_div]:contents">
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
            </Disclosure>
            <Disclosure className="shop-info" summary="交付方式" open>
              <p>本机体验店支持模拟下单、到店自提。订单信息保存在你的会员账号下。</p>
            </Disclosure>
            <Disclosure className="shop-info" summary="退货与售后">
              <p>从已购商品联系拾物客服，可以核对退货期限、整项数量和参考金额。</p>
            </Disclosure>
          </div>
        </div>
      </section>
      <section className="mt-10 md:mt-14">
        <div className="collection-head mb-4 flex items-end justify-between gap-3">
          <h2 className="text-card md:text-headline">也可以看看</h2>
          <a className={textLink} href="/#collection">
            全部商品 →
          </a>
        </div>
        <div className="dept-strip grid grid-cols-3 gap-3 md:gap-4">
          {[1, 2, 3].map((n) => {
            const i = (Math.max(0, idx) + n) % range.length;
            return (
              <a
                key={i}
                href={"/products/" + (83000 + i)}
                className="group overflow-hidden rounded-lg bg-surface"
              >
                <div className="overflow-hidden">
                  <Art
                    name={range[i]}
                    className="rounded-none transition-transform duration-300 group-hover:scale-[1.03]"
                  />
                </div>
                <span className="block truncate p-3 text-sm font-medium">{range[i]}</span>
              </a>
            );
          })}
        </div>
      </section>
      <div className="mt-10 md:mt-14">
        <RecentlyViewed exclude={p.id} />
      </div>
    </main>
  );
}
