import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from "react";
import type { Basket } from "../features/store/Bag";
import { Store } from "../features/store/Store";
import { authFetch, isNativeShell, nativeLogin, nativeLogout } from "../lib/nativeAuth";
import type { Api, Enquiry, Me } from "../lib/types";
import { Button, LinkButton, textLink } from "../ui/Button";
import { cardClass } from "../ui/Card";
import { cx } from "../ui/cx";
import { Modal } from "../ui/Modal";
import { ErrorState, LoadingState } from "../ui/States";
import { LoginForm } from "./LoginForm";
import { CompareTray } from "../features/store/CompareTray";
import { Toaster } from "../ui/Toast";
import { BottomNav, FloatingHelp, SiteFooter, SiteHeader } from "./SiteChrome";

const Bag = lazy(() => import("../features/store/Bag").then(({ Bag }) => ({ default: Bag })));
const Orders = lazy(() => import("../features/store/Orders").then(({ Orders }) => ({ default: Orders })));
const ProductPage = lazy(() => import("../features/store/ProductPage").then(({ ProductPage }) => ({ default: ProductPage })));
const Account = lazy(() => import("../features/store/Account").then(({ Account }) => ({ default: Account })));
const AfterSales = lazy(() => import("../features/aftersales/AfterSales").then(({ AfterSales }) => ({ default: AfterSales })));
const PolicyExplorer = lazy(() => import("../features/aftersales/PolicyExplorer").then(({ PolicyExplorer }) => ({ default: PolicyExplorer })));
const ReturnConfirmation = lazy(() => import("../features/aftersales/ReturnConfirmation").then(({ ReturnConfirmation }) => ({ default: ReturnConfirmation })));
const Chat = lazy(() => import("../features/chat/Chat").then(({ Chat }) => ({ default: Chat })));
const ProductHelp = lazy(() => import("../features/chat/ProductHelp").then(({ ProductHelp }) => ({ default: ProductHelp })));
const Console = lazy(() => import("../features/console/Console").then(({ Console }) => ({ default: Console })));
const MerchantCenter = lazy(() => import("../features/merchant/MerchantCenter").then(({ MerchantCenter }) => ({ default: MerchantCenter })));
const Desk = lazy(() => import("../features/desk/Desk").then(({ Desk }) => ({ default: Desk })));
const Support = lazy(() => import("../features/support/Support").then(({ Support }) => ({ default: Support })));

const confirmId = location.pathname.match(/^\/confirm\/([\w-]+)$/)?.[1];

class LoadBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false };

  static getDerivedStateFromError() {
    return { failed: true };
  }

  render() {
    return this.state.failed ? (
      <ErrorState
        className="page-container"
        message="页面暂时无法打开，刷新后再试。"
        retry={() => location.reload()}
        retryLabel="刷新页面"
      />
    ) : this.props.children;
  }
}

function PageLoading() {
  return (
    <main className="page-container">
      <LoadingState className="py-32">正在打开商城…</LoadingState>
    </main>
  );
}

function Message({ children }: { children: ReactNode }) {
  return (
    <main className="page-container py-20 text-center text-sm text-ink-muted">{children}</main>
  );
}

export function App() {
  const [me, storeMe] = useState<Me | null>(null),
    [loading, setLoading] = useState(true),
    [error, err] = useState(""),
    [busy, setBusy] = useState(false);
  const epoch = useRef(0);
  const meRef = useRef<Me | null>(null);
  const authChanging = useRef(false);
  const syncSerial = useRef(0);
  const syncSession = useRef<(force?: boolean) => Promise<void>>(
    async () => {},
  );
  const setMe = (next: Me | null) => {
    meRef.current = next;
    storeMe(next);
  };
  const notifyAuthChange = () => {
    try {
      localStorage.setItem("aftercare-auth-event", crypto.randomUUID());
    } catch {}
  };
  const [defaultShop, defaultTo] = useState("mall");
  const [experience, experienceTo] = useState(false);
  const [bagCount, countTo] = useState(0);
  useEffect(() => {
    authFetch("/api/shopping/experience")
      .then((r) => r.json())
      .then((d) => experienceTo(d.enabled))
      .catch(() => {});
  }, []);
  useEffect(() => {
    let active = true;
    async function read() {
      if (me?.role !== "customer" || me.shop !== "mall") {
        countTo(0);
        return;
      }
      try {
        const v: Basket = await api("shopping/cart");
        if (active) countTo(v.lines.reduce((n, l) => n + l.quantity, 0));
      } catch {
        if (active) countTo(0);
      }
    }
    void read();
    window.addEventListener("bag-change", read);
    return () => {
      active = false;
      window.removeEventListener("bag-change", read);
    };
  }, [me?.context_tag]);
  const api: Api = async (path, body) => {
    const generation = epoch.current;
    if (me?.context_tag !== meRef.current?.context_tag)
      throw new Error("会话已切换");
    const isReqObj =
      body !== null &&
      typeof body === "object" &&
      !(body instanceof Blob) &&
      "method" in (body as Record<string, unknown>) &&
      typeof (body as Record<string, unknown>).method === "string" &&
      ["GET", "POST", "PUT", "PATCH", "DELETE"].includes((body as Record<string, string>).method);
    const method = isReqObj
      ? (body as { method: string }).method
      : body === undefined
        ? "GET"
        : "POST";
    const rawBody = isReqObj ? (body as { body?: unknown }).body : body;
    const payload =
      rawBody === undefined
        ? undefined
        : rawBody instanceof Blob
          ? rawBody
          : JSON.stringify(rawBody);
    const urlPath = path.startsWith("/api/") ? path : "/api/" + path;
    const r = await authFetch(urlPath, {
      method,
      headers: {
        "Content-Type":
          payload instanceof Blob
            ? payload.type || "application/octet-stream"
            : "application/json",
        ...(isNativeShell() ? {} : { "X-CSRF": me?.csrf ?? "" }),
        ...(me ? { "X-AfterCare-Context": me.context_tag } : {}),
      },
      ...(payload === undefined ? {} : { body: payload }),
    });
    const d = await r.json();
    if (generation !== epoch.current) throw new Error("会话已切换");
    const responseContext = r.headers.get("X-AfterCare-Context");
    if (me && responseContext && responseContext !== me.context_tag) {
      void syncSession.current(true);
      throw new Error("账号已切换，请在当前账号重新操作");
    }
    if (r.status === 401 && path !== "login" && meRef.current) {
      notifyAuthChange();
      void syncSession.current(true);
    }
    if (!r.ok)
      throw Object.assign(new Error(typeof d.detail === "string" ? d.detail : Array.isArray(d.detail) ? "请核对提交的参数或路径格式" : "请求失败"), {
        status: r.status,
      });
    return d;
  };
  useEffect(() => {
    authFetch("/api/default-shop")
      .then((r) => r.json())
      .then((r) => defaultTo(r.shop))
      .catch(() => {});
    api("me")
      .then(setMe)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);
  const path = location.pathname;
  const legacy = path === "/service";
  const productId = path.match(/^\/products\/(\d+)$/)?.[1];
  const params = new URLSearchParams(location.search);
  const requestedChat = path === "/orders" ? params.get("chat") : null;
  const [support, S] = useState<{
    context?: Enquiry;
    chat?: string;
    service?: boolean;
  } | null>(requestedChat ? { chat: requestedChat } : null);
  const [login, setLogin] = useState(false);
  const [currentProduct, productChanged] = useState<Enquiry>();
  syncSession.current = async (force = false) => {
    if (authChanging.current) return;
    const serial = ++syncSerial.current;
    if (force) {
      epoch.current++;
      setMe(null);
      countTo(0);
      S(null);
      setLogin(false);
      setLoading(true);
      err("");
    }
    const generation = epoch.current;
    try {
      const response = await authFetch("/api/me", { cache: "no-store" });
      if (!response.ok && response.status !== 401)
        throw new Error("暂时无法核对登录状态，请刷新重试");
      const next: Me | null = response.ok ? await response.json() : null;
      if (generation !== epoch.current) return;
      if (force || next?.context_tag !== meRef.current?.context_tag) {
        epoch.current++;
        S(null);
        setLogin(false);
        countTo(0);
        setMe(next);
        err("");
      }
    } catch (e) {
      if (force && generation === epoch.current) err((e as Error).message);
    } finally {
      if (serial === syncSerial.current) setLoading(false);
    }
  };
  useEffect(() => {
    const switched = (e: StorageEvent) => {
      if (e.key === "aftercare-auth-event") void syncSession.current(true);
    };
    const focus = () => {
      if (document.visibilityState !== "hidden")
        void syncSession.current(false);
    };
    window.addEventListener("storage", switched);
    window.addEventListener("focus", focus);
    document.addEventListener("visibilitychange", focus);
    return () => {
      window.removeEventListener("storage", switched);
      window.removeEventListener("focus", focus);
      document.removeEventListener("visibilitychange", focus);
    };
  }, []);
  const identityKey = me?.context_tag ?? "anonymous";
  const contact = (context = currentProduct) => {
    S({ context });
    if (!me && !context?.productId) setLogin(true);
  };
  const closeSupport = () => {
    S(null);
    if (requestedChat) history.replaceState(null, "", "/orders");
  };
  const openLogin = () => {
    err("");
    setLogin(true);
  };
  const logout = async () => {
    try {
      if (isNativeShell()) { await nativeLogout(); } else { await api("logout", {}); }
      notifyAuthChange();
      epoch.current++;
      S(null);
      setMe(null);
      if (!legacy) location.assign("/");
    } catch (x) {
      err(String(x));
    }
  };
  const protectedPage =
    legacy ||
    path === "/bag" ||
    path === "/checkout" ||
    path === "/orders" ||
    path === "/returns" ||
    path === "/support" ||
    path === "/console" ||
    !!confirmId;
  async function signIn(values: Record<string, FormDataEntryValue>, register = false) {
    setBusy(true);
    authChanging.current = true;
    err("");
    try {
      if (isNativeShell() && !register) {
        await nativeLogin(String(values.name || ""), String(values.password || ""), String(values.shop || "mall"));
      } else {
        await api(register ? "shopping/register" : "login", values);
        if (isNativeShell() && register) {
          await nativeLogin(String(values.name || ""), String(values.password || ""), "mall");
        }
      }
      const next = await api("me");
      epoch.current++;
      setMe(next);
      notifyAuthChange();
      setLogin(false);
      if (next.role === "merchant" && path !== "/merchant") {
        location.assign("/merchant");
      } else if (next.role === "operator" && path !== "/console" && path !== "/merchant") {
        location.assign("/console");
      }
      if (next.shop === "reference" && productId) location.assign("/orders");
    } catch (x) {
      err(String(x));
    } finally {
      authChanging.current = false;
      setBusy(false);
    }
  }
  async function startExperience() {
    setBusy(true);
    authChanging.current = true;
    err("");
    try {
      await api("shopping/experience", {});
      const next = await api("me");
      epoch.current++;
      setMe(next);
      notifyAuthChange();
      setLogin(false);
    } catch (e) {
      err((e as Error).message);
    } finally {
      authChanging.current = false;
      setBusy(false);
    }
  }
  const loginForm = (
    <LoginForm
      busy={busy}
      error={error}
      defaultShop={defaultShop}
      showExperience={experience && path !== "/console" && !confirmId}
      allowRegistration={defaultShop === "mall" && path !== "/console" && path !== "/merchant" && !confirmId}
      onExperience={startExperience}
      onLogin={signIn}
    />
  );
  const gateTitle = confirmId
    ? "核对退货方案"
    : path === "/console"
      ? "客服控制台"
      : path === "/bag"
        ? "我的购物车"
        : "我的订单与服务";
  useEffect(() => {
    document.title =
      path === "/merchant" || me?.role === "merchant"
        ? "CC Shop 商家中心"
        : path === "/console" || me?.role === "operator"
          ? "CC Shop 控制台"
          : "CC Shop";
  }, [path, me?.role]);

  const content = loading ? (
    <PageLoading />
  ) : path === "/merchant" || (me?.role === "merchant" && !path.startsWith("/shops/") && !productId) ? (
    <MerchantCenter me={me} api={api} login={openLogin} logout={logout} />
  ) : !me && protectedPage ? (
    <main className="login page-container flex flex-col items-center justify-center py-12 pb-24">
      <div className={cx(cardClass, "w-full max-w-md p-6")}>
        <div className="mb-5 border-b border-hairline-soft pb-4">
          <p className="text-xs text-ink-muted">CC Shop 账号登录</p>
          <h1 className="mt-1 text-xl font-bold text-ink">{gateTitle}</h1>
          <p className="mt-1 text-sm text-ink-muted">{path === "/console" ? "请使用平台运营账号登录控制台。" : path === "/merchant" ? "请使用认证商家账号登录商家中心。" : "请使用购买时的账号登录以继续操作。"}</p>
        </div>
        {loginForm}
      </div>
    </main>
  ) : path === "/policy" ? (
    <PolicyExplorer defaultShop={me?.shop ?? defaultShop} />
  ) : path === "/console" || me?.role === "operator" ? (
    me?.role === "operator" ? (
      <Console key={identityKey} api={api} />
    ) : (
      <Message>此页面仅限操作员访问。</Message>
    )
  ) : me && !me.bound.includes(me.shop) ? (
    <Message>账号尚未绑定该商城，请联系操作员。</Message>
  ) : confirmId ? (
    <ReturnConfirmation key={identityKey} api={api} refId={confirmId} />
  ) : legacy ? (
    <Desk key={identityKey} api={api} me={me!} />
  ) : path === "/bag" || path === "/checkout" ? (
    me?.shop === "mall" ? (
      <Bag key={identityKey} api={api} owner={me.owner} />
    ) : (
      <Message>
        本商店未提供购物车。
        <a className={textLink} href="/orders">
          前往订单
        </a>
      </Message>
    )
  ) : path === "/account" ? (
    <Account api={api} me={me} openLogin={openLogin} contact={() => contact()} logout={logout} />
  ) : path === "/support" ? (
    <Support key={identityKey} api={api} />
  ) : path === "/returns" ? (
    <AfterSales key={identityKey} api={api} me={me!} contact={contact} />
  ) : path === "/orders" ? (
    <Orders key={identityKey} api={api} contact={contact} shop={me!.shop} />
  ) : (me?.shop ?? defaultShop) === "reference" ? (
    <main className="page-container py-16">
      <small className="text-sm font-medium text-ink-muted">参考商店</small>
      <h1 className="mt-1 text-title">会员服务</h1>
      <div className="mt-5 flex gap-2">
        <LinkButton href="/orders" className="button">
          我的订单
        </LinkButton>
        <Button variant="secondary" className="quiet" onClick={() => contact()}>
          联系客服
        </Button>
      </div>
    </main>
  ) : productId ? (
    <ProductPage
      id={productId}
      contact={contact}
      onSelection={productChanged}
      api={api}
      me={me}
      openLogin={openLogin}
      loginOpen={login}
    />
  ) : (
    <Store contact={contact} api={api} me={me} openLogin={openLogin} />
  );

  return (
    <>
      <SiteHeader
        me={me}
        authLoading={loading}
        path={path}
        bagCount={bagCount}
        onContact={() => contact()}
        onLogin={openLogin}
        onLogout={logout}
      />
      <LoadBoundary key={identityKey}>
        <Suspense fallback={<PageLoading />}>{content}</Suspense>
      </LoadBoundary>
      {!loading &&
        !legacy &&
        me?.role !== "operator" &&
        me?.role !== "merchant" &&
        path !== "/merchant" &&
        !confirmId &&
        path !== "/checkout" &&
        !(path === "/returns" && params.has("apply")) &&
        !support &&
        !productId && (
          <FloatingHelp onClick={() => contact()} hiddenOnSmall={path === "/bag" || path === "/orders"} />
        )}
      {support?.context?.productId && !support.service && !me && (
        <Modal drawer name="商品咨询" onClose={closeSupport}>
          <LoadBoundary>
            <Suspense fallback={<LoadingState>正在打开商品咨询…</LoadingState>}>
              <ProductHelp
                context={support.context}
                onService={() => {
                  S({ ...support, service: true });
                  if (!me) setLogin(true);
                }}
              />
            </Suspense>
          </LoadBoundary>
        </Modal>
      )}
      {support && me?.role === "customer" && me.bound.includes(me.shop) && (
        <Modal drawer name="在线客服" onClose={closeSupport}>
          <LoadBoundary>
            <Suspense fallback={<LoadingState>正在连接在线客服…</LoadingState>}>
              <Chat
                key={JSON.stringify([identityKey, support])}
                api={api}
                me={me}
                context={
                  me.shop === "reference" && !protectedPage
                    ? undefined
                    : support.context
                }
                initialChat={support.chat}
              />
            </Suspense>
          </LoadBoundary>
        </Modal>
      )}
      {login && !me && (
        <Modal
          name={support ? "登录后继续咨询" : "会员登录"}
          onClose={() => {
            setLogin(false);
            S(null);
          }}
        >
          {support && (
            <p className="signin-note px-5 pt-4 text-sm text-ink-muted md:px-6">
              登录购买账号后，客服可以核对你的订单。
            </p>
          )}
          {loginForm}
        </Modal>
      )}
      {!loading &&
        !productId &&
        !confirmId &&
        !support &&
        path !== "/merchant" && me?.role !== "merchant" && me?.role !== "operator" && <BottomNav path={path} count={bagCount} onContact={() => contact()} />}
      {!loading && !legacy && !confirmId && path !== "/merchant" && me?.role !== "merchant" && path !== "/console" && me?.role !== "operator" && <SiteFooter />}
      {!loading && me?.role !== "merchant" && me?.role !== "operator" && (path === "/" || path === "/categories" || path.startsWith("/products/") || path.startsWith("/shops/")) && <CompareTray path={path} />}
      <Toaster />
    </>
  );
}
