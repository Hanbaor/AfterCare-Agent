import type { Me } from "../lib/types";
import { Button } from "../ui/Button";
import { cx } from "../ui/cx";
import { AgentMark, BrandMark, Icon } from "../ui/Icon";
import { SearchBox } from "./SearchBox";

const navItem = cx(
  "h-9 rounded-full px-3.5 text-sm whitespace-nowrap text-ink-muted transition-all duration-150",
  "inline-flex items-center hover:bg-surface-2 hover:text-ink aria-[current=page]:bg-surface aria-[current=page]:font-medium aria-[current=page]:text-ink aria-[current=page]:shadow-card",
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
    <header className="mast sticky top-0 z-40 border-b border-hairline-soft/90 bg-canvas/90 backdrop-blur-md">
      <div className="page-container flex h-16 items-center gap-3 md:gap-5">
        <a href="/" className="brand flex shrink-0 items-center gap-2.5" aria-label="拾物商城首页">
          <BrandMark />
          <span className="wordmark hidden text-base font-semibold sm:inline">
            拾物<span className="ml-1.5 text-xs font-normal tracking-wider text-ink-subtle">SHIWU</span>
          </span>
        </a>
        <nav aria-label="商城导航" className="hidden items-center gap-1 md:flex">
          <a className={navItem} href="/" aria-current={here("/")}>
            逛商城
          </a>
          <a className={navItem} href="/orders" aria-current={here("/orders")}>
            我的订单
          </a>
          <a className={navItem} href="/policy" aria-current={here("/policy")}>
            政策检索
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
          <SearchBox />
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
                <b
                  key={bagCount}
                  className="tabular absolute -top-0.5 -right-0.5 grid h-4 min-w-4 animate-pop place-items-center rounded-full bg-agent px-1 text-[10px] font-semibold text-white"
                >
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
        "floating-help fixed right-4 bottom-20 z-30 h-12 items-center gap-2 rounded-full bg-ink pr-5 pl-2 text-sm font-medium text-white shadow-overlay ring-1 ring-white/10 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover md:right-6 md:bottom-6",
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
    <footer className="shop-footer mt-10 overflow-hidden bg-inverse pb-20 text-white md:pb-0">
      <div className="page-container grid grid-cols-2 gap-8 pt-12 md:grid-cols-[2fr_1fr_1fr]">
        <div className="col-span-2 md:col-span-1">
          <BrandMark className="size-9 bg-white! text-ink!" />
          <p className="mt-3 max-w-xs text-sm text-inverse-muted">
            数码与生活好物。买得放心，售后说一句就行。
          </p>
        </div>
        {[
          ["逛一逛", [["商城首页", "/"], ["全部分类", "/categories"], ["购物车", "/bag"]]],
          [
            "帮助",
            [
              ["我的订单", "/orders"],
              ["退款 / 售后", "/returns"],
              ["政策检索", "/policy"],
              ["客户服务", "/support"],
            ],
          ],
        ].map(([title, links]) => (
          <nav key={title as string} aria-label={title as string} className="text-sm">
            <b className="font-medium">{title as string}</b>
            {(links as string[][]).map(([label, href]) => (
              <a key={href} href={href} className="mt-2.5 block text-inverse-muted transition-colors hover:text-white">
                {label}
              </a>
            ))}
          </nav>
        ))}
      </div>
      <p
        aria-hidden="true"
        className="mt-8 -mb-[0.12em] text-center text-[21vw] leading-none font-semibold tracking-tight whitespace-nowrap text-white/[0.07] select-none xl:text-[15rem]"
      >
        SHIWU 拾物
      </p>
      <p className="page-container border-t border-white/10 py-4 text-xs text-inverse-muted">
        拾物商城 · 本机体验店，模拟下单不产生真实交易
      </p>
    </footer>
  );
}
