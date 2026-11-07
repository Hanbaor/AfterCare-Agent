import { PolicyScope } from "./PolicyScope";
import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

import { Orders, Store, ProductPage } from "./Store";
import { ProductHelp } from "./ProductHelp";
import { Bag, type Basket } from "./Bag";
import "./mall.css";
import { Account, BottomNav, ShopIcon } from "./ShopNav";
import { SignalMark } from "./Stage";
import { Chat, Modal } from "./Chat";
import { Support } from "./Support";
import { QualityConsole } from "./Feedback";
import { AfterSales, ReturnConfirmation } from "./AfterSales";
import "./commerce-ui.css";
import {
  money,
  type Me,
  type Row,
  type Api,
  type Enquiry,
} from "./retail-types";

const confirmId = location.pathname.match(/^\/confirm\/([\w-]+)$/)?.[1];
const states: Row = {
  WAITING_APPROVAL: "待本人确认",
  APPROVED: "已批准，等待提交",
  SUBMITTING: "正在提交",
  UNKNOWN: "正在核对提交结果",
  NEEDS_REVIEW: "人工核对中",
  SUCCEEDED: "申请已登记",
  REJECTED: "本次操作未受理",
  SUPERSEDED: "已被新版方案替代",
  EXPIRED: "已过期",
  CANCELLED: "草案已撤销",
};
const ticketStates: Row = {
  OPEN: "待受理",
  IN_PROGRESS: "处理中",
  RESOLVED: "已解决",
};
function App() {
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
    fetch("/api/shopping/experience")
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
    const r = await fetch("/api/" + path, {
      method: body === undefined ? "GET" : "POST",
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
    fetch("/api/default-shop")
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
      const response = await fetch("/api/me", { cache: "no-store" });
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
      await api("logout", {});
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
  const loginForm = (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        const form = new FormData(e.currentTarget);
        setBusy(true);
        authChanging.current = true;
        err("");
        try {
          await api("login", Object.fromEntries(form));
          const next = await api("me");
          epoch.current++;
          setMe(next);
          notifyAuthChange();
          setLogin(false);
          if (next.role === "operator" && path !== "/console")
            location.assign("/console");
          if (next.shop === "reference" && productId)
            location.assign("/orders");
        } catch (x) {
          err(String(x));
        } finally {
          authChanging.current = false;
          setBusy(false);
        }
      }}
    >
      <small className="eyebrow">SHIWU MEMBERS</small>
      <h2>登录账号</h2>
      {experience && path !== "/console" && !confirmId && (
        <div className="experience-entry">
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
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
            }}
          >
            一键体验商城 →
          </button>
          <small>创建独立体验会员，购物车与订单只属于本次账号。</small>
        </div>
      )}
      <label>
        账号
        <input name="name" required autoComplete="username" />
      </label>
      <label>
        密码
        <input
          name="password"
          type="password"
          required
          autoComplete="current-password"
        />
      </label>
      <label>
        商店
        <select name="shop" key={defaultShop} defaultValue={defaultShop}>
          <option value="mall">演示商城 · mall</option>
          <option value="reference">独立参考商店</option>
        </select>
      </label>
      <button disabled={busy}>登录</button>
      {error && <p role="alert">{error}</p>}
    </form>
  );
  return (
    <>
      <div className="utility-bar">
        <span>拾物商城 · 数码与生活好物</span>
        <div>
          <a href="/orders">我的订单</a>
          <a href="/support">客户服务</a>
          <span>本机体验店</span>
        </div>
      </div>
      <header className="mast">
        <a href="/" className="brand" aria-label="拾物商城首页">
          <SignalMark />
          <span className="wordmark">
            SHIWU<span className="brand-cn">拾物</span>
          </span>
        </a>
        <nav aria-label="商城导航">
          <a href="/" aria-current={path === "/" ? "page" : undefined}>
            逛商城
          </a>
          <a
            href="/orders"
            aria-current={path === "/orders" ? "page" : undefined}
          >
            我的订单
          </a>
          {me?.role === "operator" ? (
            <a href="/console">客服控制台</a>
          ) : (
            <button onClick={() => contact()}>联系客服</button>
          )}
        </nav>
        <div className="account">
          <form className="global-search" action="/">
            <input
              aria-label="全站商品搜索"
              type="search"
              name="q"
              placeholder="搜索商品"
            />
            <button aria-label="提交商品搜索">⌕</button>
          </form>
          {me ? (
            <>
              <span>
                {me.owner.startsWith("visitor-") ? "体验会员" : me.owner}
              </span>
              <button onClick={logout}>退出</button>
            </>
          ) : (
            <button onClick={openLogin}>会员登录</button>
          )}
          {(!me || (me.shop === "mall" && me.role === "customer")) && (
            <a
              href="/bag"
              className="bag-link"
              aria-label={"购物车 " + bagCount + " 件"}
            >
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M5 8h14l1 13H4L5 8zm3 0V6a4 4 0 0 1 8 0v2" />
              </svg>
              <span>购物车</span>
              <b>{bagCount}</b>
            </a>
          )}
        </div>
      </header>
      {loading ? (
        <main>正在打开商城…</main>
      ) : !me && protectedPage ? (
        <main className="login">
          <aside>
            <small>拾物会员</small>
            <h1>
              {confirmId
                ? "核对退货方案"
                : path === "/console"
                  ? "客服控制台"
                  : path === "/bag"
                    ? "我的购物车"
                    : "我的订单与服务"}
            </h1>
            <p>请使用购买时的账号登录。</p>
          </aside>
          {loginForm}
        </main>
      ) : path === "/console" || me?.role === "operator" ? (
        me?.role === "operator" ? (
          <Console key={identityKey} api={api} />
        ) : (
          <main>此页面仅限操作员访问。</main>
        )
      ) : me && !me.bound.includes(me.shop) ? (
        <main>账号尚未绑定该商城，请联系操作员。</main>
      ) : confirmId ? (
        <ReturnConfirmation key={identityKey} api={api} refId={confirmId} />
      ) : legacy ? (
        <Desk key={identityKey} api={api} me={me!} />
      ) : path === "/bag" || path === "/checkout" ? (
        me?.shop === "mall" ? (
          <Bag key={identityKey} api={api} owner={me.owner} />
        ) : (
          <main>
            本商店未提供购物车。<a href="/orders">前往订单</a>
          </main>
        )
      ) : path === "/account" ? (
        <Account
          me={me}
          openLogin={openLogin}
          contact={() => contact()}
          logout={logout}
        />
      ) : path === "/support" ? (
        <Support key={identityKey} api={api} />
      ) : path === "/returns" ? (
        <AfterSales key={identityKey} api={api} me={me!} contact={contact} />
      ) : path === "/orders" ? (
        <Orders key={identityKey} api={api} contact={contact} shop={me!.shop} />
      ) : (me?.shop ?? defaultShop) === "reference" ? (
        <main>
          <small>参考商店</small>
          <h1>会员服务</h1>
          <a href="/orders" className="button">
            我的订单
          </a>{" "}
          <button className="quiet" onClick={() => contact()}>
            联系客服
          </button>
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
        <Store contact={contact} />
      )}
      {!loading &&
        !legacy &&
        me?.role !== "operator" &&
        !confirmId &&
        path !== "/checkout" &&
        !(path === "/returns" && params.has("apply")) &&
        !support &&
        !productId && (
          <button className="floating-help" onClick={() => contact()}>
            <svg aria-hidden="true" viewBox="0 0 24 24">
              <path d="M4 13v-2a8 8 0 0 1 16 0v4q0 5-5 5h-2M4 11h3v6H5q-2 0-2-2v-2q0-2 1-2zm16 0h-3v6h2q2 0 2-2v-2q0-2-1-2z" />
            </svg>
            客服
          </button>
        )}
      {support?.context?.productId && !support.service && (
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
      {support &&
        (!support.context?.productId || support.service) &&
        me?.role === "customer" &&
        me.bound.includes(me.shop) && (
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
            <p className="signin-note">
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
      {!loading && !protectedPage && (
        <footer className="shop-footer">
          拾物商城 <span>SHIWU STORE　 /　 本机体验店</span>
        </footer>
      )}
    </>
  );
}
function Sources({ rows }: { rows: Row[] }) {
  return (
    <>
      {rows.map((s) => (
        <details key={s.clause}>
          <summary>
            {s.title} · {s.clause}
          </summary>
          <small>{s.version}</small>
          <PolicyScope source={s} />
          <p>{s.body}</p>
        </details>
      ))}
    </>
  );
}
function Proposal({ a }: { a: Row }) {
  const p = a.proposal;
  return (
    <article>
      <small>
        {states[a.state]} · 方案 v{a.version}
      </small>
      <h3>{p.title}</h3>
      <dl>
        {Object.entries({
          订单: p.order_ref,
          商品规格: p.sku,
          整项数量: p.quantity,
          退货原因: p.reason,
          参考申请金额: money(p.amount_cents),
          规则版本: p.rule_version,
          有效期: new Date(a.expires).toLocaleString(),
          申请编号: a.application ?? "尚未登记",
        }).map(([k, v]) => (
          <React.Fragment key={k}>
            <dt>{k}</dt>
            <dd>{String(v)}</dd>
          </React.Fragment>
        ))}
      </dl>
      <Sources rows={p.sources} />
    </article>
  );
}
function Desk({
  api,
  me,
  returnsOnly = false,
}: {
  api: Api;
  me: Me;
  returnsOnly?: boolean;
}) {
  const [tab, T] = useState(returnsOnly ? "我的售后" : "订单查询"),
    [keyword, K] = useState(""),
    [orders, O] = useState<Row[] | null>(null),
    [order, A] = useState<Row>(),
    [item, I] = useState<Row>(),
    [q, Q] = useState<Row>(),
    [reason, R] = useState(""),
    [p, P] = useState<Row>(),
    [sources, S] = useState<Row[]>([]),
    [sales, H] = useState<Row>(),
    [claim, C] = useState<Row>(),
    [tickets, setTickets] = useState<Row[]>([]),
    [error, E] = useState(""),
    [busy, B] = useState(false),
    [notice, N] = useState("");
  const tool = (name: string, args: Row = {}) => api("tools/" + name, args);
  async function work(fn: () => Promise<void>) {
    B(true);
    E("");
    N("");
    try {
      await fn();
    } catch (e) {
      E(String(e));
    } finally {
      B(false);
    }
  }
  async function salesLoad() {
    const [salesResult, ticketRows] = await Promise.all([
      tool("list_after_sales"),
      api("tickets"),
    ]);
    H(salesResult);
    setTickets(ticketRows);
  }
  useEffect(() => {
    work(async () => {
      if (returnsOnly) {
        await salesLoad();
        return;
      }
      O(await tool("search_orders"));
    });
  }, []);
  const select = (t: string) => {
    T(t);
    E("");
    if (t === "我的售后") work(salesLoad);
  };
  return (
    <main>
      <small>{returnsOnly ? "我的订单 ／ 售后记录" : "顾客工作区"}</small>
      <h1>{returnsOnly ? "售后记录" : "我的售后"}</h1>
      {returnsOnly ? (
        <a href="/orders">← 我的订单</a>
      ) : (
        <nav>
          {["订单查询", "售后对话", "我的售后", "政策查询"].map((t) => (
            <button
              aria-current={t === tab ? "page" : undefined}
              onClick={() => select(t)}
              key={t}
            >
              {t}
            </button>
          ))}
        </nav>
      )}
      {busy && <p role="status">正在读取或保存…</p>}
      {error && <p role="alert">{error}</p>}
      {notice && <p>{notice}</p>}
      {tab === "订单查询" && (
        <section className="split">
          <div>
            <h2>查找订单</h2>
            <form
              className="inline"
              onSubmit={(e) => {
                e.preventDefault();
                work(async () => {
                  O(await tool("search_orders", { keyword }));
                  A(undefined);
                  I(undefined);
                  Q(undefined);
                  P(undefined);
                });
              }}
            >
              <input
                placeholder="输入商品名称或订单号"
                value={keyword}
                onChange={(e) => K(e.target.value)}
              />
              <button disabled={busy}>查询</button>
            </form>
            {orders?.length === 0 && <p>没有匹配订单，试试其他关键词。</p>}
            {orders?.map((o) => (
              <button
                className="order"
                key={o.order_ref}
                onClick={() =>
                  work(async () => {
                    A(await tool("get_order", { order_ref: o.order_ref }));
                    I(undefined);
                    Q(undefined);
                    P(undefined);
                    R("");
                  })
                }
              >
                <b>{o.order_sn}</b>
                <span>{o.status}</span>
                <small>{o.create_time}</small>
              </button>
            ))}
          </div>
          <div>
            <h2>商品与办理</h2>
            {!order && <p>选择左侧订单，查看可办理的商品项。</p>}
            {order?.items.map((l: Row) => (
              <button
                className="order"
                key={l.order_item_ref}
                onClick={() =>
                  work(async () => {
                    I(l);
                    P(undefined);
                    Q(undefined);
                    Q(
                      await tool("check_return_eligibility", {
                        order_item_ref: l.order_item_ref,
                      }),
                    );
                    S(
                      await tool("search_after_sales_policy", {
                        query: "申请窗口和整项退货",
                        order_item_ref: l.order_item_ref,
                      }),
                    );
                  })
                }
              >
                <b>{l.title}</b>
                <span>
                  {l.sku} × {l.quantity}
                </span>
              </button>
            ))}
            {item && q && (
              <article>
                <small>资格核验</small>
                <h3>
                  {item.title} · {money(q.amount_cents)}
                </h3>
                <p>{q.eligible ? "符合整项退货条件" : q.decision}</p>
                <Sources rows={sources} />
                {q.eligible && (
                  <>
                    <label>
                      退货原因
                      <textarea
                        value={reason}
                        onChange={(e) => R(e.target.value)}
                        maxLength={200}
                      />
                    </label>
                    <button
                      disabled={busy || !reason.trim()}
                      onClick={() =>
                        work(async () => {
                          P(
                            await tool("prepare_return_application", {
                              order_item_ref: item.order_item_ref,
                              reason,
                              reason_code: "OTHER",
                            }),
                          );
                        })
                      }
                    >
                      生成申请方案
                    </button>
                  </>
                )}
              </article>
            )}
            {p && (
              <>
                {p.state === "HUMAN_REVIEW" ? (
                  <article>
                    <h3>需要人工核查</h3>
                    <p>{p.message}</p>
                    <a href={"/support?ticket=" + p.ticket_ref}>
                      查看工单 / 补充说明 →
                    </a>
                  </article>
                ) : (
                  <>
                    <Proposal a={p} />
                    <a className="button" href={"/confirm/" + p.action_ref}>
                      前往本人确认页
                    </a>
                  </>
                )}
              </>
            )}
          </div>
        </section>
      )}
      {tab === "政策查询" && (
        <section>
          <h2>商家政策</h2>
          <form
            className="inline"
            onSubmit={(e) => {
              e.preventDefault();
              work(async () =>
                S(
                  await tool("search_after_sales_policy", {
                    query: keyword || "申请窗口",
                  }),
                ),
              );
            }}
          >
            <input
              value={keyword}
              onChange={(e) => K(e.target.value)}
              placeholder="输入政策问题"
            />
            <button disabled={busy}>检索条款</button>
          </form>
          <Sources rows={sources} />
        </section>
      )}
      {tab === "我的售后" && (
        <section className="split">
          <div>
            <h2>我的人工工单</h2>
            {tickets.length === 0 ? (
              <p>暂无工单。</p>
            ) : (
              tickets.map((t) => (
                <details key={t.id}>
                  <summary>
                    {t.subject} · {ticketStates[t.status]}
                  </summary>
                  <small>工单 {t.id}</small>
                  <p>
                    <a href={"/support?ticket=" + t.id}>
                      查看回复 / 补充说明 →
                    </a>
                  </p>
                </details>
              ))
            )}
            <h2>进行中的方案</h2>
            {sales?.pending.length === 0 && <p>暂无待办理方案。</p>}
            {sales?.pending.map((a: Row) => (
              <article key={a.action_ref}>
                <Proposal a={a} />
                {a.state === "WAITING_APPROVAL" ? (
                  <a href={"/confirm/" + a.action_ref}>核对并确认</a>
                ) : a.state === "APPROVED" ? (
                  <button
                    disabled={busy}
                    onClick={() =>
                      work(async () => {
                        const r = await tool("commit_return_application", {
                          action_ref: a.action_ref,
                        });
                        N(states[r.state]);
                        await salesLoad();
                      })
                    }
                  >
                    提交已批准申请
                  </button>
                ) : (
                  states[a.state]
                )}
              </article>
            ))}
          </div>
          <div>
            <h2>已登记的申请</h2>
            {sales?.applications.length === 0 && <p>暂无申请记录。</p>}
            {sales?.applications.map((a: Row) => (
              <button
                className="order"
                key={a.application_ref}
                onClick={() =>
                  work(async () =>
                    C(
                      await tool("get_after_sales_application", {
                        application_ref: a.application_ref,
                      }),
                    ),
                  )
                }
              >
                <b>{a.title}</b>
                <span>{a.status}</span>
                <small>申请 {a.application_ref}</small>
              </button>
            ))}
            {claim && (
              <p>
                申请 {claim.application_ref} · {claim.status} · 参考金额{" "}
                {money(claim.amount_cents)}
              </p>
            )}
            <button
              className="quiet"
              disabled={busy}
              onClick={() => work(salesLoad)}
            >
              刷新进度
            </button>
          </div>
        </section>
      )}
      {tab === "售后对话" && (
        <section>
          <Chat api={api} me={me} />
        </section>
      )}
    </main>
  );
}
function Console({ api }: { api: Api }) {
  const [tab, T] = useState("tickets"),
    [rows, R] = useState<Row[]>([]),
    [error, E] = useState(""),
    [pending, setPending] = useState(true);
  const generation = useRef(0);
  async function load(t: string) {
    if (t === "quality") {
      setPending(false);
      return;
    }
    const request = ++generation.current;
    setPending(true);
    try {
      const next = await api("ops/" + t);
      if (request === generation.current) {
        R(next);
        E("");
      }
    } catch (e) {
      if (request === generation.current) E(String(e));
    } finally {
      if (request === generation.current) setPending(false);
    }
  }
  useEffect(() => {
    load(tab);
  }, [tab]);
  return (
    <main>
      <small>操作员工作区</small>
      <h1>运行与人工工单</h1>
      <nav>
        {Object.entries({
          tickets: "人工工单",
          events: "任务记录",
          reports: "评测报告",
          quality: "顾客反馈",
        }).map(([k, v]) => (
          <button
            key={k}
            aria-current={tab === k ? "page" : undefined}
            onClick={() => {
              if (k !== tab) {
                generation.current++;
                R([]);
                E("");
                setPending(true);
                T(k);
              }
            }}
          >
            {v}
          </button>
        ))}
      </nav>
      {error && <p role="alert">{error}</p>}
      {pending && <p role="status">正在加载记录…</p>}
      {tab !== "quality" && !pending && !error && !rows.length && (
        <section>
          {tab === "reports" ? "尚无正式评测结果。" : "暂无记录。"}
        </section>
      )}
      {tab === "reports" &&
        rows.map((r, i) => (
          <article key={i}>
            <small>
              {r.series} · {r.manifest.model} ·{" "}
              {r.manifest.evaluated_code_commit.slice(0, 10)} ·{" "}
              {r.manifest.split}
            </small>
            <h3>
              {r.manifest.variant === "full" ? "完整 Agent" : "简单基线"}　
              {r.correct} / {r.planned} 正确
            </h3>
            <p>
              任务执行 {r.observed} 次 · 模型请求 {r.attempts} 次 · token{" "}
              {r.tokens_including_estimates}（含缺失 usage 时的估算）
            </p>
            <dl>
              {Object.entries(r.by_category as Record<string, Row>).map(
                ([category, c]) => (
                  <React.Fragment key={category}>
                    <dt>{category}</dt>
                    <dd>
                      {c.passed ?? 0} 通过 /{" "}
                      {Object.values(c).reduce(
                        (a: number, b: any) => a + Number(b),
                        0,
                      )}{" "}
                      执行
                    </dd>
                  </React.Fragment>
                ),
              )}
            </dl>
            <details>
              <summary>查看失败记录（{r.failed.length}）</summary>
              {r.failed.map((f: Row, j: number) => (
                <p key={j}>
                  轮次 {f.iteration + 1} · {f.case} ·{" "}
                  {f.reason ?? "业务断言未满足"} · {f.seconds} 秒
                </p>
              ))}
            </details>
          </article>
        ))}
      {tab === "tickets" && <Support api={api} operator />}
      {tab === "quality" && <QualityConsole api={api} />}
      {tab === "events" &&
        rows.map((r, i) => (
          <article key={r.id ?? i}>
            <small>
              {r.created} · {r.owner} / {r.shop}
            </small>
            <h3>{r.subject ?? r.kind ?? "评测结果"}</h3>
            <pre>{JSON.stringify(r.facts ?? r.body ?? r, null, 2)}</pre>
          </article>
        ))}
    </main>
  );
}
createRoot(document.querySelector("#root")!).render(<App />);
