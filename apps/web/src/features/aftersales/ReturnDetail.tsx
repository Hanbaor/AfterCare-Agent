import { useEffect, useState } from "react";
import { dateText, money, type Api, type Contact, type Row } from "../../lib/types";
import { Button, LinkButton } from "../../ui/Button";
import { Card, DetailList, SectionHeading } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { ErrorState, LoadingState } from "../../ui/States";
import { ItemSummary, MemberFrame, StatusBanner } from "./shared";

type Progress = {
  raw_status: number;
  items: { decision: "approve" | "reject" | "receive"; buyer_note: string; recorded_at: string }[];
};

const statusLabels = ["待商家审核", "退货中", "处理完成", "商家已拒绝"];
const stepLabels = { approve: "商家同意退货", reject: "商家拒绝申请", receive: "商家确认收到退货" };

export function ReturnDetail({
  api,
  claim,
  contact,
  mall,
}: {
  api: Api;
  claim: string;
  contact: Contact;
  mall: boolean;
}) {
  const [r, setR] = useState<Row>(),
    [history, setHistory] = useState<Progress>(),
    [historyError, setHistoryError] = useState(false),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  async function load() {
    setBusy(true);
    try {
      const [receipt, progress] = await Promise.allSettled([
        api("tools/get_after_sales_application", {
          application_ref: claim,
        }),
        mall ? api("return-progress/" + encodeURIComponent(claim)) : Promise.resolve(undefined),
      ]);
      if (receipt.status === "rejected") throw receipt.reason;
      setR(receipt.value);
      if (progress.status === "fulfilled") setHistory(progress.value);
      setHistoryError(progress.status === "rejected");
      setError("");
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void load();
  }, [claim]);
  const status = history && !historyError ? history.raw_status :
    typeof r?.raw_status === "number"
      ? r.raw_status
      : (
          { 待商家审核: 0, 退货中: 1, 处理完成: 2, 商家已拒绝: 3 } as Record<
            string,
            number
          >
        )[r?.status];
  const copy =
    status === 0
      ? "申请已经登记，请等待商家审核。审核结果会在这里更新。"
      : status === 1
        ? "商家正在处理退货。请按商家的实际通知办理，切勿寄到未经确认的地址。"
        : status === 2
          ? history?.items.some((step) => step.decision === "receive")
            ? "商家已确认收到退货。体验订单使用模拟结算。"
            : "商城记录显示处理完成。资金是否到账，请以实际支付渠道记录为准。"
          : status === 3
            ? "商家未同意这次申请。你可以联系客服进一步核实处理原因。"
            : "当前状态需要核实，请联系客服。";
  const p = { ...r, ...r?.request_summary };
  const statusLabel = statusLabels[status] || r?.status;
  const recorded = !historyError ? history?.items ?? [] : [];
  const steps = [
    { title: "申请已登记", body: "已取得商城申请编号，可持续查询原申请。", reached: true },
    ...(recorded.length ? recorded.map((event) => ({
      title: stepLabels[event.decision],
      body: [dateText(event.recorded_at), event.buyer_note].filter(Boolean).join(" · "),
      reached: true,
    })) : [{ title: statusLabel, body: "以商家的实际处理结果为准。", reached: true }]),
    ...(status !== 2 && status !== 3
      ? [{ title: "等待后续处理", body: "后续步骤取决于商家审核，不代表退款已完成。", reached: false }]
      : []),
  ];
  return (
    <MemberFrame title="售后详情" current="returns" back="/returns">
      {error && <ErrorState message={error} retry={load} className="care-error" />}
      {!r ? (
        !error && (
          <LoadingState className="care-loading">正在查询商家的最新处理状态…</LoadingState>
        )
      ) : (
        <>
          <StatusBanner
            tone={status === 3 ? "danger" : status === 2 ? "success" : "neutral"}
            icon={status === 3 ? "help" : "return"}
            title={statusLabel}
            action={
              <Button variant="secondary" size="sm" className="care-outline" disabled={busy} onClick={load}>
                {busy ? "正在更新…" : "刷新进度"}
              </Button>
            }
          >
            <p>{copy}</p>
          </StatusBanner>
          <Card className="care-form-panel">
            <SectionHeading
              title="申请信息"
              action={<span className="text-xs text-ink-muted">退货申请</span>}
              className="care-section-heading mb-4"
            />
            <ItemSummary p={{ ...p, amount_cents: undefined }} />
            <DetailList
              className="care-details mt-5 border-t border-hairline-soft pt-4"
              rows={[
                ["申请编号", r.application_ref, "tabular"],
                ...(p.reason ? ([["申请原因", p.reason]] as [string, string][]) : []),
                ["参考申请金额", money(r.amount_cents), "tabular font-semibold"],
                ...(r.confirmed_at
                  ? ([["本人确认时间", dateText(r.confirmed_at), "tabular"]] as [string, string, string][])
                  : []),
              ]}
            />
          </Card>
          <Card className="care-form-panel">
            <h2 className="text-card">处理进度</h2>
            {historyError && <p className="mt-2 text-sm text-ink-muted" role="status">处理说明暂时无法读取，可刷新后重试。</p>}
            <ol className="care-timeline mt-5">
              {steps.map((s, i) => (
                <li key={i} className="relative flex gap-3 pb-5 last:pb-0">
                  {i < steps.length - 1 && (
                    <i
                      className={cx(
                        "absolute top-6 bottom-0 left-3 w-px -translate-x-1/2",
                        s.reached && steps[i + 1].reached ? "bg-ink" : "bg-hairline",
                      )}
                    />
                  )}
                  <span
                    className={cx(
                      "grid size-6 shrink-0 place-items-center rounded-full",
                      s.reached ? "bg-ink text-white" : "border border-hairline bg-surface text-ink-subtle",
                    )}
                  >
                    {s.reached ? (
                      <Icon name="check" className="size-3.5" strokeWidth={2.2} />
                    ) : (
                      <Icon name="clock" className="size-3.5" />
                    )}
                  </span>
                  <div className="min-w-0">
                    <b className={cx("text-sm font-medium", !s.reached && "text-ink-muted")}>{s.title}</b>
                    <p className="mt-0.5 text-sm text-ink-muted">{s.body}</p>
                  </div>
                </li>
              ))}
            </ol>
          </Card>
          <div className="care-detail-actions flex flex-wrap justify-end gap-2">
            <LinkButton variant="secondary" className="care-outline" href="/returns">
              返回售后记录
            </LinkButton>
            <Button
              className="care-primary"
              onClick={() =>
                contact({
                  name: r.title,
                  item: r.order_item_ref ? String(r.order_item_ref) : undefined,
                })
              }
            >
              联系售后客服
            </Button>
          </div>
        </>
      )}
    </MemberFrame>
  );
}
