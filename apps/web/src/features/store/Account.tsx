import { useEffect, useState, type FormEvent } from "react";
import type { Api, Me } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Field, inputClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { AddressSuggestInput } from "./AddressSuggestInput";

type Address = {
  id: string;
  label: string;
  receiver_name: string;
  receiver_phone: string;
  full_address: string;
  is_default: boolean;
};

export function Account({
  api,
  me,
  openLogin,
  contact,
  logout,
}: {
  api: Api;
  me: Me | null;
  openLogin: () => void;
  contact: () => void;
  logout: () => void;
}) {
  const [addresses, setAddresses] = useState<Address[]>([]);
  const [adding, setAdding] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [addrDetail, setAddrDetail] = useState("");

  async function loadAddresses() {
    if (!me || me.role !== "customer") return;
    try {
      const res = await api("shipping/addresses");
      setAddresses(res.items || []);
    } catch {}
  }

  useEffect(() => {
    void loadAddresses();
  }, [me?.owner]);

  async function addAddress(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    setBusy(true);
    setMsg("");
    try {
      await api("shipping/addresses", {
        label: String(fd.get("label") || "常用").trim(),
        receiver_name: String(fd.get("receiver_name") || "").trim(),
        receiver_phone: String(fd.get("receiver_phone") || "").trim(),
        detail: addrDetail.trim() || String(fd.get("detail") || "").trim(),
        is_default: true,
      });
      setAddrDetail("");
      setAdding(false);
      await loadAddresses();
    } catch (err) {
      setMsg((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function setDefault(id: string) {
    await api(`shipping/addresses/${id}/default`, {});
    await loadAddresses();
  }

  async function remove(id: string) {
    await api(`shipping/addresses/${id}/delete`, {});
    await loadAddresses();
  }

  const row =
    "flex w-full items-center gap-3 border-b border-hairline-soft px-5 py-3.5 text-left text-sm transition-colors last:border-b-0 hover:bg-canvas";
  const end = <Icon name="chevronRight" className="ml-auto size-4 text-ink-subtle" />;

  return (
    <main className="account-page mx-auto w-full max-w-2xl space-y-4 px-4 pt-6 pb-24 md:pt-10 lg:pb-16">
      <section className={cx(cardClass, "member-card flex items-center gap-4 p-5")}>
        <span className="member-avatar grid size-12 shrink-0 place-items-center rounded-full bg-canvas">
          <Icon name="user" />
        </span>
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-card">
            {me ? (me.owner.startsWith("visitor-") ? "体验会员" : me.owner) : "CC Shop 会员"}
          </h1>
          <p className="text-sm text-ink-muted">
            {me ? "管理订单、收货地址与售后服务" : "登录后查看订单、地址与售后进度"}
          </p>
        </div>
        {!me ? (
          <Button size="sm" onClick={openLogin}>
            登录 / 注册
          </Button>
        ) : (
          <Button size="sm" variant="secondary" className="quiet" onClick={logout}>
            退出登录
          </Button>
        )}
      </section>

      <section className={cx(cardClass, "member-orders p-5")}>
        <div className="flex items-baseline justify-between">
          <h2 className="text-base font-semibold">我的订单</h2>
          <a className="text-sm text-ink-muted hover:text-ink" href="/orders">
            全部订单 ›
          </a>
        </div>
        <div className="member-shortcuts mt-4 grid grid-cols-3 gap-2">
          {[
            ["/orders", "配送与自提", "pickup"],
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

      {me && me.role === "customer" && (
        <section className={cx(cardClass, "p-5 space-y-3")}>
          <div className="flex items-center justify-between">
            <h2 className="text-base font-semibold">收货地址簿</h2>
            <Button size="sm" variant="secondary" onClick={() => setAdding((v) => !v)}>
              {adding ? "取消" : "+ 新增地址"}
            </Button>
          </div>
          {msg && <p className="text-xs text-danger">{msg}</p>}
          {adding && (
            <form onSubmit={(e) => void addAddress(e)} className="space-y-3 rounded-lg border border-hairline bg-canvas p-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <Field label="标签">
                  <input className={inputClass} name="label" defaultValue="常用" maxLength={16} />
                </Field>
                <Field label="收件人">
                  <input className={inputClass} name="receiver_name" required maxLength={50} placeholder="姓名" />
                </Field>
                <Field label="联系电话">
                  <input className={inputClass} name="receiver_phone" required maxLength={30} placeholder="手机号" />
                </Field>
              </div>
              <Field label="详细地址（高德地址联想）">
                <AddressSuggestInput name="detail" value={addrDetail} onChange={setAddrDetail} required />
              </Field>
              <Button size="sm" type="submit" disabled={busy}>
                {busy ? "保存中…" : "保存地址"}
              </Button>
            </form>
          )}
          {addresses.length ? (
            <ul className="divide-y divide-hairline-soft">
              {addresses.map((a) => (
                <li key={a.id} className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-sm">
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 font-medium text-ink">
                      <span>{a.receiver_name}</span>
                      <span className="tabular text-ink-muted">{a.receiver_phone}</span>
                      <span className="rounded bg-canvas px-1.5 py-0.5 text-xs text-ink-muted">{a.label}</span>
                      {a.is_default && <span className="rounded bg-ink px-1.5 py-0.5 text-[11px] text-white">默认</span>}
                    </div>
                    <p className="mt-0.5 text-xs text-ink-muted">{a.full_address}</p>
                  </div>
                  <div className="flex items-center gap-2 text-xs">
                    {!a.is_default && (
                      <button type="button" className="text-ink-muted hover:text-ink" onClick={() => void setDefault(a.id)}>
                        设为默认
                      </button>
                    )}
                    <button type="button" className="text-ink-muted hover:text-danger" onClick={() => void remove(a.id)}>
                      删除
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-ink-muted">暂未保存收货地址，下单时或点击上方按钮可随时新增。</p>
          )}
        </section>
      )}

      <section className={cx(cardClass, "member-services overflow-hidden")}>
        <h2 className="border-b border-hairline-soft px-5 py-3.5 text-base font-semibold">常用服务</h2>
        <a className={row} href="/bag">
          <Icon name="cart" className="size-4" />
          购物车{end}
        </a>
        <button className={row} onClick={contact}>
          <Icon name="help" className="size-4" />
          在线客服{end}
        </button>
        <a className={row} href="/returns">
          <Icon name="return" className="size-4" />
          退货与售后{end}
        </a>
        <a className={row} href="/support">
          <Icon name="message" className="size-4" />
          工单记录{end}
        </a>
      </section>
    </main>
  );
}
