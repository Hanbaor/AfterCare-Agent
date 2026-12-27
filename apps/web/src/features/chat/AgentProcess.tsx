import { useState } from "react";
import { AgentMark, Icon, Spinner } from "../../ui/Icon";
import { cx } from "../../ui/cx";
import type { AgentRun, Progress, StageState, TraceStep } from "./agentSteps";

const statusStyle: Record<Progress["status"], string> = {
  idle: "bg-hairline-soft text-ink-muted",
  running: "bg-accent-soft text-accent",
  waiting: "bg-agent text-white",
  done: "bg-success-soft text-success",
  attention: "bg-warning-soft text-warning",
  answered: "bg-hairline-soft text-ink",
};
const statusLabel: Record<Progress["status"], string> = {
  idle: "待开始",
  running: "处理中",
  waiting: "待你确认",
  done: "已完成",
  attention: "需核对",
  answered: "已答复",
};

function Node({ state, icon }: { state: StageState; icon: string }) {
  if (state === "done")
    return (
      <span className="grid size-7 place-items-center rounded-full bg-ink text-white">
        <Icon name="check" className="size-4" strokeWidth={2.2} />
      </span>
    );
  if (state === "waiting")
    return (
      <span className="grid size-7 place-items-center rounded-full bg-agent text-white">
        <Icon name="lock" className="size-3.5" />
      </span>
    );
  if (state === "attention")
    return (
      <span className="grid size-7 place-items-center rounded-full bg-warning-soft text-warning">
        <Icon name="alert" className="size-3.5" />
      </span>
    );
  return (
    <span className="grid size-7 place-items-center rounded-full border border-hairline text-ink-muted">
      <Icon name={icon} className="size-3.5" />
    </span>
  );
}

const elapsed = (ms?: number) =>
  typeof ms !== "number" ? "" : ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : ms + " ms";

function ToolRow({ step, dark }: { step: TraceStep; dark?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="py-1.5">
      <button
        className="flex w-full items-start gap-2.5 text-left"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
      >
        <span
          className={cx(
            "mt-0.5 grid size-5 shrink-0 place-items-center rounded-full",
            !step.ok ? "text-warning" : dark ? "text-agent" : "text-ink",
          )}
        >
          <Icon name={step.ok ? "check" : "alert"} className="size-3.5" strokeWidth={2.2} />
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex items-baseline justify-between gap-2">
<span className="truncate text-sm">{step.label}</span>
            <time className={cx("tabular shrink-0 text-xs", dark ? "text-ink-muted" : "text-ink-subtle")}>
              {elapsed(step.ms)}
            </time>
          </span>
          {step.detail && (
            <span className={cx("mt-0.5 block text-xs break-words", dark ? "text-ink-muted" : "text-ink-muted")}>
              {step.detail}
            </span>
          )}
        </span>
      </button>
      {open && (
        <p className={cx("mt-1 ml-7.5 font-mono text-[11px] break-all", dark ? "text-ink-muted" : "text-ink-subtle")}>
          {step.name}
          {step.trace ? " · trace " + step.trace : ""}
        </p>
      )}
    </li>
  );
}

/** Desktop rail: a dark console that keeps the case in view beside the conversation. */
export function AgentPanel({ progress, memoryCount = 0 }: { progress: Progress; memoryCount?: number }) {
  const { stages, steps, status, headline, action } = progress;
  const isShoppingMode =
    steps.length > 0 &&
    steps.every((s) =>
      [
        "search_products",
        "browse_shopping_ideas",
        "get_product",
        "compare_products",
        "build_instrument_rig",
        "get_cart",
        "prepare_cart_addition",
        "apply_cart_command",
        "list_pickup_stores",
        "plan_pickup_route",
      ].includes(s.name),
    );
  const total = steps.reduce((sum, step) => sum + (step.ms || 0), 0);
  return (
    <aside
      aria-label="Agent 工作过程"
      className="hidden min-h-0 flex-col overflow-y-auto border-l border-hairline-soft bg-canvas p-5 text-ink lg:flex"
    >
      <div className="flex items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm">
          <AgentMark className="size-5 [&_svg]:size-3" active={status === "running"} />
          Agent 工作过程
        </h3>
        <span className={cx("rounded-xs px-2 py-0.5 text-xs font-medium", statusStyle[status])}>
          {statusLabel[status]}
        </span>
      </div>
      {status === "running" ? (
        <p className="mt-2 flex items-center gap-1.5 text-xs">
          <Spinner className="size-3 border-hairline border-t-ink" />
          <span className="text-ink-muted">正在查询并处理…</span>
        </p>
      ) : (
        <p className="mt-2 text-xs text-ink-muted">{headline}</p>
      )}
      {memoryCount > 0 && (
        <a
          href="/account"
          className="mt-3 flex items-center justify-between gap-2 rounded-lg border border-[#e6e3dc] bg-surface px-3 py-2 text-xs text-ink transition-colors hover:border-ink"
        >
          <span className="font-medium">CoALA 长期记忆已加载</span>
          <span className="tabular rounded-full bg-ink px-2 py-0.5 text-[10px] font-semibold text-white">
            {memoryCount} 条 ›
          </span>
        </a>
      )}
      {isShoppingMode ? (
        <ol className="mt-4 space-y-2.5 text-xs text-ink-2">
          <li className="flex items-center gap-2"><span className="grid size-5 place-items-center rounded-full bg-ink text-[10px] text-white">1</span>加载乐手 CoALA 偏好与规则</li>
          <li className="flex items-center gap-2"><span className="grid size-5 place-items-center rounded-full bg-ink text-[10px] text-white">2</span>pgvector 512d 语义与实时库存检索</li>
          <li className="flex items-center gap-2"><span className="grid size-5 place-items-center rounded-full bg-ink text-[10px] text-white">3</span>核验多规格价格与门店自提能力</li>
          <li className="flex items-center gap-2"><span className="grid size-5 place-items-center rounded-full bg-ink text-[10px] text-white">4</span>生成交互推荐 / 配单并沉淀新记忆</li>
        </ol>
      ) : (
      <ol className="mt-5">
        {stages.map((stage, i) => (
          <li key={stage.key} className="relative flex gap-3 pb-5 last:pb-0">
            {i < stages.length - 1 && (
              <i
                className={cx(
                  "absolute top-7 bottom-0 left-3.5 w-px -translate-x-1/2 transition-colors duration-500",
                  stage.state === "done" ? "bg-white" : "bg-white/15",
                )}
              />
            )}
            <Node state={stage.state} icon={stage.icon} />
            <div className="min-w-0 pt-0.5">
              <p
                className={cx(
                  "text-sm",
                  stage.state === "pending" ? "text-ink-muted" : "font-medium",
                  stage.state === "waiting" && "text-agent",
                )}
              >
                {stage.label}
              </p>
              {stage.note && (
                <p className="mt-0.5 text-xs break-words text-ink-muted">{stage.note}</p>
              )}
            </div>
          </li>
        ))}
      </ol>
      )}
      <div className="mt-5 rounded-md border border-hairline-soft p-3">
        <p className="flex items-center gap-1.5 text-xs font-medium">
          <Icon name="shield" className="size-3.5 text-agent" />
          写入前必须本人确认
        </p>
        <p className="mt-1 text-xs leading-relaxed text-ink-muted">
          {action?.version
            ? "批准只对方案 v" + action.version + " 有效，内容变化或过期后需要重新确认。"
            : "Agent 只能生成方案。批准绑定具体版本，旧版本或过期的确认不可用。"}
        </p>
      </div>
      {steps.length > 0 && (
        <div className="mt-5">
          <h4 className="flex justify-between text-xs font-medium text-ink-muted">
            <span>工具调用 · {steps.length} 次</span>
            <span className="tabular">{elapsed(total)}</span>
          </h4>
          <ul className="mt-1 divide-y divide-hairline-soft">
            {steps.map((step) => (
              <ToolRow key={step.id} step={step} />
            ))}
          </ul>
        </div>
      )}
    </aside>
  );
}

/** Below lg: one compact progress line under the chat toolbar. */
export function AgentStrip({ progress }: { progress: Progress }) {
  const { stages, status, headline } = progress;
  if (status === "idle") return null;
  const focus =
    stages.find((s) => s.state === "waiting" || s.state === "attention") ||
    stages.filter((s) => s.state === "done").at(-1);
  return (
    <div className="flex shrink-0 items-center gap-3 bg-inverse px-4 py-2 text-white lg:hidden">
      <ol className="flex items-center gap-1" aria-hidden="true">
        {stages.map((s) => (
          <li
            key={s.key}
            className={cx(
              "h-1 w-4 rounded-full transition-colors duration-500",
              s.state === "done" && "bg-white",
              s.state === "waiting" && "bg-agent",
              s.state === "attention" && "bg-warning",
              s.state === "pending" && "bg-white/20",
            )}
          />
        ))}
      </ol>
      <p className="min-w-0 truncate text-xs text-ink-muted" role="status">
        {focus ? focus.label + " · " : ""}
        {headline}
      </p>
    </div>
  );
}

/** Below lg the rail is hidden, so each run is shown inline in the conversation. */
export function AgentTrace({
  run,
  working,
  latest,
}: {
  run: AgentRun;
  working: boolean;
  latest: boolean;
}) {
  const [expanded, setExpanded] = useState<boolean | null>(null);
  const open = expanded ?? latest;
  return (
    <div className="agent-trace my-3 rounded-lg border border-hairline-soft bg-surface px-3 py-2 lg:hidden">
      <button
        className="flex w-full items-center gap-2 py-1 text-left"
        aria-expanded={open}
        onClick={() => setExpanded(!open)}
      >
        <AgentMark className="size-5 [&_svg]:size-3" active={working} />
        <span className="flex-1 text-sm font-medium">
          {working ? "Agent 正在处理" : "Agent 已完成 " + run.steps.length + " 步"}
        </span>
        <Icon
          name="chevronDown"
          className={cx("size-4 text-ink-muted transition-transform", open && "rotate-180")}
        />
      </button>
      {open && (
        <ul className="mt-1 divide-y divide-hairline-soft">
          {run.steps.map((step) => (
            <ToolRow key={step.id} step={step} />
          ))}
          {working && (
            <li className="flex items-center gap-2.5 py-2 text-sm text-ink-muted">
              <Spinner className="ml-0.5 border-t-agent" />
              正在判断下一步…
            </li>
          )}
        </ul>
      )}
    </div>
  );
}

export function WorkingRow({ reconnecting }: { reconnecting?: boolean }) {
  return (
    <div className="my-3 flex items-center gap-2.5 text-sm" role="status">
      <AgentMark className="size-6 [&_svg]:size-3.5" active />
<span className="text-ink-muted">{reconnecting ? "正在重新连接会话…" : "客服正在核对，请稍候…"}</span>
    </div>
  );
}
