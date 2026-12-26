import type {
  AnchorHTMLAttributes,
  ButtonHTMLAttributes,
  ReactNode,
} from "react";
import { cx } from "./cx";

export type Variant = "primary" | "secondary" | "ghost" | "danger" | "agent";
export type Size = "sm" | "md" | "lg";

const variants: Record<Variant, string> = {
  primary: "bg-ink text-white hover:bg-black active:bg-black",
  agent: "bg-agent text-white hover:bg-agent-ink active:bg-agent-ink",
  secondary:
    "border border-hairline bg-surface text-ink hover:border-ink active:bg-canvas",
  ghost: "text-ink-muted hover:bg-surface-2 hover:text-ink",
  danger:
    "border border-hairline bg-surface text-danger hover:border-danger active:bg-danger-soft",
};
const sizes: Record<Size, string> = {
  sm: "h-9 gap-1.5 px-3 text-sm",
  md: "h-11 gap-2 px-4.5 text-button",
  lg: "h-12 gap-2 px-6 text-base",
};

export const buttonClass = (
  variant: Variant = "primary",
  size: Size = "md",
  className?: string,
) =>
  cx(
    "inline-flex items-center justify-center rounded-md font-medium whitespace-nowrap",
    "transition-colors duration-150 select-none",
    "disabled:pointer-events-none disabled:opacity-40",
    "aria-disabled:pointer-events-none aria-disabled:opacity-40",
    variants[variant],
    sizes[size],
    className,
  );

type Common = { variant?: Variant; size?: Size; children?: ReactNode };

export function Button({
  variant,
  size,
  className,
  type = "button",
  ...props
}: Common & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      type={type}
      className={buttonClass(variant, size, className)}
      {...props}
    />
  );
}

export function LinkButton({
  variant,
  size,
  className,
  ...props
}: Common & AnchorHTMLAttributes<HTMLAnchorElement>) {
  return <a className={buttonClass(variant, size, className)} {...props} />;
}

/** Inline text action with an underline on hover. */
export const textLink =
  "inline-flex items-center gap-1 text-sm font-medium text-ink underline-offset-4 hover:underline";
