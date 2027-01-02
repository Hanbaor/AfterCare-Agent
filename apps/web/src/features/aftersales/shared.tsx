import type { ReactNode } from "react";
import { money, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { LinkButton, textLink } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { EmptyState } from "../../ui/States";
import { PolicyScope } from "./PolicyScope";

export const phase: Record<string, string> = {
  WAITING_APPROVAL: "待确认申请",
  APPROVED: "已确认，等待登记",
  SUBMITTING: "正在登记申请",
  UNKNOWN: "正在核对结果",
  NEEDS_REVIEW: "人工核查中",
  SUCCEEDED: "申请已登记",
  REJECTED: "需要重新核对",
  SUPERSEDED: "已更新申请信息",
  EXPIRED: "申请确认已过期",
  CANCELLED: "已撤销草稿",
};
export const reasons: Record<string, string> = {
  UNWANTED: "不喜欢 / 不想要了",
  QUALITY: "商品质量问题",
  WRONG_ITEM: "收到的商品不符",
  OTHER: "其他原因",
};

const sideLink = cx(
  "flex h-10 items-center gap-2.5 rounded-md px-3 text-sm text-ink-muted transition-colors",
  "hover:bg-surface-2 hover:text-ink aria-[current=page]:bg-surface aria-[current=page]:font-medium aria-[current=page]:text-ink",
);
const sideGroup = "mt-5 mb-1 px-3 text-xs text-ink-subtle first:mt-0";

export function MemberFrame({
  title,
  current,
  children,
  back = "/account",
}: {
  title: string;
  current: string;
  children: ReactNode;
  back?: string;
}) {
  const here = (name: string) => (current === name ? ("page" as const) : undefined);
  return (
    <main className="member-layout page-container grid grid-cols-1 gap-8 pt-6 pb-24 md:pt-10 lg:grid-cols-[208px_minmax(0,1fr)] lg:pb-16">
      <aside className="member-side hidden lg:block" aria-label="我的商城">
        <h2 className="mb-5 px-3 text-card">我的商城</h2>
        <p className={sideGroup}>购物与订单</p>
        <a className={sideLink} href="/orders" aria-current={here("orders")}>
          <Icon name="orders" className="size-4" />
          我的订单
        </a>
        <a className={sideLink} href="/bag">
          <Icon name="cart" className="size-4" />
          购物车
        </a>
        <p className={sideGroup}>客户服务</p>
        <a className={sideLink} href="/returns" aria-current={here("returns")}>
          <Icon name="return" className="size-4" />
          退款 / 售后
        </a>
        <a className={sideLink} href="/support" aria-current={here("support")}>
          <Icon name="help" className="size-4" />
          联系与服务记录
        </a>
        <p className={sideGroup}>账户</p>
        <a className={sideLink} href="/account">
          <Icon name="user" className="size-4" />
          会员中心
        </a>
      </aside>
      <div className="member-content min-w-0">
        <div className="member-page-title mb-5 flex items-center gap-2 md:mb-6">
          <a
            href={back}
            aria-label="返回"
            className="-ml-2 grid size-10 place-items-center rounded-md text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink lg:hidden"
          >
            <Icon name="chevronLeft" />
          </a>
          <h1 className="flex-1 text-card md:text-headline">{title}</h1>
          <a className={cx(textLink, "member-service-link font-normal text-ink-muted")} href="/support">
            客服帮助
          </a>
        </div>
        <div className="space-y-4">{children}</div>
      </div>
    </main>
  );
}

export function ItemSummary({ p }: { p: Row }) {
  return (
    <div className="care-product flex items-start gap-4">
      <Art name={p.title || p.name || "商品"} src={p.image_url} eager className="size-16 md:size-20" />
      <div className="min-w-0 flex-1">
        <strong className="block font-medium">{p.title || p.name || "订单商品"}</strong>
        {p.sku && (
          <p className="mt-1 text-sm text-ink-muted">商品规格：{p.variant_label || p.sku}</p>
        )}
        {p.quantity != null && (
          <span className="mt-0.5 block text-sm text-ink-muted">整项数量：{p.quantity} 件</span>
        )}
      </div>
      {typeof p.amount_cents === "number" && (
        <b className="tabular shrink-0 font-semibold">{money(p.amount_cents)}</b>
      )}
    </div>
  );
}

export function SalesEmpty({
  message = "暂时没有售后记录",
  action = "查看我的订单",
  href = "/orders",
}: {
  message?: string;
  action?: string;
  href?: string;
}) {
  return (
    <EmptyState
      className="care-empty"
      icon="return"
      title={message}
      description="申请和处理进度会保存在这里，随时可以回来查看。"
      action={
        <LinkButton className="care-primary" href={href}>
          {action}
        </LinkButton>
      }
    />
  );
}

export function PolicySources({
  summary,
  sources,
  lead,
}: {
  summary: string;
  sources: Row[];
  lead?: ReactNode;
}) {
  return (
    <Disclosure
      className="care-policy rounded-lg border border-hairline-soft bg-surface px-5 py-4"
      summary={summary}
    >
      <div className="space-y-4">
        {lead}
        {sources.map((s) => (
          <p key={s.clause}>
            <b className="font-medium text-ink">{s.title}</b>
            <br />
            {s.body}
            <small className="mt-1 block text-xs text-ink-subtle">
              {s.version} · {s.clause}
            </small>
            <PolicyScope source={s} />
          </p>
        ))}
      </div>
    </Disclosure>
  );
}

const bannerTones = {
  neutral: "bg-surface border border-hairline-soft",
  agent: "bg-agent-soft",
  success: "bg-success-soft",
  warning: "bg-warning-soft",
  danger: "bg-danger-soft",
};
const bannerIcons = {
  neutral: "bg-canvas text-ink",
  agent: "bg-surface text-agent-ink",
  success: "bg-surface text-success",
  warning: "bg-surface text-warning",
  danger: "bg-surface text-danger",
};

export function StatusBanner({
  tone,
  icon,
  title,
  children,
  action,
  className,
}: {
  tone: keyof typeof bannerTones;
  icon: string;
  title: ReactNode;
  children: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <section
      className={cx(
        "care-status-banner flex flex-wrap items-center gap-4 rounded-lg p-5 md:p-6",
        bannerTones[tone],
        className,
      )}
    >
      <span
        className={cx(
          "care-status-icon grid size-11 shrink-0 place-items-center rounded-full",
          bannerIcons[tone],
        )}
      >
        <Icon name={icon} />
      </span>
      <div className="min-w-[12rem] flex-1">
        <h2 className="text-card">{title}</h2>
        <div className="mt-1 text-sm text-ink-muted">{children}</div>
      </div>
      {action}
    </section>
  );
}
