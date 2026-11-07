import type { Row } from "./retail-types";
import type { TrackingIntent } from "./TrackingCards";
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
    <div className="assistance-card tracking-choices service-choices">
      <h3>找到的服务记录</h3>
      <small>
        {data.query ? "本次关键词：" + data.query : "本人的近期服务记录"} · 共{" "}
        {data.total} 条
      </small>
      {!data.items.length && (
        <p>本次条件没有匹配记录，可以换个关键词或打开完整服务记录。</p>
      )}
      {data.items.slice(0, 10).map((row: Row, index: number) => (
        <article key={row.id}>
          <span className="tracking-number">{index + 1}</span>
          <div>
            <b>{row.subject}</b>
            <p>{labels[row.status] || "状态待核对"}</p>
            {row.latest_message && (
              <small>
                {row.latest_role === "operator" ? "客服：" : "我："}
                {row.latest_message}
              </small>
            )}
          </div>
          <button
            onClick={() =>
              onChoose("查看这条服务记录：" + row.subject, {
                kind: "service_status",
                record_ref: row.id,
              })
            }
          >
            查看回复
          </button>
        </article>
      ))}
      {(data.next_cursor || data.items.length > 10) && (
        <p>这里先展示部分记录，可打开完整列表继续查找。</p>
      )}
      <a href={"/support?" + query}>完整服务记录 →</a>
    </div>
  );
}
