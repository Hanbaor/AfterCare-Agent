import { Icon } from "../../ui/Icon";

export function QuantityStepper({
  value,
  onChange,
  max,
  decreaseLabel = "减少数量",
  increaseLabel = "增加数量",
  disabled,
}: {
  value: number;
  onChange: (next: number) => void;
  max: number;
  decreaseLabel?: string;
  increaseLabel?: string;
  disabled?: boolean;
}) {
  const step =
    "grid size-9 place-items-center text-ink-muted transition-colors hover:text-ink disabled:opacity-30";
  return (
    <div className="qty inline-flex items-center rounded-md border border-hairline bg-surface">
      <button
        className={step}
        aria-label={decreaseLabel}
        disabled={disabled || value <= 1}
        onClick={() => onChange(value - 1)}
      >
        <Icon name="minus" className="size-4" />
      </button>
      <b className="tabular w-9 text-center text-sm font-medium">{value}</b>
      <button
        className={step}
        aria-label={increaseLabel}
        disabled={disabled || value >= max}
        onClick={() => onChange(value + 1)}
      >
        <Icon name="plus" className="size-4" />
      </button>
    </div>
  );
}
