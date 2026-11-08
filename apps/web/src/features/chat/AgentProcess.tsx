import { useState } from "react";
import { AgentMark, Icon, Spinner } from "../../ui/Icon";
import { cx } from "../../ui/cx";
import DecryptedText from "../../ui/reactbits/DecryptedText";
import ShinyText from "../../ui/reactbits/ShinyText";
import type { AgentRun, Progress, StageState, TraceStep } from "./agentSteps";

const statusStyle: Record<Progress["status"], string> = {
  idle: "bg-white/10 text-inverse-muted",
  running: "bg-agent/20 text-agent",
  waiting: "bg-agent text-white",
  done: "bg-white text-ink",
  attention: "bg-warning-soft text-warning",
  answered: "bg-white/10 text-white",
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
      <span className="grid size-7 animate-pop place-items-center rounded-full bg-white text-ink">
        <Icon name="check" className="size-4" strokeWidth={2.2} />
      </span>
    );
  if (state === "waiting")
    return (
      <span className="grid size-7 animate-glow place-items-center rounded-full bg-agent text-white">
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
    <span className="grid size-7 place-items-center rounded-full border border-white/15 text-inverse-muted">
      <Icon name={icon} className="size-3.5" />
    </span>
  );
}

const elapsed = (ms?: number) =>
  typeof ms !== "number" ? "" : ms >= 1000 ? (ms / 1000).toFixed(1) + " s" : ms + " ms";

function ToolRow({ step, dark }: { step: TraceStep; dark?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <li className="animate-rise py-1.5">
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
            {dark ? (
              <DecryptedText
                text={step.label}
                animateOn="view"
                sequential
                speed={35}
                useOriginalCharsOnly
                className="text-sm"
                encryptedClassName="text-sm text-agent"
              />
            ) : (
              <span className="truncate text-sm">{step.label}</span>
            )}
            <time className={cx("tabular shrink-0 text-xs", dark ? "text-inverse-muted" : "text-ink-subtle")}>
              {elapsed(step.ms)}
            </time>
          </span>
          {step.detail && (
            <span className={cx("mt-0.5 block text-xs break-words", dark ? "text-inverse-muted" : "text-ink-muted")}>
              {step.detail}
            </span>
          )}
        </span>
      </button>
      {open && (
        <p className={cx("mt-1 ml-7.5 font-mono text-[11px] break-all", dark ? "text-inverse-muted" : "text-ink-subtle")}>
          {step.name}
          {step.trace ? " · trace " + step.trace : ""}
        </p>
      )}
    </li>
  );
}

/** Desktop rail: a dark console that keeps the case in view beside the conversation. */
export function AgentPanel({ progress }: { progress: Progress }) {
  const { stages, steps, status, headline, action } = progress;
  const total = steps.reduce((sum, step) => sum + (step.ms || 0), 0);
  return (
    <aside
      aria-label="Agent 工作过程"
      className="hidden min-h-0 flex-col overflow-y-auto bg-inverse p-5 text-white lg:flex"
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
          <Spinner className="size-3 border-white/20 border-t-agent" />
          <ShinyText text="正在判断下一步…" color="#a9a8a3" shineColor="#ff8a4c" speed={1.4} />
        </p>
      ) : (
        <p className="mt-2 text-xs text-inverse-muted">{headline}</p>
      )}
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
                  stage.state === "pending" ? "text-inverse-muted" : "font-medium",
                  stage.state === "waiting" && "text-agent",
                )}
              >
                {stage.label}
              </p>
              {stage.note && (
                <p className="mt-0.5 text-xs break-words text-inverse-muted">{stage.note}</p>
              )}
            </div>
          </li>
        ))}
      </ol>
      <div className="mt-5 rounded-md border border-white/10 p-3">
        <p className="flex items-center gap-1.5 text-xs font-medium">
          <Icon name="shield" className="size-3.5 text-agent" />
          写入前必须本人确认
        </p>
        <p className="mt-1 text-xs leading-relaxed text-inverse-muted">
          {action?.version
            ? "批准只对方案 v" + action.version + " 有效，内容变化或过期后需要重新确认。"
            : "Agent 只能生成方案。批准绑定具体版本，旧版本或过期的确认不可用。"}
        </p>
      </div>
      {steps.length > 0 && (
        <div className="mt-5">
          <h4 className="flex justify-between text-xs font-medium text-inverse-muted">
            <span>工具调用 · {steps.length} 次</span>
            <span className="tabular">{elapsed(total)}</span>
          </h4>
          <ul className="mt-1 divide-y divide-white/10">
            {steps.map((step) => (
              <ToolRow key={step.id} step={step} dark />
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
      <p className="min-w-0 truncate text-xs text-inverse-muted" role="status">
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
    <div className="agent-trace my-3 animate-rise rounded-lg border border-hairline-soft bg-surface px-3 py-2 lg:hidden">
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
    <div className="my-3 flex animate-rise items-center gap-2.5 text-sm" role="status">
      <AgentMark className="size-6 [&_svg]:size-3.5" active />
      <ShinyText
        text={reconnecting ? "正在重新连接会话…" : "客服正在核对，请稍候…"}
        color="#7b7b78"
        shineColor="#ff5600"
        speed={1.5}
      />
    </div>
  );
}
