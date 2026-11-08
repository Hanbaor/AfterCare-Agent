import type { Me } from "../lib/types";
import { Button } from "../ui/Button";
import { cx } from "../ui/cx";
import { inputClass } from "../ui/Field";
import { AgentMark, BrandMark, Icon } from "../ui/Icon";

const navItem = cx(
  "h-9 rounded-md px-3 text-sm whitespace-nowrap text-ink-muted transition-colors",
  "inline-flex items-center hover:bg-surface-2 hover:text-ink aria-[current=page]:font-medium aria-[current=page]:text-ink",
);

export function SiteHeader({
  me,
  path,
  bagCount,
  onContact,
  onLogin,
  onLogout,
}: {
  me: Me | null;
  path: string;
  bagCount: number;
  onContact: () => void;
  onLogin: () => void;
  onLogout: () => void;
}) {
  const here = (p: string) => (path === p ? ("page" as const) : undefined);
  return (
    <header className="mast sticky top-0 z-40 border-b border-hairline-soft bg-canvas/95 backdrop-blur">
      <div className="page-container flex h-16 items-center gap-3 md:gap-6">
        <a href="/" className="brand flex shrink-0 items-center gap-2" aria-label="拾物商城首页">
          <BrandMark />
          <span className="wordmark hidden text-base font-semibold sm:inline">
            拾物<span className="ml-1.5 text-xs font-normal text-ink-subtle">SHIWU</span>
          </span>
        </a>
        <nav aria-label="商城导航" className="hidden items-center gap-0.5 md:flex">
          <a className={navItem} href="/" aria-current={here("/")}>
            逛商城
          </a>
          <a className={navItem} href="/orders" aria-current={here("/orders")}>
            我的订单
          </a>
          <a className={navItem} href="/support" aria-current={here("/support")}>
            客户服务
          </a>
          {me?.role === "operator" ? (
            <a className={navItem} href="/console" aria-current={here("/console")}>
              客服控制台
            </a>
          ) : (
            <button className={navItem} onClick={onContact}>
              联系客服
            </button>
          )}
        </nav>
        <div className="account ml-auto flex min-w-0 flex-1 items-center justify-end gap-2 md:flex-none">
          <form className="global-search relative min-w-0 flex-1 md:w-56 md:flex-none" action="/">
            <input
              className={cx(inputClass, "h-9! pr-9")}
              aria-label="全站商品搜索"
              type="search"
              name="q"
              placeholder="搜索商品"
            />
            <button
              aria-label="提交商品搜索"
              className="absolute inset-y-0 right-0 grid w-9 place-items-center text-ink-muted hover:text-ink"
            >
              <Icon name="search" className="size-4" />
            </button>
          </form>
          {me ? (
            <>
              <span className="hidden max-w-24 truncate text-sm text-ink-muted lg:inline">
                {me.owner.startsWith("visitor-") ? "体验会员" : me.owner}
              </span>
              <Button variant="ghost" size="sm" className="max-md:hidden" onClick={onLogout}>
                退出
              </Button>
            </>
          ) : (
            <Button size="sm" onClick={onLogin}>
              会员登录
            </Button>
          )}
          {(!me || (me.shop === "mall" && me.role === "customer")) && (
            <a
              href="/bag"
              className="bag-link relative hidden size-9 place-items-center rounded-md text-ink transition-colors hover:bg-surface-2 md:grid"
              aria-label={"购物车 " + bagCount + " 件"}
            >
              <Icon name="bag" />
              <span className="sr-only">购物车</span>
              {bagCount > 0 && (
                <b className="tabular absolute -top-0.5 -right-0.5 grid h-4 min-w-4 place-items-center rounded-full bg-ink px-1 text-[10px] font-semibold text-white">
                  {bagCount}
                </b>
              )}
            </a>
          )}
        </div>
      </div>
    </header>
  );
}

export function BottomNav({ path, count }: { path: string; count: number }) {
  return (
    <nav
      className="bottom-nav fixed inset-x-0 bottom-0 z-30 grid h-16 grid-cols-4 border-t border-hairline-soft bg-surface md:hidden"
      aria-label="手机主导航"
    >
      {[
        ["/", "首页", "home"],
        ["/categories", "分类", "category"],
        ["/bag", "购物车", "cart"],
        ["/account", "我的", "user"],
      ].map(([href, label, icon]) => (
        <a
          key={href}
          href={href}
          aria-current={path === href ? "page" : undefined}
          className="flex flex-col items-center justify-center gap-0.5 text-[11px] text-ink-muted aria-[current=page]:font-medium aria-[current=page]:text-ink"
        >
          <span className="relative">
            <Icon name={icon} />
            {href === "/bag" && count > 0 && (
              <b className="tabular absolute -top-1 -right-2 grid h-4 min-w-4 place-items-center rounded-full bg-ink px-1 text-[10px] font-semibold text-white">
                {count}
              </b>
            )}
          </span>
          {label}
        </a>
      ))}
    </nav>
  );
}

export function FloatingHelp({
  onClick,
  hiddenOnSmall,
}: {
  onClick: () => void;
  hiddenOnSmall: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className={cx(
        "floating-help fixed right-4 bottom-20 z-30 h-11 items-center gap-2 rounded-full border border-hairline bg-surface pr-4 pl-2 text-sm font-medium shadow-overlay transition-colors hover:border-ink md:right-6 md:bottom-6",
        hiddenOnSmall ? "hidden lg:flex" : "flex",
      )}
    >
      <AgentMark />
      客服
    </button>
  );
}

export function SiteFooter() {
  return (
    <footer className="shop-footer mt-6 border-t border-hairline-soft pb-20 md:pb-0">
      <div className="page-container flex flex-wrap items-center justify-between gap-2 py-8 text-xs text-ink-muted">
        <span className="font-medium text-ink">拾物商城</span>
        <span>SHIWU STORE · 本机体验店，模拟下单不产生真实交易</span>
      </div>
    </footer>
  );
}
