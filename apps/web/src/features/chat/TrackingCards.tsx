import { money, type Row } from "../../lib/types";
import { Button, LinkButton, textLink } from "../../ui/Button";
import { StatusTag, toneForStatus } from "../../ui/StatusTag";
import { assistCard } from "./cards";

export type TrackingIntent = {
  kind: "application_status" | "action_status" | "service_status";
  record_ref: string;
};

export const choiceRow =
  "flex items-start gap-3 border-t border-hairline-soft py-3 first-of-type:mt-3";
export const choiceNumber =
  "tracking-number tabular grid size-6 shrink-0 place-items-center rounded-full bg-canvas text-xs font-medium text-ink-muted";

export function TrackingChoices({
  data,
  onChoose,
}: {
  data: Row;
  onChoose: (label: string, intent: TrackingIntent) => void;
}) {
  return (
    <div className={assistCard + " tracking-choices"}>
      <h3>选择要查询的售后</h3>
      {data.items.map((item: Row, index: number) => (
        <article className={choiceRow} key={item.kind + item.record_ref}>
          <span className={choiceNumber}>{index + 1}</span>
          <div className="min-w-0 flex-1">
            <b className="block font-medium">{item.title}</b>
            {(item.sku || item.quantity != null) && (
              <p className="mt-0.5 text-xs text-ink-muted">
                {[item.sku, item.quantity != null ? item.quantity + " 件" : ""]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
            )}
            <small className="mt-0.5 block text-xs text-ink-subtle">
              {item.kind === "application_status"
                ? "申请 " + item.record_ref
                : "方案 " + item.record_ref.slice(0, 8).toUpperCase()}
              {item.created && (
                <> · {new Date(item.created).toLocaleDateString("zh-CN")}</>
              )}
            </small>
            <p className="tabular mt-1.5 flex flex-wrap items-center gap-2 text-xs text-ink-muted">
              <StatusTag tone={toneForStatus(item.status)}>{item.status}</StatusTag>
              {item.amount_cents != null && <>参考金额 {money(item.amount_cents)}</>}
            </p>
          </div>
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              onChoose("查询“" + item.title + "”的售后进度", {
                kind: item.kind,
                record_ref: item.record_ref,
              })
            }
          >
            查询进度
          </Button>
        </article>
      ))}
      {!data.items.length && (
        <p className="mt-2 text-ink-muted">
          {data.partial
            ? "部分记录暂时未能读取，请稍后再查。"
            : "本次没有找到已有申请或未完成的方案。"}
        </p>
      )}
      {data.partial && !!data.items.length && (
        <p role="status" className="mt-2 text-warning">
          另有部分记录暂时未能读取，下面不是完整查询结果。
        </p>
      )}
      {data.has_more && (
        <p className="mt-2 text-xs text-ink-muted">
          先展示待确认、处理中及部分已登记的记录，可到售后记录继续查看。
        </p>
      )}
      <a className={textLink + " mt-3"} href="/returns">
        打开我的售后记录 →
      </a>
    </div>
  );
}

export function TrackingStatus({ data }: { data: Row }) {
  return (
    <div className={assistCard}>
      <small>本次查询结果</small>
      <h3 className="mt-1">{data.status}</h3>
      <p className="mt-1">
        <b className="font-medium">{data.title}</b>
      </p>
      <LinkButton size="sm" className="care-primary mt-3" href={data.url}>
        {data.kind === "action_status" ? "查看申请方案" : "查看售后详情"}
      </LinkButton>
    </div>
  );
}
