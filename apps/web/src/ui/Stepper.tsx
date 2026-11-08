import { cx } from "./cx";
import { Icon } from "./Icon";

export function Stepper({
  steps,
  current,
  className,
}: {
  steps: string[];
  /** Zero-based index of the active step. */
  current: number;
  className?: string;
}) {
  return (
    <ol className={cx("care-steps flex items-center gap-2 sm:gap-3", className)}>
      {steps.map((label, i) => {
        const done = i < current,
          active = i === current;
        return (
          <li
            key={label}
            aria-current={active ? "step" : undefined}
            className="flex min-w-0 flex-1 items-center gap-2 last:flex-none sm:gap-3"
          >
            <b
              className={cx(
                "tabular grid size-6 shrink-0 place-items-center rounded-full text-xs font-semibold",
                done || active ? "bg-ink text-white" : "bg-surface-2 text-ink-muted",
              )}
            >
              {done ? <Icon name="check" className="size-3.5" strokeWidth={2.2} /> : i + 1}
            </b>
            <span
              className={cx(
                "text-sm whitespace-nowrap",
                active ? "font-medium text-ink" : "text-ink-muted",
                !active && "hidden sm:inline",
              )}
            >
              {label}
            </span>
            {i < steps.length - 1 && <i className="h-px min-w-3 flex-1 bg-hairline" />}
          </li>
        );
      })}
    </ol>
  );
}
