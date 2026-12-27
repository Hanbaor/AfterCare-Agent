import type { Me } from "../lib/types";
import { Button } from "../ui/Button";
import { cx } from "../ui/cx";
import { AgentMark, BrandMark, Icon } from "../ui/Icon";
import { AppInstallBanner } from "./AppInstallBanner";
import { NotificationBell } from "./NotificationBell";
import { hapticTap } from "../lib/nativeBridge";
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
  authLoading = false,
  path,
  bagCount,
  onContact,
  onLogin,
  onLogout,
}: {
  me: Me | null;
  authLoading?: boolean;
  path: string;
  bagCount: number;
  onContact: () => void;
  onLogin: () => void;
  onLogout: () => void;
}) {
  const params = new URLSearchParams(location.search);
  const currentCat = params.get("category") || "";
  const here = (href: string) => (path === href ? ("page" as const) : undefined);
  void onContact;
  const buyer = !me || me.role === "customer";
  const inMerchantCenter = path === "/merchant" || (me?.role === "merchant" && !path.startsWith("/shops/") && !path.startsWith("/products/"));

  return (
    <header className="cc-header">
      {!inMerchantCenter && <AppInstallBanner />}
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
            {!inMerchantCenter && (
              <span className="cc-brand-sub">器乐商城</span>
            )}
          </span>
        </a>

        {!inMerchantCenter && <SearchBox />}

        <div className="cc-header-actions">
          {!inMerchantCenter && buyer && (
            <a href="/orders" className="cc-icon-link cc-hide-mobile">
              <Icon name="orders" className="size-4" />
              <span>订单</span>
            </a>
          )}
          {!inMerchantCenter && <NotificationBell signedIn={Boolean(me)} contextTag={me?.context_tag} csrf={me?.csrf} />}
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
                className="cc-icon-link cc-hide-mobile max-w-48"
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
          ) : authLoading ? (
            <span className="inline-block h-8 w-20 rounded-md bg-canvas/60" aria-hidden="true" />
          ) : (
            <Button size="sm" onClick={onLogin}>
              登录 / 注册
            </Button>
          )}
          {!inMerchantCenter &&
            (!me || (me.role === "customer" && me.shop === "mall")) && (
              <a
                href="/bag"
                className="cc-icon-link cc-hide-mobile relative"
                aria-label={"购物车 " + bagCount + " 件"}
              >
                <Icon name="bag" className="size-5" />
                <span className="hidden lg:inline">购物车</span>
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
        <nav className="cc-nav-strip hidden md:block" aria-label="器乐分类导航">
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
            <a href="/merchant" className="ml-auto text-ink-muted hover:text-ink">
              商家中心
            </a>
            {me?.role === "operator" && (
              <a href="/console" className="text-ink-muted hover:text-ink">
                控制台
              </a>
            )}
          </div>
        </nav>
      )}
    </header>
  );
}

export function BottomNav({
  path,
  count,
  onContact,
}: {
  path: string;
  count: number;
  onContact?: () => void;
}) {
  return (
    <nav
      className="bottom-nav fixed inset-x-0 bottom-0 z-30 grid h-16 grid-cols-5 border-t border-hairline-soft bg-surface/95 backdrop-blur md:hidden"
      aria-label="手机主导航"
    >
      {[
        ["/", "首页", "home"],
        ["/categories", "分类", "category"],
      ].map(([href, label, icon]) => (
        <a
          key={href}
          href={href}
          aria-current={path === href ? "page" : undefined}
          className="flex flex-col items-center justify-center gap-0.5 text-[11px] text-ink-muted aria-[current=page]:font-medium aria-[current=page]:text-ink"
        >
          <Icon name={icon} />
          {label}
        </a>
      ))}
      <button
        type="button"
        onClick={() => { hapticTap("LIGHT"); onContact?.(); }}
        className="flex flex-col items-center justify-center gap-0.5 text-[11px] font-medium text-ink"
        aria-label="乐器客服"
      >
        <span className="grid size-6 place-items-center rounded-full bg-ink text-white">
          <AgentMark />
        </span>
        客服
      </button>
      {[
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
        "floating-help fixed right-6 bottom-6 z-30 h-11 items-center justify-center gap-2 rounded-full bg-ink pr-4 pl-2 text-xs font-semibold text-white shadow-overlay ring-1 ring-white/15 transition-transform hover:scale-[1.03]",
        hiddenOnSmall ? "hidden lg:flex" : "hidden md:flex",
      )}
      aria-label="乐器客服"
    >
      <AgentMark />
      <span>乐器客服</span>
    </button>
  );
}

export function SiteFooter() {
  return (
    <footer className="border-t border-hairline bg-canvas pb-20 text-ink md:pb-16">
      <div className="page-container grid grid-cols-2 gap-6 py-8 md:grid-cols-4">
        <div>
          <span className="text-sm font-bold text-ink">CC Shop</span>
          <p className="mt-2 text-xs text-ink-muted">器乐与专业音频商城</p>
        </div>
        {[
          [
            "商品分类",
            [
              ["全部商品", "/categories"],
              ["吉他与贝斯", "/categories?category=" + encodeURIComponent("吉他与贝斯")],
              ["键盘与合成器", "/categories?category=" + encodeURIComponent("键盘与合成器")],
              ["管弦与打击乐", "/categories?category=" + encodeURIComponent("管弦与打击乐")],
              ["音频与效果器", "/categories?category=" + encodeURIComponent("音频与效果器")],
            ],
          ],
          [
            "订单与配送",
            [
              ["我的订单", "/orders"],
              ["收货地址簿", "/account"],
              ["退货与售后", "/returns"],
              ["售后政策", "/policy"],
            ],
          ],
          [
            "合作与支持",
            [
              ["商家中心 / 入驻", "/merchant"],
              ["购物车", "/bag"],
              ["服务工单", "/support"],
            ],
          ],
        ].map(([title, links]) => (
          <nav key={title as string} aria-label={title as string} className="text-xs">
            <b className="font-semibold text-ink">{title as string}</b>
            {(links as string[][]).map(([label, href]) => (
              <a
                key={href}
                href={href}
                className="mt-2 block text-ink-muted hover:text-ink"
              >
                {label}
              </a>
            ))}
          </nav>
        ))}
      </div>
      <div className="page-container flex flex-wrap items-center justify-between gap-2 border-t border-hairline-soft py-4 text-xs text-ink-subtle">
        <span>© 2026 CC Shop</span>
        <span>aftercare.ccatelier.top</span>
      </div>
    </footer>
  );
}
