import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useRef, useState } from "react";
import type { Api, Enquiry, Me, Row } from "../../lib/types";
import { Art, range } from "../../ui/Art";
import { Button, textLink } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { AgentPanel, AgentStrip, WorkingRow } from "./AgentProcess";
import { buildRuns, caseProgress, isWorking } from "./agentSteps";
import { A2UIRenderer } from "./A2UIRenderer";
import { ChatFeed } from "./ChatFeed";
import { ChatServiceCase } from "./ChatServiceCase";
import { ChatWelcome } from "./ChatWelcome";
import { Composer } from "./Composer";
import { OrderPicker } from "./OrderPicker";
import type { TrackingIntent } from "./TrackingCards";


function SelfServiceHub({
  onPick,
  onHandoff,
  ctx,
}: {
  onPick: () => void;
  onHandoff: () => void;
  ctx?: Enquiry;
}) {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<{ clause: string; title: string; body: string }[]>([]);
  const [searching, setSearching] = useState(false);
  const [searched, setSearched] = useState(false);

  async function searchPolicy(queryText: string) {
    const clean = queryText.trim();
    if (!clean) return;
    setSearching(true);
    setSearched(true);
    try {
      const r = await authFetch(
        "/api/policy-explorer?shop=mall&category=all&limit=3&q=" + encodeURIComponent(clean),
      );
      if (r.ok) {
        const d = await r.json();
        setHits(d.items || []);
      }
    } finally {
      setSearching(false);
    }
  }

  return (
    <section className="cc-self-service mb-3 rounded-lg border border-hairline bg-surface p-3.5 text-sm">
      <div className="flex items-center justify-between gap-2">
        <strong className="font-semibold text-ink">CC Shop 乐器自助服务台</strong>
        <span className="rounded bg-canvas px-2 py-0.5 text-[11px] text-ink-muted">
          即时政策检索 · 人工工单就绪
        </span>
      </div>
      <p className="mt-1 text-xs leading-relaxed text-ink-muted">
        当前未接入外部大模型 API，可直接通过本地语义引擎即时检索乐器售后规则，或一键选单办理退货与人工服务。
      </p>
      <form
        className="mt-2.5 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void searchPolicy(q);
        }}
      >
        <input
          className="h-9 min-w-0 flex-1 rounded-md border border-hairline bg-canvas px-2.5 text-xs focus:border-ink focus:outline-none"
          placeholder="搜政策：如 吉他打品 / 琴弦拆封 / 7天试音 / 耳机单边无声"
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <Button type="submit" size="sm" disabled={searching || !q.trim()}>
          {searching ? "检索中" : "查政策"}
        </Button>
      </form>
      <div className="mt-2 flex flex-wrap gap-1.5">
        {["7天试音退货", "琴弦拆封能退吗", "耳机单边无声", "电钢小提琴调校"].map((preset) => (
          <button
            key={preset}
            type="button"
            onClick={() => {
              setQ(preset);
              void searchPolicy(preset);
            }}
            className="rounded-full bg-canvas px-2.5 py-1 text-[11px] text-ink-muted transition-colors hover:bg-hairline-soft hover:text-ink"
          >
            {preset}
          </button>
        ))}
      </div>
      {searched && !searching && (
        <div className="mt-2.5 space-y-2 border-t border-hairline-soft pt-2.5">
          {hits.length ? (
            hits.map((h) => (
              <div key={h.clause} className="rounded-md bg-canvas p-2.5 text-xs">
                <div className="font-medium text-ink">
                  <span className="mr-1.5 font-mono text-[10px] text-ink-muted">{h.clause}</span>
                  {h.title}
                </div>
                <p className="mt-1 leading-relaxed text-ink-muted">{h.body}</p>
              </div>
            ))
          ) : (
            <p className="text-xs text-ink-muted">未匹配到直接条款，可前往完整政策页或提交人工工单。</p>
          )}
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2 border-t border-hairline-soft pt-2.5">
        {ctx?.item ? (
          <a
            href={"/returns?apply=" + encodeURIComponent(ctx.item)}
            className="inline-flex h-8 items-center rounded-md bg-ink px-3 text-xs font-medium text-white hover:opacity-90"
          >
            直接申请该商品售后
          </a>
        ) : (
          <Button size="sm" variant="secondary" onClick={onPick}>
            选择我的订单
          </Button>
        )}
        <a
          href="/returns"
          className="inline-flex h-8 items-center rounded-md border border-hairline bg-surface px-3 text-xs font-medium text-ink hover:bg-canvas"
        >
          售后记录
        </a>
        <Button size="sm" variant="ghost" onClick={onHandoff}>
          联系人工技师/客服
        </Button>
      </div>
    </section>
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
  const [actionState, setActionState] = useState<Row>();
  const [memoryCount, setMemoryCount] = useState(0);
  useEffect(() => {
    api("memory")
      .then((res) => setMemoryCount(Number(res?.stats?.active_count || 0)))
      .catch(() => {});
  }, [me.owner]);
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
  const lastFeedHeight = useRef(0);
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
    (mode !== "tracking" || (!!selectedContext.item && lastMode?.order_item_ref === selectedContext.item))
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
      | { kind: "item_after_sales" }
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
          (!chat && ctx?.productId && !ctx.item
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
  const latestAction = caseProgress(events, false).action?.action_ref as string | undefined;
  useEffect(() => {
    if (!latestAction) {
      setActionState(undefined);
      return;
    }
    let active = true;
    api("confirm/" + latestAction)
      .then((next) => {
        if (active) setActionState(next);
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [latestAction, events.length]);
  function prefill(text: string, resetRequest = false) {
    M(text);
    if (resetRequest) requestId.current = "";
    input.current?.focus();
  }

  const working = isWorking(events, waiting);
  const runs = buildRuns(events);
  const progress = caseProgress(events, working, actionState);
  const lastIsTool = events.at(-1)?.kind === "tool";
  const lastUserRaw = [...events].reverse().find((ev) => ev.kind === "user")?.body?.message;
  const lastUserText = lastUserRaw
    ? String(lastUserRaw).startsWith("正在咨询：") && String(lastUserRaw).includes("\n")
      ? String(lastUserRaw).slice(String(lastUserRaw).indexOf("\n") + 1).trim()
      : String(lastUserRaw).trim()
    : "";
  const toolbarButton =
    "h-8 rounded-md px-2.5 text-xs font-medium text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink aria-expanded:bg-surface-2 aria-expanded:text-ink disabled:opacity-40";

  return (
    <div className="messenger grid min-h-0 flex-1 grid-cols-1 lg:grid-cols-[minmax(0,1fr)_320px]">
      <div className="relative flex min-h-0 min-w-0 flex-col">
        <div className="chat-controls flex shrink-0 items-center gap-1 border-b border-hairline-soft bg-surface px-3 py-1.5 md:px-4">
          <span className="presence mr-auto flex items-center gap-1.5 text-xs text-ink-muted">
            <i className="size-1.5 rounded-full bg-success" />
            CC Shop 智能客服
          </span>
          <button
            className={toolbarButton}
            disabled={busy || staffUncertain}
            onClick={() => setPicking((v) => !v)}
            aria-expanded={picking}
          >
            选择订单
          </button>
          <button
            className={toolbarButton}
            disabled={busy || staffUncertain}
            onClick={() => Y(!history)}
            aria-expanded={history}
          >
            历史会话
          </button>
          <button
            className={toolbarButton}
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
        {!picking && <AgentStrip progress={progress} />}
        {history && (
          <div className="chat-history max-h-48 shrink-0 divide-y divide-hairline-soft overflow-y-auto border-b border-hairline-soft bg-surface">
            {chats.length ? (
              chats.map((h) => (
                <button
                  key={h.id}
                  className="block w-full truncate px-4 py-2.5 text-left text-sm transition-colors hover:bg-canvas"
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
              <p className="px-4 py-3 text-sm text-ink-muted">还没有会话</p>
            )}
          </div>
        )}
        {label && !picking && (
          <div className="context-chip flex shrink-0 items-center gap-2.5 border-b border-hairline-soft bg-surface px-3 py-2 md:px-4">
            {ctx?.name && range.includes(ctx.name) && (
              <Art name={ctx.name} className="size-9 rounded-sm" />
            )}
            <div className="min-w-0 flex-1">
              <small className="block text-xs text-ink-muted">正在咨询的商品</small>
              <b className="block truncate text-sm font-medium" title={label}>
                {ctx?.order?.startsWith("SW")
                  ? ctx.name + " · " + (ctx.variantLabel || ctx.sku || "订单咨询")
                  : label}
              </b>
            </div>
            {ctx?.order?.startsWith("SW") && (
              <small className="tabular shrink-0 text-xs text-ink-muted">
                订单尾号 {ctx.order.slice(-8).toUpperCase()}
              </small>
            )}
          </div>
        )}
        {!label && shoppingFocus && !picking && (
          <div className="context-chip product-context-chip flex shrink-0 items-center gap-2.5 border-b border-hairline-soft bg-surface px-3 py-2 md:px-4">
            <div className="min-w-0 flex-1">
              <small className="block text-xs text-ink-muted">正在咨询</small>
              <b className="block truncate text-sm font-medium">{shoppingFocus.name}</b>
            </div>
            <a className={textLink} href={"/products/" + shoppingFocus.id}>
              商品详情
            </a>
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
          className={cx("chat-feed min-h-0 flex-1 overflow-y-auto bg-canvas px-3 py-3 md:px-5", picking && "hidden")}
          ref={feed}
          role="log"
          aria-label="客服消息"
          aria-live="polite"
          onScroll={() => {
            const el = feed.current;
            if (!el) return;
            // Late fonts and lazy markdown grow the feed between a programmatic scroll and
            // its event; that must not read as the customer scrolling away from the latest.
            const grew = el.scrollHeight > lastFeedHeight.current;
            lastFeedHeight.current = el.scrollHeight;
            if (grew && following.current) {
              el.scrollTop = el.scrollHeight;
              return;
            }
            const nearEnd = el.scrollHeight - el.scrollTop - el.clientHeight < 50;
            following.current = nearEnd;
            if (nearEnd) setShowLatest(false);
          }}
        >
          <div ref={contentFeed}>
            {!me.model_ready && !events.length && <SelfServiceHub onPick={() => setPicking(true)} onHandoff={handoff} ctx={ctx} />}
            {!events.length && (
              <ChatWelcome
                ctx={ctx}
                busy={busy}
                onPrefill={(text) => prefill(text)}
                onPick={() => setPicking(true)}
                onSend={(text) => void send(text)}
              />
            )}
            <ChatFeed
              events={events}
              runs={runs}
              working={working}
              actionState={actionState}
              api={api}
              me={me}
              chat={chat}
              ctxItem={ctx?.item}
              busy={busy}
              latestService={latestService}
              feedback={feedback}
              onFeedback={(id, value) => setFeedback((v) => ({ ...v, [id]: value }))}
              prefill={prefill}
              dispatch={(text, intent) => {
                requestId.current = "";
                void send(text, intent);
              }}
              onPick={() => setPicking(true)}
              speakToStaff={speakToStaff}
            />
            {!recipient && !working && lastUserText && (
              <A2UIRenderer
                query={lastUserText}
                onRefine={(refined) => {
                  requestId.current = "";
                  void send(refined);
                }}
              />
            )}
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
            {working && !lastIsTool && <WorkingRow />}
            {working && lastIsTool && (
              <div className="hidden lg:block">
                <WorkingRow />
              </div>
            )}
            {reconnecting && <WorkingRow reconnecting />}
            {notice && (
              <p role="status" className="my-3 rounded-md bg-success-soft px-3 py-2 text-sm text-success">
                {notice}
              </p>
            )}
            {error && (
              <p role="alert" className="my-3 rounded-md bg-danger-soft px-3 py-2 text-sm text-danger">
                {error}
              </p>
            )}
          </div>
        </div>
        {showLatest && !picking && (
          <Button
            variant="secondary"
            size="sm"
            className="chat-latest absolute bottom-40 left-1/2 z-10 -translate-x-1/2 rounded-full!"
            onClick={latest}
          >
            回到最新消息 ↓
          </Button>
        )}
        <Composer
          input={input}
          hidden={picking}
          msg={msg}
          onChange={(text) => {
            M(text);
            requestId.current = "";
          }}
          busy={busy}
          recipient={recipient}
          drafting={drafting}
          reasonCode={reasonCode}
          staffUncertain={staffUncertain}
          modelReady={me.model_ready}
          mode={mode}
          ctx={ctx}
          onSuggest={(text) => prefill(text, true)}
          onTrackItem={() => void send("查询这件商品的售后进度", { kind: "item_after_sales" })}
          onToggleDraft={() => {
            setDrafting(!drafting);
            requestId.current = "";
            input.current?.focus();
          }}
          onReason={(code) => {
            reasonTo(code);
            requestId.current = "";
          }}
          onBackToAgent={speakToAssistant}
          onHandoff={handoff}
          onSend={() => void send()}
        />
      </div>
      <AgentPanel progress={progress} memoryCount={memoryCount} />
    </div>
  );
}
