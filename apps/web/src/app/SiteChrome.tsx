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
  me, path, bagCount, onContact, onLogin, onLogout,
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
  const here = (href: string) => path === href ? ("page" as const) : undefined;
  const buyer = !me || me.role === "customer";
  const inMerchantCenter = path === "/merchant" || me?.role === "merchant";
  return (
    <header className="market-header">
      <div className="market-top">
        <div className="page-container">
          <span>CC Shop · 认证乐器行直供 · 发货前技师调校质检</span>
          <nav className="market-top-links" aria-label="账户与服务">
            <a href="/merchant" aria-current={here("/merchant")}>商家中心</a>
            {me?.role === "operator" && <a href="/console" aria-current={here("/console")}>平台控制台</a>}
            {buyer && <a href="/orders">我的订单</a>}
            {buyer && <button type="button" onClick={onContact}>售后与客服</button>}
          </nav>
        </div>
      </div>
      <div className={cx("market-main page-container", inMerchantCenter && "market-main-merchant")}>
        <a href={inMerchantCenter ? "/merchant" : "/"} className="market-brand">
          <BrandMark />
          <span>{inMerchantCenter ? "CC Shop 商家中心" : "CC Shop"}</span>
        </a>
        {!inMerchantCenter && <SearchBox />}
        <div className="market-account">
          {me ? <>
            <a
              href={me.role === "merchant" ? "/merchant" : me.role === "operator" ? "/console" : "/account"}
              className="hidden max-w-28 truncate text-sm text-ink-muted hover:text-ink sm:inline"
            >
              {me.owner.startsWith("visitor-") ? "访客会员" : me.owner}
            </a>
            <Button variant="ghost" size="sm" onClick={onLogout}>退出</Button>
          </> : <Button size="sm" onClick={onLogin}>登录 / 注册</Button>}
          {!inMerchantCenter && (!me || (me.role === "customer" && me.shop === "mall")) && (
            <a href="/bag" className="relative grid size-9 place-items-center rounded text-ink hover:bg-canvas" aria-label={"购物车 " + bagCount + " 件"}>
              <Icon name="bag" />
              {bagCount > 0 && <b className="absolute top-0 right-0 grid min-w-4 place-items-center rounded-full bg-agent px-1 text-[10px] text-white">{bagCount}</b>}
            </a>
          )}
        </div>
      </div>
      {!inMerchantCenter && <nav className="market-departments page-container" aria-label="乐器分类导航">
        <a href="/" aria-current={here("/")}>商城首页</a>
        <a href="/categories" aria-current={path === "/categories" && !currentCat ? "page" : undefined}>全部乐器</a>
        {INSTRUMENT_CATEGORIES.map((cat) => (
          <a
            key={cat}
            href={"/categories?category=" + encodeURIComponent(cat)}
            aria-current={path === "/categories" && currentCat === cat ? "page" : undefined}
          >
            {cat}
          </a>
        ))}
        <a href="/policy" aria-current={here("/policy")}>售后政策</a>
      </nav>}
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
      乐器客服
    </button>
  );
}

export function SiteFooter() {
  return (
    <footer className="shop-footer mt-12 overflow-hidden bg-inverse pb-20 text-white md:pb-0">
      <div className="page-container grid grid-cols-2 gap-8 pt-12 md:grid-cols-[2fr_1fr_1fr_1fr]">
        <div className="col-span-2 md:col-span-1">
          <div className="flex items-center gap-2.5">
            <BrandMark className="size-9 bg-white! text-ink!" />
            <span className="text-base font-semibold tracking-tight text-white">CC Shop</span>
          </div>
          <p className="mt-3 max-w-xs text-sm text-inverse-muted">
            专注原声乐器、合成器与录音室监听设备。每件乐器均由认证乐器行技师调校质检，售后全程透明可追溯。
          </p>
        </div>
        {[
          [
            "选购乐器",
            [
              ["商城首页", "/"],
              ["全部乐器", "/categories"],
              ["吉他与贝斯", "/categories?category=" + encodeURIComponent("吉他与贝斯")],
              ["键盘与合成器", "/categories?category=" + encodeURIComponent("键盘与合成器")],
              ["音频与效果器", "/categories?category=" + encodeURIComponent("音频与效果器")],
            ],
          ],
          [
            "客户保障",
            [
              ["我的订单", "/orders"],
              ["退款 / 售后", "/returns"],
              ["乐器售后政策", "/policy"],
              ["人工服务台", "/support"],
            ],
          ],
          [
            "合作与入驻",
            [
              ["乐器行商家入驻", "/merchant"],
              ["购物车与结算", "/bag"],
              ["会员账户", "/account"],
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
        className="mt-8 -mb-[0.12em] text-center text-[19vw] leading-none font-semibold tracking-tight whitespace-nowrap text-white/[0.06] select-none xl:text-[14rem]"
      >
        CC SHOP
      </p>
      <p className="page-container border-t border-white/10 py-4 text-xs text-inverse-muted">
        CC Shop · 器乐与音频选物平台 · ccatelier.top
      </p>
    </footer>
  );
}
