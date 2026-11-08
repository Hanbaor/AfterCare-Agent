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
  return (
    <aside className="animate-rise lg:sticky lg:top-24" aria-label="申请回执">
      <div className="rounded-t-xl bg-ink p-5 text-white">
        <span className="grid size-11 animate-pop place-items-center rounded-full bg-agent">
          <Icon name="check" strokeWidth={2.4} />
        </span>
        <p className="mt-3 text-sm text-inverse-muted">商城已登记</p>
        <p className="tabular mt-0.5 text-title font-semibold">
          <CountUp to={yuan} from={0} duration={0.9} prefix="¥" decimals={2} trigger="load" separator="," />
        </p>
      </div>
      <div className="relative rounded-b-xl bg-surface p-5">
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
