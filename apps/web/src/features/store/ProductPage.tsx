import { useEffect, useState } from "react";
import listening from "../../media/listening.webp";
import material from "../../media/material.webp";
import type { Basket } from "./Bag";
import { QuantityStepper } from "./QuantityStepper";
import { money, type Api, type Contact, type Enquiry, type Me } from "../../lib/types";
import { Art, captions, range } from "../../ui/Art";
import ClickSpark from "../../ui/reactbits/ClickSpark";
import { toast } from "../../ui/Toast";
import { rememberProduct, RecentlyViewed } from "./RecentlyViewed";
import { Button, textLink } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { labelClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { CatalogState, useCatalog, type Product } from "./catalog";

function ProductGallery({ product }: { product: Product }) {
  const [selected, select] = useState(0);
  const photos = product.images?.length
    ? product.images.map((image, index) => ({
        ...image, label: index ? `商品图 ${index + 1}` : "商品主图", caption: "商家提供",
        ratio: Math.max(1, Math.min(2, image.width / image.height)),
      }))
    : [
        {
          id: "main", label: "商品主图", url: undefined, thumbnail_url: undefined,
          caption: product.image_source ? "同系列实拍" : "品类示意图",
        },
        ...(product.name === range[0] ? [
          { id: "scene", label: "场景图", caption: "场景图", url: listening, thumbnail_url: listening },
          { id: "material", label: "材质近景", caption: "材质近景", url: material, thumbnail_url: material },
        ] : []),
      ];
  const current = photos[selected] ?? photos[0];
  const ratio = "ratio" in current ? current.ratio : undefined;
  return (
    <div className="gallery md:sticky md:top-24">
      <div
        key={current.id}
        className="gallery-main group relative overflow-hidden rounded-xl bg-inverse"
        style={ratio ? { aspectRatio: ratio } : undefined}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          event.currentTarget.style.setProperty("--zoom-x", ((event.clientX - box.left) / box.width) * 100 + "%");
          event.currentTarget.style.setProperty("--zoom-y", ((event.clientY - box.top) / box.height) * 100 + "%");
        }}
        role="img"
        aria-label={product.name + " · " + current.label}
      >
        <Art
          name={product.name}
          src={current.url}
          eager
          className={cx(
            "origin-[var(--zoom-x,50%)_var(--zoom-y,50%)] rounded-none transition-transform duration-300 group-hover:scale-150",
            !!ratio && "absolute inset-0 h-full aspect-auto!",
          )}
        />
        {photos.length > 1 && (
          <span className="tabular absolute right-3 bottom-3 rounded-xs bg-scrim px-2 py-0.5 text-xs text-white">
            {selected + 1} / {photos.length}
          </span>
        )}
      </div>
      {photos.length > 1 && (
        <div className="thumbs mt-3 flex items-center gap-2 overflow-x-auto">
          {photos.map((image, index) => (
            <button
              type="button"
              key={image.id}
              aria-pressed={current.id === image.id}
              aria-label={image.label}
              onClick={() => select(index)}
              className="size-14 shrink-0 overflow-hidden rounded-md border-2 border-transparent transition-colors aria-pressed:border-ink md:size-16"
            >
              <Art name={product.name} src={image.thumbnail_url} className="rounded-none" />
            </button>
          ))}
        </div>
      )}
      <small className="mt-2 block text-xs text-ink-muted">{current.caption}</small>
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
  const [selected, S] = useState<string>(),
    [qty, setQty] = useState(1),
    [notice, N] = useState(""),
    [pending, B] = useState(false),
    [choice, choose] = useState<"" | "add" | "buy">("");
  const variants = p?.variants || [];
  const v = variants.find((variant) => variant.sku === selected)
    ?? variants.find((variant) => variant.stock > 0 && variant.price_cents != null)
    ?? variants[0];
  const buyable = Boolean(v?.stock && v.price_cents != null);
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
      location.assign(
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
    if (p) rememberProduct({ id: p.id, name: p.name, price_cents: p.price_cents, image_url: p.image_url });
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
  const consult = () =>
    contact({
      name: p.name,
      sku: v?.sku,
      variantLabel: v?.label,
      productId: p.id,
    });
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
        <ProductGallery key={p.id} product={p} />
        <div className="pdp-copy">
          <small className="eyebrow text-sm font-medium text-ink-muted">
            {p.seller ? <a className={textLink} href={"/shops/" + p.seller.id}>{p.seller.name} ›</a> : "拾物自营"} · {p.category}
          </small>
          <h1 className="mt-1 text-headline md:text-title">{p.name}</h1>
          <p className="pdp-caption mt-1 text-sm text-ink-muted">{captions[idx] || p.category}</p>
          <h2 className="tabular mt-4 text-headline font-semibold" aria-live="polite">
            {money(v ? v.price_cents : p.price_cents)}
          </h2>
          {p.source && <p className="mt-1 text-xs text-ink-muted">
            {p.images?.length ? "价格和库存为演示数据。" : p.image_source ? "价格和库存为演示数据，图片为同系列实拍。" : "价格和库存为演示数据，商品图片为品类示意。"}
          </p>}
          <hr className="my-5 border-hairline" />
          <p className={labelClass}>选择规格</p>
          <div className="category-bar mt-2 flex flex-wrap gap-2">
            {variants.map((variant) => (
              <button
                aria-pressed={v?.sku === variant.sku}
                key={variant.sku}
                aria-label={variant.label || variant.sku}
                className="buy-variant rounded-md border border-hairline bg-surface px-3.5 text-sm transition-colors hover:border-ink-subtle aria-pressed:border-ink aria-pressed:font-medium aria-pressed:ring-1 aria-pressed:ring-ink"
                onClick={() => {
                  S(variant.sku);
                  setQty(1);
                  N("");
                }}
              >
                {variant.label || variant.sku}
                <small className="tabular">{variant.stock ? money(variant.price_cents) : "暂时缺货"}</small>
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
                disabled={pending || !buyable}
                onClick={() => add("add")}
              >
                加入购物车
              </Button>
            </ClickSpark>
            <Button className={cta} disabled={pending || !buyable} onClick={() => add("buy")}>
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
              {p.source && <div className="mt-3 flex flex-wrap gap-x-4 gap-y-2 text-sm">
                <a className={textLink} href={p.source} target="_blank" rel="noreferrer">品牌公开规格 ↗</a>
                {p.market_source && <a className={textLink} href={p.market_source} target="_blank" rel="noreferrer">公开商品页 ↗</a>}
                {!p.images?.length && p.image_source && <a className={textLink} href={p.image_source} target="_blank" rel="noreferrer">实拍图来源 ↗</a>}
              </div>}
            </Disclosure>
            <Disclosure className="shop-info" summary="交付方式" open>
              <p>体验店支持模拟下单、到店自提。订单信息保存在你的会员账号下。</p>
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
