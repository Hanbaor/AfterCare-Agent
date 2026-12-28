import { cx } from "./cx";

const paths: Record<string, string> = {
  image: "M3 3h18v18H3zM3 16l5-5 5 5 3-3 5 5M16 7h.01",
  home: "M3 10 12 3l9 7M5 9v12h5v-7h4v7h5V9",
  category: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  cart: "M2 3h3l3 13h11l3-10H6M9 21h.01M18 21h.01",
  bag: "M5 8h14l1 13H4L5 8zm3 0V6a4 4 0 0 1 8 0v2",
  user: "M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21v-2a8 8 0 0 1 16 0v2",
  repair:
    "M14 5a5 5 0 0 0-6 6l-5 5a2 2 0 0 0 4 4l5-5a5 5 0 0 0 6-6l-3 3-3-3 3-3",
  message: "M3 4h18v13H9l-6 4V4zM7 8h10M7 12h6",
  help: "M4 13v-2a8 8 0 0 1 16 0v4q0 5-5 5h-2M4 11h3v6H5q-2 0-2-2v-2q0-2 1-2zm16 0h-3v6h2q2 0 2-2v-2q0-2-1-2z",
  orders: "M6 3h12v18H6zM9 8h6M9 12h6M9 16h4",
  pickup: "M3 7h18v14H3zM3 7l4-4h10l4 4M12 7v14M8 3l4 4 4-4",
  return: "M8 5H3v5M3 5l5 5M4 9a8 8 0 1 0 4-5",
  search: "M16 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm-2 4 7 7",
  check: "M5 12.5 10 17.5 19.5 7",
  close: "M6 6l12 12M18 6 6 18",
  chevronRight: "M9 5l7 7-7 7",
  chevronLeft: "M15 5l-7 7 7 7",
  chevronDown: "M5 9l7 7 7-7",
  arrowRight: "M4 12h15M13 6l6 6-6 6",
  arrowDown: "M12 4v15M6 13l6 6 6-6",
  plus: "M12 5v14M5 12h14",
  minus: "M5 12h14",
  refresh: "M20 11a8 8 0 1 0-2.3 6.3M20 5v6h-6",
  policy: "M6 3h9l4 4v14H6zM14 3v5h5M9 13h7M9 17h5",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6l8-3zM8.5 12l2.5 2.5 4.5-5",
  clock: "M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2",
  alert: "M12 3 2 20h20L12 3zM12 10v4M12 17h.01",
  send: "M4 12 20 4l-4 16-4-7-8-1z",
  spark: "M12 3l1.9 5.6L19.5 10.5l-5.6 1.9L12 18l-1.9-5.6L4.5 10.5l5.6-1.9L12 3zM19 16.5l.7 1.9 1.8.6-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.6.7-1.9z",
  lock: "M6 11h12v10H6zM8.5 11V7.5a3.5 3.5 0 0 1 7 0V11",
  upload: "M12 16V4M7 9l5-5 5 5M4 20h16",
  list: "M8 6h13M8 12h13M8 18h13M3.5 6h.01M3.5 12h.01M3.5 18h.01",
  chart: "M4 20V10M10 20V4M16 20v-7M22 20H2",
  star: "M12 4l2.5 5 5.5.8-4 3.9.9 5.5L12 16.6l-4.9 2.6.9-5.5-4-3.9 5.5-.8L12 4z",
  link: "M7 17 17 7M9 7h8v8",
  activity: "M22 12h-4l-3 9L9 3l-3 9H2",
  terminal: "M4 17l6-5-6-5M12 19h8",
  copy: "M9 9h11v11H9zM5 15H4a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v1",
  layers: "M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5",
  zap: "M13 2L3 14h7l-1 8 10-12h-7l1-8z",
};

export type IconName = keyof typeof paths | string;

/** Utility sort order would otherwise let a default size beat a caller's smaller one. */
const sized = (className: string | undefined, fallback: string) =>
  /(^|\s)size-/.test(className ?? "") ? "" : fallback;

export function Icon({
  name,
  className,
  strokeWidth = 1.6,
}: {
  name: IconName;
  className?: string;
  strokeWidth?: number;
}) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth={strokeWidth}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={cx(sized(className, "size-5"), "shrink-0", className)}
    >
      <path d={paths[name] || paths.orders} />
    </svg>
  );
}

export function Spinner({ className }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cx(
        sized(className, "size-4"),
        "inline-block shrink-0 animate-spin rounded-full border-2 border-hairline border-t-ink",
        className,
      )}
    />
  );
}

/** The storefront's own mark: a charcoal tile with 拾. */
export function BrandMark({ className }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={cx(
        sized(className, "size-8"),
        "grid shrink-0 place-items-center rounded-md bg-ink text-[13px] font-bold tracking-tight text-white",
        className,
      )}
    >
      CC
    </span>
  );
}

/** The Agent's mark. Orange appears only on Agent surfaces. */
export function AgentMark({
  className,
  active = false,
}: {
  className?: string;
  active?: boolean;
}) {
  return (
    <span
      aria-hidden="true"
      className={cx(
        sized(className, "size-7"),
        "grid shrink-0 place-items-center rounded-full bg-agent text-white",
        active && "animate-glow",
        className,
      )}
    >
      <Icon name="spark" className="size-4" />
    </span>
  );
}
