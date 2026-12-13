import type { Me } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";

export function Account({
  me,
  openLogin,
  contact,
  logout,
}: {
  me: Me | null;
  openLogin: () => void;
  contact: () => void;
  logout: () => void;
}) {
  const row =
    "flex w-full items-center gap-3 border-b border-hairline-soft px-5 py-4 text-left text-sm transition-colors last:border-b-0 hover:bg-canvas";
  const end = <Icon name="chevronRight" className="ml-auto size-4 text-ink-subtle" />;
  return (
    <main className="account-page mx-auto w-full max-w-2xl space-y-4 px-4 pt-6 pb-24 md:pt-10 lg:pb-16">
      <section className={cx(cardClass, "member-card flex items-center gap-4 p-5")}>
        <span className="member-avatar grid size-12 shrink-0 place-items-center rounded-full bg-canvas">
          <Icon name="user" />
        </span>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-card">
            {me ? (me.owner.startsWith("visitor-") ? "体验会员" : me.owner) : "欢迎来到CC Shop"}
          </h1>
          <p className="text-sm text-ink-muted">
            {me ? "购物与售后，都在这里" : "登录后查看自己的订单和售后进度"}
          </p>
        </div>
        {!me ? (
          <Button size="sm" onClick={openLogin}>
            登录 / 体验
          </Button>
        ) : (
          <Button size="sm" variant="secondary" className="quiet" onClick={logout}>
            退出登录
          </Button>
        )}
      </section>
      <section className={cx(cardClass, "member-orders p-5")}>
        <div className="flex items-baseline justify-between">
          <h2 className="text-base">我的订单</h2>
          <a className="text-sm text-ink-muted hover:text-ink" href="/orders">
            查看全部订单 ›
          </a>
        </div>
        <div className="member-shortcuts mt-4 grid grid-cols-3 gap-2">
          {[
            ["/orders?status=pickup", "待自提", "pickup"],
            ["/orders?status=completed", "已完成", "orders"],
            ["/returns", "退货 / 售后", "return"],
          ].map(([href, label, icon]) => (
            <a
              key={href}
              href={href}
              className="flex flex-col items-center gap-2 rounded-md py-3 text-sm transition-colors hover:bg-canvas"
            >
              <Icon name={icon} />
              {label}
            </a>
          ))}
        </div>
      </section>
      <section className={cx(cardClass, "member-services overflow-hidden")}>
        <h2 className="border-b border-hairline-soft px-5 py-4 text-base">我的服务</h2>
        <a className={row} href="/bag">
          <Icon name="cart" className="size-4" />
          我的购物车{end}
        </a>
        <button className={row} onClick={contact}>
          <Icon name="help" className="size-4" />
          联系客服{end}
        </button>
        <a className={row} href="/returns">
          <Icon name="return" className="size-4" />
          退货申请与进度{end}
        </a>
        <a className={row} href="/support">
          <Icon name="message" className="size-4" />
          维修 / 换货咨询与服务记录{end}
        </a>
      </section>
    </main>
  );
}
