import type { Row } from "../../lib/types";
import { Button, textLink } from "../../ui/Button";
import { assistCard } from "./cards";
import { choiceNumber, choiceRow, type TrackingIntent } from "./TrackingCards";

const labels: Record<string, string> = {
  OPEN: "等待受理",
  IN_PROGRESS: "客服处理中",
  RESOLVED: "处理已结束",
};

export function ServiceChoices({
  data,
  onChoose,
}: {
  data: Row;
  onChoose: (message: string, intent: TrackingIntent) => void;
}) {
  const query = new URLSearchParams({
    q: data.query || "",
    filter_state: data.status || "ALL",
    filter_category: data.category || "ALL",
  });
  return (
    <div className={assistCard + " tracking-choices service-choices"}>
      <h3>找到的服务记录</h3>
      <small className="mt-0.5">
        {data.query ? "本次关键词：" + data.query : "本人的近期服务记录"} · 共{" "}
        {data.total} 条
      </small>
      {!data.items.length && (
        <p className="mt-2 text-ink-muted">
          本次条件没有匹配记录，可以换个关键词或打开完整服务记录。
        </p>
      )}
      {data.items.slice(0, 10).map((row: Row, index: number) => (
        <article className={choiceRow} key={row.id}>
          <span className={choiceNumber}>{index + 1}</span>
          <div className="min-w-0 flex-1">
            <b className="block font-medium">{row.subject}</b>
            <p className="mt-0.5 text-xs text-ink-muted">
              {labels[row.status] || "状态待核对"}
            </p>
            {row.latest_message && (
              <small className="mt-0.5 block text-xs text-ink-subtle">
                {row.latest_role === "operator" ? "客服：" : "我："}
                {row.latest_message}
              </small>
            )}
          </div>
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              onChoose("查看这条服务记录：" + row.subject, {
                kind: "service_status",
                record_ref: row.id,
              })
            }
          >
            查看回复
          </Button>
        </article>
      ))}
      {(data.next_cursor || data.items.length > 10) && (
        <p className="mt-2 text-xs text-ink-muted">
          这里先展示部分记录，可打开完整列表继续查找。
        </p>
      )}
      <a className={textLink + " mt-3"} href={"/support?" + query}>
        完整服务记录 →
      </a>
    </div>
  );
}
