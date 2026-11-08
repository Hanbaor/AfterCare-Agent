import { useEffect, useState } from "react";
import { type Api, type Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { EmptyState, ErrorState } from "../../ui/States";
import { StatusTag } from "../../ui/StatusTag";

export function QualityConsole({ api }: { api: Api }) {
  const [data, D] = useState<Row>(),
    [error, E] = useState(""),
    [busy, B] = useState(false);
  async function load() {
    B(true);
    E("");
    try {
      D(await api("ops/quality"));
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  return (
    <section className="quality-console space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-card">顾客回复反馈</h2>
          {data && (
            <p className="tabular mt-0.5 text-sm text-ink-muted">
              累计 {data.summary.total} 条反馈 · {data.summary.unresolved} 条标记为“没解决”
            </p>
          )}
        </div>
        <Button variant="secondary" size="sm" disabled={busy} onClick={() => void load()}>
          刷新反馈
        </Button>
      </div>
      {error && <ErrorState message={error} />}
      {data && (
        <>
          <small className="block text-xs text-ink-muted">{data.scope}</small>
          {data.items.map((r: Row) => (
            <article key={r.event_id} className={cx(cardClass, "p-5 text-sm")}>
              <div className="flex items-center justify-between gap-3">
                <small className="tabular text-xs text-ink-muted">
                  {r.owner} / {r.shop} · {new Date(r.updated).toLocaleString("zh-CN")}
                </small>
                <StatusTag tone={r.rating === 1 ? "success" : "warning"}>
                  <b className="font-medium">{r.rating === 1 ? "有帮助" : "没解决"}</b>
                </StatusTag>
              </div>
              <p className="mt-3">顾客问题：{r.question || "未记录"}</p>
              <p className="mt-1 text-ink-muted">客服回答：{r.answer}</p>
              {r.comment && <p className="mt-1">反馈原因：{r.comment}</p>}
            </article>
          ))}
          {!data.items.length && (
            <div className={cardClass}>
              <EmptyState icon="star" title="暂时没有顾客反馈。" />
            </div>
          )}
        </>
      )}
    </section>
  );
}
