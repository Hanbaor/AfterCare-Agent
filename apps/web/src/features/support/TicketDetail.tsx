import type { Api, Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Field, inputClass, labelClass, selectClass, textareaClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { StatusTag } from "../../ui/StatusTag";
import { Attachments } from "./Attachments";
import { formatTime, serviceLabels, ticketStates, ticketTones } from "./labels";

export function ProductLine({ title, meta }: { title: string; meta: string }) {
  return (
    <div className="support-product flex items-center gap-3 rounded-md bg-canvas p-3">
      <Icon name="pickup" className="text-ink-muted" />
      <div className="min-w-0">
        <b className="block truncate text-sm font-medium">{title}</b>
        {meta && <p className="tabular truncate text-xs text-ink-muted">{meta}</p>}
      </div>
    </div>
  );
}

export function TicketDetail({
  api,
  operator,
  selected,
  detail,
  text,
  note,
  status,
  review,
  busy,
  loadingOlder,
  onText,
  onNote,
  onStatus,
  onReview,
  onSubmit,
  onRefresh,
  onLoadOlder,
}: {
  api: Api;
  operator: boolean;
  selected: string;
  detail: Row;
  text: string;
  note: string;
  status: string;
  review: string;
  busy: boolean;
  loadingOlder: boolean;
  onText: (value: string) => void;
  onNote: (value: string) => void;
  onStatus: (value: string) => void;
  onReview: (value: string) => void;
  onSubmit: (event: React.FormEvent) => void;
  onRefresh: () => void;
  onLoadOlder: () => void;
}) {
  const reached = (i: number) =>
    i === 0 ||
    (i === 1 && detail.status !== "OPEN") ||
    (i === 2 && detail.status === "RESOLVED");
  return (
    <div className="space-y-5">
      <div className="support-section-title flex items-start justify-between gap-3">
        <div className="min-w-0">
          <small className="tabular block text-xs text-ink-muted">
            服务编号 {String(detail.id).slice(0, 8).toUpperCase()}
          </small>
          <h2 className="mt-0.5 text-card">{serviceLabels[detail.category] || "人工咨询"}</h2>
        </div>
        <StatusTag
          tone={ticketTones[detail.status]}
          className="support-status"
          data-state={detail.status}
          dot={false}
        >
          {ticketStates[detail.status]}
        </StatusTag>
      </div>
      <div className="support-progress flex items-center gap-2" aria-label="处理流程">
        {["已登记", "客服处理", "处理结果"].map((v, i) => (
          <span
            key={v}
            className={cx(
              "flex flex-1 items-center gap-2 text-xs last:flex-none",
              reached(i) ? "reached font-medium text-ink" : "text-ink-subtle",
            )}
          >
            <i
              className={cx(
                "tabular grid size-5 shrink-0 place-items-center rounded-full not-italic",
                reached(i) ? "bg-ink text-white" : "bg-surface-2",
              )}
            >
              {i + 1}
            </i>
            {v}
            {i < 2 && <b className="h-px flex-1 bg-hairline" />}
          </span>
        ))}
      </div>
      {detail.product?.title && (
        <ProductLine
          title={detail.product.title}
          meta={[
            detail.product.variant_label || detail.product.sku,
            detail.product.quantity != null ? `${detail.product.quantity} 件` : "",
          ].filter(Boolean).join(" · ")}
        />
      )}
      {detail.category === "RETURN_REVIEW" && (
        <p className="support-review-note rounded-md bg-warning-soft px-4 py-3 text-sm text-warning">
          {detail.review_message}
          {detail.review_decision === "ALLOW"
            ? " 人工已允许重新核验，能否准备申请仍以订单事实与本人确认为准。"
            : detail.review_decision === "DECLINE"
              ? " 人工暂未允许自动申请，可以补充说明继续沟通。"
              : ""}
        </p>
      )}
      <div className="support-thread space-y-3" aria-label="服务沟通记录">
        {detail.messages_before && (
          <Button
            variant="secondary"
            size="sm"
            className="care-outline mx-auto flex"
            disabled={loadingOlder}
            onClick={onLoadOlder}
          >
            {loadingOlder ? "正在读取…" : "查看更早的沟通记录"}
          </Button>
        )}
        {!detail.messages.length && (
          <div className="support-message customer rounded-lg bg-canvas px-4 py-3 text-sm">
            <b className="font-medium">原始问题</b>
            <p className="mt-1">{detail.subject}</p>
          </div>
        )}
        {detail.messages.map((m: Row) => (
          <div
            key={m.id}
            className={cx(
              "support-message rounded-lg px-4 py-3 text-sm",
              m.role,
              m.role === "operator" && "border border-hairline-soft bg-surface",
              m.role === "customer" && "bg-canvas",
              m.role === "system" && "bg-surface-2 text-ink-muted",
            )}
          >
            <div className="flex items-baseline justify-between gap-3 text-xs text-ink-muted">
              <b className="font-medium text-ink">
                {m.role === "operator"
                  ? "商家客服"
                  : m.role === "system"
                    ? "服务通知"
                    : operator
                      ? "顾客"
                      : "我"}
              </b>
              <time className="tabular">{formatTime(m.created)}</time>
            </div>
            <p className="mt-1 break-words whitespace-pre-wrap">{m.body}</p>
          </div>
        ))}
      </div>
      <div className="border-t border-hairline-soft pt-4">
        <Attachments
          api={api}
          ticket={selected}
          rows={detail.attachments || []}
          operator={operator}
          onChanged={async () => onRefresh()}
        />
      </div>
      <form className="support-reply space-y-3 border-t border-hairline-soft pt-4" onSubmit={onSubmit}>
        {operator && (
          <div className="support-ops-fields grid gap-3 sm:grid-cols-2">
            <Field label="处理状态">
              <select
                className={selectClass}
                aria-label="处理状态"
                value={status}
                onChange={(e) => onStatus(e.target.value)}
              >
                <option value="OPEN">待受理</option>
                <option value="IN_PROGRESS">处理中</option>
                <option value="RESOLVED">结束处理</option>
              </select>
            </Field>
            {detail.category === "RETURN_REVIEW" && (
              <Field label="人工核查结论">
                <select
                  className={selectClass}
                  aria-label="人工核查结论"
                  value={review}
                  onChange={(e) => onReview(e.target.value)}
                >
                  <option value="PENDING">继续核查</option>
                  <option value="ALLOW">允许重新准备申请</option>
                  <option value="DECLINE">暂不允许自动申请</option>
                </select>
              </Field>
            )}
            <Field label="内部备注" className="sm:col-span-2">
              <input
                className={inputClass}
                value={note}
                onChange={(e) => onNote(e.target.value)}
                maxLength={500}
                placeholder="仅操作员可见"
              />
            </Field>
          </div>
        )}
        <div>
          <label className={cx(labelClass, "mb-1.5")} htmlFor="service-reply">
            {operator
              ? "回复顾客"
              : detail.status === "RESOLVED"
                ? "仍有问题？补充后将重新打开工单"
                : "补充说明"}
          </label>
          <textarea
            id="service-reply"
            className={textareaClass}
            maxLength={1500}
            required
            value={text}
            onChange={(e) => onText(e.target.value)}
            placeholder={
              operator
                ? "请说明核实结果与下一步安排，避免承诺尚未完成的操作"
                : "继续说明情况或回复客服…"
            }
            rows={3}
          />
        </div>
        <div className="support-form-footer flex items-center justify-between gap-3">
          <Button variant="ghost" size="sm" className="quiet" disabled={busy} onClick={onRefresh}>
            刷新回复
          </Button>
          <Button type="submit" disabled={busy || !text.trim()}>
            {busy ? "正在发送…" : operator ? "保存并回复" : "发送补充"}
          </Button>
        </div>
      </form>
      {operator && (
        <Disclosure
          className="support-facts rounded-md bg-canvas px-4 py-3"
          summary="核对原始事实与交接步骤"
        >
          <pre className="max-h-72 overflow-auto font-mono text-xs whitespace-pre-wrap">
            {JSON.stringify(detail.facts, null, 2)}
          </pre>
        </Disclosure>
      )}
    </div>
  );
}
