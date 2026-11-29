import { useEffect, useRef, useState } from "react";
import type { Basket } from "../features/store/Bag";
import { Bag } from "../features/store/Bag";
import { Orders } from "../features/store/Orders";
import { ProductPage } from "../features/store/ProductPage";
import { Store } from "../features/store/Store";
import { Account } from "../features/store/Account";
import { AfterSales } from "../features/aftersales/AfterSales";
import { PolicyExplorer } from "../features/aftersales/PolicyExplorer";
import { ReturnConfirmation } from "../features/aftersales/ReturnConfirmation";
import { Chat } from "../features/chat/Chat";
import { ProductHelp } from "../features/chat/ProductHelp";
import { Console } from "../features/console/Console";
import { Desk } from "../features/desk/Desk";
import { Support } from "../features/support/Support";
import { apiCredentials, apiUrl } from "../lib/endpoint";
import {
  getAppPath,
  getAppSearch,
  isSandbox,
  navigateApp,
  subscribeNavigation,
  subscribeSandboxRole,
  switchSandboxRole,
} from "../lib/sandbox";
import type { Api, Enquiry, Me } from "../lib/types";
import { Button, LinkButton, textLink } from "../ui/Button";
import { cardClass } from "../ui/Card";
import { cx } from "../ui/cx";
import { Modal } from "../ui/Modal";
import { LoadingState } from "../ui/States";
import { LoginForm } from "./LoginForm";
import { Toaster } from "../ui/Toast";
import Aurora from "../ui/reactbits/Aurora";
import { Live2DCompanion } from "../features/live2d/Live2DCompanion";
import { BottomNav, SiteFooter, SiteHeader } from "./SiteChrome";

function Message({ children }: { children: React.ReactNode }) {
  return (
    <main className="page-container py-20 text-center text-sm text-ink-muted">{children}</main>
  );
}

function SandboxBar({ path, role }: { path: string; role?: string }) {
  const pill = (active: boolean) =>
    cx(
      "rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors whitespace-nowrap",
      active
        ? "bg-agent text-white shadow-xs"
        : "bg-white/85 text-ink hover:bg-white border border-hairline-soft",
    );
  return (
    <div className="border-b border-hairline bg-agent-soft/75 backdrop-blur-sm">
      <div className="page-container flex flex-wrap items-center justify-between gap-2 py-2 text-xs">
        <div className="flex items-center gap-2 text-agent-ink">
          <span className="size-2 shrink-0 rounded-full bg-agent" />
          <span className="font-semibold">在线交互沙盒</span>
          <span className="hidden text-ink-muted sm:inline">
            · 真实 WebGL Live2D + 全功能前端预览（后端 API 由本地模拟驱动，后续可直连云端服务）
          </span>
        </div>
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            className={pill(role !== "operator" && path === "/")}
            onClick={() => switchSandboxRole("customer", "/")}
          >
            逛商城（顾客）
          </button>
          <button
            type="button"
            className={pill(path === "/policy")}
            onClick={() => switchSandboxRole("customer", "/policy")}
          >
            政策检索 RAG
          </button>
          <button
            type="button"
            className={pill(path.startsWith("/confirm/"))}
            onClick={() => switchSandboxRole("customer", "/confirm/act-demo-ready")}
          >
            退货双确认页
          </button>
          <button
            type="button"
            className={pill(role === "operator" || path === "/console")}
            onClick={() => switchSandboxRole("operator", "/console")}
          >
            操作员控制台
          </button>
        </div>
      </div>
    </div>
  );
}

export function App() {
  const [routeTick, setRouteTick] = useState(0);
  useEffect(() => subscribeNavigation(() => setRouteTick((n) => n + 1)), []);
  const path = getAppPath();
  const search = getAppSearch();
  const confirmId = path.match(/^\/confirm\/([\w-]+)$/)?.[1];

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
    fetch(apiUrl("/api/shopping/experience"), { credentials: apiCredentials() })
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
    const r = await fetch(apiUrl("/api/" + path), {
      method: body === undefined ? "GET" : "POST",
      credentials: apiCredentials(),
      headers: {
        "Content-Type": "application/json",
        "X-CSRF": me?.csrf ?? "",
        ...(me ? { "X-AfterCare-Context": me.context_tag } : {}),
      },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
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
      throw Object.assign(new Error(String(d.detail ?? "请求失败")), {
        status: r.status,
      });
    return d;
  };
  useEffect(() => {
    fetch(apiUrl("/api/default-shop"), { credentials: apiCredentials() })
      .then((r) => r.json())
      .then((r) => defaultTo(r.shop))
      .catch(() => {});
    api("me")
      .then(setMe)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);
  const legacy = path === "/service";
  const productId = path.match(/^\/products\/(\d+)$/)?.[1];
  const params = new URLSearchParams(search);
  const requestedChat = path === "/orders" ? params.get("chat") : null;
  const [support, S] = useState<{
    context?: Enquiry;
    chat?: string;
    service?: boolean;
  } | null>(requestedChat ? { chat: requestedChat } : null);
  const [login, setLogin] = useState(false);
  const [currentProduct, productChanged] = useState<Enquiry>();
  useEffect(() => {
    if (!isSandbox) return;
    S(null);
  }, [routeTick]);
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
      const response = await fetch(apiUrl("/api/me"), {
        cache: "no-store",
        credentials: apiCredentials(),
      });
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
    if (!isSandbox) return;
    return subscribeSandboxRole(() => {
      void syncSession.current(true);
    });
  }, []);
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
    if (isSandbox && me?.role === "operator") {
      switchSandboxRole("customer");
    }
    S({ context });
    if (!me && !context?.productId) setLogin(true);
  };
  const closeSupport = () => {
    S(null);
    if (requestedChat && !isSandbox) history.replaceState(null, "", "/orders");
  };
  const openLogin = () => {
    err("");
    setLogin(true);
  };
  const logout = async () => {
    try {
      await api("logout", {});
      notifyAuthChange();
      epoch.current++;
      S(null);
      setMe(null);
      if (!legacy) navigateApp("/");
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
  async function signIn(values: Record<string, FormDataEntryValue>) {
    setBusy(true);
    authChanging.current = true;
    err("");
    try {
      await api("login", values);
      const next = await api("me");
      epoch.current++;
      setMe(next);
      notifyAuthChange();
      setLogin(false);
      if (next.role === "operator" && path !== "/console")
        navigateApp("/console");
      if (next.shop === "reference" && productId) navigateApp("/orders");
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
  return (
    <>
      {isSandbox && <SandboxBar path={path} role={me?.role} />}
      <SiteHeader
        me={me}
        path={path}
        bagCount={bagCount}
        onContact={() => contact()}
        onLogin={openLogin}
        onLogout={logout}
      />
      {loading ? (
        <main className="page-container">
          <LoadingState className="py-32">正在打开商城…</LoadingState>
        </main>
      ) : !me && protectedPage ? (
        <main className="login page-container grid grid-cols-1 items-center gap-8 py-10 pb-24 md:min-h-[calc(100dvh-4rem)] md:grid-cols-2 md:gap-16">
          <aside className="relative isolate flex min-h-64 flex-col justify-end overflow-hidden rounded-2xl bg-inverse p-8 text-white md:min-h-[32rem] md:p-12">
            <div className="absolute inset-0 -z-10 opacity-90" aria-hidden="true">
              <Aurora colorStops={["#1e7dff", "#7dd3fc", "#0d2147"]} amplitude={1.1} blend={0.65} speed={0.45} />
            </div>
            <small className="text-sm text-inverse-muted">拾物会员</small>
            <h1 className="mt-1 text-title md:text-display">{gateTitle}</h1>
            <p className="mt-3 text-inverse-muted md:text-lead">请使用购买时的账号登录。</p>
          </aside>
          <div className={cx(cardClass, "w-full max-w-md md:justify-self-end")}>{loginForm}</div>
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
        <ReturnConfirmation key={identityKey + ":" + confirmId} api={api} refId={confirmId} />
      ) : legacy ? (
        <Desk key={identityKey} api={api} me={me!} />
      ) : path === "/bag" || path === "/checkout" ? (
        me?.shop === "mall" ? (
          <Bag key={identityKey + ":" + path + search} api={api} owner={me.owner} />
        ) : (
          <Message>
            本商店未提供购物车。
            <a className={textLink} href="/orders">
              前往订单
            </a>
          </Message>
        )
      ) : path === "/account" ? (
        <Account me={me} openLogin={openLogin} contact={() => contact()} logout={logout} />
      ) : path === "/support" ? (
        <Support key={identityKey} api={api} />
      ) : path === "/returns" ? (
        <AfterSales key={identityKey + ":" + search} api={api} me={me!} contact={contact} />
      ) : path === "/orders" ? (
        <Orders key={identityKey + ":" + search} api={api} contact={contact} shop={me!.shop} />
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
          key={productId}
          id={productId}
          contact={contact}
          onSelection={productChanged}
          api={api}
          me={me}
          openLogin={openLogin}
          loginOpen={login}
        />
      ) : (
        <Store key={path + search} contact={contact} />
      )}
      {!loading &&
        !legacy &&
        path !== "/checkout" &&
        !(path === "/returns" && params.has("apply")) && (
          <Live2DCompanion
            onContact={() => contact()}
            hiddenOnSmall={path === "/bag" || Boolean(support) || Boolean(productId) || Boolean(confirmId)}
            path={path}
            chatOpen={Boolean(support)}
          />
        )}
      {support?.context?.productId && !support.service && !me && (
        <Modal drawer name="商品咨询" onClose={closeSupport}>
          <ProductHelp
            context={support.context}
            onService={() => {
              S({ ...support, service: true });
              if (!me) setLogin(true);
            }}
          />
        </Modal>
      )}
      {support && me?.role === "customer" && me.bound.includes(me.shop) && (
        <Modal drawer name="在线客服" onClose={closeSupport}>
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
        me?.role !== "operator" && <BottomNav path={path} count={bagCount} />}
      {!loading && !protectedPage && <SiteFooter />}
      <Toaster />
    </>
  );
}
