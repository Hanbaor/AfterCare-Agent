import { useEffect, useState, type FormEvent } from "react";
import { dateText, money, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Card } from "../../ui/Card";
import { inputClass } from "../../ui/Field";
import { StatusTag } from "../../ui/StatusTag";
import { toast } from "../../ui/Toast";

export type A2AMessage = {
  round: number;
  sender: string;
  sender_name: string;
  protocol: string;
  offer_type: string;
  offer_label: string;
  offer_title: string;
  offer_detail: string;
  value_cents: number;
  policy_clause: string;
  reasoning: string;
  timestamp: string;
};

export type A2ANegotiation = {
  id: string;
  owner: string;
  store_id: string;
  store_name: string;
  order_ref: string;
  order_sn: string;
  product_name: string;
  paid_cents: number;
  issue_summary: string;
  state: string;
  mandate: {
    id: string;
    protocol: string;
    signature_prefix: string;
    verified: boolean;
  };
  messages: A2AMessage[];
  resolution?: {
    offer_label?: string;
    offer_title?: string;
    offer_detail?: string;
    value_cents?: number;
    ticket_ref?: string;
    merchant_note?: string;
  } | null;
  created_at: string;
  updated_at: string;
};

const STATE_LABEL: Record<string, { text: string; tone: "neutral" | "warning" | "success" }> = {
  PROPOSED: { text: "协商发起中", tone: "neutral" },
  COUNTERED: { text: "双 Agent 协商中", tone: "warning" },
  ACCEPTED: { text: "买家已确认方案", tone: "success" },
  MERCHANT_CONFIRMED: { text: "商家已确认执行", tone: "success" },
};

export function A2ATranscript({ neg, hideStoreName = false }: { neg: A2ANegotiation; hideStoreName?: boolean }) {
  const st = STATE_LABEL[neg.state] || STATE_LABEL.COUNTERED;
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-hairline-soft bg-canvas px-3 py-2 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <StatusTag tone={st.tone}>{st.text}</StatusTag>
          <span className="inline-flex items-center gap-1 rounded-full bg-success-soft px-2 py-0.5 text-[11px] font-medium text-success">
            {neg.mandate.verified ? "✓ 授权凭证已核验" : "凭证待核验"}
          </span>
          <details className="text-[11px] text-ink-subtle">
            <summary className="cursor-pointer select-none hover:text-ink-muted">协议详情</summary>
            <span className="ml-1 font-mono">{neg.mandate.protocol} · {neg.mandate.signature_prefix}…</span>
          </details>
        </div>
        {!hideStoreName && <span className="text-ink-muted">{neg.store_name}</span>}
      </div>

      <div className="space-y-2.5">
        {neg.messages.map((m) => {
          const isMerchant = m.sender === "merchant_agent";
          return (
            <div
              key={m.round + m.sender}
              className={
                "rounded-lg border p-3 text-xs space-y-1.5 " +
                (isMerchant
                  ? "border-hairline bg-surface"
                  : "border-hairline-soft bg-canvas")
              }
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <strong className="font-semibold text-ink">{m.sender_name}</strong>
                  <span className="rounded-full bg-surface-2 px-2 py-0.5 text-[10px] text-ink-muted">
                    第 {m.round} 轮
                  </span>
                  <span className="rounded bg-canvas px-1.5 py-0.5 text-[11px] font-medium text-ink">
                    {m.offer_label}
                  </span>
                </div>
                <time className="text-[11px] text-ink-subtle">{dateText(m.timestamp)}</time>
              </div>
              <p className="text-sm font-medium text-ink">{m.offer_title}</p>
              <p className="leading-relaxed text-ink-2">{m.offer_detail}</p>
              <div className="flex flex-wrap items-center gap-3 text-[11px] text-ink-muted">
                {m.value_cents > 0 && <span className="tabular font-medium text-ink">方案金额 {money(m.value_cents)}</span>}
                <span>引用条款：{m.policy_clause}</span>
                <span>{m.reasoning}</span>
              </div>
            </div>
          );
        })}
      </div>

      {neg.resolution && (
        <div className="rounded-lg border border-success/40 bg-success-soft px-3.5 py-2.5 text-xs text-success space-y-1">
          <div className="font-semibold">已达成协商方案：{neg.resolution.offer_title || neg.resolution.offer_label}</div>
          <p>{neg.resolution.offer_detail}</p>
          {neg.resolution.merchant_note && <p>商家执行备注：{neg.resolution.merchant_note}</p>}
          {neg.resolution.ticket_ref && (
            <a href={"/support?ticket=" + neg.resolution.ticket_ref} className="inline-block font-medium underline underline-offset-2">
              查看关联履约工单 →
            </a>
          )}
        </div>
      )}
    </div>
  );
}

export function BuyerOrderA2A({ api, orderRef }: { api: Api; orderRef: string }) {
  const [neg, setNeg] = useState<A2ANegotiation | null>(null);
  const [open, setOpen] = useState(false);
  const [issue, setIssue] = useState("");
  const [pref, setPref] = useState("");
  const [counterMsg, setCounterMsg] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api("a2a/negotiations")
      .then((res) => {
        const match = (res.items || []).find((x: A2ANegotiation) => x.order_ref === orderRef);
        if (match) {
          setNeg(match);
          setOpen(true);
        }
      })
      .catch(() => {});
  }, [orderRef]);

  async function start(e: FormEvent) {
    e.preventDefault();
    if (!issue.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      const created = await api("a2a/negotiations", {
        order_ref: orderRef,
        issue: issue.trim(),
        preferred_resolution: pref.trim(),
      });
      setNeg(created);
      setOpen(true);
      toast("商家 Agent 已响应协商方案");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function sendCounter(e: FormEvent) {
    e.preventDefault();
    if (!neg || !counterMsg.trim() || busy) return;
    setBusy(true);
    setError("");
    try {
      const next = await api(`a2a/negotiations/${neg.id}/counter`, { message: counterMsg.trim() });
      setNeg(next);
      setCounterMsg("");
      toast("已收到商家 Agent 新一轮回应");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function accept() {
    if (!neg || busy) return;
    setBusy(true);
    setError("");
    try {
      const done = await api(`a2a/negotiations/${neg.id}/accept`, {});
      setNeg(done);
      toast("已接受 A2A 方案并生成履约工单");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-base font-semibold text-ink">AI 跨店协商（A2A / AP2）</h2>
          <p className="text-xs text-ink-muted">不想整单退货？由买家 Agent 携带 AP2 签名授权与琴行商家 Agent 自动协商调校、配件补发或折让方案。</p>
        </div>
        {!neg && (
          <Button size="sm" variant="secondary" onClick={() => setOpen((v) => !v)}>
            {open ? "收起" : "发起 A2A 协商"}
          </Button>
        )}
      </div>

      {error && <p role="alert" className="text-xs text-danger">{error}</p>}

      {!neg && open && (
        <form onSubmit={(e) => void start(e)} className="space-y-2.5 border-t border-hairline-soft pt-3">
          <textarea
            className={inputClass + " min-h-16 py-2"}
            required
            minLength={4}
            maxLength={400}
            placeholder="描述遇到的小问题，例如：吉他 12 品轻微打品，不想来回寄回，希望补发琴弦或到店免费调校…"
            value={issue}
            onChange={(e) => setIssue(e.target.value)}
          />
          <div className="flex flex-wrap gap-2">
            <input
              className={inputClass + " min-w-0 flex-1"}
              maxLength={120}
              placeholder="期望处理方式（选填，如：门店免费调校 / 补发琴弦）"
              value={pref}
              onChange={(e) => setPref(e.target.value)}
            />
            <Button size="sm" type="submit" disabled={busy}>
              {busy ? "双 Agent 协商中…" : "发送给商家 Agent"}
            </Button>
          </div>
        </form>
      )}

      {neg && (
        <div className="space-y-3 border-t border-hairline-soft pt-3">
          <A2ATranscript neg={neg} />
          {neg.state === "COUNTERED" && (
            <div className="flex flex-col gap-2 pt-1 sm:flex-row sm:items-center">
              <form onSubmit={(e) => void sendCounter(e)} className="flex min-w-0 flex-1 gap-2">
                <input
                  className={inputClass + " min-w-0 flex-1"}
                  maxLength={300}
                  placeholder="对方案不满意？输入补充要求继续协商…"
                  value={counterMsg}
                  onChange={(e) => setCounterMsg(e.target.value)}
                  disabled={busy || neg.messages.length >= 6}
                />
                <Button size="sm" variant="secondary" type="submit" disabled={busy || !counterMsg.trim() || neg.messages.length >= 6}>
                  继续协商
                </Button>
              </form>
              <Button size="sm" className="w-full sm:w-auto" disabled={busy} onClick={() => void accept()}>
                确认接受方案
              </Button>
            </div>
          )}
        </div>
      )}
    </Card>
  );
}
