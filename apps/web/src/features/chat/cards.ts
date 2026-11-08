import { cx } from "../../ui/cx";

/** Shared surface for every structured card rendered inside the conversation. */
export const assistCard = cx(
  "assistance-card my-3 animate-rise rounded-lg border border-hairline-soft bg-surface p-4 text-sm",
  "[&>h3]:text-base [&>small]:block [&>small]:text-xs [&>small]:text-ink-muted",
);
export const chipClass =
  "h-8 shrink-0 rounded-full border border-hairline bg-surface px-3 text-xs font-medium whitespace-nowrap text-ink transition-colors hover:border-ink disabled:opacity-40";
