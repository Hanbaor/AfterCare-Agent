import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import "./style.css";

type Row = Record<string, any>;
type Me = {
  owner: string;
  role: string;
  shop: string;
  csrf: string;
  bound: string[];
  model_ready: boolean;
};
type Api = (path: string, body?: unknown) => Promise<any>;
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
const toolLabels: Row = {
  get_shop_capabilities: "查询商店服务",
  search_orders: "查找本人订单",
  get_order: "查看订单明细",
  search_after_sales_policy: "检索商家政策",
  check_return_eligibility: "核验退货资格",
  list_after_sales: "查询已有售后",
  prepare_return_application: "生成退货方案",
  get_action: "回查原方案",
  commit_return_application: "提交并核对申请",
  get_after_sales_application: "跟踪商家处理进度",
  create_handoff: "转交人工客服",
};
const money = (v: number | null) =>
  typeof v === "number" ? "¥" + (v / 100).toFixed(2) : "待核实";

function App() {
  const [me, setMe] = useState<Me | null>(null),
    [loading, setLoading] = useState(true),
    [error, err] = useState(""),
    [busy, setBusy] = useState(false);
  const [defaultShop, defaultTo] = useState("mall");
  const epoch = useRef(0);
  const api: Api = async (path, body) => {
    const generation = epoch.current;
    const r = await fetch("/api/" + path, {
      method: body === undefined ? "GET" : "POST",
      headers: { "Content-Type": "application/json", "X-CSRF": me?.csrf ?? "" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    const d = await r.json();
    if (generation !== epoch.current) throw new Error("会话已切换");
    if (r.status === 401 && path !== "login") {
      epoch.current++;
      setMe(null);
    }
    if (!r.ok) throw new Error(String(d.detail ?? "请求失败"));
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
  return (
    <>
      <header>
        <b>
          AfterCare <em>／</em> 售后服务
        </b>
        <span>
          {me
            ? me.owner + " · " + (me.shop === "mall" ? "演示商城" : "参考商店")
            : "顾客服务中心"}
        </span>
        {me && (
          <button
            className="quiet"
            onClick={async () => {
              await api("logout", {});
              epoch.current++;
              setMe(null);
              err("");
            }}
          >
            退出
          </button>
        )}
      </header>
      {loading ? (
        <main>正在读取会话…</main>
      ) : !me ? (
        <main className="login">
          <aside>
            <small>商城服务中心</small>
            <h1>订单售后</h1>
            <p>查询购买记录，核对退货方案，跟踪商家处理进度。</p>
          </aside>
          <form
            onSubmit={async (e) => {
              e.preventDefault();
              const form = new FormData(e.currentTarget);
              setBusy(true);
              err("");
              try {
                await api("login", Object.fromEntries(form));
                setMe(await api("me"));
              } catch (x) {
                err(String(x));
              } finally {
                setBusy(false);
              }
            }}
          >
            <h2>登录工作区</h2>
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
        </main>
      ) : me.role === "operator" ? (
        <Console api={api} />
      ) : !me.bound.includes(me.shop) ? (
        <main>账号尚未绑定该商城，请联系操作员。</main>
      ) : confirmId ? (
        <Confirm api={api} />
      ) : (
        <Desk key={me.owner + me.shop} api={api} me={me} />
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
          <small>
            {s.shop} / {s.version} · {s.category}
          </small>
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
function Confirm({ api }: { api: Api }) {
  const [a, set] = useState<Row>(),
    [error, err] = useState(""),
    [busy, b] = useState(false);
  const path = "confirm/" + confirmId;
  async function reload() {
    try {
      set(await api(path));
      err("");
    } catch (e) {
      err(String(e));
    }
  }
  useEffect(() => {
    reload();
  }, []);
  async function act(approve: boolean) {
    b(true);
    try {
      set(await api(path, { version: a!.version, hash: a!.hash, approve }));
      err("");
    } catch (e) {
      err(String(e));
    } finally {
      b(false);
    }
  }
  return (
    <main className="narrow">
      <a href="/">← 返回售后工作区</a>
      <small>本人确认</small>
      <h1>核对退货申请</h1>
      {error && <p role="alert">{error}</p>}
      {!a ? (
        "正在读取方案…"
      ) : (
        <>
          <Proposal a={a} />
          {a.state === "WAITING_APPROVAL" && (
            <div className="actions">
              <button disabled={busy} onClick={() => act(true)}>
                确认提交退货申请
              </button>
              <button
                className="quiet"
                disabled={busy}
                onClick={() => act(false)}
              >
                拒绝方案
              </button>
            </div>
          )}
          {a.state === "APPROVED" && (
            <p>
              批准已保存。请返回原会话继续提交，或在工作区「我的售后」中提交。
            </p>
          )}
        </>
      )}
      <button className="quiet" onClick={reload}>
        重新读取状态
      </button>
    </main>
  );
}
function Desk({ api, me }: { api: Api; me: Me }) {
  const [tab, T] = useState("订单查询"),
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
    [chat, G] = useState(""),
    [chats, GC] = useState<Row[]>([]),
    [events, V] = useState<Row[]>([]),
    [msg, M] = useState(""),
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
      GC(await api("chats"));
      O(await tool("search_orders"));
    });
  }, []);
  useEffect(() => {
    if (!chat) {
      V([]);
      return;
    }
    V([]);
    let active = true;
    const es = new EventSource("/api/chats/" + chat + "/events?stream=true");
    es.onmessage = (e) => {
      if (active)
        V((v) =>
          v.some((x) => x.id === Number(e.lastEventId))
            ? v
            : [...v, JSON.parse(e.data)],
        );
    };
    return () => {
      active = false;
      es.close();
    };
  }, [chat]);
  const select = (t: string) => {
    T(t);
    E("");
    if (t === "我的售后") work(salesLoad);
  };
  return (
    <main>
      <small>顾客工作区</small>
      <h1>我的售后</h1>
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
                <Proposal a={p} />
                <a className="button" href={"/confirm/" + p.action_ref}>
                  前往本人确认页
                </a>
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
        <section className="split">
          <div>
            <h2>我的会话</h2>
            <button
              className="quiet"
              onClick={() => {
                G("");
                V([]);
              }}
            >
              新会话
            </button>
            {chats.map((h) => (
              <button className="order" key={h.id} onClick={() => G(h.id)}>
                {h.title}
              </button>
            ))}
          </div>
          <div>
            <h2>售后助手</h2>
            {!me.model_ready && (
              <p className="hint">
                本机尚未配置模型。可在「订单查询」中手动核验并办理退货。
              </p>
            )}
            {events.map((e) => (
              <article key={e.id}>
                {e.kind === "tool" ? (
                  <>
                    <small>{toolLabels[e.body.name] ?? "服务查询"}</small>
                    {e.body.name === "search_after_sales_policy" &&
                      Array.isArray(e.body.result?.data) && (
                        <Sources rows={e.body.result.data} />
                      )}
                    {e.body.name === "search_orders" &&
                      Array.isArray(e.body.result?.data) &&
                      e.body.result.data.map((o: Row) => (
                        <button
                          className="order"
                          key={o.order_ref}
                          onClick={() => M("我选择订单 " + o.order_ref)}
                        >
                          {o.order_sn} · {o.status}
                        </button>
                      ))}
                    {e.body.name === "get_order" &&
                      e.body.result?.data?.items?.map((l: Row) => (
                        <button
                          className="order"
                          key={l.order_item_ref}
                          onClick={() => M("我选择商品项 " + l.order_item_ref)}
                        >
                          {l.title} · {l.sku} × {l.quantity}
                        </button>
                      ))}
                    {e.body.result?.data?.confirmation_url && (
                      <a href={"/confirm/" + e.body.result.data.action_ref}>
                        打开确认页
                      </a>
                    )}
                  </>
                ) : (
                  <>
                    <small>{e.kind === "user" ? "我" : "售后助手"}</small>
                    <p>{e.body.message}</p>
                  </>
                )}
              </article>
            ))}
            <textarea
              value={msg}
              onChange={(e) => M(e.target.value)}
              placeholder="描述商品、订单或遇到的问题"
            />
            <div className="actions">
              <button
                disabled={busy || !msg.trim() || !me.model_ready}
                onClick={() =>
                  work(async () => {
                    const r = await api("messages", {
                      message_id: crypto.randomUUID(),
                      message: msg,
                      chat: chat || null,
                    });
                    M("");
                    G(r.chat);
                    GC(await api("chats"));
                  })
                }
              >
                发送
              </button>
              <button
                className="quiet"
                disabled={busy || !msg.trim()}
                onClick={() =>
                  work(async () => {
                    const r = await tool("create_handoff", {
                      case_ref: chat || null,
                      issue: msg,
                    });
                    N("人工工单已创建：" + r.ticket_ref);
                  })
                }
              >
                转人工
              </button>
            </div>
          </div>
        </section>
      )}
    </main>
  );
}
function Console({ api }: { api: Api }) {
  const [tab, T] = useState("tickets"),
    [rows, R] = useState<Row[]>([]),
    [error, E] = useState(""),
    [note, N] = useState(""),
    [pending, setPending] = useState(true);
  const generation = useRef(0);
  async function load(t: string) {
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
      {!pending && !error && !rows.length && (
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
      {tab !== "reports" &&
        rows.map((r, i) => (
          <article key={r.id ?? i}>
            <small>
              {r.created} · {r.owner} / {r.shop}
            </small>
            <h3>{r.subject ?? r.kind ?? "评测结果"}</h3>
            <pre>{JSON.stringify(r.facts ?? r.body ?? r, null, 2)}</pre>
            {tab === "tickets" && (
              <>
                <p>
                  {r.status} · {r.note}
                </p>
                <input
                  placeholder="处理备注"
                  value={note}
                  onChange={(e) => N(e.target.value)}
                />
                {["IN_PROGRESS", "RESOLVED"].map((s, i) => (
                  <button
                    key={s}
                    onClick={async () => {
                      try {
                        await api("ops/tickets/" + r.id, { status: s, note });
                        await load(tab);
                      } catch (e) {
                        E(String(e));
                      }
                    }}
                  >
                    {i ? "标记已解决" : "开始处理"}
                  </button>
                ))}
              </>
            )}
          </article>
        ))}
    </main>
  );
}
createRoot(document.querySelector("#root")!).render(<App />);
