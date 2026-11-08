import type { ReactNode } from "react";
import { cx } from "./cx";

export type Tone = "neutral" | "success" | "warning" | "danger" | "agent";

const tones: Record<Tone, string> = {
  neutral: "bg-surface-2 text-ink-muted",
  success: "bg-success-soft text-success",
  warning: "bg-warning-soft text-warning",
  danger: "bg-danger-soft text-danger",
  agent: "bg-agent-soft text-agent-ink",
};
const dots: Record<Tone, string> = {
  neutral: "bg-ink-subtle",
  success: "bg-success",
  warning: "bg-warning",
  danger: "bg-danger",
  agent: "bg-agent",
};

export function StatusTag({
  tone = "neutral",
  children,
  className,
  dot = true,
  ...rest
}: {
  tone?: Tone;
  children: ReactNode;
  className?: string;
  dot?: boolean;
} & Record<`data-${string}`, string | undefined>) {
  return (
    <span
      {...rest}
      className={cx(
        "inline-flex h-6 items-center gap-1.5 rounded-xs px-2 text-xs font-medium whitespace-nowrap",
        tones[tone],
        className,
      )}
    >
      {dot && <i className={cx("size-1.5 rounded-full", dots[tone])} />}
      {children}
    </span>
  );
}

/** Text-based lookup for statuses that arrive as already-localised strings. */
export function toneForStatus(status?: string): Tone {
  const s = status || "";
  if (/拒绝|失败|未受理|异常/.test(s)) return "danger";
  if (/待.*确认|待确认/.test(s)) return "agent";
  if (/完成|已登记|已解决|已结束/.test(s)) return "success";
  if (/过期|撤销|替代|取消/.test(s)) return "neutral";
  if (/待|中|核对|核查|审核|受理/.test(s)) return "warning";
  return "neutral";
}
