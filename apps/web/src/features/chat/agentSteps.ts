// Derives the customer-visible Agent process purely from persisted chat events.
// Tool events are written after each call completes, so "in progress" can only ever
// mean "still working on the next step"; a step is never shown as started before it ran.
import { money, type Row } from "../../lib/types";

export type StageKey =
  | "locate"
  | "policy"
  | "eligibility"
  | "confirm"
  | "submit"
  | "verify";

export const STAGES: { key: StageKey; label: string; icon: string }[] = [
  { key: "locate", label: "定位订单", icon: "orders" },
  { key: "policy", label: "检索政策", icon: "policy" },
  { key: "eligibility", label: "核验资格", icon: "shield" },
  { key: "confirm", label: "等待确认", icon: "lock" },
  { key: "submit", label: "提交申请", icon: "send" },
  { key: "verify", label: "回查结果", icon: "refresh" },
];

const TOOLS: Record<string, { label: string; stage?: StageKey; icon: string }> =
  {
    search_orders: { label: "查询本人订单", stage: "locate", icon: "orders" },
    get_order: { label: "读取订单明细", stage: "locate", icon: "orders" },
    get_order_service_status: {
      label: "核对订单状态",
      stage: "locate",
      icon: "orders",
    },
    search_after_sales_policy: {
      label: "检索售后政策",
      stage: "policy",
      icon: "policy",
    },
    check_return_eligibility: {
      label: "核验退货资格",
      stage: "eligibility",
      icon: "shield",
    },
    prepare_return_application: {
      label: "生成退货方案",
      stage: "confirm",
      icon: "lock",
    },
    cancel_return_draft: { label: "撤销退货草案", icon: "close" },
    commit_return_application: {
      label: "提交已批准方案",
      stage: "submit",
      icon: "send",
    },
    get_action: { label: "回查办理任务", stage: "verify", icon: "refresh" },
    get_after_sales_application: {
      label: "回查商城申请",
      stage: "verify",
      icon: "refresh",
    },
    list_after_sales: { label: "查询售后记录", icon: "list" },
    search_after_sales_records: { label: "查询售后记录", icon: "list" },
    create_handoff: { label: "创建人工工单", icon: "help" },
    create_service_request: { label: "登记服务诉求", icon: "help" },
    append_service_message: { label: "补充到服务单", icon: "message" },
    get_service_request: { label: "读取服务单", icon: "message" },
    list_service_requests: { label: "查询服务记录", icon: "list" },
    search_service_requests: { label: "查询服务记录", icon: "list" },
    search_products: { label: "pgvector 语义与库存检索", icon: "search" },
    build_instrument_rig: { label: "AI 交互乐器配单", icon: "search" },
    browse_shopping_ideas: { label: "浏览商品推荐", icon: "search" },
    get_product: { label: "读取商品详情", icon: "search" },
    compare_products: { label: "对比商品", icon: "list" },
    get_cart: { label: "读取购物车", icon: "cart" },
    prepare_cart_addition: { label: "核对加购信息", icon: "cart" },
    apply_cart_command: { label: "更新购物车", icon: "cart" },
    get_cart_command: { label: "回查购物车操作", icon: "cart" },
    get_shop_capabilities: { label: "读取服务能力", icon: "help" },
    list_pickup_stores: { label: "查询自提门店", icon: "pickup" },
    plan_pickup_route: { label: "高德路线规划", icon: "pickup" },
    check_delivery_eta_and_weather: { label: "高德测距与天气", icon: "search" },
  };

function detail(name: string, data: Row | undefined): string {
  if (!data) return "";
  switch (name) {
    case "search_orders":
      return Array.isArray(data) ? "找到 " + data.length + " 笔订单" : "";
    case "get_order":
      return (
        "订单尾号 " +
        String(data.order_sn || "").slice(-6) +
        (data.items ? " · " + data.items.length + " 件商品" : "")
      );
    case "search_after_sales_policy":
      return Array.isArray(data) ? "命中 " + data.length + " 条商家条款" : "";
    case "check_return_eligibility":
      return data.eligible
        ? "符合整项退货 · " + money(data.amount_cents)
        : data.decision === "ALREADY_EXISTS"
          ? "该商品已有售后申请"
          : "当前不符合整项退货";
    case "prepare_return_application":
      return data.state === "HUMAN_REVIEW"
        ? "需要人工核查"
        : "方案 v" + data.version + " · 等待本人确认";
    case "commit_return_application":
      return data.application
        ? "申请编号 " + data.application
        : data.state === "UNKNOWN"
          ? "回执未取得，正在按原操作核对"
          : "";
    case "get_after_sales_application":
      return data.status ? "商城状态：" + data.status : "";
    case "create_handoff":
    case "create_service_request":
      return data.ticket_ref
        ? "工单 " + String(data.ticket_ref).slice(0, 8).toUpperCase()
        : "";
    default:
      return "";
  }
}

export type TraceStep = {
  id: number;
  name: string;
  label: string;
  icon: string;
  stage?: StageKey;
  ok: boolean;
  ms?: number;
  detail: string;
  trace?: string;
};

export function toStep(e: Row): TraceStep {
  const meta = TOOLS[e.body.name] || { label: e.body.name, icon: "list" };
  const ok = !!e.body.result?.ok;
  return {
    id: e.id,
    name: e.body.name,
    label: meta.label,
    icon: meta.icon,
    stage: meta.stage,
    ok,
    ms: e.body.ms,
    detail: ok
      ? detail(e.body.name, e.body.result?.data)
      : e.body.result?.error?.message || "这一步未取得结果",
    trace: e.body.result?.trace_id,
  };
}

export type AgentRun = { firstId: number; steps: TraceStep[] };

/** Consecutive tool calls between two chat messages form one run. */
export function buildRuns(events: Row[]) {
  const runs: AgentRun[] = [];
  let current: AgentRun | null = null;
  for (const e of events) {
    if (e.kind === "user" || e.kind === "assistant") current = null;
    if (e.kind !== "tool") continue;
    if (!current) {
      current = { firstId: e.id, steps: [] };
      runs.push(current);
    }
    current.steps.push(toStep(e));
  }
  return runs;
}

const STALE_AFTER_MS = 180_000;

/** Whether a job is still expected to produce output for this chat. */
export function isWorking(events: Row[], waiting: boolean) {
  if (waiting) return true;
  const last = events.at(-1);
  if (!last?.created || Date.now() - Date.parse(last.created) > STALE_AFTER_MS)
    return false;
  const speech = events.filter((e) => e.kind === "user" || e.kind === "assistant").at(-1);
  const tool = events.filter((e) => e.kind === "tool").at(-1);
  return speech?.kind === "user" || (!!tool && (!speech || tool.id > speech.id));
}

export type StageState = "pending" | "done" | "waiting" | "attention";
export type StageView = {
  key: StageKey;
  label: string;
  icon: string;
  state: StageState;
  note: string;
};
export type Progress = {
  status: "idle" | "running" | "waiting" | "done" | "attention" | "answered";
  headline: string;
  stages: StageView[];
  steps: TraceStep[];
  action?: Row;
  application?: string;
};

/** Action states in which the customer's approval has already been recorded. */
const APPROVED_STATES = ["APPROVED", "SUBMITTING", "UNKNOWN", "NEEDS_REVIEW", "SUCCEEDED"];
const CLOSED_NOTES: Record<string, string> = {
  CANCELLED: "方案已撤销",
  EXPIRED: "方案已过期，需要重新确认",
  SUPERSEDED: "已被新版方案替代",
};

/**
 * `actionState` is the server's current record for the latest proposal. The confirmation
 * page commits on its own, so chat events alone cannot tell whether a proposal was approved.
 */
export function caseProgress(
  events: Row[],
  working: boolean,
  actionState?: Row,
): Progress {
  const prepared = events
    .map(
      (e) =>
        e.kind === "tool" &&
        e.body.name === "prepare_return_application" &&
        !!e.body.result?.ok,
    )
    .lastIndexOf(true);
  const anchor = prepared >= 0 ? prepared : events.length - 1;
  let start = 0;
  for (let i = anchor; i >= 0; i--) {
    if (events[i].kind === "user") {
      start = i;
      break;
    }
  }
  const scoped = events.slice(start).filter((e) => e.kind === "tool");
  const steps = scoped.map(toStep);
  const action = prepared >= 0 ? events[prepared].body.result.data : undefined;
  const commit = scoped.filter((e) => e.body.name === "commit_return_application").at(-1);
  const committedOk = !!commit?.body.result?.ok;
  const commitState = commit?.body.result?.data?.state;
  const review = action?.state === "HUMAN_REVIEW";
  const current = actionState?.action_ref === action?.action_ref ? actionState : undefined;
  const liveState: string | undefined = current?.state;
  const approved = !!commit || APPROVED_STATES.includes(liveState ?? "");
  const located = steps.some((s) => s.ok && (s.stage === "eligibility" || s.stage === "confirm"));

  const stages: StageView[] = STAGES.map((stage) => {
    const hits = steps.filter((s) => s.stage === stage.key);
    // Eligibility re-checked after submission only reports the application that now exists,
    // so the stage keeps the result the proposal was actually based on.
    const last = stage.key === "eligibility" ? hits[0] : hits.at(-1);
    let state: StageState = "pending";
    let note = "";
    if (last) {
      state = hits.some((s) => s.ok) ? "done" : "attention";
      note = last.detail;
    }
    if (stage.key === "confirm" && action) {
      if (review) {
        state = "attention";
        note = "需要人工核查，不会生成确认链接";
      } else if (approved) {
        state = "done";
        note = "方案 v" + action.version + " 已获本人批准";
      } else if (liveState && CLOSED_NOTES[liveState]) {
        state = "pending";
        note = CLOSED_NOTES[liveState];
      } else if (liveState === "REJECTED") {
        state = "attention";
        note = "提交前复核未通过，没有写入商城";
      } else {
        state = "waiting";
        note = "方案 v" + action.version + " · 批准前不写入商城";
      }
    }
    if (stage.key === "locate" && !last && located) {
      state = "done";
      note = "由所选订单商品带入";
    }
    if (stage.key === "submit") {
      const outcome = liveState ?? (committedOk ? commitState : undefined);
      if (outcome === "SUCCEEDED") {
        state = "done";
        note = "申请编号 " + (current?.application ?? commit?.body.result?.data?.application);
      } else if (outcome === "UNKNOWN" || outcome === "NEEDS_REVIEW") {
        state = "attention";
        note = "结果待核对，不会重复提交";
      } else if (outcome === "APPROVED" || outcome === "SUBMITTING") {
        state = "waiting";
        note = "已批准，正在提交";
      }
    }
    return { key: stage.key, label: stage.label, icon: stage.icon, state, note };
  });

  const verified = stages[5].state === "done";
  let status: Progress["status"] = "idle";
  let headline = "描述问题后，这里会显示每一步";
  if (working) {
    status = "running";
    headline = "Agent 正在处理";
  } else if (stages.some((s) => s.state === "attention")) {
    status = "attention";
    headline = "需要进一步核对";
  } else if (stages[3].state === "waiting") {
    status = "waiting";
    headline = "等待你确认方案";
  } else if (verified && stages[4].state === "done") {
    status = "done";
    headline = "已提交并完成回查";
  } else if (steps.length) {
    status = "answered";
    headline = "本轮已答复";
  }
  return {
    status,
    headline,
    stages,
    steps,
    action,
    application: current?.application ?? commit?.body.result?.data?.application ?? undefined,
  };
}
