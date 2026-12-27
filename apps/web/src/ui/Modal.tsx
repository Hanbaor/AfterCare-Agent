import { useEffect, useRef, type ReactNode } from "react";
import { cx } from "./cx";
import { AgentMark, BrandMark, Icon } from "./Icon";

export function Modal({
  name,
  onClose,
  drawer = false,
  wide = false,
  subtitle,
  children,
}: {
  name: string;
  onClose: () => void;
  drawer?: boolean;
  wide?: boolean;
  subtitle?: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = ref.current!;
    el.showModal();
    // Land focus on the dialog itself so the close button does not open with a focus ring.
    el.focus();
    const viewport = window.visualViewport;
    const fit = () => {
      if (drawer) {
        el.style.setProperty(
          "--viewport-height",
          (viewport?.height || window.innerHeight) + "px",
        );
        el.style.setProperty(
          "--viewport-top",
          (viewport?.offsetTop || 0) + "px",
        );
      }
    };
    fit();
    viewport?.addEventListener("resize", fit);
    viewport?.addEventListener("scroll", fit);
    return () => {
      viewport?.removeEventListener("resize", fit);
      viewport?.removeEventListener("scroll", fit);
      el.close();
    };
  }, []);
  return (
    <dialog
      role="dialog"
      aria-modal="true"
      aria-label={name}
      ref={ref}
      tabIndex={-1}
      className={cx(
        "overflow-hidden bg-surface text-ink shadow-overlay outline-none open:animate-rise",
        drawer
          ? "chat-drawer fixed top-[var(--viewport-top,0px)] right-0 left-auto m-0 h-[var(--viewport-height,100dvh)] max-h-none w-full max-w-none open:flex open:flex-col lg:top-3 lg:right-3 lg:h-[calc(100dvh-24px)] lg:w-[min(1040px,calc(100vw-24px))] lg:rounded-xl"
          : wide
            ? "signin-dialog m-auto w-[min(880px,calc(100vw-32px))] rounded-xl"
            : "signin-dialog m-auto w-[min(440px,calc(100vw-32px))] rounded-xl",
      )}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === ref.current) {
          const b = ref.current.getBoundingClientRect();
          if (
            e.clientX < b.left ||
            e.clientX > b.right ||
            e.clientY < b.top ||
            e.clientY > b.bottom
          )
            onClose();
        }
      }}
    >
      <div className="modal-bar flex shrink-0 items-center gap-3 border-b border-hairline-soft px-4 py-3 md:px-5">
        {drawer ? <AgentMark className="size-9" /> : <BrandMark />}
        <div className="min-w-0 flex-1">
          <b className="block truncate text-base font-semibold">
            {drawer && name === "在线客服" ? "CC Shop 乐器客服" : name}
          </b>
          <small className="block truncate text-xs text-ink-muted">
            {subtitle ?? (drawer ? "智能客服 · 商品咨询、订单与售后" : "CC Shop 会员")}
          </small>
        </div>
        <button
          aria-label="关闭"
          onClick={onClose}
          className="dismiss grid size-10 shrink-0 place-items-center rounded-md text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink"
        >
          <Icon name="close" />
        </button>
      </div>
      {children}
    </dialog>
  );
}
