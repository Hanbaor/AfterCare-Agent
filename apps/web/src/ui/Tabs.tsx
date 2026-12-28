import type { ReactNode } from "react";
import { Button } from "./Button";
import { cx } from "./cx";

/** Pill toggle group: the selected option lifts onto white. */
export const pillGroup =
  "scroll-hidden flex max-w-full items-center gap-1 overflow-x-auto rounded-full bg-surface-2 p-1";
export const pillItem = cx(
  "h-9 shrink-0 rounded-full px-3 text-xs font-medium whitespace-nowrap text-ink-muted transition-colors duration-150 sm:px-4 sm:text-sm",
  "hover:text-ink aria-pressed:bg-surface aria-pressed:text-ink aria-selected:bg-surface aria-selected:text-ink",
  "aria-[current=page]:bg-surface aria-[current=page]:text-ink",
);

export function Count({ children }: { children: ReactNode }) {
  return (
    <i className="tabular ml-1.5 text-xs font-normal text-ink-muted not-italic">
      {children}
    </i>
  );
}

export function Pagination({
  summary,
  onPrev,
  onNext,
  canPrev,
  canNext,
  className,
}: {
  summary: ReactNode;
  onPrev: () => void;
  onNext: () => void;
  canPrev: boolean;
  canNext: boolean;
  className?: string;
}) {
  return (
    <div className={cx("pagination flex items-center justify-center gap-4", className)}>
      <Button variant="secondary" size="sm" disabled={!canPrev} onClick={onPrev}>
        上一页
      </Button>
      <span className="tabular text-sm text-ink-muted">{summary}</span>
      <Button variant="secondary" size="sm" disabled={!canNext} onClick={onNext}>
        下一页
      </Button>
    </div>
  );
}
