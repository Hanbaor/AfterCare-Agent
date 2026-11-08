import type { ReactNode } from "react";
import { cx } from "./cx";

export const controlClass = cx(
  "w-full rounded-md border border-hairline bg-surface px-3.5 text-sm text-ink",
  "transition-colors duration-150 placeholder:text-ink-subtle",
  "hover:border-ink-subtle focus:border-ink focus:outline-none",
  "disabled:opacity-50",
);
export const inputClass = cx(controlClass, "h-11");
export const textareaClass = cx(controlClass, "resize-y py-2.5 leading-relaxed");
export const selectClass = cx(
  controlClass,
  "select-chevron h-11 appearance-none pr-9",
);
export const labelClass = "block text-sm font-medium text-ink";

/** Wraps a control in its label so the accessible name stays attached. */
export function Field({
  label,
  hint,
  children,
  className,
}: {
  label: ReactNode;
  hint?: ReactNode;
  children: ReactNode;
  className?: string;
}) {
  return (
    <label className={cx("block", className)}>
      <span className={cx(labelClass, "mb-1.5")}>{label}</span>
      {children}
      {hint && <span className="mt-1.5 block text-xs text-ink-muted">{hint}</span>}
    </label>
  );
}

export function Requirement({ required }: { required: boolean }) {
  return (
    <em className="ml-1 text-xs font-normal text-ink-muted not-italic">
      {required ? "必填" : "选填"}
    </em>
  );
}
