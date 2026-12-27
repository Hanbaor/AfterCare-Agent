import { useEffect, useState, type FormEvent } from "react";
import { dateText, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { Field, inputClass, selectClass } from "../../ui/Field";
import { ErrorState, LoadingState } from "../../ui/States";
import { StatusTag } from "../../ui/StatusTag";

type TicketRow = {
  id: string;
  buyer: string;
  subject: string;
  category: string;
  status: string;
  item: string | null;
  last_message: string;
  last_role: string;
  created: string;
  updated: string;
};

type TicketDetail = {
  id: string;
  buyer: string;
  subject: string;
  category: string;
  status: string;
  item: string | null;
  messages: { id: string; author: string; role: string; body: string; created: string }[];
};

const statusMap: Record<string, { label: string; tone: "warning" | "neutral" | "success" }> = {
  OPEN: { label: "待回复", tone: "warning" },
  IN_PROGRESS: { label: "跟进中", tone: "neutral" },
  IN_REVIEW: { label: "跟进中", tone: "neutral" },
  RESOLVED: { label: "已解决", tone: "success" },
};

export function MerchantTickets({ api }: { api: Api }) {
  const [rows, setRows] = useState<TicketRow[]>();
  const [selectedId, setSelectedId] = useState("");
  const [detail, setDetail] = useState<TicketDetail | null>(null);
  const [replyText, setReplyText] = useState("");
  const [nextStatus, setNextStatus] = useState<"IN_PROGRESS" | "RESOLVED">("IN_PROGRESS");
  const [busy, setBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  async function loadList() {
    setError("");
    try {
      const res = await api("merchant/tickets");
      setRows(res.items || []);
    } catch (err) {
      setError((err as Error).message);
    }
  }

  async function loadDetail(id: string) {
    setSelectedId(id);
    setDetail(null);
    setNotice("");
    setError("");
    try {
      setDetail(await api("merchant/tickets/" + id));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  useEffect(() => {
    void loadList();
  }, []);

  async function draftWithAi() {
    if (!selectedId || aiBusy) return;
    setAiBusy(true);
    setError("");
    try {
      const res = await api("merchant/copilot/draft-ticket-reply/" + selectedId, {});
      setReplyText(res.draft || "");
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setAiBusy(false);
    }
  }

  async function submitReply(e: FormEvent) {
    e.preventDefault();
    if (!selectedId || !replyText.trim() || busy) return;
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api("merchant/tickets/" + selectedId + "/reply", {
        message: replyText.trim(),
        status: nextStatus,
      });
      setReplyText("");
      setNotice("回复已发送给买家，买家可在服务记录中实时查看。");
      await Promise.all([loadDetail(selectedId), loadList()]);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="merchant-panel space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1>本店买家咨询与售后工单</h1>
          <p className="mt-1 text-sm text-ink-muted">
            直接查看和回复关联本店商品或订单的买家服务单，支持一键调用 AI 拟定专业乐器技师回复。
          </p>
        </div>
        <Button size="sm" variant="secondary" onClick={() => void loadList()}>
          刷新工单
        </Button>
      </div>

      {error && <ErrorState message={error} retry={() => void loadList()} />}
      {notice && <p className="merchant-notice" role="status">{notice}</p>}

      {!rows ? (
        !error && <LoadingState>正在读取本店买家工单</LoadingState>
      ) : !rows.length ? (
        <p className="rounded-lg bg-canvas p-6 text-center text-sm text-ink-muted">
          暂无关联本店的买家工单。当买家就本店乐器提交人工咨询、调校或售后复核时，会实时出现在这里。
        </p>
      ) : (
        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          <div className="space-y-2">
            {rows.map((r) => {
              const st = statusMap[r.status] || { label: r.status, tone: "neutral" as const };
              return (
                <button
                  key={r.id}
                  type="button"
                  onClick={() => void loadDetail(r.id)}
                  className={`w-full rounded-lg border p-3 text-left transition-colors ${
                    selectedId === r.id
                      ? "border-ink bg-canvas"
                      : "border-hairline bg-surface hover:border-ink-subtle"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <b className="truncate text-sm">{r.subject}</b>
                    <StatusTag tone={st.tone}>{st.label}</StatusTag>
                  </div>
                  <p className="mt-1 truncate text-xs text-ink-muted">{r.last_message || "暂无正文"}</p>
                  <small className="mt-1.5 block text-[11px] text-ink-subtle">
                    买家：{r.buyer} · 更新于 {dateText(r.updated)}
                  </small>
                </button>
              );
            })}
          </div>

          <div className="rounded-lg border border-hairline bg-canvas p-4">
            {!selectedId ? (
              <p className="py-12 text-center text-sm text-ink-muted">点击左侧工单查看完整对话并回复买家</p>
            ) : !detail ? (
              <LoadingState>正在读取工单对话</LoadingState>
            ) : (
              <div className="space-y-4">
                <div className="border-b border-hairline pb-2">
                  <h2 className="text-base font-bold">{detail.subject}</h2>
                  <small className="text-xs text-ink-muted">
                    买家：{detail.buyer} {detail.item ? `· 订单明细 #${detail.item}` : ""}
                  </small>
                </div>
                <div className="max-h-72 space-y-2.5 overflow-y-auto">
                  {detail.messages.map((m) => (
                    <div
                      key={m.id}
                      className={`rounded-lg p-3 text-sm ${
                        m.role === "customer"
                          ? "bg-surface border border-hairline"
                          : "bg-ink text-white"
                      }`}
                    >
                      <div className="mb-1 flex items-center justify-between text-[11px] opacity-75">
                        <span>{m.role === "customer" ? `买家 ${m.author}` : m.author}</span>
                        <span>{dateText(m.created)}</span>
                      </div>
                      <p className="whitespace-pre-wrap leading-relaxed">{m.body}</p>
                    </div>
                  ))}
                </div>

                <form onSubmit={submitReply} className="space-y-3 border-t border-hairline pt-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-ink">回复买家</span>
                    <Button type="button" size="sm" variant="secondary" disabled={aiBusy} onClick={() => void draftWithAi()}>
                      {aiBusy ? "AI 拟稿中…" : "AI 拟定回复"}
                    </Button>
                  </div>
                  <textarea
                    className={inputClass + " min-h-24 py-2"}
                    placeholder="输入回复内容，支持先点击上方「AI 拟定专业回复」再微调发送"
                    value={replyText}
                    onChange={(e) => setReplyText(e.target.value)}
                    maxLength={1500}
                    required
                    disabled={busy}
                  />
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <Field label="" className="w-36">
                      <select
                        aria-label="更新工单状态"
                        className={selectClass + " h-9!"}
                        value={nextStatus}
                        onChange={(e) => setNextStatus(e.target.value as "IN_PROGRESS" | "RESOLVED")}
                      >
                        <option value="IN_PROGRESS">保持跟进中</option>
                        <option value="RESOLVED">回复并标记解决</option>
                      </select>
                    </Field>
                    <Button type="submit" size="sm" disabled={busy || !replyText.trim()}>
                      {busy ? "发送中…" : "发送店铺回复"}
                    </Button>
                  </div>
                </form>
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
