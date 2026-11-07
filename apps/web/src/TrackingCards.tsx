import { money, type Row } from "./retail-types";
export type TrackingIntent = {
  kind: "application_status" | "action_status" | "service_status";
  record_ref: string;
};
export function TrackingChoices({
  data,
  onChoose,
}: {
  data: Row;
  onChoose: (label: string, intent: TrackingIntent) => void;
}) {
  return (
    <div className="assistance-card tracking-choices">
      <h3>选择要查询的售后</h3>
      {data.items.map((item: Row, index: number) => (
        <article key={item.kind + item.record_ref}>
          <span className="tracking-number">{index + 1}</span>
          <div>
            <b>{item.title}</b>
            <p>
              {item.status}
              {item.amount_cents != null && (
                <> · 参考金额 {money(item.amount_cents)}</>
              )}
            </p>
          </div>
          <button
            onClick={() =>
              onChoose("查询“" + item.title + "”的售后进度", {
                kind: item.kind,
                record_ref: item.record_ref,
              })
            }
          >
            查询进度
          </button>
        </article>
      ))}
      {!data.items.length && <p>本次没有找到已有申请。</p>}
      {data.has_more && <p>这里先列出近期 10 条，可到售后记录继续查看。</p>}
      <a href="/returns">打开我的售后记录 →</a>
    </div>
  );
}
export function TrackingStatus({ data }: { data: Row }) {
  return (
    <div className="assistance-card">
      <small>本次查询结果</small>
      <h3>{data.status}</h3>
      <p>
        <b>{data.title}</b>
      </p>
      <a className="care-primary" href={data.url}>
        {data.kind === "action_status" ? "查看申请方案" : "查看售后详情"}
      </a>
    </div>
  );
}
