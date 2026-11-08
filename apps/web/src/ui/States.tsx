import type { ReactNode } from "react";
import { Button } from "./Button";
import { cx } from "./cx";
import { Icon, Spinner } from "./Icon";

export function LoadingState({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div
      role="status"
      className={cx(
        "flex items-center justify-center gap-2.5 py-16 text-sm text-ink-muted",
        className,
      )}
    >
      <Spinner />
      {children}
    </div>
  );
}

export function ErrorState({
  message,
  retry,
  retryLabel = "重新加载",
  className,
}: {
  message: ReactNode;
  retry?: () => void;
  retryLabel?: string;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cx(
        "flex flex-wrap items-center gap-3 rounded-md bg-danger-soft px-4 py-3 text-sm text-danger",
        className,
      )}
    >
      <Icon name="alert" className="size-4" />
      <p className="min-w-0 flex-1 break-words">{message}</p>
      {retry && (
        <Button variant="danger" size="sm" onClick={retry}>
          {retryLabel}
        </Button>
      )}
    </div>
  );
}

export function EmptyState({
  icon = "orders",
  title,
  description,
  action,
  className,
}: {
  icon?: string;
  title: ReactNode;
  description?: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cx("flex flex-col items-center px-6 py-14 text-center", className)}>
      <span className="mb-4 grid size-12 place-items-center rounded-full bg-canvas text-ink-muted">
        <Icon name={icon} />
      </span>
      <h3 className="text-base">{title}</h3>
      {description && (
        <p className="mt-1.5 max-w-sm text-sm text-ink-muted">{description}</p>
      )}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Notice({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: "neutral" | "success" | "warning";
  className?: string;
}) {
  const palette = {
    neutral: "bg-surface-2 text-ink",
    success: "bg-success-soft text-success",
    warning: "bg-warning-soft text-warning",
  };
  return (
    <p
      role="status"
      className={cx("rounded-md px-4 py-3 text-sm", palette[tone], className)}
    >
      {children}
    </p>
  );
}
