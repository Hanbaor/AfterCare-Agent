import { useEffect, useState } from "react";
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
        ...image,
        label: index ? `细节实拍 ${index + 1}` : "商品主图",
        caption: "CC Shop 棚拍与商家实拍图库",
        ratio: Math.max(1, Math.min(2, image.width / image.height)),
      }))
    : [
        {
          id: "main",
          label: "商品主图",
          url: undefined,
          thumbnail_url: undefined,
          caption: "CC Shop 工作室棚拍主图",
        },
      ];
  const current = photos[selected] ?? photos[0];
  const ratio = "ratio" in current ? current.ratio : undefined;
  return (
    <div className="gallery md:sticky md:top-24">
      <div
        key={current.id}
        className="gallery-main group relative overflow-hidden rounded-xl border border-hairline-soft bg-[#f5f3ee]"
        style={ratio ? { aspectRatio: ratio } : undefined}
        onPointerMove={(event) => {
          const box = event.currentTarget.getBoundingClientRect();
          event.currentTarget.style.setProperty(
            "--zoom-x",
            ((event.clientX - box.left) / box.width) * 100 + "%",
          );
          event.currentTarget.style.setProperty(
            "--zoom-y",
            ((event.clientY - box.top) / box.height) * 100 + "%",
          );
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
  const [selected, S] = useState<string>();
  const [qty, setQty] = useState(1);
  const [notice, N] = useState("");
  const [pending, B] = useState(false);
  const [choice, choose] = useState<"" | "add" | "buy">("");

  const variants = p?.variants || [];
  const v =
    variants.find((variant) => variant.sku === selected) ??
    variants.find((variant) => variant.stock > 0 && variant.price_cents != null) ??
    variants[0];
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
        "/checkout?" + new URLSearchParams({ sku: v.sku, quantity: String(qty) }),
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
    if (p)
      rememberProduct({
        id: p.id,
        name: p.name,
        price_cents: p.price_cents,
        image_url: p.image_url,
      });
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
        <a
          className="hover:text-ink"
          href={"/categories?category=" + encodeURIComponent(p.category)}
        >
          {p.category}
        </a>
        <span>/</span>
        <span className="text-ink">{p.name}</span>
      </div>

      <section className="product-detail grid grid-cols-1 items-start gap-6 md:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:gap-12">
        <ProductGallery key={p.id} product={p} />
        <div className="pdp-copy">
          <div className="flex flex-wrap items-center gap-2 text-xs font-medium text-ink-muted">
            {p.brand && <span className="rounded bg-canvas px-2 py-0.5 text-ink">{p.brand}</span>}
            <span>{p.category}</span>
            {p.seller && (
              <>
                <span>·</span>
                <a className={textLink} href={"/shops/" + p.seller.id}>
                  {p.seller.name} ›
                </a>
              </>
            )}
          </div>
          <h1 className="mt-2 text-headline md:text-title">{p.name}</h1>
          <p className="pdp-caption mt-2 text-sm leading-relaxed text-ink-muted">
            {p.description || captions[idx] || p.summary || p.category}
          </p>
          <div className="mt-4 flex items-baseline gap-3">
            <h2 className="tabular text-headline font-semibold" aria-live="polite">
              {money(v ? v.price_cents : p.price_cents)}
            </h2>
            <span className="text-xs text-ink-muted">
              {v && v.stock > 0 ? `现货 · 剩余 ${v.stock} 件` : "暂时缺货"}
            </span>
          </div>

          <div className="cc-guarantee-strip mt-4">
            <span>出货前技师调校质检</span>
            <span>防震加固专业包装</span>
            <span>7 天试音退换保障</span>
            <span>认证乐器行直供</span>
          </div>

          <hr className="my-5 border-hairline" />
          <p className={labelClass}>选择配置 / 规格</p>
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
                <small className="tabular">
                  {variant.stock ? money(variant.price_cents) : "暂时缺货"}
                </small>
              </button>
            ))}
          </div>

          <p className={cx(labelClass, "mt-5")}>购买数量</p>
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
            <ClickSpark sparkColor="#a84424" sparkSize={9} sparkRadius={22} sparkCount={9} className="flex flex-1">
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
              <a className="ml-2 font-medium underline-offset-4 hover:underline" href="/bag">
                查看购物车 →
              </a>
            </p>
          )}

          {p.seller && (
            <div className="cc-pdp-shop mt-5">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <b className="text-sm">{p.seller.name}</b>
                  {p.seller.agent_enabled && <span className="cc-agent-pill">AI 售后协同</span>}
                </div>
                {p.seller.note && <p className="mt-1 text-xs text-ink-muted">{p.seller.note}</p>}
              </div>
              <a className={cx(textLink, "shrink-0 text-xs font-medium")} href={"/shops/" + p.seller.id}>
                进店逛逛 →
              </a>
            </div>
          )}

          <div className="product-actions mt-4 flex flex-wrap items-center gap-4">
            <Button variant="ghost" size="sm" className="-ml-3" onClick={consult}>
              <Icon name="help" className="size-4" />
              咨询选琴与售后
            </Button>
            <a className={textLink + " text-xs"} href="/policy">
              查看乐器售后政策 →
            </a>
          </div>

          <div className="mt-6 space-y-2 border-t border-hairline pt-4">
            {p.specifications && p.specifications.length > 0 && (
              <Disclosure className="shop-info" summary="详细参数配置" open>
                <dl className="cc-spec-table">
                  {p.specifications.map((spec) => (
                    <div key={spec.name}>
                      <dt>{spec.name}</dt>
                      <dd>{spec.value}</dd>
                    </div>
                  ))}
                </dl>
              </Disclosure>
            )}
            <Disclosure className="shop-info" summary="交付与调校备货说明" open>
              <p className="text-sm leading-relaxed text-ink-muted">
                下单后由对应乐器行技师完成出货前琴颈/弦距/通电质检并登记备货；支持各店备齐后到店试音自提，跨店订单可在订单详情按店铺实时查看备货进度。
              </p>
            </Disclosure>
            <Disclosure className="shop-info" summary="7 天试音与售后保障">
              <p className="text-sm leading-relaxed text-ink-muted">
                确认收货或提货后 7 天内，保持乐器外观无明显磕碰划痕、原装琴箱及附件齐全即可在线发起退货审核；已拆封上弦的琴弦、护理油等消耗品非质量问题不支持无理由退换。
              </p>
            </Disclosure>
          </div>
        </div>
      </section>
      <RecentlyViewed exclude={p.id} />
    </main>
  );
}
