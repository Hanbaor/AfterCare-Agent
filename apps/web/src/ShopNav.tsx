import type { Me } from "./retail-types";
export function ShopIcon({ name }: { name: string }) {
  const paths: Record<string, string> = {
    image: "M3 3h18v18H3zM3 16l5-5 5 5 3-3 5 5M16 7h.01",
    home: "M3 10 12 3l9 7M5 9v12h5v-7h4v7h5V9",
    category: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
    cart: "M2 3h3l3 13h11l3-10H6M9 21h.01M18 21h.01",
    user: "M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21v-2a8 8 0 0 1 16 0v2",
    repair:
      "M14 5a5 5 0 0 0-6 6l-5 5a2 2 0 0 0 4 4l5-5a5 5 0 0 0 6-6l-3 3-3-3 3-3",
    message: "M3 4h18v13H9l-6 4V4zM7 8h10M7 12h6",
    help: "M4 13v-2a8 8 0 0 1 16 0v4q0 5-5 5h-2M4 11h3v6H5q-2 0-2-2v-2q0-2 1-2zm16 0h-3v6h2q2 0 2-2v-2q0-2-1-2z",
    orders: "M6 3h12v18H6zM9 8h6M9 12h6M9 16h4",
    pickup: "M3 7h18v14H3zM3 7l4-4h10l4 4M12 7v14M8 3l4 4 4-4",
    return: "M8 5H3v5M3 5l5 5M4 9a8 8 0 1 0 4-5",
    search: "M16 10a6 6 0 1 1-12 0 6 6 0 0 1 12 0Zm-2 4 7 7",
  };
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.6"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d={paths[name] || paths.orders} />
    </svg>
  );
}
export function BottomNav({ path, count }: { path: string; count: number }) {
  return (
    <nav className="bottom-nav" aria-label="手机主导航">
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
        >
          <span>
            <ShopIcon name={icon} />
            {href === "/bag" && count > 0 && <b>{count}</b>}
          </span>
          {label}
        </a>
      ))}
    </nav>
  );
}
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
  return (
    <main className="account-page">
      <section className="member-card">
        <span className="member-avatar">
          <ShopIcon name="user" />
        </span>
        <div>
          <h1>
            {me
              ? me.owner.startsWith("visitor-")
                ? "体验会员"
                : me.owner
              : "欢迎来到拾物商城"}
          </h1>
          <p>
            {me ? "购物与售后，都在这里" : "登录后查看自己的订单和售后进度"}
          </p>
        </div>
        {!me ? (
          <button onClick={openLogin}>登录 / 体验</button>
        ) : (
          <button className="quiet" onClick={logout}>
            退出登录
          </button>
        )}
      </section>
      <section className="member-orders">
        <div>
          <h2>我的订单</h2>
          <a href="/orders">查看全部订单 ›</a>
        </div>
        <div className="member-shortcuts">
          {[
            ["/orders?status=pickup", "待自提", "pickup"],
            ["/orders?status=completed", "已完成", "orders"],
            ["/returns", "退货 / 售后", "return"],
          ].map(([href, label, icon]) => (
            <a key={href} href={href}>
              <ShopIcon name={icon} />
              {label}
            </a>
          ))}
        </div>
      </section>
      <section className="member-services">
        <h2>我的服务</h2>
        <a href="/bag">
          <ShopIcon name="cart" />
          我的购物车<span>›</span>
        </a>
        <button onClick={contact}>
          <ShopIcon name="help" />
          联系客服<span>›</span>
        </button>
        <a href="/returns">
          <ShopIcon name="return" />
          退货申请与进度<span>›</span>
        </a>
        <a href="/support">
          <ShopIcon name="message" />
          维修 / 换货咨询与服务记录<span>›</span>
        </a>
      </section>
    </main>
  );
}
