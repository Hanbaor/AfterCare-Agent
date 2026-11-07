import { useEffect, useRef, useState } from "react";
import { ShopIcon } from "./ShopNav";
import { Attachments } from "./Attachments";
import { money, type Api, type Row } from "./retail-types";
import "./support.css";

export const serviceLabels: Record<string, string> = {
  GENERAL: "人工咨询",
  ORDER: "订单问题",
  DELIVERY: "配送咨询",
  EXCHANGE: "换货咨询",
  REPAIR: "维修咨询",
  INVOICE: "发票咨询",
  COMPLAINT: "投诉反馈",
  RETURN_REVIEW: "退货人工核查",
};
const states: Record<string, string> = {
  OPEN: "等待受理",
  IN_PROGRESS: "客服处理中",
  RESOLVED: "处理已结束",
};
const formatTime = (value: string) =>
  new Date(value).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
const icons: Record<string, string> = {
  GENERAL: "help",
  ORDER: "orders",
  DELIVERY: "pickup",
  EXCHANGE: "return",
  REPAIR: "repair",
  INVOICE: "orders",
  COMPLAINT: "message",
};
const tips: Record<string, string> = {
  GENERAL: "告诉我们你遇到的情况，客服会在这里继续回复。",
  ORDER: "说明哪笔订单、哪件商品，以及需要协助的事项。",
  DELIVERY: "描述配送或领取问题。客服会核对情况；当前没有实时快递轨迹。",
  EXCHANGE: "请说明商品问题、想更换的规格和商品使用情况。客服核实条件后回复。",
  REPAIR: "请描述故障现象、出现时间及已经尝试的排查步骤。",
  INVOICE: "先说明开票问题与关联订单，客服会核实可办理方式。",
  COMPLAINT: "请说明事情经过、发生时间和你希望得到的处理结果。",
};

export function Support({
  api,
  operator = false,
}: {
  api: Api;
  operator?: boolean;
}) {
  const params = new URLSearchParams(location.search);
  const [selected, select] = useState(params.get("ticket") || "");
  const [category, choose] = useState(params.get("category") || "GENERAL");
  const [items, setItems] = useState<Row[]>([]);
  const [detail, setDetail] = useState<Row | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState("");
  const [status, setStatus] = useState("IN_PROGRESS");
  const [review, setReview] = useState("PENDING");
  const [filter, setFilter] = useState("ALL");
  const [loading, setLoading] = useState(true);
  const [waiting, setWaiting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [product, setProduct] = useState<Row | null>(null);
  const item = params.get("item");
  const [composer, showComposer] = useState(!operator && !selected);
  const [loadingOlder, setLoadingOlder] = useState(false);
  async function loadOlder() {
    if (!detail?.messages_before || loadingOlder) return;
    const selectedId = selected;
    const cursor = detail.messages_before;
    setLoadingOlder(true);
    try {
      const page = await api(
        detailPath(selectedId) + "/messages?before=" + encodeURIComponent(cursor),
      );
      setDetail((current) =>
        current?.ticket_ref === selectedId && current.messages_before === cursor
          ? {
              ...current,
              messages: [
                ...new Map(
                  [...page.items, ...current.messages].map((m: Row) => [m.id, m]),
                ).values(),
              ],
              messages_before: page.next_before,
            }
          : current,
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoadingOlder(false);
    }
  }
  const generation = useRef(0);
  const messageKey = useRef(crypto.randomUUID());
  const changeText = (v: string) => {
    setText(v);
    messageKey.current = crypto.randomUUID();
  };
  const listPath = operator ? "ops/tickets" : "tickets";
  const detailPath = (id: string) =>
    (operator ? "ops/ticket/" : "tickets/") + id;
  async function refreshList() {
    const next = await api(listPath);
    setItems(next);
    setLoading(false);
  }
  async function refreshDetail(id = selected) {
    if (!id) return;
    const sequence = ++generation.current;
    setWaiting(true);
    try {
      const next = await api(detailPath(id));
      if (sequence === generation.current) {
        setDetail(next);
        setStatus(next.status === "OPEN" ? "IN_PROGRESS" : next.status);
        setReview(next.review_decision || "PENDING");
        setNote(next.note || "");
        setError("");
        await refreshList();
      }
    } catch (e) {
      if (sequence === generation.current) setError(String(e));
    } finally {
      if (sequence === generation.current) setWaiting(false);
    }
  }
  useEffect(() => {
    let active = true;
    api(listPath)
      .then((v) => {
        if (active) {
          setItems(v);
          setLoading(false);
        }
      })
      .catch((e) => {
        if (active) {
          setError(String(e));
          setLoading(false);
        }
      });
    return () => {
      active = false;
      generation.current++;
    };
  }, [operator]);
  useEffect(() => {
    if (selected) void refreshDetail();
    return () => {
      generation.current++;
    };
  }, [selected]);
  useEffect(() => {
    if (!item || operator) return;
    let active = true;
    api("tools/check_return_eligibility", { order_item_ref: item })
      .then((q) => {
        if (active) setProduct(q);
      })
      .catch((e) => {
        if (active) setError(String(e));
      });
    return () => {
      active = false;
    };
  }, [item, operator]);
  function open(id: string) {
    select(id);
    setDetail(null);
    changeText("");
    setNotice("");
    setError("");
    showComposer(false);
    history.replaceState(
      null,
      "",
      (operator ? "/console" : "/support") +
        "?ticket=" +
        encodeURIComponent(id),
    );
  }
  function newRequest(kind = "GENERAL") {
    generation.current++;
    select("");
    setDetail(null);
    choose(kind);
    changeText("");
    setNotice("");
    setError("");
    showComposer(true);
    history.replaceState(
      null,
      "",
      "/support?category=" +
        kind +
        (item ? "&item=" + encodeURIComponent(item) : ""),
    );
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (composer) {
        const created = await api("tickets", {
          category,
          description: text,
          ...(item ? { order_item_ref: item } : {}),
        });
        await refreshList();
        open(created.ticket_ref);
        setNotice("已登记。客服回复会保存在这条服务记录中。");
      } else if (detail) {
        const next = operator
          ? await api("ops/ticket/" + selected, {
              version: detail.version,
              status,
              note,
              response: text,
              message_id: messageKey.current,
              ...(detail.category === "RETURN_REVIEW"
                ? { review_decision: review }
                : {}),
            })
          : await api("tickets/" + selected + "/messages", {
              message: text,
              message_id: messageKey.current,
            });
        setDetail(next);
        changeText("");
        await refreshList();
        setNotice(operator ? "回复已保存，顾客可以查看。" : "补充说明已送达。");
      }
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const visible = items.filter((r) => filter === "ALL" || r.status === filter);
  return (
    <div
      className={
        "support-page " +
        (operator ? "support-operator" : "") +
        (selected ? " support-has-detail" : "") +
        (composer ? " support-compose" : "")
      }
    >
      {!operator && (
        <>
          <div className="support-breadcrumb">
            <a href="/account">我的账户</a>
            <span>/</span>客户服务
          </div>
          <header className="support-hero">
            <div>
              <span className="support-eyebrow">拾物 · 客户服务</span>
              <h1>我的客服</h1>
              <p>咨询订单问题，补充商品情况，查看客服回复。</p>
            </div>
            <div className="support-hero-icon">
              <ShopIcon name="help" />
            </div>
          </header>
          <nav className="support-entries" aria-label="服务入口">
            <a href="/orders">
              <ShopIcon name="orders" />
              <span>
                <b>我的订单</b>
                <small>选商品，咨询或申请退货</small>
              </span>
              <i>›</i>
            </a>
            <a href="/returns">
              <ShopIcon name="return" />
              <span>
                <b>退货进度</b>
                <small>查看申请与商家处理状态</small>
              </span>
              <i>›</i>
            </a>
            <button onClick={() => newRequest("GENERAL")}>
              <ShopIcon name="message" />
              <span>
                <b>人工协助</b>
                <small>说明问题，由客服继续跟进</small>
              </span>
              <i>›</i>
            </button>
          </nav>
        </>
      )}
      <div className="support-layout">
        <aside className="support-list">
          <div className="support-section-title">
            <h2>{operator ? "待办服务" : "我的服务记录"}</h2>
            <button
              className="quiet"
              onClick={() => refreshList().catch((e) => setError(String(e)))}
            >
              刷新
            </button>
          </div>
          <div className="support-filters" aria-label="工单状态">
            {[
              ["ALL", "全部"],
              ["OPEN", "待受理"],
              ["IN_PROGRESS", "处理中"],
              ["RESOLVED", "已结束"],
            ].map(([v, label]) => (
              <button
                key={v}
                aria-pressed={filter === v}
                onClick={() => setFilter(v)}
              >
                {label}
              </button>
            ))}
          </div>
          {loading ? (
            <p role="status">正在读取服务记录…</p>
          ) : !visible.length ? (
            <div className="support-empty">
              <ShopIcon name="message" />
              <b>这里还没有服务记录</b>
              <p>提出的问题和客服回复会保存在这里。</p>
            </div>
          ) : (
            <div className="support-case-list">
              {visible.map((r) => (
                <button
                  className={
                    "support-case " + (selected === r.id ? "active" : "")
                  }
                  key={r.id}
                  onClick={() => open(r.id)}
                >
                  <span>
                    <b>{serviceLabels[r.category] || "人工咨询"}</b>
                    <em data-state={r.status}>{states[r.status]}</em>
                  </span>
                  <p>{r.subject}</p>
                  <small>
                    {formatTime(r.updated || r.created)}
                    {operator ? " · " + r.owner + " / " + r.shop : ""}
                  </small>
                </button>
              ))}
            </div>
          )}
          <small className="support-list-note">显示最近 100 条记录</small>
          {!operator && (
            <button className="support-new" onClick={() => newRequest()}>
              ＋ 发起新的咨询
            </button>
          )}
        </aside>
        <section
          className="support-content"
          aria-label={composer ? "发起服务咨询" : "服务详情"}
        >
          {!operator && selected && (
            <button
              className="quiet support-back"
              onClick={() => {
                generation.current++;
                select("");
                setDetail(null);
                showComposer(false);
                setNotice("");
                history.replaceState(null, "", "/support");
              }}
            >
              ← 全部服务记录
            </button>
          )}
          {error && (
            <div className="support-error" role="alert">
              <p>{error}</p>
              <button
                className="quiet"
                onClick={() =>
                  selected
                    ? refreshDetail()
                    : refreshList().catch((e) => setError(String(e)))
                }
              >
                重新读取
              </button>
            </div>
          )}
          {notice && (
            <p className="support-notice" role="status">
              {notice}
            </p>
          )}
          {composer ? (
            <>
              <div className="support-section-title">
                <div>
                  <small>选择你需要的帮助</small>
                  <h2>有什么可以帮你？</h2>
                </div>
              </div>
              <div className="support-types">
                {Object.keys(tips).map((key) => (
                  <button
                    key={key}
                    aria-pressed={category === key}
                    onClick={() => choose(key)}
                  >
                    <ShopIcon name={icons[key]} />
                    {serviceLabels[key]}
                  </button>
                ))}
              </div>
              {product && (
                <div className="support-product">
                  <ShopIcon name="pickup" />
                  <div>
                    <b>{product.title}</b>
                    <p>
                      {product.variant_label || product.sku} · 购买{" "}
                      {product.quantity} 件 · {money(product.amount_cents)}
                    </p>
                  </div>
                </div>
              )}
              <form onSubmit={submit}>
                <label htmlFor="service-description">
                  {serviceLabels[category] || "问题描述"}
                </label>
                <p className="support-form-tip">{tips[category]}</p>
                <textarea
                  id="service-description"
                  maxLength={1500}
                  required
                  value={text}
                  onChange={(e) => changeText(e.target.value)}
                  placeholder="请描述具体问题，方便客服了解情况…"
                  rows={5}
                />
                <div className="support-form-footer">
                  <small>{text.length} / 1500</small>
                  <button disabled={busy || !text.trim()}>
                    {busy ? "正在登记…" : "提交给客服"}
                  </button>
                </div>
                <p className="support-boundary">
                  维修、换货、配送与发票诉求将由客服核实并回复；提交咨询不会直接执行退款、换货或开票。
                </p>
              </form>
            </>
          ) : waiting && !detail ? (
            <p role="status">正在读取工单详情…</p>
          ) : detail ? (
            <>
              <div className="support-section-title">
                <div>
                  <small>
                    服务编号 {String(detail.id).slice(0, 8).toUpperCase()}
                  </small>
                  <h2>{serviceLabels[detail.category] || "人工咨询"}</h2>
                </div>
                <span className="support-status" data-state={detail.status}>
                  {states[detail.status]}
                </span>
              </div>
              <div className="support-progress" aria-label="处理流程">
                {["已登记", "客服处理", "处理结果"].map((v, i) => (
                  <span
                    key={v}
                    className={
                      i === 0 ||
                      (i === 1 && detail.status !== "OPEN") ||
                      (i === 2 && detail.status === "RESOLVED")
                        ? "reached"
                        : ""
                    }
                  >
                    <i>{i + 1}</i>
                    {v}
                  </span>
                ))}
              </div>
              {detail.product && (
                <div className="support-product">
                  <ShopIcon name="pickup" />
                  <div>
                    <b>{detail.product.title}</b>
                    <p>
                      {detail.product.variant_label || detail.product.sku} ·{" "}
                      {detail.product.quantity} 件
                    </p>
                  </div>
                </div>
              )}
              {detail.category === "RETURN_REVIEW" && (
                <p className="support-review-note">
                  {detail.review_message}
                  {detail.review_decision === "ALLOW"
                    ? " 人工已允许重新核验，能否准备申请仍以订单事实与本人确认为准。"
                    : detail.review_decision === "DECLINE"
                      ? " 人工暂未允许自动申请，可以补充说明继续沟通。"
                      : ""}
                </p>
              )}

              <div className="support-thread" aria-label="服务沟通记录">
                {detail.messages_before && <button className="care-outline" disabled={loadingOlder} onClick={()=>void loadOlder()}>{loadingOlder ? "正在读取…" : "查看更早的沟通记录"}</button>}
                {!detail.messages.length && (
                  <div className="support-message customer">
                    <b>原始问题</b>
                    <p>{detail.subject}</p>
                  </div>
                )}
                {detail.messages.map((m: Row) => (
                  <div key={m.id} className={"support-message " + m.role}>
                    <div>
                      <b>
                        {m.role === "operator"
                          ? "商家客服"
                          : m.role === "system"
                            ? "服务通知"
                            : operator
                              ? "顾客"
                              : "我"}
                      </b>
                      <time>{formatTime(m.created)}</time>
                    </div>
                    <p>{m.body}</p>
                  </div>
                ))}
              </div>
              <Attachments
                api={api}
                ticket={selected}
                rows={detail.attachments || []}
                operator={operator}
                onChanged={() => refreshDetail()}
              />
              <form className="support-reply" onSubmit={submit}>
                {operator && (
                  <div className="support-ops-fields">
                    <label>
                      处理状态
                      <select
                        aria-label="处理状态"
                        value={status}
                        onChange={(e) => setStatus(e.target.value)}
                      >
                        <option value="OPEN">待受理</option>
                        <option value="IN_PROGRESS">处理中</option>
                        <option value="RESOLVED">结束处理</option>
                      </select>
                    </label>
                    {detail.category === "RETURN_REVIEW" && (
                      <label>
                        人工核查结论
                        <select
                          aria-label="人工核查结论"
                          value={review}
                          onChange={(e) => setReview(e.target.value)}
                        >
                          <option value="PENDING">继续核查</option>
                          <option value="ALLOW">允许重新准备申请</option>
                          <option value="DECLINE">暂不允许自动申请</option>
                        </select>
                      </label>
                    )}
                    <label>
                      内部备注
                      <input
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        maxLength={500}
                        placeholder="仅操作员可见"
                      />
                    </label>
                  </div>
                )}
                <label htmlFor="service-reply">
                  {operator
                    ? "回复顾客"
                    : detail.status === "RESOLVED"
                      ? "仍有问题？补充后将重新打开工单"
                      : "补充说明"}
                </label>
                <textarea
                  id="service-reply"
                  maxLength={1500}
                  required
                  value={text}
                  onChange={(e) => changeText(e.target.value)}
                  placeholder={
                    operator
                      ? "请说明核实结果与下一步安排，避免承诺尚未完成的操作"
                      : "继续说明情况或回复客服…"
                  }
                  rows={3}
                />
                <div className="support-form-footer">
                  <button
                    type="button"
                    className="quiet"
                    disabled={busy}
                    onClick={() => refreshDetail()}
                  >
                    刷新回复
                  </button>
                  <button disabled={busy || !text.trim()}>
                    {busy ? "正在发送…" : operator ? "保存并回复" : "发送补充"}
                  </button>
                </div>
              </form>
              {operator && (
                <details className="support-facts">
                  <summary>核对原始事实与交接步骤</summary>
                  <pre>{JSON.stringify(detail.facts, null, 2)}</pre>
                </details>
              )}
            </>
          ) : (
            <div className="support-empty">
              <ShopIcon name="help" />
              <h2>选择一条服务记录</h2>
              <p>在这里核对情况、查看消息并继续处理。</p>
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
