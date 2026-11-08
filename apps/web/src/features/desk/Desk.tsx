import { useEffect, useState } from "react";
import { money, type Api, type Me, type Row } from "../../lib/types";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { Disclosure, DetailList, cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Field, inputClass, textareaClass } from "../../ui/Field";
import { ErrorState, Notice } from "../../ui/States";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { pillGroup, pillItem } from "../../ui/Tabs";
import { PolicyScope } from "../aftersales/PolicyScope";
import { Chat } from "../chat/Chat";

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

function Sources({ rows }: { rows: Row[] }) {
  return (
    <div className="mt-3 space-y-2">
      {rows.map((s) => (
        <Disclosure key={s.clause} summary={s.title + " · " + s.clause}>
          <small className="text-xs">{s.version}</small>
          <PolicyScope source={s} />
          <p className="mt-1">{s.body}</p>
        </Disclosure>
      ))}
    </div>
  );
}

function Proposal({ a }: { a: Row }) {
  const p = a.proposal;
  return (
    <article className="rounded-md bg-canvas p-4">
      <small className="text-xs text-ink-muted">
        {states[a.state]} · 方案 v{a.version}
      </small>
      <h3 className="mt-1 mb-3 text-base">{p.title}</h3>
      <DetailList
        rows={Object.entries({
          订单: p.order_ref,
          商品规格: p.sku,
          整项数量: p.quantity,
          退货原因: p.reason,
          参考申请金额: money(p.amount_cents),
          规则版本: p.rule_version,
          有效期: new Date(a.expires).toLocaleString(),
          申请编号: a.application ?? "尚未登记",
        }).map(([k, v]) => [k, String(v)])}
      />
      <Sources rows={p.sources} />
    </article>
  );
}

const orderRow =
  "order flex w-full flex-wrap items-center gap-x-3 gap-y-0.5 rounded-md border border-hairline-soft p-3 text-left text-sm transition-colors hover:border-ink [&>b]:font-medium [&>small]:text-xs [&>small]:text-ink-muted [&>span]:text-ink-muted";
const panel = cx(cardClass, "min-w-0 space-y-3 p-5");

/** Legacy tool-by-tool customer workspace kept for scripted verification at /service. */
export function Desk({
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
    <main className="page-container space-y-4 pt-6 pb-24 md:pt-10">
      <div>
        <small className="text-sm font-medium text-ink-muted">
          {returnsOnly ? "我的订单 ／ 售后记录" : "顾客工作区"}
        </small>
        <h1 className="mt-1 text-headline">{returnsOnly ? "售后记录" : "我的售后"}</h1>
      </div>
      {returnsOnly ? (
        <a className={textLink} href="/orders">
          ← 我的订单
        </a>
      ) : (
        <nav className={pillGroup}>
          {["订单查询", "售后对话", "我的售后", "政策查询"].map((t) => (
            <button
              key={t}
              className={pillItem}
              aria-current={t === tab ? "page" : undefined}
              onClick={() => select(t)}
            >
              {t}
            </button>
          ))}
        </nav>
      )}
      {busy && <Notice>正在读取或保存…</Notice>}
      {error && <ErrorState message={error} />}
      {notice && <Notice tone="success">{notice}</Notice>}
      {tab === "订单查询" && (
        <section className="split grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className={panel}>
            <h2 className="text-card">查找订单</h2>
            <form
              className="inline flex gap-2"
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
                className={cx(inputClass, "min-w-0 flex-1")}
                placeholder="输入商品名称或订单号"
                value={keyword}
                onChange={(e) => K(e.target.value)}
              />
              <Button type="submit" disabled={busy}>
                查询
              </Button>
            </form>
            {orders?.length === 0 && (
              <p className="text-sm text-ink-muted">没有匹配订单，试试其他关键词。</p>
            )}
            {orders?.map((o) => (
              <button
                className={orderRow}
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
          <div className={panel}>
            <h2 className="text-card">商品与办理</h2>
            {!order && <p className="text-sm text-ink-muted">选择左侧订单，查看可办理的商品项。</p>}
            {order?.items.map((l: Row) => (
              <button
                className={orderRow}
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
              <article className="rounded-md bg-canvas p-4">
                <small className="text-xs text-ink-muted">资格核验</small>
                <h3 className="mt-1 text-base">
                  {item.title} · {money(q.amount_cents)}
                </h3>
                <p className="mt-1 text-sm">{q.eligible ? "符合整项退货条件" : q.decision}</p>
                <Sources rows={sources} />
                {q.eligible && (
                  <div className="mt-3 space-y-2">
                    <Field label="退货原因">
                      <textarea
                        className={textareaClass}
                        value={reason}
                        onChange={(e) => R(e.target.value)}
                        maxLength={200}
                      />
                    </Field>
                    <Button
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
                    </Button>
                  </div>
                )}
              </article>
            )}
            {p &&
              (p.state === "HUMAN_REVIEW" ? (
                <article className="rounded-md bg-warning-soft p-4 text-sm">
                  <h3 className="text-base">需要人工核查</h3>
                  <p className="mt-1">{p.message}</p>
                  <a className={textLink + " mt-2"} href={"/support?ticket=" + p.ticket_ref}>
                    查看工单 / 补充说明 →
                  </a>
                </article>
              ) : (
                <>
                  <Proposal a={p} />
                  <LinkButton className="button" href={"/confirm/" + p.action_ref}>
                    前往本人确认页
                  </LinkButton>
                </>
              ))}
          </div>
        </section>
      )}
      {tab === "政策查询" && (
        <section className={panel}>
          <h2 className="text-card">商家政策</h2>
          <form
            className="inline flex gap-2"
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
              className={cx(inputClass, "min-w-0 flex-1")}
              value={keyword}
              onChange={(e) => K(e.target.value)}
              placeholder="输入政策问题"
            />
            <Button type="submit" disabled={busy}>
              检索条款
            </Button>
          </form>
          <Sources rows={sources} />
        </section>
      )}
      {tab === "我的售后" && (
        <section className="split grid grid-cols-1 gap-4 lg:grid-cols-2">
          <div className={panel}>
            <h2 className="text-card">我的人工工单</h2>
            {tickets.length === 0 ? (
              <p className="text-sm text-ink-muted">暂无工单。</p>
            ) : (
              tickets.map((t) => (
                <Disclosure key={t.id} summary={t.subject + " · " + ticketStates[t.status]}>
                  <small className="text-xs">工单 {t.id}</small>
                  <p>
                    <a className={textLink} href={"/support?ticket=" + t.id}>
                      查看回复 / 补充说明 →
                    </a>
                  </p>
                </Disclosure>
              ))
            )}
            <h2 className="pt-2 text-card">进行中的方案</h2>
            {sales?.pending.length === 0 && <p className="text-sm text-ink-muted">暂无待办理方案。</p>}
            {sales?.pending.map((a: Row) => (
              <article key={a.action_ref} className="space-y-2">
                <Proposal a={a} />
                {a.state === "WAITING_APPROVAL" ? (
                  <a className={textLink} href={"/confirm/" + a.action_ref}>
                    核对并确认
                  </a>
                ) : a.state === "APPROVED" ? (
                  <Button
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
                  </Button>
                ) : (
                  <StatusTag tone={toneForStatus(states[a.state])}>{states[a.state]}</StatusTag>
                )}
              </article>
            ))}
          </div>
          <div className={panel}>
            <h2 className="text-card">已登记的申请</h2>
            {sales?.applications.length === 0 && <p className="text-sm text-ink-muted">暂无申请记录。</p>}
            {sales?.applications.map((a: Row) => (
              <button
                className={orderRow}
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
              <p className="tabular text-sm">
                申请 {claim.application_ref} · {claim.status} · 参考金额 {money(claim.amount_cents)}
              </p>
            )}
            <Button variant="secondary" className="quiet" disabled={busy} onClick={() => work(salesLoad)}>
              刷新进度
            </Button>
          </div>
        </section>
      )}
      {tab === "售后对话" && (
        <section className={cx(cardClass, "flex h-[70dvh] flex-col overflow-hidden")}>
          <Chat api={api} me={me} />
        </section>
      )}
    </main>
  );
}
