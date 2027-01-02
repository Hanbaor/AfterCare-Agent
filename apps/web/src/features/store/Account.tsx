import { useEffect, useState, type FormEvent } from "react";
import { authFetch } from "../../lib/nativeAuth";
import { dateText, money, type Api, type Me, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Field, inputClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { toast } from "../../ui/Toast";
import { AddressSuggestInput } from "./AddressSuggestInput";
import { MemoryPanel } from "./MemoryPanel";
import { RecentlyViewed } from "./RecentlyViewed";
import { shopCover } from "./Store";
import type { Product, ShopSummary } from "./catalog";

type Address = {
  id: string;
  label: string;
  receiver_name: string;
  receiver_phone: string;
  full_address: string;
  is_default: boolean;
};

type AccountReview = {
  id: string;
  product_id: number;
  product_name: string;
  product_image?: string | null;
  rating: number;
  variant_label?: string;
  comment: string;
  verified_purchase: boolean;
  created_at: string;
};

type AccountSummary = {
  owner: string;
  orders: {
    total: number;
    in_progress: number;
    completed: number;
    recent: Row[];
  };
  returns_pending: number;
  tickets_open: number;
  addresses_count: number;
  reviews_count: number;
  reviews: AccountReview[];
  favorites_count: number;
  favorite_products: Product[];
  followed_shops_count: number;
  followed_shops: ShopSummary[];
};

type AccountTab = "overview" | "favorites" | "trials" | "watches" | "reviews" | "addresses" | "memory";

export function Account({
  api,
  me,
  openLogin,
  contact,
  logout,
}: {
  api: Api;
  me: Me | null;
  openLogin: () => void;
  contact: () => void;
  logout: () => void;
}) {
  const [tab, setTab] = useState<AccountTab>("overview");
  const [summary, setSummary] = useState<AccountSummary | null>(null);
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [myTrials, setMyTrials] = useState<Array<{ id: string; store_name: string; store_address: string; amap_nav_url: string; product_id: number; product_name: string; preferred_date: string; time_slot: string; status: string }>>([]);
  const [priceWatches, setPriceWatches] = useState<Array<{ id: string; product_id: number; product_name: string; watch_type: string; target_price_cents: number }>>([]);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [addrDetail, setAddrDetail] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deletePwd, setDeletePwd] = useState("");
  const [deleteMsg, setDeleteMsg] = useState("");
  const [deleteBusy, setDeleteBusy] = useState(false);

  async function deleteAccount(e: React.FormEvent) {
    e.preventDefault();
    if (!deletePwd.trim()) return;
    setDeleteBusy(true);
    setDeleteMsg("");
    try {
      await api("/api/v1/account", { method: "DELETE", body: { password: deletePwd } });
      location.href = "/";
    } catch (err: unknown) {
      setDeleteMsg(err instanceof Error ? err.message : "注销失败，请检查密码");
    } finally {
      setDeleteBusy(false);
    }
  }

  async function loadAll() {
    if (!me || me.role !== "customer") return;
    try {
      const [sum, addr, watchesRes, trialsRes] = await Promise.all([
        api("account/summary").catch(() => null),
        api("shipping/addresses").catch(() => ({ items: [] })),
        api("watches").catch(() => ({ items: [] })),
        api("trials/mine").catch(() => ({ items: [] })),
      ]);
      if (sum) setSummary(sum);
      setAddresses(addr.items || []);
      setPriceWatches(watchesRes?.items || []);
      setMyTrials(trialsRes?.items || []);
    } catch {}
  }

  useEffect(() => {
    void loadAll();
  }, [me?.owner]);

  async function addAddress(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    setBusy(true);
    setMsg("");
    try {
      await api("shipping/addresses", {
        label: String(fd.get("label") || "常用").trim(),
        receiver_name: String(fd.get("receiver_name") || "").trim(),
        receiver_phone: String(fd.get("receiver_phone") || "").trim(),
        detail: addrDetail.trim() || String(fd.get("detail") || "").trim(),
        is_default: true,
      });
      setAddrDetail("");
      setAdding(false);
      toast("收货地址已保存");
      await loadAll();
    } catch (err) {
      setMsg((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function setDefault(id: string) {
    await api(`shipping/addresses/${id}/default`, {});
    toast("已设为默认地址");
    await loadAll();
  }

  async function removeAddress(id: string) {
    await api(`shipping/addresses/${id}/delete`, {});
    toast("已删除地址");
    await loadAll();
  }

  async function cancelTrial(bookingId: string) {
    if (!me) return;
    const r = await authFetch(`/api/trials/${bookingId}/cancel`, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-AfterCare-Context": me.context_tag, "X-CSRF": me.csrf },
    });
    if (r.ok) {
      setMyTrials((prev) => prev.map((t) => (t.id === bookingId ? { ...t, status: "CANCELLED" } : t)));
      toast("已取消该次线下试音预约");
    } else {
      toast("取消预约失败");
    }
  }

  async function removeWatch(productId: number) {
    if (!me) return;
    const r = await authFetch(`/api/watches/${productId}`, {
      method: "DELETE",
      credentials: "same-origin",
      headers: { "X-AfterCare-Context": me.context_tag, "X-CSRF": me.csrf },
    });
    if (r.ok) {
      setPriceWatches((prev) => prev.filter((w) => w.product_id !== productId));
      toast("已取消降价 / 到货提醒");
    } else {
      toast("取消提醒失败");
    }
  }

  async function removeFavorite(target_type: "product" | "shop", target_id: string) {
    await api("account/favorites", { target_type, target_id });
    toast(target_type === "product" ? "已取消收藏" : "已取消关注");
    await loadAll();
  }

  async function deleteReview(productId: number) {
    const res = await authFetch(`/api/catalog/${productId}/reviews/mine`, {
      method: "DELETE",
      credentials: "same-origin",
      headers: me?.csrf ? { "X-CSRF": me.csrf } : {},
    });
    if (res.ok) {
      toast("已删除评价");
      await loadAll();
    }
  }

  if (!me) {
    return (
      <main className="page-container py-14 pb-24">
        <div className={cx(cardClass, "mx-auto max-w-md space-y-5 p-6 text-center")}>
          <span className="mx-auto grid size-14 place-items-center rounded-full bg-canvas text-ink">
            <Icon name="user" className="size-6" />
          </span>
          <div>
            <h1 className="text-lg font-bold text-ink">个人中心</h1>
            <p className="mt-1 text-sm text-ink-muted">登录后查看订单、收藏、评价与收货地址</p>
          </div>
          <div className="flex justify-center gap-2">
            <Button onClick={openLogin}>登录 / 注册</Button>
            <LinkButton href="/" variant="secondary">去逛商城</LinkButton>
          </div>
        </div>
      </main>
    );
  }

  const displayName = me.owner.startsWith("visitor-") ? "体验会员" : me.owner;
  const initials = displayName.slice(0, 2).toUpperCase();
  const favTotal = (summary?.favorites_count || 0) + (summary?.followed_shops_count || 0);
  const defaultAddr = addresses.find((a) => a.is_default) || addresses[0];

  return (
    <main className="page-container py-6 pb-24 md:py-8 md:pb-16">
      <div className="cc-account-layout">
        {/* Left Navigation Sidebar */}
        <aside className="cc-account-sidebar">
          <div className="flex items-center gap-3 border-b border-hairline-soft pb-4">
            <span className="grid size-11 shrink-0 place-items-center rounded-full bg-ink text-xs font-bold text-white">
              {initials}
            </span>
            <div className="min-w-0 flex-1">
              <b className="block truncate text-sm font-semibold text-ink">{displayName}</b>
              <span className="text-xs text-ink-muted">CC Shop 会员</span>
            </div>
          </div>

          <nav className="cc-account-nav scroll-hidden" aria-label="个人中心导航">
            <button type="button" aria-current={tab === "overview" ? "page" : undefined} onClick={() => { setTab("overview"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>个人总览</span>
            </button>
            <a href="/orders">
              <span>我的订单</span>
              {(summary?.orders.total || 0) > 0 && (
                <em className="cc-nav-count">{summary?.orders.total}</em>
              )}
            </a>
            <button type="button" aria-current={tab === "favorites" ? "page" : undefined} onClick={() => { setTab("favorites"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>我的收藏</span>
              {favTotal > 0 && <em className="cc-nav-count">{favTotal}</em>}
            </button>
            <button type="button" aria-current={tab === "trials" ? "page" : undefined} onClick={() => { setTab("trials"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>线下试音预约</span>
              {myTrials.filter((t) => t.status === "CONFIRMED").length > 0 && (
                <em className="cc-nav-count">{myTrials.filter((t) => t.status === "CONFIRMED").length}</em>
              )}
            </button>
            <button type="button" aria-current={tab === "watches" ? "page" : undefined} onClick={() => { setTab("watches"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>降价 / 到货提醒</span>
              {priceWatches.length > 0 && <em className="cc-nav-count">{priceWatches.length}</em>}
            </button>
            <button type="button" aria-current={tab === "reviews" ? "page" : undefined} onClick={() => { setTab("reviews"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>我的评价</span>
              {(summary?.reviews_count || 0) > 0 && <em className="cc-nav-count">{summary?.reviews_count}</em>}
            </button>
            <button type="button" aria-current={tab === "memory" ? "page" : undefined} onClick={() => { setTab("memory"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>AI 记忆画像</span>
            </button>
            <button type="button" aria-current={tab === "addresses" ? "page" : undefined} onClick={() => { setTab("addresses"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
              <span>收货地址</span>
              {addresses.length > 0 && <em className="cc-nav-count">{addresses.length}</em>}
            </button>
            <a href="/returns">
              <span>退货与售后</span>
              {(summary?.returns_pending || 0) > 0 && <em className="cc-nav-badge">{summary?.returns_pending}</em>}
            </a>
            <a href="/support">
              <span>服务工单</span>
              {(summary?.tickets_open || 0) > 0 && <em className="cc-nav-count">{summary?.tickets_open}</em>}
            </a>
          </nav>

          <div className="mt-4 hidden border-t border-hairline-soft pt-3 lg:flex lg:flex-col lg:gap-1.5">
            <Button size="sm" variant="secondary" onClick={contact}>联系客服</Button>
            <Button size="sm" variant="ghost" onClick={logout}>退出登录</Button>
          </div>
        </aside>

        {/* Right Content Area */}
        <div className="min-w-0 space-y-5">
          {tab === "overview" && (
            <>
              {/* 5-Stat Overview Grid */}
              <section className="grid grid-cols-2 gap-3 sm:grid-cols-5">
                <a href="/orders" className="cc-acct-stat">
                  <strong className="tabular">{summary ? summary.orders.total : "…"}</strong>
                  <span>全部订单</span>
                </a>
                <a href="/orders?status=pickup" className="cc-acct-stat">
                  <strong className="tabular">{summary ? summary.orders.in_progress : "…"}</strong>
                  <span>待收货 / 自提</span>
                </a>
                <a href="/orders?status=completed" className="cc-acct-stat">
                  <strong className="tabular">{summary ? summary.orders.completed : "…"}</strong>
                  <span>已完成</span>
                </a>
                <a href="/returns" className="cc-acct-stat">
                  <strong className="tabular">{summary ? summary.returns_pending : "…"}</strong>
                  <span>处理中售后</span>
                </a>
                <button type="button" className="cc-acct-stat col-span-2 sm:col-span-1" onClick={() => { setTab("favorites"); window.scrollTo({ top: 0, behavior: "smooth" }); }}>
                  <strong className="tabular">{summary ? favTotal : "…"}</strong>
                  <span>收藏与关注</span>
                </button>
              </section>

              {/* Recent Orders Card */}
              <section className={cx(cardClass, "overflow-hidden p-0")}>
                <div className="flex items-center justify-between border-b border-hairline-soft px-5 py-3.5">
                  <h2 className="text-base font-semibold text-ink">最近订单</h2>
                  <a href="/orders" className="text-xs font-medium text-ink-muted hover:text-ink">
                    全部订单 ({summary?.orders.total ?? 0}) ›
                  </a>
                </div>
                {!summary ? (<div className="px-5 py-8 text-center text-xs text-ink-muted">正在加载订单…</div>) : summary.orders.recent.length > 0 ? (
                  <div className="divide-y divide-hairline-soft">
                    {summary.orders.recent.map((o) => {
                      const first = (o.items || [])[0];
                      const itemCount = (o.items || []).reduce((n: number, i: Row) => n + (i.quantity || 1), 0);
                      return (
                        <div key={o.order_ref} className="flex flex-wrap items-center gap-4 px-5 py-3.5">
                          <Art name={first?.title || o.order_sn} className="size-14 shrink-0 rounded-md" />
                          <div className="min-w-0 flex-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <b className="truncate text-sm font-medium text-ink">{first?.title || o.order_sn}</b>
                              {itemCount > 1 && <span className="text-xs text-ink-muted">等 {itemCount} 件</span>}
                            </div>
                            <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-ink-muted">
                              <span className="tabular">{o.order_sn}</span>
                              {o.create_time && <span>· {dateText(o.create_time)}</span>}
                            </div>
                          </div>
                          <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:justify-end">
                            <StatusTag tone={toneForStatus(o.status)}>{o.status}</StatusTag>
                            {typeof o.amount_cents === "number" && (
                              <b className="tabular text-sm font-semibold text-ink">{money(o.amount_cents)}</b>
                            )}
                            <LinkButton size="sm" variant="secondary" href={"/orders?detail=" + encodeURIComponent(o.order_ref)}>
                              详情
                            </LinkButton>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="py-10">
                    <EmptyState
                      icon="orders"
                      title="暂无订单"
                      action={<LinkButton size="sm" href="/">去逛商城</LinkButton>}
                    />
                  </div>
                )}
              </section>

              {/* Quick Row: Default Address + Followed Shops */}
              <div className="grid gap-4 md:grid-cols-2">
                <section className={cx(cardClass, "space-y-3 p-5")}>
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-ink">默认收货地址</h2>
                    <button type="button" onClick={() => { setTab("addresses"); window.scrollTo({ top: 0, behavior: "smooth" }); }} className="text-xs text-ink-muted hover:text-ink">
                      管理地址 ›
                    </button>
                  </div>
                  {defaultAddr ? (
                    <div className="space-y-1 text-xs">
                      <div className="flex items-center gap-2 font-medium text-ink">
                        <span>{defaultAddr.receiver_name}</span>
                        <span className="tabular text-ink-muted">{defaultAddr.receiver_phone}</span>
                        <span className="rounded bg-canvas px-1.5 py-0.5 text-[11px] text-ink-muted">{defaultAddr.label}</span>
                      </div>
                      <p className="text-ink-muted">{defaultAddr.full_address}</p>
                    </div>
                  ) : (
                    <p className="text-xs text-ink-muted">暂无收货地址</p>
                  )}
                </section>

                <section className={cx(cardClass, "space-y-3 p-5")}>
                  <div className="flex items-center justify-between">
                    <h2 className="text-sm font-semibold text-ink">关注的琴行</h2>
                    <button type="button" onClick={() => { setTab("favorites"); window.scrollTo({ top: 0, behavior: "smooth" }); }} className="text-xs text-ink-muted hover:text-ink">
                      查看全部 ›
                    </button>
                  </div>
                  {summary?.followed_shops && summary.followed_shops.length > 0 ? (
                    <div className="flex flex-wrap gap-2">
                      {summary.followed_shops.slice(0, 4).map((sh) => (
                        <a
                          key={sh.id}
                          href={"/shops/" + sh.id}
                          className="inline-flex items-center gap-2 rounded-md border border-hairline bg-canvas px-3 py-1.5 text-xs font-medium text-ink hover:border-ink"
                        >
                          <span>{sh.name}</span>
                          <span className="text-ink-muted">›</span>
                        </a>
                      ))}
                    </div>
                  ) : (
                    <p className="text-xs text-ink-muted">暂未关注琴行</p>
                  )}
                </section>
              </div>

              <RecentlyViewed />

              <section className={cx(cardClass, "p-5")}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-sm font-semibold text-ink">账号安全与注销</h2>
                    <p className="mt-0.5 text-xs text-ink-muted">注销后账号将永久停用并清除登录会话。</p>
                  </div>
                  <Button size="sm" variant="ghost" onClick={() => { setDeleteOpen((v) => !v); setDeleteMsg(""); }}>
                    {deleteOpen ? "取消" : "注销账号"}
                  </Button>
                </div>
                {deleteOpen && (
                  <form onSubmit={(e) => void deleteAccount(e)} className="mt-3 flex flex-wrap items-end gap-2 border-t border-hairline-soft pt-3">
                    <div className="min-w-[200px] flex-1">
                      <Field label="输入当前登录密码确认注销">
                        <input
                          type="password"
                          className={inputClass}
                          value={deletePwd}
                          onChange={(e) => setDeletePwd(e.target.value)}
                          placeholder="请输入登录密码"
                          required
                        />
                      </Field>
                    </div>
                    <Button size="sm" variant="danger" type="submit" disabled={deleteBusy}>
                      {deleteBusy ? "处理中…" : "确认注销"}
                    </Button>
                    {deleteMsg && <p className="w-full text-xs text-danger">{deleteMsg}</p>}
                  </form>
                )}
              </section>
            </>
          )}

          {tab === "trials" && (
            <div className="space-y-5">
              {myTrials.length > 0 ? (

                <section className={cx(cardClass, "p-5")}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-base font-semibold text-ink">
                      我的线下试音预约 ({myTrials.filter((t) => t.status === "CONFIRMED").length})
                    </h2>
                    <span className="text-xs text-ink-muted">支持到店前免费取消</span>
                  </div>
                  <ul className="mt-3 divide-y divide-hairline-soft">
                    {myTrials.map((t) => (
                      <li key={t.id} className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm">
                        <div className="space-y-0.5">
                          <a href={"/products/" + t.product_id} className="font-medium text-ink hover:underline">
                            {t.product_name}
                          </a>
                          <p className="text-xs text-ink-muted">
                            {t.store_name} · {t.preferred_date} {t.time_slot}
                            {t.store_address ? ` · ${t.store_address}` : ""}
                          </p>
                        </div>
                        <div className="flex items-center gap-2 text-xs">
                          {t.amap_nav_url && t.status === "CONFIRMED" && (
                            <a href={t.amap_nav_url} target="_blank" rel="noreferrer" className="text-ink underline-offset-4 hover:underline">
                              高德导航 ↗
                            </a>
                          )}
                          <span className="rounded-full bg-canvas px-2.5 py-0.5 text-ink-2">
                            {t.status === "CONFIRMED" ? "已确认" : t.status === "COMPLETED" ? "已核销" : "已取消"}
                          </span>
                          {t.status === "CONFIRMED" && (
                            <Button size="sm" variant="ghost" onClick={() => void cancelTrial(t.id)}>
                              取消预约
                            </Button>
                          )}
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              
              ) : (
                <section className={cx(cardClass, "p-6")}>
                  <EmptyState
                    icon="pickup"
                    title="暂无预约记录"
                    description="在任意乐器详情页点击「预约到店试音」，即可预约合作琴行线下试奏。"
                    action={<LinkButton size="sm" href="/categories">挑选试音器材</LinkButton>}
                  />
                </section>
              )}
            </div>
          )}

          {tab === "watches" && (
            <div className="space-y-5">
              {priceWatches.length > 0 ? (

                <section className={cx(cardClass, "p-5")}>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h2 className="text-base font-semibold text-ink">
                      降价 / 到货提醒订阅 ({priceWatches.length})
                    </h2>
                    <span className="text-xs text-ink-muted">价格或库存变动时自动推送通知</span>
                  </div>
                  <ul className="mt-3 divide-y divide-hairline-soft">
                    {priceWatches.map((w) => (
                      <li key={w.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5 text-sm">
                        <a href={"/products/" + w.product_id} className="font-medium text-ink hover:underline">
                          {w.product_name}
                        </a>
                        <div className="flex items-center gap-3 text-xs">
                          <span className="rounded-full bg-canvas px-2.5 py-0.5 text-ink-2">
                            {w.watch_type === "restock" ? "到货提醒" : "降价提醒"}
                          </span>
                          <Button size="sm" variant="ghost" onClick={() => void removeWatch(w.product_id)}>
                            取消订阅
                          </Button>
                        </div>
                      </li>
                    ))}
                  </ul>
                </section>
              
              ) : (
                <section className={cx(cardClass, "p-6")}>
                  <EmptyState
                    icon="orders"
                    title="暂无降价或到货提醒"
                    description="在商品详情页点击「降价提醒」，价格或现货变动时系统将第一时间通知你。"
                    action={<LinkButton size="sm" href="/categories">浏览现货目录</LinkButton>}
                  />
                </section>
              )}
            </div>
          )}

          {tab === "favorites" && (
            <div className="space-y-5">
              {!summary ? (
                <section className={cx(cardClass, "p-8 text-center text-xs text-ink-muted")}>
                  正在读取收藏与关注…
                </section>
              ) : (
                <>
              <section className={cx(cardClass, "space-y-4 p-5")}>
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold text-ink">
                    收藏的商品 ({summary?.favorites_count ?? 0})
                  </h2>
                  <a href="/categories" className="text-xs text-ink-muted hover:text-ink">去逛更多 ›</a>
                </div>
                {summary?.favorite_products && summary.favorite_products.length > 0 ? (
                  <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                    {summary.favorite_products.map((p) => (
                      <article key={p.id} className="cc-card">
                        <a href={"/products/" + p.id} className="flex flex-1 flex-col">
                          <div className="cc-card-media">
                            <Art name={p.name} src={p.image_url} />
                          </div>
                          <div className="cc-card-body">
                            {p.brand && <span className="cc-card-brand">{p.brand}</span>}
                            <h3 className="cc-card-title">{p.name}</h3>
                            <strong className="cc-card-price mt-auto pt-2">{money(p.price_cents)}</strong>
                          </div>
                        </a>
                        <div className="cc-card-foot flex items-center justify-between gap-3">
                          <a href={"/products/" + p.id}>查看详情</a>
                          <button
                            type="button"
                            className="cc-card-ask"
                            onClick={() => void removeFavorite("product", String(p.id))}
                          >
                            取消收藏
                          </button>
                        </div>
                      </article>
                    ))}
                  </div>
                ) : (
                  <EmptyState icon="category" title="暂无收藏商品" action={<LinkButton size="sm" href="/categories">浏览乐器</LinkButton>} />
                )}
              </section>

              <section className={cx(cardClass, "space-y-4 p-5")}>
                <h2 className="text-base font-semibold text-ink">
                  关注的琴行 ({summary?.followed_shops_count ?? 0})
                </h2>
                {summary?.followed_shops && summary.followed_shops.length > 0 ? (
                  <div className="grid gap-3 sm:grid-cols-2">
                    {summary.followed_shops.map((sh) => (
                      <div key={sh.id} className="flex items-center gap-3 rounded-lg border border-hairline p-3">
                        <img
                          src={shopCover(sh.name)}
                          alt={sh.name}
                          className="size-12 shrink-0 rounded-md object-cover"
                        />
                        <div className="min-w-0 flex-1">
                          <a href={"/shops/" + sh.id} className="block truncate text-sm font-semibold text-ink hover:underline">
                            {sh.name}
                          </a>
                          <span className="text-xs text-ink-muted">{sh.product_count} 款在售</span>
                        </div>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => void removeFavorite("shop", sh.id)}
                        >
                          取消关注
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-sm text-ink-muted">暂未关注任何琴行。</p>
                )}
              </section>
                </>
              )}
            </div>
          )}

          {tab === "reviews" && (
            <section className={cx(cardClass, "overflow-hidden p-0")}>
              <div className="border-b border-hairline-soft px-5 py-3.5">
                <h2 className="text-base font-semibold text-ink">我的评价 ({summary?.reviews_count ?? 0})</h2>
              </div>
              {summary?.reviews && summary.reviews.length > 0 ? (
                <div className="divide-y divide-hairline-soft">
                  {summary.reviews.map((rev) => (
                    <article key={rev.id} className="flex flex-col gap-3 p-4 sm:flex-row sm:items-start">
                      <a href={"/products/" + rev.product_id + "#reviews"} className="flex shrink-0 items-center gap-3 sm:w-52">
                        <Art name={rev.product_name} src={rev.product_image} className="size-14 shrink-0 rounded-md" />
                        <b className="line-clamp-2 text-xs font-medium text-ink hover:underline">{rev.product_name}</b>
                      </a>
                      <div className="min-w-0 flex-1 space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                          <div className="flex items-center gap-2">
                            <span className="text-[#d97706]">{"★".repeat(rev.rating)}{"☆".repeat(5 - rev.rating)}</span>
                            {rev.verified_purchase && (
                              <span className="rounded bg-success-soft px-1.5 py-0.5 text-[11px] font-medium text-success">已购验证</span>
                            )}
                            {rev.variant_label && <span className="text-ink-muted">{rev.variant_label}</span>}
                          </div>
                          <time className="text-ink-subtle">{dateText(rev.created_at)}</time>
                        </div>
                        <p className="text-sm text-ink-2">{rev.comment}</p>
                        <div className="flex items-center gap-3 pt-1 text-xs">
                          <a href={"/products/" + rev.product_id + "#reviews"} className="text-ink-muted hover:text-ink hover:underline">
                            修改评价
                          </a>
                          <button type="button" className="text-ink-muted hover:text-danger" onClick={() => void deleteReview(rev.product_id)}>
                            删除
                          </button>
                        </div>
                      </div>
                    </article>
                  ))}
                </div>
              ) : (
                <div className="py-10">
                  <EmptyState icon="orders" title="暂无已发评价" description="收货后可在订单详情点击「去评价」。" />
                </div>
              )}
            </section>
          )}

          {tab === "memory" && <MemoryPanel api={api} scope="buyer" />}

          {tab === "addresses" && (
            <section className={cx(cardClass, "space-y-4 p-5")}>
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold text-ink">收货地址簿</h2>
                <Button size="sm" variant="secondary" onClick={() => setAdding((v) => !v)}>
                  {adding ? "取消" : "+ 新增地址"}
                </Button>
              </div>
              {msg && <p className="text-xs text-danger">{msg}</p>}
              {adding && (
                <form onSubmit={(e) => void addAddress(e)} className="space-y-3 rounded-lg border border-hairline bg-canvas p-4">
                  <div className="grid gap-3 sm:grid-cols-3">
                    <Field label="标签">
                      <input className={inputClass} name="label" defaultValue="常用" maxLength={16} />
                    </Field>
                    <Field label="收件人">
                      <input className={inputClass} name="receiver_name" required maxLength={50} placeholder="姓名" />
                    </Field>
                    <Field label="联系电话">
                      <input className={inputClass} name="receiver_phone" required maxLength={30} placeholder="手机号" />
                    </Field>
                  </div>
                  <Field label="详细地址">
                    <AddressSuggestInput name="detail" value={addrDetail} onChange={setAddrDetail} required />
                  </Field>
                  <Button size="sm" type="submit" disabled={busy}>
                    {busy ? "保存中…" : "保存地址"}
                  </Button>
                </form>
              )}
              {addresses.length ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  {addresses.map((a) => (
                    <div key={a.id} className="flex flex-col justify-between gap-3 rounded-lg border border-hairline bg-canvas/50 p-4 text-sm">
                      <div>
                        <div className="flex flex-wrap items-center gap-2 font-medium text-ink">
                          <span>{a.receiver_name}</span>
                          <span className="tabular text-xs text-ink-muted">{a.receiver_phone}</span>
                          <span className="rounded bg-surface px-1.5 py-0.5 text-[11px] text-ink-muted">{a.label}</span>
                          {a.is_default && <span className="rounded bg-ink px-1.5 py-0.5 text-[11px] text-white">默认</span>}
                        </div>
                        <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{a.full_address}</p>
                      </div>
                      <div className="flex items-center gap-3 border-t border-hairline-soft pt-2 text-xs">
                        {!a.is_default && (
                          <button type="button" className="text-ink-muted hover:text-ink" onClick={() => void setDefault(a.id)}>
                            设为默认
                          </button>
                        )}
                        <button type="button" className="text-ink-muted hover:text-danger" onClick={() => void removeAddress(a.id)}>
                          删除
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-ink-muted">暂无收货地址</p>
              )}
            </section>
          )}
        </div>
      </div>
    </main>
  );
}
