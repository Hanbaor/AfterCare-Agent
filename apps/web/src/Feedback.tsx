import { useState, useEffect } from "react";
import { type Api, type Row } from "./retail-types";
export function ResponseFeedback({
  api,
  eventId,
  value,
  onSaved,
}: {
  api: Api;
  eventId: number;
  value?: Row;
  onSaved: (value: Row) => void;
}) {
  const [busy, B] = useState(false),
    [error, E] = useState(""),
    [editing, S] = useState(false),
    [comment, C] = useState(value?.comment || "");
  async function submit(rating: number, note = comment) {
    B(true);
    E("");
    try {
      const v = await api("feedback", {
        event_id: eventId,
        rating,
        comment: note,
      });
      onSaved(v);
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="response-feedback">
      <span>这条回复有帮助吗？</span>
      <button
        disabled={busy}
        aria-pressed={value?.rating === 1}
        onClick={() => {
          S(false);
          void submit(1, "");
        }}
      >
        有帮助
      </button>
      <button
        disabled={busy}
        aria-pressed={value?.rating === -1}
        onClick={() => {
          S(true);
          void submit(-1);
        }}
      >
        没解决
      </button>
      {editing && (
        <div>
          <input
            aria-label="反馈原因"
            maxLength={500}
            placeholder="可以补充哪里没解决（选填）"
            value={comment}
            onChange={(e) => C(e.target.value)}
          />
          <button disabled={busy} onClick={() => void submit(-1)}>
            保存原因
          </button>
        </div>
      )}
      {error && <small role="alert">{error}</small>}
    </div>
  );
}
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
    <section className="quality-console">
      <h2>顾客回复反馈</h2>
      <button disabled={busy} onClick={() => void load()}>
        刷新反馈
      </button>
      {error && <p role="alert">{error}</p>}
      {data && (
        <>
          <p>
            累计 {data.summary.total} 条反馈 · {data.summary.unresolved}{" "}
            条标记为“没解决”
          </p>
          <small>{data.scope}</small>
          {data.items.map((r: Row) => (
            <article key={r.event_id}>
              <small>
                {r.owner} / {r.shop} ·{" "}
                {new Date(r.updated).toLocaleString("zh-CN")}
              </small>
              <b>{r.rating === 1 ? "有帮助" : "没解决"}</b>
              <p>顾客问题：{r.question || "未记录"}</p>
              <p>客服回答：{r.answer}</p>
              {r.comment && <p>反馈原因：{r.comment}</p>}
            </article>
          ))}
          {!data.items.length && <p>暂时没有顾客反馈。</p>}
        </>
      )}
    </section>
  );
}
