import type { Me } from "../lib/types";
import { Button } from "../ui/Button";
import { cx } from "../ui/cx";
import { AgentMark, BrandMark, Icon } from "../ui/Icon";
import { SearchBox } from "./SearchBox";
import "../styles/marketplace.css";

export const INSTRUMENT_CATEGORIES = [
  "吉他与贝斯",
  "键盘与合成器",
  "管弦与打击乐",
  "音频与效果器",
  "琴弦与配件",
] as const;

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
  const params = new URLSearchParams(location.search);
  const currentCat = params.get("category") || "";
  const here = (href: string) => (path === href ? ("page" as const) : undefined);
  const buyer = !me || me.role === "customer";
  const inMerchantCenter = path === "/merchant" || me?.role === "merchant";

  return (
    <header className="cc-header">
      <div className="cc-util-bar">
        <div className="cc-util-inner page-container">
          <span>发货前技师调校质检 · 7 天试音退换保障 · 认证乐器行直供</span>
          <nav className="cc-util-links" aria-label="快捷服务">
            <a href="/merchant">乐器行入驻 / 商家中心</a>
            {me?.role === "operator" && <a href="/console">平台控制台</a>}
            {buyer && <a href="/policy">售后政策</a>}
            {buyer && (
              <button type="button" onClick={onContact}>
                乐器客服
              </button>
            )}
          </nav>
        </div>
      </div>

      <div
        className={cx(
          "cc-main-bar page-container",
          inMerchantCenter && "cc-main-bar-merchant",
        )}
      >
        <a href={inMerchantCenter ? "/merchant" : "/"} className="cc-brand">
          <BrandMark className="size-9 rounded-lg" />
          <span className="cc-brand-text">
            <span className="cc-brand-name">
              {inMerchantCenter ? "CC Shop 商家中心" : "CC Shop"}
            </span>
            <span className="cc-brand-sub">
              {inMerchantCenter ? "MERCHANT ATELIER" : "MUSICAL INSTRUMENTS"}
            </span>
          </span>
        </a>

        {!inMerchantCenter && <SearchBox />}

        <div className="cc-header-actions">
          {!inMerchantCenter && buyer && (
            <a href="/orders" className="cc-icon-link hidden md:inline-flex">
              <Icon name="orders" className="size-4" />
              <span>订单</span>
            </a>
          )}
          {me ? (
            <>
              <a
                href={
                  me.role === "merchant"
                    ? "/merchant"
                    : me.role === "operator"
                      ? "/console"
                      : "/account"
                }
                className="cc-icon-link hidden max-w-32 sm:inline-flex"
              >
                <Icon name="user" className="size-4 shrink-0" />
                <span className="truncate">
                  {me.owner.startsWith("visitor-") ? "访客会员" : me.owner}
                </span>
              </a>
              <Button variant="ghost" size="sm" onClick={onLogout}>
                退出
              </Button>
            </>
          ) : (
            <Button size="sm" onClick={onLogin}>
              登录 / 注册
            </Button>
          )}
          {!inMerchantCenter &&
            (!me || (me.role === "customer" && me.shop === "mall")) && (
              <a
                href="/bag"
                className="cc-icon-link relative"
                aria-label={"购物车 " + bagCount + " 件"}
              >
                <Icon name="bag" className="size-5" />
                <span className="hidden lg:inline">购物袋</span>
                {bagCount > 0 && (
                  <b className="tabular absolute -top-0.5 right-0 grid min-w-4 place-items-center rounded-full bg-agent px-1 text-[10px] text-white">
                    {bagCount}
                  </b>
                )}
              </a>
            )}
        </div>
      </div>

      {!inMerchantCenter && (
        <nav className="cc-nav-strip" aria-label="器乐分类导航">
          <div className="cc-nav-inner page-container scroll-hidden">
            <a href="/" aria-current={here("/")}>
              商城首页
            </a>
            <a
              href="/categories"
              aria-current={
                path === "/categories" && !currentCat ? "page" : undefined
              }
            >
              全部乐器
            </a>
            {INSTRUMENT_CATEGORIES.map((cat) => (
              <a
                key={cat}
                href={"/categories?category=" + encodeURIComponent(cat)}
                aria-current={
                  path === "/categories" && currentCat === cat
                    ? "page"
                    : undefined
                }
              >
                {cat}
              </a>
            ))}
            <a href="/returns" aria-current={here("/returns")}>
              售后中心
            </a>
            <a href="/policy" aria-current={here("/policy")}>
              政策与保障
            </a>
          </div>
        </nav>
      )}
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
        ["/bag", "购物袋", "cart"],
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
        "floating-help fixed right-4 bottom-20 z-30 h-11 items-center gap-2 rounded-full bg-ink pr-4 pl-2 text-xs font-semibold text-white shadow-overlay ring-1 ring-white/15 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-hover md:right-6 md:bottom-6",
        hiddenOnSmall ? "hidden lg:flex" : "flex",
      )}
    >
      <AgentMark />
      乐器客服
    </button>
  );
}

export function SiteFooter() {
  return (
    <footer className="shop-footer overflow-hidden bg-inverse pb-20 text-white md:pb-0">
      <div className="page-container grid grid-cols-2 gap-8 pt-14 pb-8 md:grid-cols-[2.2fr_1fr_1fr_1fr]">
        <div className="col-span-2 md:col-span-1">
          <div className="flex items-center gap-2.5">
            <BrandMark className="size-9 rounded-lg bg-white! text-ink!" />
            <div>
              <span className="block text-base font-bold tracking-tight text-white">
                CC Shop
              </span>
              <span className="block text-[10px] tracking-[0.12em] text-inverse-muted">
                MUSICAL INSTRUMENTS
              </span>
            </div>
          </div>
          <p className="mt-4 max-w-xs text-sm leading-relaxed text-inverse-muted">
            专注原声吉他、模拟合成器、电钢琴、管弦打击乐与专业录音监听设备。每一件出库乐器均由认证技师调校质检，售后全程透明可追溯。
          </p>
        </div>
        {[
          [
            "器乐品类",
            [
              ["全部乐器", "/categories"],
              ["吉他与贝斯", "/categories?category=" + encodeURIComponent("吉他与贝斯")],
              ["键盘与合成器", "/categories?category=" + encodeURIComponent("键盘与合成器")],
              ["管弦与打击乐", "/categories?category=" + encodeURIComponent("管弦与打击乐")],
              ["音频与效果器", "/categories?category=" + encodeURIComponent("音频与效果器")],
              ["琴弦与配件", "/categories?category=" + encodeURIComponent("琴弦与配件")],
            ],
          ],
          [
            "售后与保障",
            [
              ["我的订单", "/orders"],
              ["退款 / 售后办理", "/returns"],
              ["器乐售后政策", "/policy"],
              ["人工技师工单", "/support"],
            ],
          ],
          [
            "合作与账户",
            [
              ["乐器行商家入驻", "/merchant"],
              ["我的购物袋", "/bag"],
              ["会员账户", "/account"],
            ],
          ],
        ].map(([title, links]) => (
          <nav key={title as string} aria-label={title as string} className="text-sm">
            <b className="font-semibold text-white">{title as string}</b>
            {(links as string[][]).map(([label, href]) => (
              <a
                key={href}
                href={href}
                className="mt-2.5 block text-inverse-muted transition-colors hover:text-white"
              >
                {label}
              </a>
            ))}
          </nav>
        ))}
      </div>
      <div className="page-container flex flex-wrap items-center justify-between gap-2 border-t border-white/10 py-5 text-xs text-inverse-muted">
        <span>© 2026 CC Shop · 器乐与音频选物平台</span>
        <span>aftercare.ccatelier.top · 认证乐器行直供与智能售后</span>
      </div>
    </footer>
  );
}
