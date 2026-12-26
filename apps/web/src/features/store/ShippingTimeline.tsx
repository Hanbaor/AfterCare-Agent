import { useState } from "react";
import { dateText } from "../../lib/types";
import { Icon } from "../../ui/Icon";

export type TrackingEvent = {
  id: number;
  carrier: string;
  tracking_no: string;
  stage: string;
  location: string;
  description: string;
  created_at: string | null;
};

export type TrackingInfo = {
  order_ref: string;
  order_sn: string;
  raw_status: number;
  fulfillment_mode: "shipping" | "pickup";
  carrier: string;
  tracking_no: string;
  freight_cents: number;
  receiver_name: string;
  receiver_phone: string;
  receiver_address: string;
  current_stage: string;
  events: TrackingEvent[];
};

const STAGE_STEPS = [
  { key: "ORDER_PLACED", label: "已下单" },
  { key: "PICKED_UP", label: "已发货" },
  { key: "IN_TRANSIT", label: "运输中" },
  { key: "DELIVERED", label: "已签收" },
];

function stageIndex(stage: string, rawStatus: number) {
  if (rawStatus === 3 || stage === "DELIVERED") return 3;
  if (stage === "OUT_FOR_DELIVERY" || stage === "IN_TRANSIT") return 2;
  if (stage === "PICKED_UP" || stage === "PACKED") return 1;
  return 0;
}

export function ShippingTimeline({ tracking }: { tracking: TrackingInfo }) {
  const [copied, setCopied] = useState(false);
  const currentIdx = stageIndex(tracking.current_stage, tracking.raw_status);

  function copyNo() {
    if (!tracking.tracking_no) return;
    navigator.clipboard?.writeText(tracking.tracking_no).catch(() => {});
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1600);
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <div className="flex flex-wrap items-center gap-2">
          <strong className="font-semibold text-ink">{tracking.carrier || "快递配送"}</strong>
          {tracking.tracking_no && (
            <span className="tabular inline-flex items-center gap-1.5 rounded border border-hairline bg-canvas px-2 py-0.5 text-xs text-ink-2">
              {tracking.tracking_no}
              <button
                type="button"
                onClick={copyNo}
                className="text-ink-muted hover:text-ink"
                aria-label="复制运单号"
              >
                <Icon name={copied ? "check" : "copy"} className="size-3.5" />
              </button>
            </span>
          )}
        </div>
        {tracking.receiver_address && (
          <span className="text-xs text-ink-muted">
            {tracking.receiver_name} {tracking.receiver_phone} · {tracking.receiver_address}
          </span>
        )}
      </div>

      {/* 4-step horizontal progress bar */}
      <ol className="grid grid-cols-4 gap-2 text-xs">
        {STAGE_STEPS.map((step, idx) => {
          const active = idx <= currentIdx;
          return (
            <li key={step.key} className="flex flex-col gap-1.5">
              <div
                className={
                  "h-1.5 rounded-full " +
                  (active ? "bg-ink" : "bg-hairline")
                }
              />
              <span className={active ? "font-medium text-ink" : "text-ink-subtle"}>
                {step.label}
              </span>
            </li>
          );
        })}
      </ol>

      {/* Chronological nodes (latest first) */}
      <ol className="space-y-3 border-l border-hairline pl-4">
        {[...tracking.events].reverse().map((ev, i) => (
          <li key={ev.id + "-" + i} className="relative text-sm">
            <span
              className={
                "absolute -left-[21px] top-1.5 size-2.5 rounded-full border-2 border-surface " +
                (i === 0 ? "bg-ink" : "bg-ink-subtle")
              }
            />
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className={i === 0 ? "font-medium text-ink" : "text-ink-2"}>
                {ev.location ? `【${ev.location}】` : ""}
                {ev.description}
              </span>
              {ev.created_at && (
                <time className="tabular shrink-0 text-xs text-ink-muted">
                  {dateText(ev.created_at)}
                </time>
              )}
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}
