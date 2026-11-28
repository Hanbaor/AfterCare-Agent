import type { HTMLAttributes, ReactNode } from "react";
import { cx } from "./cx";

export const cardClass =
  "rounded-xl border border-hairline-soft bg-surface shadow-card";

export function Card({
  className,
  ...props
}: HTMLAttributes<HTMLElement>) {
  return <section className={cx(cardClass, "p-5 md:p-6", className)} {...props} />;
}

export function SectionHeading({
  title,
  eyebrow,
  action,
  className,
}: {
  title: ReactNode;
  eyebrow?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cx("flex items-end justify-between gap-4", className)}>
      <div className="min-w-0">
        {eyebrow && <p className="mb-1 text-sm font-medium text-ink-muted">{eyebrow}</p>}
        <h2 className="text-card">{title}</h2>
      </div>
      {action}
    </div>
  );
}

/** Label / value rows used by proposals, receipts and specifications. */
export function DetailList({
  rows,
  className,
}: {
  rows: [ReactNode, ReactNode, string?][];
  className?: string;
}) {
  return (
    <dl className={cx("divide-y divide-hairline-soft", className)}>
      {rows.map(([label, value, valueClass], i) => (
        <div
          key={i}
          className="grid grid-cols-[6.5rem_minmax(0,1fr)] items-baseline gap-3 py-3 first:pt-0 last:pb-0"
        >
          <dt className="text-sm text-ink-muted">{label}</dt>
          <dd className={cx("text-sm break-words", valueClass)}>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

export function Disclosure({
  summary,
  children,
  className,
  open,
}: {
  summary: ReactNode;
  children: ReactNode;
  className?: string;
  open?: boolean;
}) {
  return (
    <details className={cx("group", className)} open={open}>
      <summary className="flex items-center justify-between gap-3 text-sm font-medium">
        <span className="min-w-0">{summary}</span>
        <svg
          viewBox="0 0 24 24"
          aria-hidden="true"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.6"
          strokeLinecap="round"
          strokeLinejoin="round"
          className="size-4 shrink-0 text-ink-muted transition-transform group-open:rotate-180"
        >
          <path d="M5 9l7 7 7-7" />
        </svg>
      </summary>
      <div className="mt-3 text-sm text-ink-muted">{children}</div>
    </details>
  );
}
