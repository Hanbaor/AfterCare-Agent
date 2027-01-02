import { GearKGPanel } from "./GearKGPanel";
import { TrialBookingModal } from "./TrialBookingModal";
import { toggleCompareId, useCompareIds } from "./CompareTray";
import { useEffect, useState } from "react";
import type { Basket } from "./Bag";
import { QuantityStepper } from "./QuantityStepper";
import { authFetch } from "../../lib/nativeAuth";
import { money, type Api, type Contact, type Enquiry, type Me } from "../../lib/types";
import { Art, captions, range } from "../../ui/Art";
import { hapticTap, shareLink } from "../../lib/nativeBridge";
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
        label: index === 0 ? "商品主图" : index === 1 ? "工艺细节" : `角度实拍 ${index + 1}`,
        ratio: Math.max(1, Math.min(2, image.width / image.height)),
      }))
    : [
        {
          id: "main",
          label: "商品主图",
          url: undefined,
          thumbnail_url: undefined,
        },
      ];
  const current = photos[selected] ?? photos[0];
  const ratio = "ratio" in current ? current.ratio : undefined;
  return (
    <div className="gallery md:sticky md:top-24">
      <div
        key={current.id}
        className="gallery-main group relative overflow-hidden rounded-2xl bg-[#f4f1eb]"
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
          <span className="tabular absolute right-3.5 bottom-3.5 rounded-full bg-ink/75 px-2.5 py-1 text-[11px] font-medium text-white backdrop-blur">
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
              className="size-16 shrink-0 overflow-hidden rounded-xl bg-[#f4f1eb] ring-2 ring-transparent transition-all hover:opacity-90 aria-pressed:ring-ink md:size-20"
            >
              <Art name={product.name} src={image.thumbnail_url} className="rounded-none" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}



function ToneSamplePlayer({ label, src }: { label: string; src: string }) {
  const [playing, setPlaying] = useState(false);
  const [audioEl, setAudioEl] = useState<HTMLAudioElement | null>(null);
  useEffect(() => {
    return () => {
      if (audioEl) audioEl.pause();
    };
  }, [audioEl]);
  function toggle() {
    if (playing && audioEl) {
      audioEl.pause();
      setPlaying(false);
      return;
    }
    const el = audioEl && audioEl.src.endsWith(src) ? audioEl : new Audio(src);
    el.onended = () => setPlaying(false);
    setAudioEl(el);
    el.currentTime = 0;
    void el.play().then(() => setPlaying(true)).catch(() => setPlaying(false));
  }
  return (
    <div className="flex items-center justify-between gap-3 rounded-xl border border-[#ece9e2] bg-[#faf9f6] px-4 py-2.5">
      <div className="min-w-0">
        <span className="block text-xs font-semibold text-ink">{label}</span>
        <span className="block text-[11px] text-ink-muted">录音室参考音色片段</span>
      </div>
      <button
        type="button"
        onClick={toggle}
        className="inline-flex h-8 shrink-0 items-center gap-1.5 rounded-full bg-ink px-3.5 text-xs font-medium text-white transition-opacity hover:opacity-90"
      >
        <span>{playing ? "■ 停止" : "▶ 试听"}</span>
      </button>
    </div>
  );
}

function resolveToneSample(name: string, category: string): { label: string; src: string } | null {
  if (/琴包|吉他架|支架|背带|调湿|护理油|松香|耳罩|防喷罩|变调夹|调音器|调音表|音频线|连接线/.test(name)) {
    return null;
  }
  if (/电吉他|Stratocaster|Telecaster|Les Paul|SG|PRS|Ibanez|效果器|混响|过载|BigSky|Strymon|Boss|Line 6|贝斯|Bass/i.test(name)) {
    return { label: "音色试听 · 电吉他", src: "/samples/electric_guitar.wav" };
  }
  if (/民谣|古典|尤克里里|Martin|Taylor|Cordoba|Alhambra|吉他|琴弦/i.test(name)) {
    return { label: "音色试听 · 原声吉他", src: "/samples/acoustic_guitar.wav" };
  }
  if (/电钢琴|钢琴|舞台电钢|Nord|CP88|FP-|P-225/i.test(name)) {
    return { label: "音色试听 · 电钢琴", src: "/samples/digital_piano.wav" };
  }
  if (/合成器|Minilogue|Moog|Sequential|Prophet|MiniFreak|MIDI|键盘/i.test(name) || category === "键盘与合成器") {
    return { label: "音色试听 · 合成器", src: "/samples/analog_synth.wav" };
  }
  if (/提琴|Eastman|V5SC|弦乐/i.test(name)) {
    return { label: "音色试听 · 弦乐", src: "/samples/violin_bow.wav" };
  }
  if (/鼓|镲|Roland TD|DTX|Pearl|Zildjian|Meinl/i.test(name) || category === "管弦与打击乐") {
    return { label: "音色试听 · 打击乐", src: "/samples/drum_groove.wav" };
  }
  return null;
}

type ReviewItem = {
  id: string;
  author: string;
  is_mine: boolean;
  rating: number;
  variant_label: string;
  comment: string;
  verified_purchase: boolean;
  created_at: string | null;
};

type ReviewBundle = {
  average_rating: number | null;
  review_count: number;
  can_review: boolean;
  my_review: ReviewItem | null;
  items: ReviewItem[];
};

function ProductReviews({ productId, variantLabel }: { productId: number; variantLabel?: string }) {
  const [data, setData] = useState<ReviewBundle | null>(null);
  const [rating, setRating] = useState(5);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState("");

  async function load() {
    try {
      const res = await authFetch(`/api/catalog/${productId}/reviews`, { credentials: "same-origin" });
      if (!res.ok) return;
      const body: ReviewBundle = await res.json();
      setData(body);
      if (body.my_review) {
        setRating(body.my_review.rating);
        setComment(body.my_review.comment);
      }
    } catch {}
  }

  useEffect(() => {
    void load();
  }, [productId]);

  async function submitReview(e: React.FormEvent) {
    e.preventDefault();
    if (!comment.trim()) return;
    setBusy(true);
    setFeedback("");
    try {
      const meRes = await authFetch("/api/me", { credentials: "same-origin" });
      const me = meRes.ok ? await meRes.json() : null;
      const res = await authFetch(`/api/catalog/${productId}/reviews`, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          ...(me?.csrf ? { "X-CSRF": me.csrf } : {}),
        },
        body: JSON.stringify({
          rating,
          comment: comment.trim(),
          variant_label: variantLabel || "",
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "提交评价失败");
      }
      setFeedback("已发布");
      await load();
    } catch (err) {
      setFeedback((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteReview() {
    setBusy(true);
    setFeedback("");
    try {
      const meRes = await authFetch("/api/me", { credentials: "same-origin" });
      const me = meRes.ok ? await meRes.json() : null;
      const res = await authFetch(`/api/catalog/${productId}/reviews/mine`, {
        method: "DELETE",
        credentials: "same-origin",
        headers: me?.csrf ? { "X-CSRF": me.csrf } : {},
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || "删除评价失败");
      }
      setComment("");
      setRating(5);
      setFeedback("已删除你的评价。");
      await load();
    } catch (err) {
      setFeedback((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section id="reviews" className="mt-10 scroll-mt-20 border-t border-hairline pt-8" aria-label="乐手评价">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div className="flex items-baseline gap-3">
          <h2 className="text-lg font-bold text-ink">乐手评价</h2>
          {data && data.review_count > 0 ? (
            <span className="tabular text-sm text-ink-2">
              <b className="text-ink">★ {data.average_rating?.toFixed(1)}</b> · {data.review_count} 条评价
            </span>
          ) : data ? (
            <span className="text-sm text-ink-muted">暂无评价</span>
          ) : null}
        </div>
        {data && !data.can_review && (
          <span className="text-xs text-ink-muted">登录后可评价</span>
        )}
      </div>

      {data?.can_review && (
        <form onSubmit={(e) => void submitReview(e)} className="mt-4 space-y-3 rounded-lg border border-hairline bg-surface p-4">
          <div className="flex flex-wrap items-center gap-3 text-sm">
            <span className="font-medium text-ink">{data.my_review ? "更新我的评价" : "写一条乐器评价"}</span>
            <div className="flex items-center gap-1" role="radiogroup" aria-label="评分">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setRating(star)}
                  aria-label={`${star} 星`}
                  className={cx(
                    "px-1 text-base leading-none",
                    star <= rating ? "text-[#d97706]" : "text-ink-subtle",
                  )}
                >
                  ★
                </button>
              ))}
              <span className="ml-1 text-xs text-ink-muted">{rating}.0 分</span>
            </div>
          </div>
          <textarea
            className="w-full rounded-md border border-hairline bg-canvas px-3 py-2 text-sm text-ink focus:border-ink focus:outline-none"
            rows={4}
            minLength={2}
            maxLength={500}
            required
            placeholder="写下使用体验…"
            value={comment}
            onChange={(e) => setComment(e.target.value)}
          />
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs text-ink-muted">{feedback}</span>
            <div className="flex items-center gap-2">
              {data.my_review && (
                <Button size="sm" type="button" variant="ghost" disabled={busy} onClick={() => void deleteReview()}>
                  删除评价
                </Button>
              )}
              <Button size="sm" type="submit" disabled={busy}>
                {busy ? "提交中…" : data.my_review ? "保存修改" : "发布评价"}
              </Button>
            </div>
          </div>
        </form>
      )}

      {data && data.items.length > 0 && (
        <ul className="mt-4 divide-y divide-hairline-soft rounded-lg border border-hairline bg-surface">
          {data.items.map((item) => (
            <li key={item.id} className="space-y-1.5 p-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs text-[#d97706]" aria-label={`${item.rating} 星`}>
                    {"★".repeat(item.rating)}{"☆".repeat(5 - item.rating)}
                  </span>
                  <strong className="font-medium text-ink">{item.author}</strong>
                  {item.verified_purchase && (
                    <span className="rounded bg-success-soft px-1.5 py-0.5 text-[11px] font-medium text-success">
                      已购验证
                    </span>
                  )}
                  {item.variant_label && (
                    <span className="text-xs text-ink-muted">{item.variant_label}</span>
                  )}
                </div>
                {item.created_at && (
                  <time className="tabular text-xs text-ink-subtle">
                    {new Date(item.created_at).toLocaleDateString("zh-CN")}
                  </time>
                )}
              </div>
              <p className="leading-relaxed text-ink-2">{item.comment}</p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}


function SimilarInstruments({ product }: { product: Product }) {
  const [items, setItems] = useState<Product[]>([]);
  useEffect(() => {
    let active = true;
    authFetch(
      "/api/catalog/semantic-search?" +
        new URLSearchParams({ q: `${product.brand || ""} ${product.name}`, limit: "6" }),
    )
      .then((r) => (r.ok ? r.json() : { items: [] }))
      .then((d) => {
        if (!active) return;
        const list = ((d.items || []) as Product[]).filter((x) => x.id !== product.id).slice(0, 4);
        setItems(list);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [product.id, product.name, product.brand]);
  if (!items.length) return null;
  return (
    <section className="mt-10 mb-8 border-t border-hairline pt-8" aria-label="同类乐器推荐">
      <div className="mb-4 flex items-baseline justify-between">
        <h2 className="text-lg font-bold text-ink">同类乐器推荐</h2>
        <a
          href={"/categories?category=" + encodeURIComponent(product.category)}
          className="text-xs font-medium text-ink-muted hover:text-ink"
        >
          更多 {product.category} ›
        </a>
      </div>
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {items.map((item) => (
          <a key={item.id} href={"/products/" + item.id} className="group block">
            <div className="aspect-square overflow-hidden rounded-xl bg-[#f4f1eb]">
              <Art
                name={item.name}
                src={item.image_url}
                className="rounded-none transition-transform duration-300 group-hover:scale-105"
              />
            </div>
            <div className="pt-2.5">
              {item.brand && <span className="block text-[11px] text-ink-muted">{item.brand}</span>}
              <h3 className="mt-0.5 line-clamp-2 text-sm font-medium text-ink">{item.name}</h3>
              <strong className="tabular mt-1 block text-sm font-bold text-ink">{money(item.price_cents)}</strong>
            </div>
          </a>
        ))}
      </div>
    </section>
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
  const [savedFav, setSavedFav] = useState(false);
  const [favBusy, setFavBusy] = useState(false);
  const [watched, setWatched] = useState(false);
  const [watchBusy, setWatchBusy] = useState(false);
  const [trialOpen, setTrialOpen] = useState(false);
  const compareIds = useCompareIds();
  const inCompare = compareIds.includes(Number(id));

  useEffect(() => {
    if (!me || me.role !== "customer") {
      setSavedFav(false);
      return;
    }
    authFetch("/api/account/favorites", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && Array.isArray(d.product_ids)) setSavedFav(d.product_ids.includes(id));
      })
      .catch(() => {});
  }, [id, me?.owner]);

  useEffect(() => {
    if (!me || me.role !== "customer") {
      setWatched(false);
      return;
    }
    authFetch("/api/watches", { credentials: "same-origin" })
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => {
        if (d && Array.isArray(d.items)) {
          setWatched(d.items.some((it: { product_id: number }) => String(it.product_id) === String(id)));
        }
      })
      .catch(() => {});
  }, [id, me?.owner]);

  function toggleCompare() {
    if (!p) return;
    const added = toggleCompareId(Number(id));
    if (added) {
      toast("已加入对比清单");
    } else if (compareIds.includes(Number(id))) {
      toast("已移出对比清单");
    }
  }

  async function toggleWatch() {
    if (!me || me.role !== "customer") {
      openLogin();
      return;
    }
    setWatchBusy(true);
    try {
      if (watched) {
        const r = await authFetch(`/api/watches/${id}`, { method: "DELETE", credentials: "same-origin", headers: { "X-AfterCare-Context": me.context_tag, "X-CSRF": me.csrf } });
        if (!r.ok) throw new Error("取消提醒失败");
        setWatched(false);
        toast("已取消降价 / 到货提醒");
      } else {
        const r = await authFetch("/api/watches", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json", "X-AfterCare-Context": me.context_tag, "X-CSRF": me.csrf },
          body: JSON.stringify({
            product_id: Number(id),
            product_name: p?.name || "",
            watch_type: p?.variants?.length && p.variants.every((v) => v.stock <= 0) ? "restock" : "price_drop",
            target_price_cents: p?.price_cents ?? 0,
          }),
        });
        if (!r.ok) throw new Error("订阅失败");
        setWatched(true);
        toast("已开启降价 / 到货提醒");
      }
    } catch (e) {
      toast((e as Error).message || "操作失败");
    } finally {
      setWatchBusy(false);
    }
  }

  async function toggleFav() {
    if (!me || me.role !== "customer") {
      openLogin();
      return;
    }
    setFavBusy(true);
    try {
      const res = await api("account/favorites", { target_type: "product", target_id: String(id) });
      setSavedFav(Boolean(res.saved));
      toast(res.saved ? "已加入收藏" : "已取消收藏");
    } catch (e) {
      toast((e as Error).message || "操作失败");
    } finally {
      setFavBusy(false);
    }
  }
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
                <span className="hidden sm:inline">·</span>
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
          {(() => {
            const tone = resolveToneSample(p.name, p.category);
            return tone ? (
              <div className="mt-3">
                <ToneSamplePlayer label={tone.label} src={tone.src} />
              </div>
            ) : null;
          })()}
          <div className="mt-4 flex items-baseline gap-3">
            <h2 className="tabular text-headline font-semibold" aria-live="polite">
              {money(v ? v.price_cents : p.price_cents)}
            </h2>
            <span className="text-xs text-ink-muted">
              {v && v.stock > 0 ? `现货 · 剩余 ${v.stock} 件` : "暂时缺货"}
            </span>
          </div>

          <div className="cc-guarantee-strip mt-4">
            <span>技师调校</span>
            <span>防震包装</span>
            <span>7 天退换</span>
            <span>正品直供</span>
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
            <Button
              variant="secondary"
              className={cta}
              disabled={pending || !buyable}
              onClick={() => add("add")}
            >
              加入购物车
            </Button>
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
              <b className="min-w-0 truncate text-sm">{p.seller.name}</b>
              <a className={cx(textLink, "shrink-0 text-xs font-medium")} href={"/shops/" + p.seller.id}>
                进店 ›
              </a>
            </div>
          )}

          <div className="product-actions mt-4 flex flex-wrap items-center gap-4">
            <Button variant="ghost" size="sm" className="-ml-3" disabled={favBusy} onClick={() => void toggleFav()}>
              <span>{savedFav ? "★ 已收藏" : "☆ 收藏"}</span>
            </Button>
            <Button variant="ghost" size="sm" disabled={watchBusy} onClick={() => void toggleWatch()}>
              <span>{watched ? "✓ 已设提醒" : "降价/到货提醒"}</span>
            </Button>
            <Button variant="ghost" size="sm" onClick={toggleCompare}>
              <span>{inCompare ? "✓ 已选对比" : "+ 加入对比"}</span>
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                if (!me || me.role !== "customer") {
                  openLogin();
                  return;
                }
                setTrialOpen(true);
              }}
            >
              <span>预约到店试音</span>
            </Button>
            <Button variant="ghost" size="sm" onClick={consult}>
              <Icon name="help" className="size-4" />
              咨询客服
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={async () => {
                hapticTap("LIGHT");
                const mode = await shareLink({
                  title: `${p.name} · CC Shop`,
                  text: `${p.brand || "CC Shop"} ${p.name}`,
                  url: location.href,
                });
                if (mode === "clipboard") toast("商品链接已复制，可直接分享给乐友");
              }}
            >
              分享
            </Button>
            <a className={textLink + " text-xs"} href="/policy">
              售后政策 ›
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
            <Disclosure className="shop-info" summary="配送与运费">
              <ul className="space-y-1 text-sm text-ink-muted">
                <li>· 顺丰防震：满 ¥299 包邮（未满 ¥15），2–3 天</li>
                <li>· 木架专运：满 ¥5,000 包邮（未满 ¥38），2–4 天</li>
                <li>· 到店自提：免运费，备货后可取</li>
              </ul>
            </Disclosure>
            <Disclosure className="shop-info" summary="售后保障">
              <p className="text-sm text-ink-muted">
                签收后 7 天内完好支持退换；已拆封琴弦、护理油等耗材不支持无理由退换。
              </p>
            </Disclosure>
          </div>
        </div>
      </section>
      <ProductReviews productId={p.id} variantLabel={v?.label} />
      <GearKGPanel productId={Number(id)} />
      <SimilarInstruments product={p} />
      <RecentlyViewed exclude={p.id} />
          <TrialBookingModal
        open={trialOpen}
        onClose={() => setTrialOpen(false)}
        me={me}
        productId={Number(id)}
        productName={p.name}
        storeId={p.seller?.id}
        storeName={p.seller?.name}
      />
    </main>
  );
}
