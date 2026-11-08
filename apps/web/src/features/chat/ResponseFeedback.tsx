import { useState } from "react";
import { type Api, type Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { inputClass } from "../../ui/Field";

const choice =
  "h-7 rounded-full px-2.5 text-xs text-ink-muted transition-colors hover:bg-surface-2 hover:text-ink aria-pressed:bg-ink aria-pressed:text-white disabled:opacity-40";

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
    <div className="response-feedback mt-2 flex flex-wrap items-center gap-1 border-t border-hairline-soft pt-2">
      <span className="mr-1 text-xs text-ink-subtle">这条回复有帮助吗？</span>
      <button
        className={choice}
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
        className={choice}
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
        <div className="mt-1.5 flex w-full gap-2">
          <input
            className={cx(inputClass, "h-9! flex-1")}
            aria-label="反馈原因"
            maxLength={500}
            placeholder="可以补充哪里没解决（选填）"
            value={comment}
            onChange={(e) => C(e.target.value)}
          />
          <Button size="sm" variant="secondary" disabled={busy} onClick={() => void submit(-1)}>
            保存原因
          </Button>
        </div>
      )}
      {error && (
        <small role="alert" className="w-full text-xs text-danger">
          {error}
        </small>
      )}
    </div>
  );
}
