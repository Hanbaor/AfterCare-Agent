import { useEffect, useRef, useState, type FormEvent } from "react";
import { dateText, money, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { ErrorState, LoadingState } from "../../ui/States";
import { Pagination } from "../../ui/Tabs";

type ReturnClaim = {
  id: string;
  order_sn: string;
  title: string;
  sku: string;
  quantity: number;
  amount_cents: number | null;
  reason: string | null;
  description: string | null;
  status: number;
  created_at: string;
  buyer_note: string | null;
};

type ReviewRequest = {
  operation_id: string;
  decision: "approve" | "reject" | "receive";
  buyer_note: string;
};

const labels = ["待审核", "退货中", "处理完成", "已拒绝"];

function ReviewClaim({
  api, claim, save, refresh,
}: {
  api: Api;
  claim: ReturnClaim;
  save: (body: ReviewRequest) => Promise<void>;
  refresh: () => void;
}) {
  const retry = useRef<ReviewRequest | undefined>(undefined);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [noteVal, setNoteVal] = useState("");
  const [aiBusy, setAiBusy] = useState(false);
  const [aiAdvice, setAiAdvice] = useState<{ recommendation: string; risk_level: string; policy_citations?: string[]; reasoning: string; suggested_buyer_note: string } | null>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = new FormData(event.currentTarget, (event.nativeEvent as SubmitEvent).submitter);
    const decision = values.get("decision") as ReviewRequest["decision"];
    const buyerNote = String(values.get("buyer_note")).trim();
    if (decision === "reject" && !buyerNote) {
      setError("请填写给买家的拒绝原因。");
      return;
    }
    const previous = retry.current;
    const request = previous?.decision === decision && previous.buyer_note === buyerNote
      ? previous
      : { operation_id: crypto.randomUUID(), decision, buyer_note: buyerNote };
    retry.current = request;
    setError("");
    setBusy(true);
    try {
      await save(request);
      retry.current = undefined;
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return <details className="merchant-return-case">
    <summary>
      <span className="merchant-return-name"><strong>{claim.title}</strong>
        <small>申请 {claim.id} · {claim.quantity} 件 · {dateText(claim.created_at)}</small></span>
      <span className="tabular">{money(claim.amount_cents)}</span>
      <span className="merchant-return-state" data-state={claim.status}>{labels[claim.status] || "待核对"}</span>
      <Icon name="chevronDown" className="merchant-return-arrow size-4" />
    </summary>
    <div className="merchant-return-body">
      <dl className="merchant-return-facts">
        <dt>订单号</dt><dd>{claim.order_sn}</dd>
        <dt>商品规格编号</dt><dd>{claim.sku}</dd>
        <dt>买家申请原因</dt><dd>{claim.description || claim.reason || "未填写"}</dd>
        {claim.buyer_note && <><dt>最近一次处理说明</dt><dd>{claim.buyer_note}</dd></>}
      </dl>
      {claim.status === 0 && <div className="mb-3 rounded-lg border border-hairline bg-canvas p-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-semibold">AI 器乐售后审单顾问</span>
          <Button type="button" size="sm" variant="secondary" disabled={aiBusy} onClick={async () => {
            setAiBusy(true); setError("");
            try { setAiAdvice(await api("merchant/copilot/review-return/" + claim.id, {})); }
            catch (e) { setError((e as Error).message); }
            finally { setAiBusy(false); }
          }}>{aiBusy ? "AI 核查政策中…" : "✨ AI 辅助审单"}</Button>
        </div>
        {aiAdvice && <div className="mt-2.5 space-y-1.5 border-t border-hairline-soft pt-2.5 text-xs">
          <div className="flex flex-wrap items-center gap-2">
            <b>建议：{aiAdvice.recommendation === "approve" ? "同意退货" : aiAdvice.recommendation === "reject" ? "建议驳回" : "建议补充核验"}</b>
            <span className="rounded bg-surface px-1.5 py-0.5 text-ink-muted">风险：{aiAdvice.risk_level}</span>
            {aiAdvice.policy_citations?.map((c) => <span key={c} className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px]">{c}</span>)}
          </div>
          <p className="text-ink-muted">{aiAdvice.reasoning}</p>
          {aiAdvice.suggested_buyer_note && <div className="flex flex-wrap items-center justify-between gap-2 rounded bg-surface p-2">
            <span className="flex-1 text-ink">建议回复：{aiAdvice.suggested_buyer_note}</span>
            <Button type="button" size="sm" variant="ghost" onClick={() => setNoteVal(aiAdvice.suggested_buyer_note)}>一键填入</Button>
          </div>}
        </div>}
      </div>}
      {(claim.status === 0 || claim.status === 1) && <form onSubmit={(event) => void submit(event)}>
        <Field label="给买家的说明">
          <textarea className={inputClass} name="buyer_note" maxLength={300} rows={2} disabled={busy}
            value={noteVal} onChange={(e) => setNoteVal(e.target.value)}
            placeholder={claim.status === 0 ? "可填写退货寄回与防震打包说明；拒绝时需填写原因。" : "可填写乐器验收与收货情况。"} />
        </Field>
        {claim.status === 1 && <p className="text-sm">体验订单使用模拟结算。请在核实收到退回商品后确认收货。</p>}
        {error && <div className="merchant-error" role="alert">{error} <button type="button" onClick={refresh}>刷新</button></div>}
        <div className="mt-3 flex flex-wrap gap-2">
          {claim.status === 0 ? <>
            <Button type="submit" name="decision" value="approve" size="sm" disabled={busy}>同意退货</Button>
            <Button type="submit" name="decision" value="reject" size="sm" variant="secondary" disabled={busy}>拒绝申请</Button>
          </> : <Button type="submit" name="decision" value="receive" size="sm" disabled={busy}>确认收到退货</Button>}
        </div>
      </form>}
    </div>
  </details>;
}

export function MerchantReturns({ api }: { api: Api }) {
  const [query, setQuery] = useState("");
  const [filter, setFilter] = useState("0");
  const [page, setPage] = useState(1);
  const [rows, setRows] = useState<ReturnClaim[]>();
  const [more, setMore] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const latest = useRef(0);

  async function load() {
    const request = ++latest.current;
    const params = new URLSearchParams({ keyword: query, page: String(page) });
    if (filter) params.set("status", filter);
    try {
      const result = await api("merchant/returns?" + params);
      if (request !== latest.current) return;
      setRows(result.items);
      setMore(result.has_more);
      setError("");
    } catch (err) {
      if (request === latest.current) setError((err as Error).message);
    }
  }

  useEffect(() => { void load(); }, [api, query, filter, page]);

  async function save(claim: ReturnClaim, body: ReviewRequest) {
    const result = await api("merchant/returns/" + claim.id, body);
    setNotice(`申请 ${claim.id} 已更新为${labels[result.raw_status]}。`);
    await load();
  }

  return <section className="merchant-panel">
    <h1>售后处理</h1>
    <form className="merchant-return-filters" onSubmit={(event) => {
      event.preventDefault();
      setPage(1);
      const next = String(new FormData(event.currentTarget).get("q")).trim();
      if (next === query && page === 1) void load();
      setQuery(next);
    }}>
      <input className={inputClass} name="q" type="search" aria-label="查找售后申请" maxLength={80} placeholder="输入订单号或商品名称" />
      <select className={selectClass} aria-label="申请状态" value={filter} onChange={(event) => {
        setFilter(event.target.value); setPage(1);
      }}>
        <option value="">全部状态</option>
        {labels.map((label, status) => <option key={label} value={status}>{label}</option>)}
      </select>
      <Button variant="secondary" type="submit">查询</Button>
    </form>
    {notice && <p className="merchant-notice" role="status">{notice}</p>}
    {error ? <ErrorState message={error} retry={() => void load()} /> : !rows ? <LoadingState>正在查询售后申请</LoadingState> :
      rows.length ? <div className="merchant-returns-list">
        {rows.map((claim) => <ReviewClaim key={`${claim.id}/${claim.status}`} api={api} claim={claim}
          save={(body) => save(claim, body)} refresh={() => void load()} />)}
      </div> : <p>暂无符合条件的售后申请。</p>}
    {(page > 1 || more) && <Pagination summary={`第 ${page} 页`} className="mt-3"
      canPrev={page > 1} canNext={more} onPrev={() => setPage(page - 1)} onNext={() => setPage(page + 1)} />}
  </section>;
}
