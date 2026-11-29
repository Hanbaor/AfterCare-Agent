import { useState } from "react";
import { dateText, type Row } from "../../lib/types";
import { Icon } from "../../ui/Icon";
import CountUp from "../../ui/reactbits/CountUp";

/** Bars derived from the real application number, so each receipt is visibly its own. */
function Barcode({ value }: { value: string }) {
  const digits = Array.from(value).map((c) => c.charCodeAt(0) % 10);
  return (
    <div className="flex h-11 items-stretch gap-[2px]" aria-hidden="true">
      {[...digits, ...digits.slice().reverse(), ...digits].map((d, i) => (
        <i key={i} className="bg-ink" style={{ width: 1 + (d % 4), opacity: d % 5 === 0 ? 0.35 : 1 }} />
      ))}
    </div>
  );
}

const notch = "absolute top-0 size-5 -translate-y-1/2 rounded-full bg-canvas";

export function ReceiptTicket({ a, status }: { a: Row; status?: string }) {
  const yuan = a.proposal.amount_cents / 100;
  const [copied, setCopied] = useState(false);
  function copyRef() {
    navigator.clipboard?.writeText(String(a.application)).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  }
  return (
    <aside className="animate-rise drop-shadow-[0_14px_28px_rgba(17,17,17,0.08)] lg:sticky lg:top-24" aria-label="申请回执">
      <div className="rounded-t-xl bg-ink p-5 text-white">
        <div className="flex items-start justify-between gap-2">
          <span className="grid size-11 animate-pop place-items-center rounded-full bg-agent">
            <Icon name="check" strokeWidth={2.4} />
          </span>
          <button
            type="button"
            onClick={copyRef}
            className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/10 px-2.5 py-1 text-xs text-white transition-colors hover:bg-white/20"
            aria-label="复制申请编号"
          >
            <Icon name={copied ? "check" : "copy"} className="size-3.5" />
            {copied ? "已复制" : "复制单号"}
          </button>
        </div>
        <p className="mt-3 text-sm text-inverse-muted">商城已登记</p>
        <p className="tabular mt-0.5 text-title font-semibold">
          <CountUp to={yuan} from={0} duration={0.9} prefix="¥" decimals={2} trigger="load" separator="," />
        </p>
      </div>
      <div className="relative rounded-b-xl border border-t-0 border-hairline-soft bg-surface p-5">
        <i className={notch + " -left-2.5"} />
        <i className={notch + " -right-2.5"} />
        <i className="absolute inset-x-5 top-0 border-t-2 border-dashed border-hairline" />
        <dl className="space-y-2.5 text-sm">
          {[
            ["申请编号", a.application],
            ["当前状态", status || "待商家审核"],
            ["方案版本", "v" + a.version],
            ["批准时间", dateText(a.confirmed_at)],
          ].map(([k, v]) => (
            <div key={k} className="flex justify-between gap-3">
              <dt className="text-ink-muted">{k}</dt>
              <dd className="tabular text-right font-medium">{v}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-5">
          <Barcode value={String(a.application)} />
          <p className="tabular mt-1.5 font-mono text-xs tracking-widest text-ink-muted">
            {String(a.hash || "").slice(0, 16).toUpperCase()}
          </p>
        </div>
        <p className="mt-3 text-xs text-ink-muted">登记不代表退款到账，后续以商家处理为准。</p>
      </div>
    </aside>
  );
}
