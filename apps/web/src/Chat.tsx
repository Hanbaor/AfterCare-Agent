import { ServiceChoices } from "./ServiceChoices";
import { ChatServiceCase } from "./ChatServiceCase";
import {
  TrackingChoices,
  TrackingStatus,
  type TrackingIntent,
} from "./TrackingCards";
import { PolicyScope } from "./PolicyScope";
import { SignalMark } from "./Stage";
import { ShopIcon } from "./ShopNav";
import { OrderPicker } from "./OrderPicker";
import { ModelRecovery } from "./ModelRecovery";
import { CatalogCards } from "./CatalogCards";
import {
  ComparisonCard,
  CartSummary,
  CartAddition,
  CartCommandResult,
  OrderServiceCard,
  ServiceOptions,
} from "./AssistanceCards";
import { ResponseFeedback } from "./Feedback";
const SafeAnswer = lazy(() =>
  import("./SafeAnswer").then((m) => ({ default: m.SafeAnswer })),
);
import { Art, range } from "./Art";
import {
  useEffect,
  useRef,
  useState,
  lazy,
  Suspense,
  type ReactNode,
} from "react";
import {
  money,
  type Me,
  type Api,
  type Enquiry,
  type Row,
} from "./retail-types";

export function Modal({
  name,
  onClose,
  drawer = false,
  children,
}: {
  name: string;
  onClose: () => void;
  drawer?: boolean;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    const viewport = window.visualViewport;
    const fit = () => {
      if (drawer) {
        el.style.setProperty(
          "--viewport-height",
          (viewport?.height || window.innerHeight) + "px",
        );
        el.style.setProperty(
          "--viewport-top",
          (viewport?.offsetTop || 0) + "px",
        );
      }
    };
    fit();
    viewport?.addEventListener("resize", fit);
    viewport?.addEventListener("scroll", fit);
    return () => {
      viewport?.removeEventListener("resize", fit);
      viewport?.removeEventListener("scroll", fit);
      el.close();
    };
  }, []);
  return (
    <dialog
      aria-label={name}
      ref={ref}
      className={drawer ? "chat-drawer" : "signin-dialog"}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) {
          const b = ref.current.getBoundingClientRect();
          if (
            e.clientX < b.left ||
            e.clientX > b.right ||
            e.clientY < b.top ||
            e.clientY > b.bottom
          )
            onClose();
        }
      }}
    >
      <div className="modal-bar">
        {drawer && (
          <span className="care-mark" aria-hidden="true">
            <SignalMark />
          </span>
        )}
        <div>
          <small>{drawer ? "商品咨询 · 订单与售后" : "拾物会员"}</small>
          <b>{drawer && name === "在线客服" ? "拾物在线客服" : name}</b>
        </div>
        <button className="dismiss" aria-label="关闭" onClick={onClose}>
          ×
        </button>
      </div>
      {children}
    </dialog>
  );
}

export function Chat({
  api,
  me,
  context,
  initialChat,
}: {
  api: Api;
  me: Me;
  context?: Enquiry;
  initialChat?: string;
}) {
  const [selectedContext, selectContext] = useState<Enquiry | undefined>(
    context,
  );
  const [picking, setPicking] = useState(false);
  const [feedback, setFeedback] = useState<Record<number, Row>>({});
  const storeKey =
    "aftercare:conversation:" +
    JSON.stringify([
      me.owner,
      me.shop,
      selectedContext?.order,
      selectedContext?.item,
      selectedContext?.name,
      selectedContext?.sku,
    ]);
  const [chat, G] = useState(
      initialChat || sessionStorage.getItem(storeKey) || "",
    ),
    [events, V] = useState<Row[]>([]),
    [chats, H] = useState<Row[]>([]),
    [msg, M] = useState(""),
    [busy, B] = useState(false),
    [error, E] = useState(""),
    [notice, N] = useState(""),
    [history, Y] = useState(false),
    [reconnecting, Z] = useState(false),
    [waiting, W] = useState(false),
    [attached, A] = useState(true);
  const recipientSlot = storeKey + ":recipient";
  const pendingSlot = storeKey + ":pending-service-message";
  const [recipient, setRecipient] = useState<string | null>(() =>
    sessionStorage.getItem(recipientSlot),
  );
  const staffPending = useRef<{
    ticket: string;
    message: string;
    message_id: string;
  } | null>(
    (() => {
      try {
        return JSON.parse(sessionStorage.getItem(pendingSlot) || "null");
      } catch {
        return null;
      }
    })(),
  );
  const [staffUncertain, setStaffUncertain] = useState(!!staffPending.current);
  const handoffRequested = useRef(false);
  useEffect(() => {
    if (staffPending.current) {
      setRecipient(staffPending.current.ticket);
      M(staffPending.current.message);
    }
  }, []);
  function speakToStaff(ticket: string) {
    if (
      busy ||
      (staffPending.current && staffPending.current.ticket !== ticket)
    ) {
      E("上一条留言仍在核对，请先处理原留言再切换服务单。");
      return;
    }
    setRecipient(ticket);
    sessionStorage.setItem(recipientSlot, ticket);
    setDrafting(false);
    E("");
    input.current?.focus();
  }
  function speakToAssistant() {
    if (staffPending.current || busy) return;
    setRecipient(null);
    sessionStorage.removeItem(recipientSlot);
    E("");
    input.current?.focus();
  }
  async function sendToStaff() {
    if (busy || !recipient || (!staffPending.current && !msg.trim())) return;
    const intent = staffPending.current || {
      ticket: recipient,
      message: msg.trim(),
      message_id: crypto.randomUUID(),
    };
    staffPending.current = intent;
    sessionStorage.setItem(pendingSlot, JSON.stringify(intent));
    B(true);
    E("");
    N("");
    try {
      await api("tickets/" + intent.ticket + "/messages", {
        message: intent.message,
        message_id: intent.message_id,
      });
      staffPending.current = null;
      sessionStorage.removeItem(pendingSlot);
      setStaffUncertain(false);
      M("");
      N("留言已保存到原服务单，人工客服可继续查看。");
      window.dispatchEvent(
        new CustomEvent("service-case-changed", {
          detail: { ticket: intent.ticket },
        }),
      );
    } catch (error) {
      if ([400, 403, 404, 409, 422].includes((error as any).status)) {
        staffPending.current = null;
        sessionStorage.removeItem(pendingSlot);
        setStaffUncertain(false);
        E((error as Error).message);
      } else {
        setStaffUncertain(true);
        E("这条留言暂未确认保存。可以重试原留言，或打开服务记录核对。");
      }
    } finally {
      B(false);
    }
  }
  const cartUpdate = events
    .filter(
      (e) =>
        e.kind === "tool" &&
        e.body.result?.ok &&
        ["apply_cart_command", "get_cart_command"].includes(e.body.name),
    )
    .at(-1)?.id;
  useEffect(() => {
    if (cartUpdate) window.dispatchEvent(new Event("bag-change"));
  }, [cartUpdate]);
  const [drafting, setDrafting] = useState(false),
    [reasonCode, reasonTo] = useState("QUALITY");
  const contentFeed = useRef<HTMLDivElement>(null);
  const following = useRef(true);
  const [showLatest, setShowLatest] = useState(false);
  function latest() {
    following.current = true;
    setShowLatest(false);
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }
  const feed = useRef<HTMLDivElement>(null),
    input = useRef<HTMLTextAreaElement>(null),
    requestId = useRef("");
  function choose(id: string, remember = true) {
    if (staffPending.current) {
      E("上一条留言仍在核对，请先处理原留言再切换会话。");
      return;
    }
    setRecipient(null);
    sessionStorage.removeItem(recipientSlot);
    handoffRequested.current = false;
    following.current = true;
    setShowLatest(false);
    setDrafting(false);
    G(id);
    V([]);
    W(false);
    E("");
    N("");
    Y(false);
    if (remember) sessionStorage.setItem(storeKey, id);
  }
  useEffect(() => {
    let alive = true;
    api("chats")
      .then((rows) => {
        if (alive) {
          H(rows);
          if (chat && !rows.some((r: Row) => r.id === chat)) choose("");
        }
      })
      .catch((e) => {
        if (alive) E(e.message);
      });
    return () => {
      alive = false;
    };
  }, []);
  useEffect(() => {
    if (!chat) {
      Z(false);
      return;
    }
    let live = true;
    const es = new EventSource(
      "/api/chats/" + encodeURIComponent(chat) + "/events?stream=true",
    );
    es.onopen = () => {
      if (live) Z(false);
    };
    es.onerror = () => {
      if (live) {
        Z(true);
        // An expired session must return to login, not loop forever as a network outage.
        void api("me").catch(() => {});
      }
    };
    es.onmessage = (e) => {
      if (!live) return;
      const row = JSON.parse(e.data);
      V((v) => (v.some((x) => x.id === row.id) ? v : [...v, row]));
      if (row.kind === "assistant") W(false);
    };
    return () => {
      live = false;
      es.close();
    };
  }, [chat]);
  useEffect(() => {
    if (following.current) latest();
    else if (events.length) setShowLatest(true);
  }, [events, notice]);
  useEffect(() => {
    const observer = new ResizeObserver(() => {
      // Markdown/chip expansion and virtual-keyboard changes can resize after React's effect.
      if (following.current && feed.current)
        feed.current.scrollTop = feed.current.scrollHeight;
    });
    if (contentFeed.current) observer.observe(contentFeed.current);
    if (feed.current) observer.observe(feed.current);
    return () => observer.disconnect();
  }, []);
  useEffect(() => {
    let active = true;
    setFeedback({});
    if (chat)
      void api("chats/" + chat + "/feedback")
        .then((rows) => {
          if (active)
            setFeedback(
              Object.fromEntries(rows.map((r: Row) => [r.event_id, r])),
            );
        })
        .catch(() => {});
    return () => {
      active = false;
    };
  }, [chat]);
  const lastMode = [...events]
    .reverse()
    .find((e) => e.kind === "conversation_mode")?.body;
  const mode = lastMode?.topic;
  const shoppingFocus = ["shopping", "cart"].includes(mode)
    ? lastMode?.product
    : null;
  const latestService = [...events]
    .reverse()
    .find(
      (event) =>
        event.kind === "tool" &&
        event.body.result?.ok &&
        event.body.result.data?.ticket_ref &&
        [
          "get_service_request",
          "create_handoff",
          "create_service_request",
          "prepare_return_application",
        ].includes(event.body.name),
    )?.body.result.data.ticket_ref;
  useEffect(() => {
    if (handoffRequested.current && latestService) {
      handoffRequested.current = false;
      setRecipient(latestService);
      sessionStorage.setItem(recipientSlot, latestService);
      setDrafting(false);
    }
  }, [latestService]);
  const ctx =
    selectedContext &&
    attached &&
    mode !== "shopping" &&
    mode !== "general" &&
    mode !== "tracking"
      ? selectedContext
      : undefined;
  const label = ctx
    ? [
        ctx.order ? "订单 " + ctx.order : "商品咨询",
        ctx.item || !ctx.order ? ctx.name : "",
        ctx.variantLabel || ctx.sku,
      ]
        .filter(Boolean)
        .join(" · ")
    : "";
  async function send(
    text = msg,
    customerIntent?:
      | { kind: string; product_ids: number[]; quantity?: number }
      | TrackingIntent
      | { kind: "handoff_request"; product_id?: number; sku?: string },
  ) {
    if (recipient && !customerIntent) {
      await sendToStaff();
      return;
    }
    if (staffPending.current) {
      E("请先核对上一条人工留言，再进行其他操作。");
      return;
    }
    if (
      !text.trim() ||
      busy ||
      (!customerIntent && !drafting && !me.model_ready)
    )
      return;
    if (customerIntent && customerIntent.kind !== "handoff_request")
      speakToAssistant();
    following.current = true;
    B(true);
    E("");
    N("");
    const prefix =
      ctx && !ctx.item && !ctx.productId && !chat
        ? "正在咨询：" + label + "。\n"
        : "";
    requestId.current ||= crypto.randomUUID();
    try {
      const r = await api("messages", {
        message_id: requestId.current,
        draft_reason_code: drafting ? reasonCode : undefined,
        message: prefix + text.trim(),
        customer_intent:
          customerIntent ||
          (!chat && ctx?.productId
            ? {
                kind: "product_question",
                product_ids: [ctx.productId],
                sku: ctx.sku,
              }
            : undefined),
        chat: chat || null,
        order_item_ref: !chat ? ctx?.item : undefined,
      });
      requestId.current = "";
      M("");
      setDrafting(false);
      W(true);
      G(r.chat);
      if (attached) sessionStorage.setItem(storeKey, r.chat);
      Y(false);
      H(await api("chats"));
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  async function handoff() {
    if (busy || staffPending.current) return;
    if (latestService) {
      speakToStaff(latestService);
      return;
    }
    handoffRequested.current = true;
    await send(msg.trim() || "请转人工客服，帮我处理问题。", {
      kind: "handoff_request",
      product_id: !chat ? ctx?.productId : undefined,
      sku: !chat ? ctx?.sku : undefined,
    });
  }
  const shownPolicies = new Set<string>();
  return (
    <div className="messenger">
      <div className="chat-controls">
        <span className="presence">拾物智能客服</span>
        <button
          disabled={busy || staffUncertain}
          onClick={() => setPicking((v) => !v)}
          aria-expanded={picking}
        >
          选择订单
        </button>
        <button
          disabled={busy || staffUncertain}
          onClick={() => Y(!history)}
          aria-expanded={history}
        >
          历史会话
        </button>
        <button
          disabled={busy || staffUncertain}
          onClick={() => {
            choose("");
            A(true);
            M("");
            requestId.current = "";
          }}
        >
          新会话
        </button>
      </div>
      {history && (
        <div className="chat-history">
          {chats.length ? (
            chats.map((h) => (
              <button
                key={h.id}
                onClick={() => {
                  choose(h.id, false);
                  A(false);
                  M("");
                  requestId.current = "";
                }}
              >
                {h.title}
              </button>
            ))
          ) : (
            <p>还没有会话</p>
          )}
        </div>
      )}
      {label && (
        <div className="context-chip">
          {ctx?.name && range.includes(ctx.name) && <Art name={ctx.name} />}
          <small>正在咨询的商品</small>
          <b title={label}>
            {ctx?.order?.startsWith("SW")
              ? ctx.name + " · " + (ctx.variantLabel || ctx.sku || "订单咨询")
              : label}
          </b>
          {ctx?.order?.startsWith("SW") && (
            <small>订单尾号 {ctx.order.slice(-8).toUpperCase()}</small>
          )}
        </div>
      )}
      {!label && shoppingFocus && (
        <div className="context-chip product-context-chip">
          <small>正在咨询</small>
          <b>{shoppingFocus.name}</b>
          <a href={"/products/" + shoppingFocus.id}>商品详情</a>
        </div>
      )}
      {picking && (
        <OrderPicker
          api={api}
          me={me}
          onClose={() => setPicking(false)}
          onChoose={(value) => {
            choose("");
            selectContext(value);
            A(true);
            M("");
            requestId.current = "";
            setPicking(false);
          }}
        />
      )}
      <div
        hidden={picking}
        className="chat-feed"
        ref={feed}
        role="log"
        aria-label="客服消息"
        aria-live="polite"
        onScroll={() => {
          const el = feed.current;
          if (!el) return;
          const nearEnd = el.scrollHeight - el.scrollTop - el.clientHeight < 50;
          following.current = nearEnd;
          if (nearEnd) setShowLatest(false);
        }}
      >
        <div ref={contentFeed}>
          {!events.length && (
            <div className="welcome-care">
              <span className="care-greeting-icon">
                <ShopIcon name="help" />
              </span>
              <h3>
                {ctx?.item ? "这件商品怎么了？" : "你好，有什么可以帮你？"}
              </h3>
              <p>
                {ctx?.item
                  ? "已经带上你的订单和规格，直接描述问题就好。"
                  : ctx
                    ? "可以问我这件商品的售后政策，也可以到订单里选已购商品。"
                    : "选商品、比价格、管理购物车，或查询订单与售后，都可以直接告诉我。"}
              </p>
              <div className="service-shortcuts">
                <button
                  disabled={busy}
                  onClick={() => {
                    M("我想买点东西，有什么推荐？");
                    input.current?.focus();
                  }}
                >
                  <ShopIcon name="cart" />
                  商品选购
                </button>
                <button disabled={busy} onClick={() => setPicking(true)}>
                  <ShopIcon name="orders" />
                  订单咨询
                </button>
                <a href="/returns">
                  <ShopIcon name="return" />
                  售后进度
                </a>
                <a
                  href={
                    "/support" +
                    (ctx?.item ? "?item=" + encodeURIComponent(ctx.item) : "")
                  }
                >
                  <ShopIcon name="repair" />
                  人工服务
                </a>
              </div>
              <button
                className="more-service-entry"
                disabled={busy}
                onClick={() => void send("你能提供哪些服务？")}
              >
                查看全部客服服务 →
              </button>
              <div className="care-common">
                <b>猜你想问</b>
                {[
                  "退货需要满足什么条件？",
                  "商品有质量问题怎么办？",
                  "可以换货或维修吗？",
                ].map((text) => (
                  <button
                    key={text}
                    onClick={() => {
                      M(text);
                      input.current?.focus();
                    }}
                  >
                    {text}
                    <span>›</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          {events.map((e, eventIndex) => {
            if (e.kind === "user") shownPolicies.clear();
            const d = e.body.result?.data;
            if (e.kind === "conversation_mode")
              return (
                <div key={e.id} className="conversation-mode" role="status">
                  {e.body.topic === "shopping"
                    ? e.body.product
                      ? "正在咨询 · " + e.body.product.name
                      : "商品选购"
                    : e.body.topic === "tracking"
                      ? "正在查询售后进度"
                      : e.body.topic === "cart"
                        ? "购物车服务"
                        : e.body.reason === "return_cancelled"
                          ? "已停止本次退货办理"
                          : e.body.reason === "get_shop_capabilities"
                            ? "服务能力与办理方式"
                            : e.body.topic === "service"
                              ? "正在跟进人工服务"
                              : "正在核对订单服务"}
                </div>
              );
            if (e.kind === "after_sales_choices")
              return (
                <TrackingChoices
                  key={e.id}
                  data={e.body}
                  onChoose={(label, intent) => {
                    requestId.current = "";
                    void send(label, intent);
                  }}
                />
              );
            if (e.kind === "after_sales_status")
              return <TrackingStatus key={e.id} data={e.body} />;
            if (e.kind === "service_entry")
              return (
                <div key={e.id} className="action-bubble service-entry">
                  <b>
                    {e.body.kind === "order_status"
                      ? "选择要查询的订单"
                      : "选择要办理的商品"}
                  </b>
                  <span>订单、规格和申请资格会从商城核对。</span>
                  <button onClick={() => setPicking(true)}>选择订单</button>
                  <a href="/returns">查看已有售后</a>
                </div>
              );
            if (e.kind === "tool" && e.body.result?.ok) {
              if (e.body.name === "get_shop_capabilities" && d.services)
                return (
                  <ServiceOptions
                    key={e.id}
                    data={d}
                    onAsk={(text) => {
                      M(text);
                      input.current?.focus();
                    }}
                  />
                );
              if (e.body.name === "search_service_requests") {
                if (
                  events.some(
                    (later) =>
                      later.id > e.id &&
                      later.body.job_id === e.body.job_id &&
                      later.body.name === "search_service_requests" &&
                      later.body.result?.ok,
                  )
                )
                  return null;
                return (
                  <ServiceChoices
                    key={e.id}
                    data={d}
                    onChoose={(message, intent) => {
                      requestId.current = "";
                      void send(message, intent);
                    }}
                  />
                );
              }
              if (e.body.name === "compare_products")
                return <ComparisonCard key={e.id} data={d} />;
              if (
                e.body.name === "apply_cart_command" ||
                e.body.name === "get_cart_command"
              )
                return <CartCommandResult key={e.id} data={d} />;
              if (e.body.name === "get_cart") {
                const superseded =
                  e.body.job_id &&
                  events.some(
                    (later) =>
                      later.id > e.id &&
                      later.body.job_id === e.body.job_id &&
                      later.body.name === "apply_cart_command" &&
                      later.body.result?.ok &&
                      later.body.result.data.state === "APPLIED",
                  );
                return superseded ? null : <CartSummary key={e.id} data={d} />;
              }
              if (e.body.name === "prepare_cart_addition")
                return (
                  <CartAddition
                    key={e.id}
                    data={d}
                    api={api}
                    me={me}
                    eventId={e.id}
                  />
                );
              if (e.body.name === "get_order_service_status")
                return <OrderServiceCard key={e.id} data={d} />;
              if (e.body.name === "append_service_message")
                return (
                  <div key={e.id} className="action-bubble">
                    <b>说明已保存到原服务单</b>
                    <a href={"/support?ticket=" + d.ticket_ref}>
                      查看回复与处理记录
                    </a>
                  </div>
                );
            }
            if (
              e.kind === "tool" &&
              [
                "search_products",
                "get_product",
                "browse_shopping_ideas",
              ].includes(e.body.name) &&
              e.body.result?.ok
            )
              return (
                <CatalogCards
                  key={e.id}
                  result={d}
                  onAction={(text, intent) => {
                    if (!busy) {
                      requestId.current = "";
                      void send(text, intent);
                    }
                  }}
                  onAsk={(text) => {
                    M(text);
                    requestId.current = "";
                    input.current?.focus();
                  }}
                />
              );
            if (!["user", "assistant", "tool"].includes(e.kind)) return null;
            if (e.kind !== "tool") {
              let content = String(e.body.message || "");
              if (e.kind === "assistant") {
                for (const event of events) {
                  const url = event.body.result?.data?.confirmation_url;
                  if (url && content.includes(url))
                    content = content
                      .replace(url, "上方方案卡")
                      .replace("核对：上方方案卡", "核对上方方案卡");
                }
              }
              const failure =
                e.kind === "assistant" &&
                e.body.status === "FAILED" &&
                events[eventIndex - 1]?.kind === "failure"
                  ? events[eventIndex - 1].body
                  : null;
              return (
                <div
                  key={e.id}
                  className={"bubble " + (e.kind === "user" ? "mine" : "")}
                >
                  <div className="byline">
                    <small>{e.kind === "user" ? "我" : "商城客服"}</small>
                    {e.created && (
                      <time>
                        {new Date(e.created).toLocaleTimeString("zh-CN", {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}
                      </time>
                    )}
                  </div>
                  {failure &&
                    [
                      "MODEL_RATE_LIMIT",
                      "MODEL_QUEUE_BUSY",
                      "MODEL_BUDGET",
                    ].includes(failure.code) && (
                      <ModelRecovery
                        api={api}
                        failure={failure}
                        item={ctx?.item}
                        onChoose={() => setPicking(true)}
                      />
                    )}
                  {e.kind === "assistant" ? (
                    <Suspense fallback={<p>{content}</p>}>
                      <SafeAnswer text={content} />
                    </Suspense>
                  ) : (
                    <p>
                      {String(e.body.message).startsWith("正在咨询：") &&
                      String(e.body.message).includes("\n")
                        ? String(e.body.message).slice(
                            String(e.body.message).indexOf("\n") + 1,
                          )
                        : content}
                    </p>
                  )}
                  {e.kind === "assistant" && (
                    <ResponseFeedback
                      api={api}
                      eventId={e.id}
                      value={feedback[e.id]}
                      onSaved={(value) =>
                        setFeedback((v) => ({ ...v, [e.id]: value }))
                      }
                    />
                  )}
                </div>
              );
            }
            if (
              [
                "get_service_request",
                "create_handoff",
                "create_service_request",
                "prepare_return_application",
              ].includes(e.body.name) &&
              d?.ticket_ref
            )
              return events.some(
                (later) =>
                  later.id > e.id &&
                  later.kind === "tool" &&
                  later.body.result?.ok &&
                  later.body.result.data?.ticket_ref === d.ticket_ref &&
                  [
                    "get_service_request",
                    "create_handoff",
                    "create_service_request",
                    "prepare_return_application",
                  ].includes(later.body.name),
              ) ? null : (
                <ChatServiceCase
                  key={"case-" + d.ticket_ref}
                  api={api}
                  ticket={d.ticket_ref}
                  live={d.ticket_ref === latestService}
                  onReply={speakToStaff}
                />
              );
            if (e.body.name === "check_return_eligibility" && d)
              return (
                <div className="quote-card" key={e.id}>
                  <small>商城核验 · 本次查询</small>
                  <strong>
                    {d.title} · {d.variant_label || d.sku}
                  </strong>
                  <span>
                    购买 {d.quantity} 件 · 整项参考金额 {money(d.amount_cents)}
                  </span>
                  <b>
                    {d.eligible ? "符合整项退货条件" : "当前不符合整项退货条件"}
                  </b>
                </div>
              );
            if (
              e.body.name === "search_after_sales_policy" &&
              Array.isArray(d)
            ) {
              const signature = JSON.stringify(
                d.map((p) => [
                  p.clause,
                  p.version,
                  p.content_hash,
                  p.applicability,
                ]),
              );
              if (shownPolicies.has(signature)) return null;
              shownPolicies.add(signature);
              return (
                <details key={e.id} className="evidence">
                  <summary>查看引用的商家条款（{d.length}）</summary>
                  {d.map((p: Row) => (
                    <p key={p.clause}>
                      <b>{p.title}</b> · {p.version} / {p.clause}
                      <br />
                      {p.body}
                      <PolicyScope source={p} />
                    </p>
                  ))}
                </details>
              );
            }
            if (
              d?.confirmation_url &&
              e.body.name === "prepare_return_application"
            )
              return (
                <div key={e.id} className="action-bubble">
                  <small>退货申请方案　/　v{d.version}</small>
                  <b>
                    {d.proposal?.title} · {d.proposal?.quantity} 件
                  </b>
                  <span className="card-amount">
                    整项参考金额{" "}
                    <strong>{money(d.proposal?.amount_cents)}</strong>
                  </span>
                  <a
                    href={
                      "/confirm/" +
                      d.action_ref +
                      "?chat=" +
                      encodeURIComponent(chat)
                    }
                  >
                    打开确认页 →
                  </a>
                </div>
              );
            if (
              e.body.name === "search_orders" &&
              Array.isArray(d) &&
              d.length > 0
            )
              return (
                <details key={e.id} className="evidence">
                  <summary>相关订单（{d.length}）</summary>
                  {d.map((o: Row) => (
                    <button
                      key={o.order_ref}
                      className="quiet"
                      onClick={() => {
                        M("我选择订单 " + o.order_sn);
                        input.current?.focus();
                      }}
                    >
                      {o.order_sn} · {o.status}
                    </button>
                  ))}
                </details>
              );
            if (e.body.name === "get_order" && d?.items)
              return (
                <details key={e.id} className="evidence">
                  <summary>订单中的商品</summary>
                  {d.items.map((l: Row) => (
                    <button
                      className="quiet"
                      key={l.order_item_ref}
                      onClick={() => {
                        M(
                          "我选择 " +
                            l.title +
                            "，规格 " +
                            l.sku +
                            "，商品项 " +
                            l.order_item_ref,
                        );
                        input.current?.focus();
                      }}
                    >
                      {l.title} · {l.variant_label || l.sku}
                    </button>
                  ))}
                </details>
              );
            return null;
          })}
          {recipient &&
            !events.some(
              (event) => event.body.result?.data?.ticket_ref === recipient,
            ) && (
              <ChatServiceCase
                key={"recipient-" + recipient}
                api={api}
                ticket={recipient}
                onReply={speakToStaff}
              />
            )}
          {waiting && <small role="status">客服正在核对，请稍候…</small>}
          {reconnecting && <small role="status">正在重新连接会话…</small>}
          {notice && <p role="status">{notice}</p>}
          {error && <p role="alert">{error}</p>}
        </div>
      </div>
      {showLatest && !picking && (
        <button className="chat-latest" onClick={latest}>
          回到最新消息 ↓
        </button>
      )}
      <div className="compose" hidden={picking}>
        {!me.model_ready && !recipient && (
          <p className="hint">智能客服暂未配置，可转人工处理。</p>
        )}
        {recipient && (
          <div className="composer-recipient">
            <div>
              <b>给人工客服留言</b>
              <small>内容会保存到原服务单，等待客服回复</small>
            </div>
            <button
              className="quiet"
              disabled={busy || staffUncertain}
              onClick={speakToAssistant}
            >
              继续问智能助手
            </button>
          </div>
        )}
        <div className="suggestions" hidden={!!recipient}>
          {ctx?.item && (
            <button
              aria-pressed={drafting}
              onClick={() => {
                setDrafting(!drafting);
                requestId.current = "";
                input.current?.focus();
              }}
            >
              {drafting ? "返回聊天" : "申请整项退货"}
            </button>
          )}
          {!drafting &&
            (mode === "shopping"
              ? ["预算50元以内", "有没有更便宜的？", "这些有库存吗？"]
              : ctx?.order
                ? ["能退货吗？", "查一下售后进度"]
                : ["退货有什么条件？", "帮我查一下订单"]
            ).map((t) => (
              <button
                key={t}
                onClick={() => {
                  M(t);
                  requestId.current = "";
                  input.current?.focus();
                }}
              >
                {t}
              </button>
            ))}
        </div>
        {drafting && (
          <div className="draft-field">
            <label>
              退货原因类型
              <select
                value={reasonCode}
                onChange={(e) => {
                  reasonTo(e.target.value);
                  requestId.current = "";
                }}
              >
                <option value="QUALITY">商品质量问题</option>
                <option value="WRONG_ITEM">收到的商品不符</option>
                <option value="UNWANTED">不再需要</option>
                <option value="OTHER">其他原因</option>
              </select>
            </label>
            <small>此处只生成方案，核对并批准后才会登记申请。</small>
          </div>
        )}
        <textarea
          ref={input}
          value={msg}
          maxLength={recipient ? 1500 : drafting ? 200 : 1250}
          readOnly={!!recipient && (busy || staffUncertain)}
          aria-label={
            recipient ? "给人工客服留言" : drafting ? "原因说明" : "咨询内容"
          }
          placeholder={
            recipient
              ? "补充问题、使用情况或你希望的处理方式…"
              : drafting
                ? "请描述商品问题或退货原因"
                : "描述商品、订单或遇到的问题"
          }
          onChange={(e) => {
            M(e.target.value);
            requestId.current = "";
          }}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void send();
            }
          }}
        />
        <div className="send-row">
          {!recipient && (
            <button className="plain" disabled={busy} onClick={handoff}>
              转人工
            </button>
          )}
          <a
            href={
              recipient
                ? "/support?ticket=" + encodeURIComponent(recipient)
                : "/support" +
                  (ctx?.item ? "?item=" + encodeURIComponent(ctx.item) : "")
            }
            className="chat-service-link"
          >
            服务记录
          </a>
          <button
            disabled={
              busy ||
              !msg.trim() ||
              (!recipient && !drafting && !me.model_ready) ||
              (drafting && msg.trim().length > 200)
            }
            onClick={() => void send()}
          >
            {recipient
              ? staffUncertain
                ? "重试原留言"
                : "发送给人工"
              : drafting
                ? "生成退货方案"
                : "发送"}
          </button>
        </div>
      </div>
    </div>
  );
}
