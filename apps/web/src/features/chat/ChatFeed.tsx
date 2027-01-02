import { lazy, Suspense } from "react";
import { money, type Api, type Me, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, LinkButton, buttonClass } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { AgentMark, Icon } from "../../ui/Icon";
import { StatusTag } from "../../ui/StatusTag";
import { PolicyScope } from "../aftersales/PolicyScope";
import { AgentTrace } from "./AgentProcess";
import type { AgentRun } from "./agentSteps";
import {
  CartAddition,
  CartCommandResult,
  CartSummary,
  ComparisonCard,
  OrderServiceCard,
  ServiceOptions,
} from "./AssistanceCards";
import { CatalogCards } from "./CatalogCards";
import { RigBuilderCard } from "./RigBuilderCard";
import { ChatServiceCase } from "./ChatServiceCase";
import { ModelRecovery } from "./ModelRecovery";
import { ResponseFeedback } from "./ResponseFeedback";
import { ServiceChoices } from "./ServiceChoices";
import { TrackingChoices, TrackingStatus, type TrackingIntent } from "./TrackingCards";
import { assistCard } from "./cards";

const SafeAnswer = lazy(() =>
  import("./SafeAnswer").then((m) => ({ default: m.SafeAnswer })),
);

const CASE_TOOLS = [
  "get_service_request",
  "create_handoff",
  "create_service_request",
  "prepare_return_application",
];

type Intent =
  | { kind: string; product_ids: number[]; quantity?: number }
  | TrackingIntent;

function modeLabel(body: Row) {
  if (body.topic === "shopping")
    return body.product ? "正在咨询 · " + body.product.name : "商品选购";
  if (body.topic === "tracking") return "正在查询售后进度";
  if (body.topic === "cart") return "购物车服务";
  if (body.reason === "return_cancelled") return "已停止本次退货办理";
  if (body.reason === "get_shop_capabilities") return "服务能力与办理方式";
  if (body.topic === "service") return "正在跟进人工服务";
  return "正在核对订单服务";
}

const evidenceBox = "evidence my-3 animate-rise rounded-lg border border-hairline-soft bg-surface px-4 py-3";

export function ChatFeed({
  events,
  runs,
  working,
  actionState,
  api,
  me,
  chat,
  ctxItem,
  busy,
  latestService,
  feedback,
  onFeedback,
  prefill,
  dispatch,
  onPick,
  speakToStaff,
}: {
  events: Row[];
  runs: AgentRun[];
  working: boolean;
  actionState?: Row;
  api: Api;
  me: Me;
  chat: string;
  ctxItem?: string;
  busy: boolean;
  latestService?: string;
  feedback: Record<number, Row>;
  onFeedback: (id: number, value: Row) => void;
  /** Places text in the composer; resetRequest also starts a new idempotency key. */
  prefill: (text: string, resetRequest?: boolean) => void;
  dispatch: (text: string, intent: Intent) => void;
  onPick: () => void;
  speakToStaff: (ticket: string) => void;
}) {
  const shownPolicies = new Set<string>();
  const runByFirst = new Map(runs.map((r) => [r.firstId, r]));
  const lastRun = runs.at(-1);

  const renderTool = (e: Row) => {
    const d = e.body.result?.data;
    if (e.kind === "tool" && e.body.result?.ok) {
      if (e.body.name === "get_shop_capabilities" && d.services)
        return <ServiceOptions key={e.id} data={d} onAsk={(text) => prefill(text)} />;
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
        return <ServiceChoices key={e.id} data={d} onChoose={dispatch} />;
      }
      if (e.body.name === "compare_products")
        return <ComparisonCard key={e.id} data={d} />;
      if (e.body.name === "build_instrument_rig" && d?.slots)
        return <RigBuilderCard key={e.id} data={d} api={api} />;
      if (e.body.name === "apply_cart_command" || e.body.name === "get_cart_command")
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
        return <CartAddition key={e.id} data={d} api={api} me={me} eventId={e.id} />;
      if (e.body.name === "get_order_service_status")
        return <OrderServiceCard key={e.id} data={d} />;
      if (e.body.name === "append_service_message")
        return (
          <div key={e.id} className="action-bubble my-3 rounded-lg border border-hairline-soft bg-surface p-4 text-sm">
            <b className="font-medium">说明已保存到原服务单</b>
            <a
              className="mt-1 block font-medium underline-offset-4 hover:underline"
              href={"/support?ticket=" + d.ticket_ref}
            >
              查看回复与处理记录
            </a>
          </div>
        );
    }
    if (
      e.kind === "tool" &&
      ["search_products", "get_product", "browse_shopping_ideas"].includes(e.body.name) &&
      e.body.result?.ok
    )
      return (
        <CatalogCards
          key={e.id}
          result={d}
          onAction={(text, intent) => {
            if (!busy) dispatch(text, intent);
          }}
          onAsk={(text) => prefill(text, true)}
        />
      );
    if (CASE_TOOLS.includes(e.body.name) && d?.ticket_ref)
      return events.some(
        (later) =>
          later.id > e.id &&
          later.kind === "tool" &&
          later.body.result?.ok &&
          later.body.result.data?.ticket_ref === d.ticket_ref &&
          CASE_TOOLS.includes(later.body.name),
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
        <div
          className="quote-card my-3 flex animate-rise items-start justify-between gap-3 rounded-lg border border-hairline-soft bg-surface p-4 text-sm"
          key={e.id}
        >
          <div className="min-w-0">
            <small className="block text-xs text-ink-muted">商城核验 · 本次查询</small>
            <strong className="mt-1 block font-medium">
              {d.title} · {d.variant_label || d.sku}
            </strong>
            <span className="tabular mt-0.5 block text-ink-muted">
              购买 {d.quantity} 件 · 整项参考金额 {money(d.amount_cents)}
            </span>
          </div>
          <StatusTag
            tone={d.eligible ? "success" : d.decision === "ALREADY_EXISTS" ? "neutral" : "warning"}
          >
            {d.eligible
              ? "符合整项退货条件"
              : d.decision === "ALREADY_EXISTS"
                ? "该商品已有售后申请"
                : "当前不符合整项退货条件"}
          </StatusTag>
        </div>
      );
    if (e.body.name === "search_after_sales_policy" && Array.isArray(d)) {
      const signature = JSON.stringify(
        d.map((p) => [p.clause, p.version, p.content_hash, p.applicability]),
      );
      if (shownPolicies.has(signature)) return null;
      shownPolicies.add(signature);
      return (
        <div key={e.id} className={evidenceBox}>
          <Disclosure summary={"查看引用的商家条款（" + d.length + "）"}>
            <div className="space-y-3">
              {d.map((p: Row) => (
                <p key={p.clause}>
                  <b className="font-medium text-ink">{p.title}</b>
                  <span className="text-xs"> · {p.version} / {p.clause}</span>
                  <br />
                  {p.body}
                  <PolicyScope source={p} />
                </p>
              ))}
            </div>
          </Disclosure>
        </div>
      );
    }
    if (d?.confirmation_url && e.body.name === "prepare_return_application") {
      // Once the customer has decided, this card is history: it must not keep asking.
      const live: string | undefined =
        actionState?.action_ref === d.action_ref ? actionState?.state : undefined;
      const decided =
        ["APPROVED", "SUBMITTING", "UNKNOWN", "NEEDS_REVIEW", "SUCCEEDED"].includes(live ?? "") ||
        events.some(
          (later) =>
            later.id > e.id &&
            later.kind === "tool" &&
            later.body.name === "commit_return_application" &&
            later.body.arguments?.action_ref === d.action_ref,
        );
      const closed: Record<string, string> = {
        CANCELLED: "草案已撤销",
        EXPIRED: "确认已过期",
        SUPERSEDED: "已被新版方案替代",
        REJECTED: "未通过提交前复核",
      };
      const settled = decided || (!!live && !!closed[live]);
      return (
        <div
          key={e.id}
          className={cx(
            "action-bubble my-3 animate-rise overflow-hidden rounded-lg border bg-surface text-sm",
            settled ? "border-hairline-soft" : "border-agent",
          )}
        >
          <div
            className={cx(
              "flex items-center gap-2 px-4 py-2 text-xs font-medium",
              settled ? "bg-canvas text-ink-muted" : "bg-agent-soft text-agent-ink",
            )}
          >
            <Icon name={decided ? "check" : settled ? "close" : "lock"} className="size-3.5" />
            <small className="text-xs">退货申请方案　/　v{d.version}</small>
            <span className="ml-auto">{decided ? "已获本人批准" : settled ? closed[live!] : "等待本人确认"}</span>
          </div>
          <div className="flex items-center gap-3 p-4">
            <Art name={d.proposal?.title || ""} className="size-14" />
            <div className="min-w-0 flex-1">
              <b className="block font-medium">
                {d.proposal?.title} · {d.proposal?.quantity} 件
              </b>
              <span className="card-amount tabular mt-0.5 block text-ink-muted">
                整项参考金额{" "}
                <strong className="font-semibold text-ink">{money(d.proposal?.amount_cents)}</strong>
              </span>
            </div>
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline-soft px-4 py-3">
            <span className="text-xs text-ink-muted">
              {decided
                ? "已按批准的版本办理"
                : settled
                  ? "这一版方案不会再提交"
                  : "批准前不会向商城提交任何内容"}
            </span>
            {settled ? (
              <a
                className={buttonClass("secondary", "sm")}
                href={"/confirm/" + d.action_ref + "?chat=" + encodeURIComponent(chat)}
              >
                查看确认页 →
              </a>
            ) : (
              <a
                className={buttonClass("primary", "sm")}
                href={"/confirm/" + d.action_ref + "?chat=" + encodeURIComponent(chat)}
              >
                打开确认页 →
              </a>
            )}
          </div>
        </div>
      );
    }
    if (e.body.name === "search_orders" && Array.isArray(d) && d.length > 0)
      return (
        <div key={e.id} className={evidenceBox}>
          <Disclosure summary={"相关订单（" + d.length + "）"}>
            <div className="flex flex-wrap gap-2">
              {d.map((o: Row) => (
                <Button
                  key={o.order_ref}
                  size="sm"
                  variant="secondary"
                  className="quiet"
                  onClick={() => prefill("我选择订单 " + o.order_sn)}
                >
                  {o.order_sn} · {o.status}
                </Button>
              ))}
            </div>
          </Disclosure>
        </div>
      );
    if (e.body.name === "get_order" && d?.items)
      return (
        <div key={e.id} className={evidenceBox}>
          <Disclosure summary="订单中的商品">
            <div className="flex flex-wrap gap-2">
              {d.items.map((l: Row) => (
                <Button
                  size="sm"
                  variant="secondary"
                  className="quiet"
                  key={l.order_item_ref}
                  onClick={() =>
                    prefill(
                      "我选择 " + l.title + "，规格 " + l.sku + "，商品项 " + l.order_item_ref,
                    )
                  }
                >
                  {l.title} · {l.variant_label || l.sku}
                </Button>
              ))}
            </div>
          </Disclosure>
        </div>
      );
    if (e.body.name === "plan_pickup_route" && d?.ok) {
      const navUrl = typeof d.amap_nav_url === "string" && d.amap_nav_url.startsWith("https://uri.amap.com/") ? d.amap_nav_url : "";
      const modeCn = d.mode === "transit" ? "公交/地铁" : d.mode === "walking" ? "步行" : "驾车";
      return (
        <div key={e.id} className={evidenceBox}>
          <div className="rounded-lg border border-hairline bg-surface p-3.5 text-sm space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <strong className="font-semibold text-ink">{d.store_name || "自提门店"} · {modeCn}路线</strong>
              <span className="tabular text-xs font-medium text-ink">
                约 {d.distance_km} km · {d.duration_min} 分钟
                {d.cost_yuan != null ? ` · ¥${d.cost_yuan}` : ""}
              </span>
            </div>
            <p className="text-xs text-ink-2">{d.summary}</p>
            <p className="text-xs text-ink-muted">门店地址：{d.destination}（营业 {d.store_hours}）</p>
            {navUrl && (
              <div className="pt-1">
                <a href={navUrl} target="_blank" rel="noreferrer" className={buttonClass("primary", "sm")}>
                  打开高德地图导航 ↗
                </a>
              </div>
            )}
          </div>
        </div>
      );
    }
    if (e.body.name === "list_pickup_stores" && Array.isArray(d?.stores) && d.stores.length > 0) {
      return (
        <div key={e.id} className={evidenceBox}>
          <div className="space-y-2 rounded-lg border border-hairline bg-surface p-3.5 text-xs">
            <b className="block text-sm font-semibold text-ink">CC Shop 线下自提门店（{d.stores.length} 家）</b>
            {d.stores.map((st: Row) => {
              const navUrl = typeof st.amap_nav_url === "string" && st.amap_nav_url.startsWith("https://uri.amap.com/") ? st.amap_nav_url : "";
              return (
                <div key={st.owner || st.name} className="flex items-center justify-between gap-3 border-t border-hairline-soft pt-2 first:border-t-0 first:pt-0">
                  <div className="min-w-0 flex-1">
                    <b className="text-ink">{st.name}</b>
                    <span className="ml-1.5 text-ink-muted">{st.address}（{st.hours}）</span>
                  </div>
                  {navUrl && (
                    <a href={navUrl} target="_blank" rel="noreferrer" className={buttonClass("secondary", "sm", "shrink-0 whitespace-nowrap")}>
                      高德导航 ↗
                    </a>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      );
    }
    if (e.body.name === "check_delivery_eta_and_weather" && d?.ok) {
      const w = d.weather || {};
      return (
        <div key={e.id} className={evidenceBox}>
          <div className="rounded-lg border border-hairline bg-surface p-3.5 text-xs space-y-1">
            <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
              <strong className="font-semibold text-ink">{d.origin_city} → {d.destination_city || "收货地"}</strong>
              <span className="tabular font-medium text-ink">约 {d.distance_km} km · {d.eta_text}</span>
            </div>
            {w.weather && (
              <p className="text-ink-2">
                实时天气：{w.city || ""} {w.weather} {w.temperature_c}°C{w.humidity_pct != null ? ` · 湿度 ${w.humidity_pct}%` : ""}
              </p>
            )}
            {w.care_tip && <p className="text-ink-muted">{w.care_tip}</p>}
          </div>
        </div>
      );
    }
    return null;
  };

  return (
    <>
      {events.map((e, eventIndex) => {
        if (e.kind === "user") shownPolicies.clear();
        if (e.kind === "conversation_mode")
          return (
            <div key={e.id} className="conversation-mode my-3 flex justify-center" role="status">
              <span className="rounded-full bg-surface-2 px-3 py-1 text-xs text-ink-muted">
                {modeLabel(e.body)}
              </span>
            </div>
          );
        if (e.kind === "after_sales_choices")
          return <TrackingChoices key={e.id} data={e.body} onChoose={dispatch} />;
        if (e.kind === "after_sales_status")
          return <TrackingStatus key={e.id} data={e.body} />;
        if (e.kind === "service_entry")
          return (
            <div key={e.id} className={cx(assistCard, "action-bubble service-entry")}>
              <b className="font-medium">
                {e.body.kind === "order_status" ? "选择要查询的订单" : "选择要办理的商品"}
              </b>
              <span className="mt-0.5 block text-ink-muted">订单、规格和申请资格会从商城核对。</span>
              <div className="mt-3 flex flex-wrap gap-2">
                <Button size="sm" onClick={onPick}>
                  选择订单
                </Button>
                <LinkButton size="sm" variant="secondary" href="/returns">
                  查看已有售后
                </LinkButton>
              </div>
            </div>
          );
        if (e.kind === "tool") {
          const run = runByFirst.get(e.id);
          const card = renderTool(e);
          if (!run) return card;
          return (
            <div key={e.id}>
              <AgentTrace run={run} latest={run === lastRun} working={working && run === lastRun} />
              {card}
            </div>
          );
        }
        if (e.kind !== "user" && e.kind !== "assistant") return null;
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
        const mine = e.kind === "user";
        const shownQuestion =
          String(e.body.message).startsWith("正在咨询：") &&
          String(e.body.message).includes("\n")
            ? String(e.body.message).slice(String(e.body.message).indexOf("\n") + 1)
            : content;
        return (
          <div key={e.id} className={cx("my-3 flex animate-rise gap-2.5", mine && "justify-end")}>
            {!mine && <AgentMark className="mt-0.5" />}
            <div
              className={cx(
                "bubble min-w-0 rounded-lg px-4 py-3 text-sm",
                mine
                  ? "mine max-w-[85%] bg-ink text-white"
                  : "max-w-[92%] border border-hairline-soft bg-surface",
              )}
            >
              <div
                className={cx(
                  "byline mb-1 flex items-center gap-2 text-xs",
                  mine ? "text-inverse-muted" : "text-ink-muted",
                )}
              >
                <small className="text-xs">{mine ? "我" : "商城客服"}</small>
                {e.created && (
                  <time className="tabular">
                    {new Date(e.created).toLocaleTimeString("zh-CN", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </time>
                )}
              </div>
              {failure &&
                ["MODEL_RATE_LIMIT", "MODEL_QUEUE_BUSY", "MODEL_BUDGET"].includes(failure.code) && (
                  <ModelRecovery api={api} failure={failure} item={ctxItem} onChoose={onPick} />
                )}
              {!mine ? (
                <Suspense fallback={<p>{content}</p>}>
                  <SafeAnswer text={content} />
                </Suspense>
              ) : (
                <p className="whitespace-pre-wrap">{shownQuestion}</p>
              )}
              {!mine && (
                <ResponseFeedback
                  api={api}
                  eventId={e.id}
                  value={feedback[e.id]}
                  onSaved={(value) => onFeedback(e.id, value)}
                />
              )}
            </div>
          </div>
        );
      })}
    </>
  );
}
