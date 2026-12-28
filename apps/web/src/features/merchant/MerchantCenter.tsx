import { MerchantIntelPanel } from "./MerchantIntelPanel";
import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useState, type FormEvent } from "react";
import { dateText, type Api, type Me } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { ErrorState, LoadingState } from "../../ui/States";
import { MerchantInventory, MerchantOrders } from "./MerchantOperations";
import { MerchantA2A } from "./MerchantA2A";
import { MerchantCopilot } from "./MerchantCopilot";
import { MerchantReturns } from "./MerchantReturns";
import { MerchantTickets } from "./MerchantTickets";
import { AddressSuggestInput } from "../store/AddressSuggestInput";

const features = [
  ["catalog_read", "查询商品", "读取本店乐器、规格、参数和库存"],
  ["order_read", "查询订单", "核对当前顾客的订单和售后状态"],
  ["return_prepare", "生成退货方案", "根据已核对的订单和器乐售后规则准备方案"],
  ["return_submit", "提交售后申请", "顾客完成本人确认后提交至商城"],
  ["service_request", "创建和跟进工单", "补充调校/破损证据或交由人工技师处理"],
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
  APPROVED: "已认证开通",
  REJECTED: "未通过审核",
  WAITING_APPROVAL: "待顾客确认",
  SUCCEEDED: "已登记",
  UNKNOWN: "待回查",
  CANCELLED: "已取消",
  FAILED: "提交失败",
  SUBMITTING: "提交中",
};

const auditLabels: Record<string, string> = {
  REGISTERED: "提交乐器行入驻申请",
  APPROVED: "通过入驻审核",
  REJECTED: "驳回入驻申请",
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
  pickup_address?: string;
  pickup_city?: string;
  pickup_location?: string;
  pickup_hours?: string;
  pickup_phone?: string;
};

type OverviewStats = {
  store_id: string;
  product_count: number;
  published_count: number;
  low_stock_skus: number;
  pending_orders: number;
  pending_returns: number;
};

type Activity = {
  audit: { kind: string; created: string }[];
  actions: { id: string; state: string; created: string; application: string | null }[];
};

function Registration({ login }: { login: () => void }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = Object.fromEntries(new FormData(event.currentTarget));
    setPending(true);
    setError("");
    try {
      const response = await authFetch("/api/merchant/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok) {
        throw new Error(typeof result?.detail === "string" ? result.detail : "请核对账号、邮箱和密码格式");
      }
      // Backend sets session cookie automatically; reload straight into Merchant Workspace!
      location.reload();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="merchant-hero">
      <div>
        <a className="merchant-return" href="/">← 返回 CC Shop</a>
        <h1>乐器行入驻</h1>
        <p>入驻后可自主管理商品、库存、订单与售后。</p>
        <ol className="merchant-steps">
          <li>注册店铺</li><li>平台认证</li><li>上架与授权</li>
        </ol>
        <Button variant="secondary" onClick={login}>已有商家账号，直接登录</Button>
      </div>
      <form className="merchant-panel" onSubmit={submit}>
        <h2>创建乐器行账号</h2>
        <Field label="店铺名称"><input className={inputClass} name="name" minLength={2} maxLength={64} placeholder="例如：声浪吉他工坊" required /></Field>
        <Field label="联系邮箱"><input className={inputClass} name="contact_email" autoComplete="email" type="email" maxLength={120} placeholder="store@example.com" required /></Field>
        <Field label="登录账号"><input className={inputClass} name="username" autoComplete="username" pattern="[a-z0-9_\-]{4,40}" placeholder="4–40 位小写字母、数字、下划线或连字符" required /></Field>
        <Field label="登录密码"><input className={inputClass} name="password" type="password" autoComplete="new-password" minLength={12} maxLength={128} placeholder="至少 12 位安全密码" required /></Field>
        {error && <p className="merchant-error" role="alert">{error}</p>}
        <Button type="submit" disabled={pending}>{pending ? "正在创建并登录…" : "提交入驻申请并进入后台"}</Button>
      </form>
    </div>
  );
}

function Workspace({ api }: { api: Api }) {
  const [shop, setShop] = useState<Shop | null>(null);
  const [overview, setOverview] = useState<OverviewStats | null>(null);
  const [activity, setActivity] = useState<Activity>({ actions: [], audit: [] });
  const [grants, setGrants] = useState<string[]>([]);
  const [enabled, setEnabled] = useState(false);
  const [tab, setTab] = useState<"overview" | "copilot" | "a2a" | "tickets" | "agent" | "actions" | "inventory" | "orders" | "returns" | "profile">("overview");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [copilotDraft, setCopilotDraft] = useState("");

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
      if (row.status === "APPROVED" && row.shop === "mall") {
        api("merchant/overview").then(setOverview).catch(() => {});
      }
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
  const canOperateMall = shop.status === "APPROVED" && shop.shop === "mall";

  return (
    <div className="merchant-workspace">
      <aside className="merchant-sidebar">
        <span>CC Shop 商家中心</span>
        <b>{shop.name}</b>
        <small>{stateLabels[shop.status]}</small>
        
        <nav aria-label="商家中心分区">
          <button type="button" aria-current={tab === "overview" ? "page" : undefined} onClick={() => setTab("overview")}>经营概览</button>
          {canOperateMall && <button type="button" aria-current={tab === "copilot" ? "page" : undefined} onClick={() => setTab("copilot")}>经营 AI 助手</button>}
          {canOperateMall && <>
            <button type="button" aria-current={tab === "inventory" ? "page" : undefined} onClick={() => setTab("inventory")}>乐器与库存</button>
            <button type="button" aria-current={tab === "orders" ? "page" : undefined} onClick={() => setTab("orders")}>
              订单与备货{overview && overview.pending_orders > 0 ? ` (${overview.pending_orders})` : ""}
            </button>
            <button type="button" aria-current={tab === "returns" ? "page" : undefined} onClick={() => setTab("returns")}>
              售后审核{overview && overview.pending_returns > 0 ? ` (${overview.pending_returns})` : ""}
            </button>
          </>}
          {canOperateMall && <button type="button" aria-current={tab === "a2a" ? "page" : undefined} onClick={() => setTab("a2a")}>A2A 协商</button>}
          {canOperateMall && <button type="button" aria-current={tab === "tickets" ? "page" : undefined} onClick={() => setTab("tickets")}>买家工单</button>}
          <button type="button" aria-current={tab === "agent" ? "page" : undefined} onClick={() => setTab("agent")}>买家 Agent 授权</button>
          <button type="button" aria-current={tab === "actions" ? "page" : undefined} onClick={() => setTab("actions")}>授权与操作记录</button>
          <button type="button" aria-current={tab === "profile" ? "page" : undefined} onClick={() => setTab("profile")}>店铺资料</button>
        </nav>
      </aside>

      <div className="merchant-content">
        {error && <p role="alert" className="merchant-error">{error}</p>}
        {notice && <p role="status" className="merchant-notice">{notice}</p>}

        {tab === "overview" ? (
          <section className="merchant-panel space-y-5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h1>{shop.name}</h1>
                {shop.status !== "APPROVED" && (
                  <p className="mt-1 text-sm text-ink-muted">
                    {shop.status === "PENDING"
                      ? "入驻审核中，通过后即可上架商品。"
                      : `审核未通过：${shop.note || "请联系平台核对资料。"}`}
                  </p>
                )}
              </div>
              {canOperateMall && (
                <a
                  href={"/shops/" + shop.id}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex h-9 items-center rounded-md bg-ink px-3.5 text-xs font-medium text-white hover:opacity-90"
                >
                  访问公开店铺主页 ↗
                </a>
              )}
            </div>

            {canOperateMall && overview && (
              <div className="cc-kpi-grid">
                <button type="button" className="cc-kpi-card" onClick={() => setTab("inventory")}>
                  <span>在售 / 总乐器</span>
                  <strong className="tabular">{overview.published_count} / {overview.product_count}</strong>
                  <small>管理商品与规格 →</small>
                </button>
                <button type="button" className="cc-kpi-card" onClick={() => setTab("orders")} data-alert={overview.pending_orders > 0}>
                  <span>待调校备货订单</span>
                  <strong className="tabular">{overview.pending_orders}</strong>
                  <small>查看本店订单 →</small>
                </button>
                <button type="button" className="cc-kpi-card" onClick={() => setTab("returns")} data-alert={overview.pending_returns > 0}>
                  <span>待处理售后退货</span>
                  <strong className="tabular">{overview.pending_returns}</strong>
                  <small>审核与确认收货 →</small>
                </button>
                <button type="button" className="cc-kpi-card" onClick={() => setTab("inventory")} data-alert={overview.low_stock_skus > 0}>
                  <span>低库存预警 SKU</span>
                  <strong className="tabular">{overview.low_stock_skus}</strong>
                  <small>库存 ≤ 3 件 →</small>
                </button>
              </div>
            )}

            {canOperateMall && (
              <MerchantIntelPanel api={api} onAskCopilot={(brief?: string) => { if (brief) setCopilotDraft(brief); setTab("copilot"); }} />
            )}

            <div className="rounded-lg border border-hairline-soft bg-canvas p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <b className="text-sm">售后 Agent</b>
                  <p className="mt-1 text-xs text-ink-muted">
                    {!canOperateMall
                      ? "认证通过后可配置店铺 AI 权限。"
                      : shop.agent_enabled
                        ? `已启用 · 已授权 ${shop.permissions.length}/6 项`
                        : shop.agent_requested_at
                          ? "已关闭"
                          : "未开通"}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  {canOperateMall && <Button size="sm" onClick={() => setTab("copilot")}>经营 AI 助手</Button>}
                  <Button size="sm" variant="secondary" onClick={() => setTab("agent")}>权限设置 →</Button>
                </div>
              </div>
            </div>
          </section>
        ) : tab === "copilot" ? (
          <MerchantCopilot api={api} storeName={shop.name} initialPrompt={copilotDraft} onConsumePrompt={() => setCopilotDraft("")} />
        ) : tab === "a2a" ? (
          <MerchantA2A api={api} />
        ) : tab === "tickets" ? (
          <MerchantTickets api={api} />
        ) : tab === "inventory" ? (
          <MerchantInventory api={api} />
        ) : tab === "orders" ? (
          <MerchantOrders api={api} />
        ) : tab === "returns" ? (
          <MerchantReturns api={api} />
        ) : tab === "profile" ? (
          <MerchantProfileForm shop={shop} busy={busy} save={save} />
        ) : tab === "actions" ? (
          <>
            <section className="merchant-panel">
              <h1>售后提交记录</h1>
              {activity.actions.length ? (
                <div className="merchant-table-wrap">
                  <table className="merchant-table">
                    <thead><tr><th>申请编号</th><th>办理状态</th><th>商城回执</th><th>创建时间</th></tr></thead>
                    <tbody>
                      {activity.actions.map((item) => (
                        <tr key={item.id}>
                          <td>{item.id.slice(0, 8)}</td>
                          <td>{item.state === "APPROVED" ? "已确认" : stateLabels[item.state] || item.state}</td>
                          <td>{item.application || "—"}</td>
                          <td>{dateText(item.created)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p>暂无本店售后申请。</p>
              )}
            </section>
            <section className="merchant-panel">
              <h2>授权与变更日志</h2>
              <ul className="merchant-audit">
                {activity.audit.map((entry) => (
                  <li key={entry.kind + entry.created}>
                    <span>{auditLabels[entry.kind] || entry.kind}</span>
                    <time>{dateText(entry.created)}</time>
                  </li>
                ))}
              </ul>
            </section>
          </>
        ) : (
          <section className="merchant-panel">
            <h1>售后 Agent 权限管理</h1>
            {shop.status !== "APPROVED" ? (
              <p>{shop.note || "平台审核通过后，可在此开通售后 Agent。"}</p>
            ) : !shop.agent_requested_at ? (
              <>
                <p>开通后可按需勾选店铺 AI 工具权限。</p>
                <Button disabled={busy} onClick={() => void save("merchant/agent/apply", {}, "已开通，可配置权限")}>
                  申请开通售后 Agent
                </Button>
              </>
            ) : (
              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void save("merchant/agent", { enabled, permissions: grants, version: shop.version }, "授权已更新");
                }}
              >
                <label className="merchant-switch">
                  <input type="checkbox" checked={enabled} disabled={busy} onChange={(event) => setEnabled(event.target.checked)} />
                  启用店铺售后 Agent
                </label>
                <p>依赖权限会自动联动；撤回提交权限将作废未提交草案。</p>
                <div className="merchant-permissions">
                  {features.map(([key, title, desc]) => (
                    <label key={key}>
                      <input
                        type="checkbox"
                        checked={grants.includes(key)}
                        disabled={busy}
                        onChange={(event) => {
                          const checked = event.target.checked;
                          setGrants((prev) => changeGrant(prev, key, checked));
                        }}
                      />
                      <span><b>{title}</b><small>{desc}</small></span>
                    </label>
                  ))}
                </div>
                {enabled && !grants.length && <p className="merchant-error" role="status">当前未授予任何工具权限。</p>}
                <Button type="submit" disabled={busy}>保存授权配置</Button>
              </form>
            )}
          </section>
        )}
      </div>
    </div>
  );
}

export function ReviewQueue({ api, embedded = false }: { api: Api; embedded?: boolean }) {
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
        decision,
        shop: decision === "approve" ? (form.get("shop") === "reference" ? "reference" : "mall") : null,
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

  return (
    <section className="merchant-panel merchant-review">
      {!embedded && <a href="/console">← 返回平台控制台</a>}
      <div className="flex flex-wrap items-center justify-between gap-2">
        {embedded ? <h2 className="text-base font-semibold text-ink">乐器行入驻审核</h2> : <h1>乐器行入驻审核</h1>}
        <Button size="sm" variant="secondary" onClick={() => void refresh()}>刷新列表</Button>
      </div>
      {error && <p className="merchant-error" role="alert">{error}</p>}
      {!rows && !error && <LoadingState>正在读取入驻申请</LoadingState>}
      {rows?.length === 0 && <p>暂无入驻申请。</p>}
      {rows?.map((row) => (
        <article key={row.id} className="merchant-review-item">
          <div className="flex flex-wrap items-baseline gap-2">
            <b>{row.name}</b>
            <small className="text-ink-muted">{row.owner} · {stateLabels[row.status]}{row.note ? ` · ${row.note}` : ""}</small>
          </div>
          {row.status === "PENDING" && (
            <form onSubmit={(event) => void review(event, row)}>
              <select className={selectClass} aria-label="开通方式" name="shop">
                <option value="mall">开通独立乐器店铺</option>
                <option value="incumbent">绑定 CC Shop 自营目录</option>
                <option value="reference">绑定参考商店</option>
              </select>
              <input className={inputClass} aria-label="审核备注" name="note" maxLength={500} placeholder="审核备注 / 认证说明" />
              <Button type="submit" name="decision" value="approve" disabled={busy === row.id}>通过并开通</Button>
              <Button type="submit" name="decision" value="reject" variant="secondary" disabled={busy === row.id}>驳回</Button>
            </form>
          )}
        </article>
      ))}
    </section>
  );
}

export function MerchantCenter({ me, api, login, logout }: { me: Me | null; api: Api; login: () => void; logout: () => void }) {
  return (
    <main className="merchant-page page-container">
      {me?.role === "operator" ? (
        <ReviewQueue key={me.context_tag} api={api} />
      ) : me?.role === "merchant" ? (
        <Workspace key={me.context_tag} api={api} />
      ) : me ? (
        <section className="merchant-panel merchant-review">
          <h1>CC Shop 商家中心</h1>
          <p>当前登录的是买家账号（{me.owner}）。退出后可使用商家账号登录或申请乐器行入驻。</p>
          <Button onClick={logout}>退出当前账号</Button>
        </section>
      ) : (
        <Registration login={login} />
      )}
    </main>
  );
}

function MerchantProfileForm({
  shop,
  busy,
  save,
}: {
  shop: Shop;
  busy: boolean;
  save: (path: string, body: object, message: string) => Promise<void>;
}) {
  const [pickupAddr, setPickupAddr] = useState(shop.pickup_address || "");
  useEffect(() => {
    setPickupAddr(shop.pickup_address || "");
  }, [shop.version, shop.pickup_address]);

  return (
    <form
      className="merchant-panel space-y-4"
      key={shop.version}
      onSubmit={(event) => {
        event.preventDefault();
        const fd = new FormData(event.currentTarget);
        void save(
          "merchant/profile",
          {
            name: String(fd.get("name") || "").trim(),
            contact_email: String(fd.get("contact_email") || "").trim(),
            pickup_address: pickupAddr.trim(),
            pickup_hours: String(fd.get("pickup_hours") || "").trim(),
            pickup_phone: String(fd.get("pickup_phone") || "").trim(),
            version: shop.version,
          },
          "店铺资料与线下自提地址已保存",
        );
      }}
    >
      <h1>店铺资料</h1>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="店铺名称">
          <input className={inputClass} name="name" required minLength={2} maxLength={64} defaultValue={shop.name} />
        </Field>
        <Field label="联系邮箱">
          <input className={inputClass} name="contact_email" required type="email" defaultValue={shop.contact_email} />
        </Field>
      </div>
      <div className="space-y-3 border-t border-hairline-soft pt-4">
        <h2 className="text-sm font-semibold text-ink">线下自提门店</h2>
        <Field label="门店地址">
          <AddressSuggestInput
            name="pickup_address"
            value={pickupAddr}
            onChange={setPickupAddr}
            placeholder="输入门店详细地址"
          />
        </Field>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="自提营业时间">
            <input className={inputClass} name="pickup_hours" maxLength={64} defaultValue={shop.pickup_hours || ""} placeholder="例如：10:00–21:00（每日）" />
          </Field>
          <Field label="门店联系电话">
            <input className={inputClass} name="pickup_phone" maxLength={32} defaultValue={shop.pickup_phone || ""} placeholder="例如：021-6433-8201" />
          </Field>
        </div>
        <p className="text-xs text-ink-muted">
          {shop.pickup_location
            ? `已定位：${shop.pickup_city || "已解析"}（${shop.pickup_location}）`
            : "保存地址后自动启用到店导航。"}
        </p>
      </div>
      <Button type="submit" disabled={busy}>保存店铺资料</Button>
    </form>
  );
}
