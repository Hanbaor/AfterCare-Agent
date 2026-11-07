import { PolicyScope } from "./PolicyScope";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Art } from "./Art";
import { ShopIcon } from "./ShopNav";
import {
  money,
  type Api,
  type Contact,
  type Me,
  type Row,
} from "./retail-types";

const phase: Record<string, string> = {
  WAITING_APPROVAL: "待确认申请",
  APPROVED: "已确认，等待登记",
  SUBMITTING: "正在登记申请",
  UNKNOWN: "正在核对结果",
  NEEDS_REVIEW: "人工核查中",
  SUCCEEDED: "申请已登记",
  REJECTED: "需要重新核对",
  SUPERSEDED: "已更新申请信息",
  EXPIRED: "申请确认已过期",
  CANCELLED: "已撤销草稿",
};
const reasons: Record<string, string> = {
  UNWANTED: "不喜欢 / 不想要了",
  QUALITY: "商品质量问题",
  WRONG_ITEM: "收到的商品不符",
  OTHER: "其他原因",
};
const caseLabels: Record<string, string> = {
  GENERAL: "人工咨询",
  ORDER: "订单问题",
  DELIVERY: "配送咨询",
  EXCHANGE: "换货咨询",
  REPAIR: "维修咨询",
  INVOICE: "发票咨询",
  COMPLAINT: "投诉反馈",
  RETURN_REVIEW: "退货核查",
};
const caseStates: Record<string, string> = {
  OPEN: "等待客服受理",
  IN_PROGRESS: "客服处理中",
  RESOLVED: "处理已结束",
};
export const dateText = (date?: string) =>
  date
    ? new Date(date).toLocaleString("zh-CN", {
        month: "2-digit",
        day: "2-digit",
        hour: "2-digit",
        minute: "2-digit",
      })
    : "";

export function MemberFrame({
  title,
  current,
  children,
  back = "/account",
}: {
  title: string;
  current: string;
  children: ReactNode;
  back?: string;
}) {
  return (
    <main className="member-layout">
      <aside className="member-side">
        <h2>我的商城</h2>
        <small>购物与订单</small>
        <a
          href="/orders"
          aria-current={current === "orders" ? "page" : undefined}
        >
          <ShopIcon name="orders" />
          我的订单
        </a>
        <a href="/bag">
          <ShopIcon name="cart" />
          购物车
        </a>
        <small>客户服务</small>
        <a
          href="/returns"
          aria-current={current === "returns" ? "page" : undefined}
        >
          <ShopIcon name="return" />
          退款 / 售后
        </a>
        <a
          href="/support"
          aria-current={current === "support" ? "page" : undefined}
        >
          <ShopIcon name="help" />
          联系与服务记录
        </a>
        <small>账户</small>
        <a href="/account">
          <ShopIcon name="user" />
          会员中心
        </a>
      </aside>
      <div className="member-content">
        <div className="member-page-title">
          <a href={back} aria-label="返回">
            ‹
          </a>
          <h1>{title}</h1>
          <a className="member-service-link" href="/support">
            客服帮助
          </a>
        </div>
        {children}
      </div>
    </main>
  );
}
export function ItemSummary({ p }: { p: Row }) {
  return (
    <div className="care-product">
      <Art name={p.title || p.name || "商品"} />
      <div>
        <strong>{p.title || p.name || "订单商品"}</strong>
        {p.sku && <p>商品规格：{p.variant_label || p.sku}</p>}
        {p.quantity != null && <span>整项数量：{p.quantity} 件</span>}
      </div>
      {typeof p.amount_cents === "number" && <b>{money(p.amount_cents)}</b>}
    </div>
  );
}
function ErrorBox({ error, retry }: { error: string; retry?: () => void }) {
  return (
    <div className="care-error" role="alert">
      <p>{error}</p>
      {retry && (
        <button className="quiet" onClick={retry}>
          重新加载
        </button>
      )}
    </div>
  );
}
function Empty({
  message = "暂时没有售后记录",
  action = "查看我的订单",
  href = "/orders",
}: {
  message?: string;
  action?: string;
  href?: string;
}) {
  return (
    <div className="care-empty">
      <ShopIcon name="return" />
      <h3>{message}</h3>
      <p>申请和处理进度会保存在这里，随时可以回来查看。</p>
      <a className="care-primary" href={href}>
        {action}
      </a>
    </div>
  );
}
export function AfterSales({
  api,
  me,
  contact,
}: {
  api: Api;
  me: Me;
  contact: Contact;
}) {
  const params = new URLSearchParams(location.search),
    item = params.get("apply"),
    claim = params.get("application");
  if (item)
    return (
      <ReturnRequest
        key={item}
        api={api}
        me={me}
        item={item}
        contact={contact}
      />
    );
  if (claim)
    return (
      <ReturnDetail key={claim} api={api} claim={claim} contact={contact} />
    );
  return <SalesList api={api} />;
}
function SalesList({ api }: { api: Api }) {
  const params = new URLSearchParams(location.search);
  const [kind, setKind] = useState(
    params.get("kind") === "tasks" || params.get("status") === "todo"
      ? "tasks"
      : "applications",
  );
  const [filter, setFilter] = useState(
    ["all", "todo", "progress", "done"].includes(params.get("status") || "")
      ? params.get("status")!
      : "all",
  );
  const [query, setQuery] = useState(params.get("q") || "");
  const [keyword, setKeyword] = useState(query);
  const [items, setItems] = useState<Row[]>([]);
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [total, setTotal] = useState(0);
  const [cursor, setCursor] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [moreLoading, setMoreLoading] = useState(false);
  const seq = useRef(0);
  async function load(next?: string) {
    const id = ++seq.current;
    next ? setMoreLoading(true) : setLoading(true);
    setError("");
    try {
      const search = new URLSearchParams({
        kind,
        keyword,
        status: filter,
        limit: "20",
      });
      if (next) search.set("cursor", next);
      const result = await api("after-sales-page?" + search);
      if (id !== seq.current) return;
      const rows = result.items.map((r: Row) =>
        kind === "tasks"
          ? {
              id: r.action_ref,
              type: "draft",
              title: r.proposal.title,
              sku: r.proposal.sku,
              variant_label: r.proposal.variant_label,
              quantity: r.proposal.quantity,
              amount_cents: r.proposal.amount_cents,
              status: phase[r.state] || "需要核对",
              state: r.state,
              created: r.created,
              todo: r.state === "WAITING_APPROVAL",
              done: ["EXPIRED", "CANCELLED", "REJECTED"].includes(r.state),
              href: "/confirm/" + r.action_ref,
              action:
                r.state === "WAITING_APPROVAL" ? "核对并确认" : "查看任务",
            }
          : {
              ...r,
              id: r.application_ref,
              type: "application",
              done: ["处理完成", "商家已拒绝"].includes(r.status),
              href:
                "/returns?application=" + encodeURIComponent(r.application_ref),
              action: "查看详情",
            },
      );
      setItems((previous) =>
        next
          ? [
              ...new Map(
                [...previous, ...rows].map((row) => [row.id, row]),
              ).values(),
            ]
          : rows,
      );
      setCounts(result.counts);
      setTotal(result.total);
      setCursor(result.next_cursor);
    } catch (e) {
      if (id === seq.current) setError((e as Error).message);
    } finally {
      if (id === seq.current) {
        setLoading(false);
        setMoreLoading(false);
      }
    }
  }
  useEffect(() => {
    setItems([]);
    setCounts({});
    setTotal(0);
    setCursor(null);
    void load();
    const search = new URLSearchParams({ kind, status: filter });
    if (keyword) search.set("q", keyword);
    history.replaceState(null, "", "/returns?" + search);
    return () => {
      seq.current++;
    };
  }, [kind, filter, keyword]);
  return (
    <MemberFrame title="退款 / 售后" current="returns">
      <div className="care-intro">
        <div>
          <h2>查看申请，跟进处理</h2>
          <p>申请是否登记、商家是否处理完成，都可以在这里核对。</p>
        </div>
        <a className="care-primary" href="/orders">
          申请售后
        </a>
      </div>
      <nav className="sales-sources" aria-label="售后记录类型">
        <button
          aria-pressed={kind === "applications"}
          onClick={() => {
            setKind("applications");
            setFilter("all");
          }}
        >
          商城申请
        </button>
        <button
          aria-pressed={kind === "tasks"}
          onClick={() => {
            setKind("tasks");
            setFilter("all");
          }}
        >
          办理任务
        </button>
        <a href="/support">
          人工服务记录 <span>↗</span>
        </a>
      </nav>
      <div className="care-list-panel">
        <p className="sales-source-note">
          {kind === "tasks"
            ? "查看待确认、结果待核对和已结束的方案；成功登记的申请显示在「商城申请」。"
            : "这里是商城已经登记的退货申请；尚未提交的方案和未决操作在「办理任务」。"}
        </p>
        <div className="care-tabs" role="tablist" aria-label="售后记录状态">
          {[
            ["all", "全部"],
            ...(kind === "tasks" ? [["todo", "待我确认"]] : []),
            ["progress", "处理中"],
            ["done", "已结束"],
          ].map(([key, label]) => (
            <button
              key={key}
              role="tab"
              aria-selected={filter === key}
              onClick={() => setFilter(key)}
            >
              {label}
              {counts[key] !== undefined && <i>{counts[key]}</i>}
            </button>
          ))}
        </div>
        <form
          className="care-search"
          onSubmit={(e) => {
            e.preventDefault();
            if (keyword === query.trim()) void load();
            else setKeyword(query.trim());
          }}
        >
          <ShopIcon name="search" />
          <input
            aria-label="搜索售后记录"
            placeholder="商品名称 / 申请编号 / 订单号"
            maxLength={80}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <button type="submit" disabled={loading}>
            查询
          </button>
          <button
            type="button"
            onClick={() => void load()}
            disabled={loading || moreLoading}
          >
            刷新
          </button>
        </form>
        {error && <ErrorBox error={error} retry={() => void load()} />}
        {loading && !items.length ? (
          <div className="care-loading" role="status">
            正在读取你的售后记录…
          </div>
        ) : !items.length && !error ? (
          <Empty
            message={
              keyword || filter !== "all"
                ? "没有符合条件的记录"
                : kind === "tasks"
                  ? "目前没有办理任务"
                  : "暂时没有已登记的申请"
            }
          />
        ) : (
          items.map((r) => (
            <article className="care-record" key={r.type + r.id}>
              <div className="care-record-top">
                <span>
                  <ShopIcon name="orders" />
                  {kind === "tasks" ? "办理任务" : "商城申请"}
                </span>
                <b className={r.done ? "muted" : ""}>{r.status}</b>
              </div>
              <ItemSummary p={r} />
              <div className="care-record-bottom">
                <div className="sales-record-meta">
                  <small>
                    {r.type === "application"
                      ? "申请编号：" + r.id
                      : "任务编号：" + String(r.id).slice(0, 8).toUpperCase()}
                    {(r.created_at || r.created) && (
                      <> · {dateText(r.created_at || r.created)}</>
                    )}
                  </small>
                  {r.order_sn && <small>订单 {r.order_sn}</small>}
                  {r.type === "draft" && (
                    <small>
                      {["UNKNOWN", "SUBMITTING", "NEEDS_REVIEW"].includes(
                        r.state,
                      )
                        ? "结果尚未核实，请打开原任务核对，勿重复申请"
                        : r.todo
                          ? "核对并确认后才会提交"
                          : "查看此方案的处理记录"}
                    </small>
                  )}
                </div>
                <a
                  className={r.todo ? "care-primary" : "care-outline"}
                  href={r.href}
                >
                  {r.action}
                </a>
              </div>
            </article>
          ))
        )}
        {!loading && !error && (
          <p className="sales-page-summary">
            已显示 {items.length} / {total} 条 ·{" "}
            {kind === "tasks" ? "按方案保存时间排列" : "按申请编号排列"}
          </p>
        )}
        {cursor && !loading && (
          <button
            className="sales-load-more"
            disabled={moreLoading}
            onClick={() => void load(cursor)}
          >
            {moreLoading ? "正在加载…" : "加载更多记录"}
          </button>
        )}
      </div>
      <p className="care-footnote">
        申请登记、商家审核和退款到账是不同阶段，请以对应的处理结果为准。
      </p>
    </MemberFrame>
  );
}
function ReturnRequest({
  api,
  me,
  item,
  contact,
}: {
  api: Api;
  me: Me;
  item: string;
  contact: Contact;
}) {
  const [q, setQ] = useState<Row>(),
    [sources, setSources] = useState<Row[]>([]),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [service, setService] = useState("return"),
    [code, setCode] = useState(""),
    [reason, setReason] = useState(""),
    [review, setReview] = useState<Row>();
  const slot = "care-form:" + me.owner + ":" + me.shop + ":" + item;
  useEffect(() => {
    let active = true;
    Promise.all([
      api("tools/check_return_eligibility", { order_item_ref: item }),
      api("tools/search_after_sales_policy", {
        query: "退货申请 原因 整项数量 确认",
        order_item_ref: item,
      }),
    ])
      .then(([quote, policies]) => {
        if (active) {
          setQ(quote);
          setSources(policies);
          try {
            const saved = JSON.parse(sessionStorage.getItem(slot) || "null");
            if (saved) {
              setCode(saved.code || "");
              setReason(saved.reason || "");
              if (["return", "repair", "exchange"].includes(saved.service))
                setService(saved.service);
            }
          } catch {}
        }
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [item, slot]);
  useEffect(() => {
    if (q)
      sessionStorage.setItem(slot, JSON.stringify({ code, reason, service }));
  }, [q, code, reason, service, slot]);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (busy || !q) return;
    setBusy(true);
    setError("");
    try {
      if (service !== "return") {
        const t = await api("tickets", {
          category: service === "repair" ? "REPAIR" : "EXCHANGE",
          description: reason,
          order_item_ref: item,
        });
        sessionStorage.removeItem(slot);
        location.assign("/support?ticket=" + encodeURIComponent(t.ticket_ref));
      } else {
        const proposal = await api("tools/prepare_return_application", {
          order_item_ref: item,
          reason_code: code,
          reason: reason.trim() || reasons[code],
        });
        if (proposal.state === "HUMAN_REVIEW") {
          setReview(proposal);
        } else if (proposal.action_ref) {
          sessionStorage.removeItem(slot);
          location.assign("/confirm/" + proposal.action_ref);
        }
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const decision: Record<string, string> = {
    NOT_RECEIVED: "当前订单尚不满足已收货条件，暂时无法申请退货。",
    OUTSIDE_WINDOW: "当前商品已超出本商店配置的申请期限，可联系人工核实。",
    ALREADY_EXISTS: "该商品已有售后申请，请直接查看原申请进度。",
    LEGACY_REVIEW: "订单有需要人工核对的历史售后记录。",
  };
  return (
    <MemberFrame title="申请售后" current="returns" back="/orders">
      <ol className="care-steps">
        <li className="active">
          <b>1</b>填写申请
        </li>
        <li>
          <b>2</b>核对并确认
        </li>
        <li>
          <b>3</b>查看处理进度
        </li>
      </ol>
      {error && <ErrorBox error={error} />}
      {!q ? (
        !error && (
          <div className="care-loading" role="status">
            正在核对订单商品…
          </div>
        )
      ) : (
        <>
          <section className="care-form-panel">
            <div className="care-section-heading">
              <h2>申请商品</h2>
              <span>拾物商城</span>
            </div>
            <ItemSummary p={q} />
          </section>
          {review ? (
            <section className="care-form-panel care-review">
              <ShopIcon name="help" />
              <h2>需要人工核实</h2>
              <p>{review.message}</p>
              <a
                className="care-primary"
                href={"/support?ticket=" + review.ticket_ref}
              >
                补充说明 / 查看回复
              </a>
            </section>
          ) : (
            <form className="care-form-panel" onSubmit={submit}>
              <h2>售后信息</h2>
              <label>服务类型</label>
              <div className="care-type-options">
                {[
                  ["return", "退货申请", "退回该商品项的全部数量"],
                  ["exchange", "换货咨询", "由客服核实换货条件"],
                  ["repair", "维修咨询", "由客服核实检测安排"],
                ].map(([v, l, desc]) => (
                  <button
                    type="button"
                    key={v}
                    aria-pressed={service === v}
                    onClick={() => {
                      setService(v);
                      setError("");
                    }}
                  >
                    <ShopIcon name={v === "repair" ? "repair" : "return"} />
                    <b>{l}</b>
                    <small>{desc}</small>
                    {service === v && <i>✓</i>}
                  </button>
                ))}
              </div>
              {service === "return" && !q.eligible ? (
                <div className="care-review">
                  <p>
                    {decision[q.decision] ||
                      "当前条件暂不支持自动申请，可联系人工核实。"}
                  </p>
                  <a className="care-outline" href="/returns">
                    查看已有售后
                  </a>
                  <button
                    type="button"
                    className="care-outline"
                    onClick={() => contact({ name: q.title, sku: q.sku, item })}
                  >
                    联系客服
                  </button>
                </div>
              ) : (
                <>
                  {service === "return" && (
                    <>
                      <label htmlFor="return-reason">
                        申请原因 <em>必填</em>
                      </label>
                      <select
                        id="return-reason"
                        required
                        value={code}
                        onChange={(e) => setCode(e.target.value)}
                      >
                        <option value="">请选择申请原因</option>
                        {Object.entries(reasons).map(([v, l]) => (
                          <option key={v} value={v}>
                            {l}
                          </option>
                        ))}
                      </select>
                      <div className="care-amount-row">
                        <span>整项参考申请金额</span>
                        <strong>{money(q.amount_cents)}</strong>
                      </div>
                      <p className="care-field-help">
                        共 {q.quantity}{" "}
                        件，金额由商城按实际支付数据核算，最终处理需等待商家审核。
                      </p>
                    </>
                  )}
                  <label htmlFor="return-description">
                    {service === "return" ? "补充说明" : "问题描述"}{" "}
                    <em>
                      {service !== "return" || code !== "UNWANTED"
                        ? "必填"
                        : "选填"}
                    </em>
                  </label>
                  <textarea
                    id="return-description"
                    rows={4}
                    maxLength={200}
                    required={service !== "return" || code !== "UNWANTED"}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    placeholder={
                      service === "return"
                        ? "请如实描述商品问题、收货情况或退货原因"
                        : "请描述商品问题和你希望得到的帮助"
                    }
                  />
                  <small className="care-counter">{reason.length}/200</small>
                  <div className="care-submit-bar">
                    <span>
                      {service === "return"
                        ? "下一步会展示完整申请，核对后再提交。"
                        : "提交后由客服跟进，不会直接换货出库或产生维修费用。"}
                    </span>
                    <button
                      className="care-primary"
                      disabled={busy || (service === "return" && !code)}
                    >
                      {busy
                        ? "正在保存…"
                        : service === "return"
                          ? "下一步，核对申请"
                          : "提交咨询"}
                    </button>
                  </div>
                </>
              )}
            </form>
          )}
          {sources.length > 0 && (
            <details className="care-policy">
              <summary>申请须知与适用条款</summary>
              {sources.map((s) => (
                <p key={s.clause}>
                  <b>{s.title}</b>
                  <br />
                  {s.body}
                  <small>
                    {s.version} · {s.clause}
                  </small>
                  <PolicyScope source={s} />
                </p>
              ))}
            </details>
          )}
        </>
      )}
    </MemberFrame>
  );
}
function ReturnDetail({
  api,
  claim,
  contact,
}: {
  api: Api;
  claim: string;
  contact: Contact;
}) {
  const [r, setR] = useState<Row>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true);
    try {
      setR(
        await api("tools/get_after_sales_application", {
          application_ref: claim,
        }),
      );
      setError("");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void load();
  }, [claim]);
  const status =
    typeof r?.raw_status === "number"
      ? r.raw_status
      : (
          { 待商家审核: 0, 退货中: 1, 处理完成: 2, 商家已拒绝: 3 } as Record<
            string,
            number
          >
        )[r?.status];
  const copy =
    status === 0
      ? "申请已经登记，请等待商家审核。审核结果会在这里更新。"
      : status === 1
        ? "商家正在处理退货。请按商家的实际通知办理，切勿寄到未经确认的地址。"
        : status === 2
          ? "商城记录显示处理完成。资金是否到账，请以实际支付渠道记录为准。"
          : status === 3
            ? "商家未同意这次申请。你可以联系客服进一步核实处理原因。"
            : "当前状态需要核实，请联系客服。";
  const p = { ...r, ...r?.request_summary };
  return (
    <MemberFrame title="售后详情" current="returns" back="/returns">
      {error && <ErrorBox error={error} retry={load} />}
      {!r ? (
        !error && (
          <div className="care-loading" role="status">
            正在查询商家的最新处理状态…
          </div>
        )
      ) : (
        <>
          <section className="care-status-banner">
            <span className="care-status-icon">
              <ShopIcon name={status === 3 ? "help" : "return"} />
            </span>
            <div>
              <h2>{r.status}</h2>
              <p>{copy}</p>
            </div>
            <button className="care-outline" disabled={busy} onClick={load}>
              {busy ? "正在更新…" : "刷新进度"}
            </button>
          </section>
          <section className="care-form-panel">
            <div className="care-section-heading">
              <h2>申请信息</h2>
              <span>退货申请</span>
            </div>
            <ItemSummary p={p} />
            <dl className="care-details">
              <dt>申请编号</dt>
              <dd>{r.application_ref}</dd>
              {p.reason && (
                <>
                  <dt>申请原因</dt>
                  <dd>{p.reason}</dd>
                </>
              )}
              <dt>参考申请金额</dt>
              <dd>{money(r.amount_cents)}</dd>
              {r.confirmed_at && (
                <>
                  <dt>本人确认时间</dt>
                  <dd>{dateText(r.confirmed_at)}</dd>
                </>
              )}
            </dl>
          </section>
          <section className="care-form-panel">
            <h2>处理进度</h2>
            <ol className="care-timeline">
              <li className="reached">
                <b>申请已登记</b>
                <p>已取得商城申请编号，可持续查询原申请。</p>
              </li>
              <li className="reached">
                <b>{r.status}</b>
                <p>{copy}</p>
              </li>
              {status !== 2 && status !== 3 && (
                <li>
                  <b>等待后续处理</b>
                  <p>后续步骤取决于商家审核，不代表退款已完成。</p>
                </li>
              )}
            </ol>
          </section>
          <div className="care-detail-actions">
            <a className="care-outline" href="/returns">
              返回售后记录
            </a>
            <button
              className="care-primary"
              onClick={() =>
                contact({
                  name: r.title,
                  item: r.order_item_ref ? String(r.order_item_ref) : undefined,
                })
              }
            >
              联系售后客服
            </button>
          </div>
        </>
      )}
    </MemberFrame>
  );
}
export function ReturnConfirmation({
  api,
  refId,
}: {
  api: Api;
  refId: string;
}) {
  const [a, setA] = useState<Row>(),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [receipt, setReceipt] = useState<Row>();
  const [resume, setResume] = useState(0);
  const committing = useRef(false),
    live = useRef(true);
  const chat = new URLSearchParams(location.search).get("chat");
  async function read() {
    try {
      const next = await api("confirm/" + refId);
      if (live.current) setA(next);
    } catch (e) {
      if (live.current) setError(String(e));
    }
  }
  useEffect(() => {
    live.current = true;
    void read();
    return () => {
      live.current = false;
    };
  }, [refId]);
  useEffect(() => {
    if (!a) return;
    if (a.state === "APPROVED" && !committing.current) {
      committing.current = true;
      setBusy(true);
      api("tools/commit_return_application", { action_ref: refId })
        .then((v) => {
          if (live.current) {
            setA(v);
            setError("");
          }
        })
        .catch((e) => {
          if (live.current) {
            setError(
              "提交回执暂时未取得，请查询原申请状态，避免重新申请。" +
                String(e),
            );
            void read();
          }
        })
        .finally(() => {
          if (live.current) setBusy(false);
        });
    }
    if (["APPROVED", "SUBMITTING", "UNKNOWN"].includes(a.state)) {
      const id = setInterval(() => void read(), 2500);
      return () => clearInterval(id);
    }
    if (a.state === "SUCCEEDED" && a.application) {
      api("tools/get_after_sales_application", {
        application_ref: a.application,
      })
        .then((v) => {
          if (live.current) setReceipt(v);
        })
        .catch(() => {});
    }
  }, [a?.state, a?.application, refId, resume]);
  async function decide(approve: boolean) {
    if (!a || busy) return;
    setBusy(true);
    setError("");
    try {
      const next = await api("confirm/" + refId, {
        version: a.version,
        hash: a.hash,
        approve,
      });
      if (live.current) setA(next);
    } catch (e) {
      setError(String(e));
      await read();
    } finally {
      if (live.current) setBusy(false);
    }
  }
  const done = a?.state === "SUCCEEDED";
  const waiting = a?.state === "WAITING_APPROVAL";
  return (
    <MemberFrame
      title={done ? "售后申请已登记" : "核对售后申请"}
      current="returns"
      back="/returns"
    >
      {!done && (
        <ol className="care-steps">
          <li className="complete">
            <b>✓</b>填写申请
          </li>
          <li className="active">
            <b>2</b>核对并确认
          </li>
          <li>
            <b>3</b>查看处理进度
          </li>
        </ol>
      )}
      {error && <ErrorBox error={error} retry={read} />}
      {!a ? (
        !error && (
          <div className="care-loading" role="status">
            正在读取本人申请…
          </div>
        )
      ) : (
        <>
          <section
            className={"care-status-banner " + (done ? "care-submitted" : "")}
          >
            <span className="care-status-icon">
              <ShopIcon name={done ? "orders" : "return"} />
            </span>
            <div>
              <h2>{done ? receipt?.status || "申请已登记" : phase[a.state]}</h2>
              <p>
                {done
                  ? "已收到商城申请编号，无需重复提交。接下来等待商家处理；申请登记不代表退款到账。"
                  : waiting
                    ? "请核对商品、数量、申请原因和参考金额。确认后将向商家提交申请。"
                    : ["UNKNOWN", "SUBMITTING"].includes(a.state)
                      ? "正在核对原行动的结果，请勿重新申请。"
                      : a.state === "REJECTED"
                        ? "本次没有提交新的申请。请重新核对商品与规则，再生成并确认方案。"
                        : "请查看当前状态；失效或被替代的申请无法继续提交。"}
              </p>
              {a.last_error && <p role="status">{a.last_error.message}</p>}
            </div>
          </section>
          <section className="care-form-panel">
            <h2>申请商品</h2>
            <ItemSummary p={a.proposal} />
            <dl className="care-details">
              <dt>售后类型</dt>
              <dd>整项退货申请</dd>
              <dt>申请原因</dt>
              <dd>{a.proposal.reason}</dd>
              <dt>参考申请金额</dt>
              <dd className="care-price">{money(a.proposal.amount_cents)}</dd>
              <dt>申请数量</dt>
              <dd>{a.proposal.quantity} 件（该商品项的全部购买数量）</dd>
              {waiting && (
                <>
                  <dt>确认有效期</dt>
                  <dd>{dateText(a.expires)} 前</dd>
                </>
              )}
              {a.application && (
                <>
                  <dt>申请编号</dt>
                  <dd>{a.application}</dd>
                </>
              )}
            </dl>
          </section>
          {waiting && (
            <div className="care-confirm-actions">
              <button
                className="care-outline"
                disabled={busy}
                onClick={() => decide(false)}
              >
                撤销草稿
              </button>
              <button
                className="care-primary"
                disabled={busy}
                onClick={() => decide(true)}
              >
                {busy ? "正在保存确认…" : "确认并提交申请"}
              </button>
            </div>
          )}
          {!waiting && (
            <div className="care-detail-actions">
              <button className="care-outline" onClick={read}>
                重新读取状态
              </button>
              {a.state === "APPROVED" && !busy && (
                <button
                  className="care-primary"
                  onClick={() => {
                    committing.current = false;
                    setResume((n) => n + 1);
                  }}
                >
                  继续登记已确认申请
                </button>
              )}
              {done && (
                <a
                  className="care-primary"
                  href={
                    "/returns?application=" + encodeURIComponent(a.application)
                  }
                >
                  查看售后详情
                </a>
              )}
              {chat && (
                <a
                  className="care-outline"
                  href={"/orders?chat=" + encodeURIComponent(chat)}
                >
                  返回客服对话
                </a>
              )}
              {["EXPIRED", "SUPERSEDED", "CANCELLED", "REJECTED"].includes(
                a.state,
              ) && (
                <a className="care-outline" href="/orders">
                  返回订单重新选择
                </a>
              )}
            </div>
          )}
          <details className="care-policy">
            <summary>查看适用规则与申请版本</summary>
            <p>
              申请版本 {a.version} · 规则 {a.proposal.rule_version}
            </p>
            {a.proposal.sources?.map((s: Row) => (
              <p key={s.clause}>
                <b>{s.title}</b>
                <br />
                {s.body}
                <small>
                  {s.version} · {s.clause}
                </small>
                <PolicyScope source={s} />
              </p>
            ))}
          </details>
        </>
      )}
    </MemberFrame>
  );
}
