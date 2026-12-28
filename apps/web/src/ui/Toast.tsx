import { useEffect, useState } from "react";
import { Icon } from "./Icon";

type ToastItem = { id: number; message: string; href?: string; action?: string };
let serial = 0;

/** Fire-and-forget confirmation; any component can call it without a provider. */
export function toast(message: string, link?: { href: string; action: string }) {
  window.dispatchEvent(
    new CustomEvent<ToastItem>("shiwu-toast", {
      detail: { id: ++serial, message, ...link },
    }),
  );
}

export function Toaster() {
  const [items, setItems] = useState<ToastItem[]>([]);
  useEffect(() => {
    const add = (event: Event) => {
      const item = (event as CustomEvent<ToastItem>).detail;
      setItems((current) => [...current.slice(-2), item]);
      window.setTimeout(
        () => setItems((current) => current.filter((x) => x.id !== item.id)),
        6000,
      );
    };
    window.addEventListener("shiwu-toast", add);
    return () => window.removeEventListener("shiwu-toast", add);
  }, []);
  return (
    <div className="pointer-events-none fixed inset-x-0 top-20 z-[60] flex flex-col items-center gap-2 px-4">
      {items.map((item) => (
        <div
          key={item.id}
          role="status"
          className="pointer-events-auto flex animate-drop items-center gap-3 rounded-full bg-ink py-2 pr-4 pl-2 text-sm text-white shadow-overlay"
        >
          {(() => {
            const isError = /失败|错误|无法|拒绝|超限/.test(item.message);
            return (
              <span
                className={
                  isError
                    ? "grid size-6 place-items-center rounded-full bg-danger text-xs font-bold text-white"
                    : "grid size-6 place-items-center rounded-full bg-agent"
                }
              >
                {isError ? "!" : <Icon name="check" className="size-3.5" strokeWidth={2.4} />}
              </span>
            );
          })()}
          {item.message}
          {item.href && (
            <a className="font-medium text-agent underline-offset-4 hover:underline" href={item.href}>
              {item.action} →
            </a>
          )}
        </div>
      ))}
    </div>
  );
}
