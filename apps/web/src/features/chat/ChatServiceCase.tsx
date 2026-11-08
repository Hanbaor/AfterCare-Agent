import { useEffect, useRef, useState } from "react";
import { Attachments } from "../support/Attachments";
import type { Api, Row } from "../../lib/types";
import { Button, textLink } from "../../ui/Button";
import { Field, textareaClass } from "../../ui/Field";
import { assistCard } from "./cards";

const labels: Record<string, string> = {
  OPEN: "等待客服受理",
  IN_PROGRESS: "客服处理中",
  RESOLVED: "处理已结束",
};
export function ChatServiceCase({
  api,
  ticket,
  live = true,
  onReply,
}: {
  api: Api;
  ticket: string;
  live?: boolean;
  onReply?: (ticket: string) => void;
}) {
  const [detail, setDetail] = useState<Row | null>(null);
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [updateNotice, setUpdateNotice] = useState("");
  const [syncFailed, setSyncFailed] = useState(false);
  const pending = useRef<{ message: string; message_id: string } | null>(null);
  const current = useRef<Row | null>(null);
  const request = useRef(api);
  request.current = api;
  const epoch = useRef(0);
  const reading = useRef(false);
  const liveUpdates = useRef(live);
  liveUpdates.current = live;

  function accept(next: Row, announce = false) {
    if (
      next.ticket_ref !== ticket ||
      (current.current && next.version < current.current.version)
    )
      return;
    if (
      announce &&
      current.current &&
      next.latest_operator_message &&
      next.latest_operator_message.id !==
        current.current.latest_operator_message?.id
    ) {
      setUpdateNotice("客服有新回复，已同步到下方记录。");
    }
    current.current = next;
    setDetail(next);
  }
  async function refresh(incremental = false) {
    if (reading.current) return;
    reading.current = true;
    const generation = epoch.current;
    try {
      const result = await request.current(
        "tickets/" +
          ticket +
          (incremental && current.current
            ? "/updates?version=" + current.current.version
            : ""),
      );
      if (generation !== epoch.current) return;
      if (result.ticket_ref) accept(result);
      else if (result.changed) accept(result.ticket, true);
      setSyncFailed(false);
      if (!incremental) setError("");
    } catch (error) {
      if (generation !== epoch.current) return;
      setSyncFailed(true);
      if (!incremental) setError((error as Error).message);
    } finally {
      if (generation === epoch.current) reading.current = false;
    }
  }
  useEffect(() => {
    epoch.current++;
    current.current = null;
    reading.current = false;
    setDetail(null);
    pending.current = null;
    setText("");
    setBusy(false);
    setNotice("");
    setUpdateNotice("");
    void refresh();
    const update = () => {
      if (live && document.visibilityState !== "hidden" && navigator.onLine)
        void refresh(true);
    };
    const timer = window.setInterval(update, 10000);
    const changed = (event: Event) => {
      if ((event as CustomEvent).detail?.ticket === ticket) void refresh(true);
    };
    window.addEventListener("service-case-changed", changed);
    const offline = () => setSyncFailed(true);
    window.addEventListener("offline", offline);
    window.addEventListener("focus", update);
    window.addEventListener("online", update);
    document.addEventListener("visibilitychange", update);
    return () => {
      epoch.current++;
      window.clearInterval(timer);
      window.removeEventListener("service-case-changed", changed);
      window.removeEventListener("offline", offline);
      window.removeEventListener("focus", update);
      window.removeEventListener("online", update);
      document.removeEventListener("visibilitychange", update);
    };
  }, [ticket]);

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    if (busy || (!pending.current && !text.trim())) return;
    const intent = pending.current || {
      message: text.trim(),
      message_id: crypto.randomUUID(),
    };
    pending.current = intent;
    const generation = epoch.current;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const next = await request.current(
        "tickets/" + ticket + "/messages",
        intent,
      );
      if (generation !== epoch.current) return;
      accept(next, true);
      pending.current = null;
      setText("");
      setNotice("补充已发送，客服可以在原服务单查看。");
    } catch (error) {
      if (generation === epoch.current)
        setError((error as Error).message + "。可刷新核对，或重试这条补充。");
    } finally {
      if (generation === epoch.current) setBusy(false);
    }
  }
  return (
    <div className={assistCard + " chat-service-case"}>
      <small>人工服务记录</small>
      <h3 className="mt-1">{detail ? labels[detail.status] || "等待核对" : "服务诉求已登记"}</h3>
      {live && (
        <small className="service-sync mt-0.5" role="status">
          {syncFailed ? "同步暂时中断，恢复连接后会继续核对" : "服务进度会自动更新"}
        </small>
      )}
      {detail && <p className="mt-2">{detail.subject}</p>}
      {updateNotice && (
        <p className="service-new-reply mt-2 text-success" role="status">
          {updateNotice}
        </p>
      )}
      {detail?.latest_operator_message && (
        <blockquote className="mt-3 rounded-md bg-canvas p-3">
          <b className="font-medium">客服最新回复</b>
          <p className="mt-1">{detail.latest_operator_message.body}</p>
          <small className="mt-1 block text-xs text-ink-muted">
            {new Date(detail.latest_operator_message.created).toLocaleString("zh-CN")}
          </small>
        </blockquote>
      )}
      {detail &&
        (() => {
          const own = detail.messages
            .filter((m: Row) => m.role === "customer")
            .at(-1);
          return own && own.body !== detail.subject ? (
            <div className="latest-customer-note mt-3">
              <small className="text-xs text-ink-muted">我的最新留言</small>
              <p className="mt-0.5">{own.body}</p>
            </div>
          ) : null;
        })()}
      <div className="assistance-actions mt-3 flex flex-wrap items-center gap-2">
        {onReply && (
          <Button size="sm" className="care-primary" onClick={() => onReply(ticket)}>
            向人工留言
          </Button>
        )}
        <Button
          size="sm"
          variant="secondary"
          className="care-outline"
          onClick={() => {
            setOpen(!open);
            if (!open) void refresh();
          }}
        >
          {open ? "收起记录" : onReply ? "沟通记录 / 图片" : "补充说明 / 图片"}
        </Button>
        <a className={textLink} href={"/support?ticket=" + encodeURIComponent(ticket)}>
          完整服务记录 →
        </a>
      </div>
      {open && detail && (
        <div className="mt-3 space-y-3 border-t border-hairline-soft pt-3">
          <div className="case-recent-messages space-y-1.5">
            {detail.messages.slice(-3).map((message: Row) => (
              <p key={message.id}>
                <small className="text-xs text-ink-muted">
                  {message.role === "operator" ? "客服" : "我"}：
                </small>
                {message.body}
              </p>
            ))}
          </div>
          {!onReply && (
            <form onSubmit={submit} className="space-y-2">
              <Field label="补充给客服">
                <textarea
                  className={textareaClass}
                  aria-label="补充给客服"
                  value={text}
                  maxLength={1500}
                  readOnly={busy || !!pending.current}
                  placeholder="继续说明问题或期望的处理方式"
                  onChange={(event) => setText(event.target.value)}
                />
              </Field>
              <Button type="submit" size="sm" disabled={busy || (!text.trim() && !pending.current)}>
                {busy ? "正在发送…" : pending.current ? "重试原补充" : "发送补充"}
              </Button>
            </form>
          )}
          <Attachments
            api={api}
            ticket={ticket}
            rows={detail.attachments || []}
            operator={false}
            onChanged={() => refresh()}
          />
        </div>
      )}
      {notice && (
        <p role="status" className="mt-2 text-success">
          {notice}
        </p>
      )}
      {error && (
        <p role="alert" className="mt-2 text-danger">
          {error}
        </p>
      )}
      <Button size="sm" variant="ghost" className="mt-2 -ml-2" onClick={() => void refresh()}>
        刷新服务进度
      </Button>
    </div>
  );
}
