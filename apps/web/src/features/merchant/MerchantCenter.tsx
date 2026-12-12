import { useEffect, useState, type FormEvent } from "react";
import { dateText, type Api, type Me } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { ErrorState, LoadingState } from "../../ui/States";
import { MerchantInventory, MerchantOrders } from "./MerchantOperations";
import { MerchantReturns } from "./MerchantReturns";

const features = [
  ["catalog_read", "查询商品", "读取本店商品、规格和库存"],
  ["order_read", "查询订单", "核对当前顾客的订单和售后状态"],
  ["return_prepare", "生成退货方案", "根据已核对的订单和规则准备方案"],
  ["return_submit", "提交售后申请", "顾客完成确认后提交商城"],
  ["service_request", "创建和跟进工单", "补充资料或交由人工处理"],
  ["cart_write", "协助修改购物车", "执行顾客已确认的加购操作"],
] as const;

const returnSteps = ["order_read", "return_prepare", "return_submit"];

function changeGrant(previous: string[], permission: string, checked: boolean) {
  const step = returnSteps.indexOf(permission);
  if (step < 0)
    return checked ? [...previous, permission] : previous.filter((value) => value !== permission);
  if (checked)
    return [...new Set([...previous, ...returnSteps.slice(0, step + 1)])];
  return previous.filter((value) => returnSteps.indexOf(value) < step);
}

const stateLabels: Record<string, string> = {
  PENDING: "待平台审核",
  APPROVED: "已开通",
  REJECTED: "未通过审核",
  WAITING_APPROVAL: "待顾客确认",
  SUCCEEDED: "已登记",
  UNKNOWN: "待回查",
  CANCELLED: "已取消",
  FAILED: "提交失败",
  SUBMITTING: "提交中",
};

const auditLabels: Record<string, string> = {
  REGISTERED: "提交开店申请",
  APPROVED: "通过开店审核",
  REJECTED: "驳回开店申请",
  AGENT_REQUESTED: "申请开通售后 Agent",
  AGENT_GRANTS_CHANGED: "更新 Agent 权限",
  PRODUCT_IMAGE_ADDED: "上传商品图片",
  PRODUCT_IMAGE_FEATURED: "设置商品主图",
  PRODUCT_IMAGE_REMOVED: "移除商品图片",
  PROFILE_UPDATED: "更新店铺资料",
};

type Shop = {
  id: string;
  owner: string;
  name: string;
  contact_email: string;
  status: "PENDING" | "APPROVED" | "REJECTED";
  shop: "mall" | "reference" | null;
  note: string;
  agent_requested_at: string | null;
  agent_enabled: boolean;
  permissions: string[];
  version: number;
};

type Activity = {
  audit: { kind: string; created: string }[];
  actions: { id: string; state: string; created: string; application: string | null }[];
};

function Registration({ login }: { login: () => void }) {
  const [sent, setSent] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    setPending(true);
    setError("");
    try {
      const response = await fetch("/api/merchant/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(typeof result?.detail === "string" ? result.detail : "请核对账号、邮箱和密码格式");
      }
      setSent(true);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  return <div className="merchant-hero">
    <div>
      <a className="merchant-return" href="/">返回商城</a>
      <h1>商家入驻</h1>
      <p>创建商家账号并提交店铺资料。平台审核通过后，可为店铺开通售后 Agent 并配置权限。</p>
      <ol className="merchant-steps">
        <li>填写店铺资料</li><li>平台审核</li><li>配置 Agent</li>
      </ol>
      <Button variant="secondary" onClick={login}>已有商家账号，去登录</Button>
    </div>
    {sent ? <section className="merchant-panel">
      <h2>申请已提交</h2>
      <p>登录商家账号后，可以查看审核进度。</p>
      <Button onClick={login}>登录商家账号</Button>
    </section> : <form className="merchant-panel" onSubmit={submit}>
      <h2>创建商家账号</h2>
      <Field label="店铺名称"><input className={inputClass} name="name" minLength={2} maxLength={64} required /></Field>
      <Field label="联系邮箱"><input className={inputClass} name="contact_email" autoComplete="email" type="email" maxLength={120} required /></Field>
      <Field label="登录账号"><input className={inputClass} name="username" autoComplete="username" pattern="[a-z0-9_\-]{4,40}" placeholder="4–40 位小写字母、数字、下划线或连字符" required /></Field>
      <Field label="设置密码"><input className={inputClass} name="password" autoComplete="new-password" type="password" minLength={12} maxLength={128} placeholder="至少 12 位" required /></Field>
      {error && <p className="merchant-error" role="alert">{error}</p>}
      <Button type="submit" disabled={pending}>{pending ? "正在提交" : "提交入驻申请"}</Button>
    </form>}
  </div>;
}

function Workspace({ api }: { api: Api }) {
  const [shop, setShop] = useState<Shop | null>(null);
  const [activity, setActivity] = useState<Activity>({ actions: [], audit: [] });
  const [grants, setGrants] = useState<string[]>([]);
  const [enabled, setEnabled] = useState(false);
  const [tab, setTab] = useState<"agent" | "actions" | "inventory" | "orders" | "returns" | "profile">("agent");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  function receive(row: Shop) {
    setShop(row);
    setEnabled(row.agent_enabled);
    setGrants(row.permissions);
  }

  async function load() {
    setError("");
    try {
      const [row, recent] = await Promise.all([api("merchant/store"), api("merchant/activity")]);
      receive(row);
      setActivity(recent);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  useEffect(() => { void load(); }, []);

  async function save(path: string, body: object, message: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      receive(await api(path, body));
      setNotice(message);
      setActivity(await api("merchant/activity"));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  if (!shop) return error ? <ErrorState message={error} retry={load} /> : <LoadingState>正在加载商家中心</LoadingState>;
  return <div className="merchant-workspace">
    <aside className="merchant-sidebar">
      <span>商家中心</span>
      <b>{shop.name}</b>
      <small>{stateLabels[shop.status]}</small>
      <nav aria-label="商家中心分区">
        <button type="button" aria-current={tab === "agent" ? "page" : undefined} onClick={() => setTab("agent")}>售后 Agent</button>
        {shop.shop === "mall" && <>
          <button type="button" aria-current={tab === "inventory" ? "page" : undefined} onClick={() => setTab("inventory")}>商品与库存</button>
          <button type="button" aria-current={tab === "orders" ? "page" : undefined} onClick={() => setTab("orders")}>商城订单</button>
          <button type="button" aria-current={tab === "returns" ? "page" : undefined} onClick={() => setTab("returns")}>售后处理</button>
        </>}
        <button type="button" aria-current={tab === "actions" ? "page" : undefined} onClick={() => setTab("actions")}>申请与授权记录</button>
        <button type="button" aria-current={tab === "profile" ? "page" : undefined} onClick={() => setTab("profile")}>店铺资料</button>
      </nav>
    </aside>
    <div className="merchant-content">
      {error && <p role="alert" className="merchant-error">{error}</p>}
      {notice && <p role="status" className="merchant-notice">{notice}</p>}
      {tab === "inventory" ? <MerchantInventory api={api} />
        : tab === "orders" ? <MerchantOrders api={api} />
        : tab === "returns" ? <MerchantReturns api={api} />
        : tab === "profile" ? <form className="merchant-panel" key={shop.version}
        onSubmit={(event) => {
          event.preventDefault();
          const values = Object.fromEntries(new FormData(event.currentTarget));
          void save("merchant/profile", { ...values, version: shop.version }, "店铺资料已更新");
        }}>
        <h1>店铺资料</h1>
        <Field label="店铺名称"><input className={inputClass} name="name" required minLength={2} maxLength={64} defaultValue={shop.name} /></Field>
        <Field label="联系邮箱"><input className={inputClass} name="contact_email" required type="email" defaultValue={shop.contact_email} /></Field>
        <Button type="submit" disabled={busy}>保存店铺资料</Button>
      </form> : tab === "actions" ? <>
        <section className="merchant-panel">
          <h1>售后提交记录</h1>
          {activity.actions.length ? <div className="merchant-table-wrap"><table className="merchant-table">
            <thead><tr><th>申请编号</th><th>办理状态</th><th>商城回执</th><th>创建时间</th></tr></thead>
            <tbody>{activity.actions.map((item) => <tr key={item.id}><td>{item.id.slice(0, 8)}</td><td>{item.state === "APPROVED" ? "已确认" : stateLabels[item.state] || item.state}</td><td>{item.application || "—"}</td><td>{dateText(item.created)}</td></tr>)}</tbody>
          </table></div> : <p>暂无本店售后申请。</p>}
        </section>
        <section className="merchant-panel">
          <h2>授权记录</h2>
          <ul className="merchant-audit">{activity.audit.map((entry) => <li key={entry.kind + entry.created}><span>{auditLabels[entry.kind] || entry.kind}</span><time>{dateText(entry.created)}</time></li>)}</ul>
        </section>
      </> : <section className="merchant-panel">
        <h1>售后 Agent</h1>
        {shop.status !== "APPROVED" ? <p>{shop.note || "平台审核通过后，可在此开通售后 Agent。"}</p>
          : !shop.agent_requested_at ? <>
            <p>商城已绑定。开通后可选择 Agent 能调用哪些工具。</p>
            <Button disabled={busy} onClick={() => void save("merchant/agent/apply", {}, "已开通，可配置权限")}>申请开通 Agent</Button>
          </> : <form onSubmit={(event) => {
            event.preventDefault();
            void save("merchant/agent", { enabled, permissions: grants, version: shop.version }, "授权已更新");
          }}>
            <label className="merchant-switch"><input type="checkbox" checked={enabled} disabled={busy} onChange={(event) => setEnabled(event.target.checked)} />启用售后 Agent</label>
            <p>生成方案需要查询订单，提交申请还需要生成方案。勾选或取消时会同步调整关联权限，保存后生效。</p>
            <p>售后申请仍需顾客本人确认。撤回提交权限会停止尚未提交的委托。</p>
            <div className="merchant-permissions">{features.map(([key, title, desc]) => <label key={key}>
              <input type="checkbox" checked={grants.includes(key)} disabled={busy} onChange={(event) => {
                const checked = event.target.checked;
                setGrants((prev) => changeGrant(prev, key, checked));
              }} />
              <span><b>{title}</b><small>{desc}</small></span>
            </label>)}</div>
            {enabled && !grants.length && <p className="merchant-error" role="status">当前未授予任何工具权限。</p>}
            <Button type="submit" disabled={busy}>保存授权</Button>
          </form>}
      </section>}
    </div>
  </div>;
}

function ReviewQueue({ api }: { api: Api }) {
  const [rows, setRows] = useState<Shop[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const refresh = () => api("merchant/applications").then(setRows).catch((err) => setError(err.message));
  useEffect(() => { void refresh(); }, []);

  async function review(event: FormEvent<HTMLFormElement>, row: Shop) {
    event.preventDefault();
    const form = new FormData(event.currentTarget, (event.nativeEvent as SubmitEvent).submitter);
    const decision = form.get("decision");
    setBusy(row.id);
    setError("");
    try {
      await api("merchant/applications/" + row.id, {
        decision, shop: decision === "approve" ? (form.get("shop") === "reference" ? "reference" : "mall") : null,
        manages_legacy_catalog: decision === "approve" && form.get("shop") === "incumbent",
        note: form.get("note"),
      });
      await refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy("");
    }
  }

  return <section className="merchant-panel merchant-review">
    <a href="/console">返回操作员控制台</a>
    <h1>商家入驻审核</h1>
    {error && <p className="merchant-error" role="alert">{error}</p>}
    {!rows && !error && <LoadingState>正在读取申请</LoadingState>}
    {rows?.length === 0 && <p>暂无申请。</p>}
    {rows?.map((row) => <article key={row.id} className="merchant-review-item">
      <div><b>{row.name}</b><small>{row.owner} · {stateLabels[row.status]}</small></div>
      {row.status === "PENDING" && <form onSubmit={(event) => void review(event, row)}>
        <select className={selectClass} aria-label="开通方式" name="shop">
          <option value="mall">新建独立店铺</option>
          <option value="incumbent">绑定拾物自营目录</option>
          <option value="reference">绑定参考商店</option>
        </select>
        <input className={inputClass} aria-label="审核备注" name="note" maxLength={500} placeholder="审核备注" />
        <Button type="submit" name="decision" value="approve" disabled={busy === row.id}>通过并绑定</Button>
        <Button type="submit" name="decision" value="reject" variant="secondary" disabled={busy === row.id}>驳回</Button>
      </form>}
    </article>)}
  </section>;
}

export function MerchantCenter({ me, api, login, logout }: { me: Me | null; api: Api; login: () => void; logout: () => void }) {
  return <main className="merchant-page page-container">
    {me?.role === "operator" ? <ReviewQueue key={me.context_tag} api={api} />
      : me?.role === "merchant" ? <Workspace key={me.context_tag} api={api} />
      : me ? <section className="merchant-panel merchant-review">
        <h1>商家中心</h1>
        <p>当前登录的是顾客账号。退出后可用商家账号登录或注册。</p>
        <Button onClick={logout}>退出当前账号</Button>
      </section> : <Registration login={login} />}
  </main>;
}
