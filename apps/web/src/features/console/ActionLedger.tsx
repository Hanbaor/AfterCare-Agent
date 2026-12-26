import { useEffect, useState } from "react";
import { dateText, money, type Api, type Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass, Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { Modal } from "../../ui/Modal";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";
import { pillGroup, pillItem } from "../../ui/Tabs";

const FILTERS = [
  ["ALL", "全部"],
  ["WAITING_APPROVAL", "待确认"],
  ["APPROVED", "已批准"],
  ["UNKNOWN", "回执未知"],
  ["SUCCEEDED", "已登记"],
  ["NEEDS_REVIEW", "需人工"],
  ["REJECTED", "已拒绝"],
];

const BADGE_TONE: Record<string, string> = {
  SUCCEEDED: "bg-success-soft text-success",
  WAITING_APPROVAL: "bg-agent-soft text-agent-ink",
  APPROVED: "bg-ink text-white",
  SUBMITTING: "bg-warning-soft text-warning",
  UNKNOWN: "bg-warning-soft text-warning",
  NEEDS_REVIEW: "bg-danger-soft text-danger",
  REJECTED: "bg-danger-soft text-danger",
  SUPERSEDED: "bg-surface-2 text-ink-muted",
  EXPIRED: "bg-surface-2 text-ink-muted",
  CANCELLED: "bg-surface-2 text-ink-muted",
};

function StatePipeline({ state }: { state: string }) {
  const rank =
    state === "SUCCEEDED"
      ? 4
      : state === "SUBMITTING" || state === "UNKNOWN" || state === "NEEDS_REVIEW"
        ? 3
        : state === "APPROVED"
          ? 2
          : 1;
  const steps = ["草稿 vN", "本人批准", "商城提交", "回查落库"];
  return (
    <ol className="flex flex-wrap items-center gap-1.5 text-[11px]" aria-label="状态机进度">
      {steps.map((label, idx) => {
        const step = idx + 1;
        const done = step < rank || state === "SUCCEEDED";
        const current = step === rank && state !== "SUCCEEDED";
        const warn = current && (state === "UNKNOWN" || state === "NEEDS_REVIEW");
        return (
          <li key={label} className="inline-flex items-center gap-1">
            <span
              className={cx(
                "rounded-full px-2 py-0.5 font-medium",
                done
                  ? "bg-ink text-white"
                  : warn
                    ? "bg-warning text-white"
                    : current
                      ? "bg-agent text-white"
                      : "bg-surface-2 text-ink-subtle",
              )}
            >
              {label}
            </span>
            {idx < steps.length - 1 && <span className="text-hairline">→</span>}
          </li>
        );
      })}
    </ol>
  );
}

export function ActionLedger({ api }: { api: Api }) {
  const [stateFilter, setStateFilter] = useState("ALL");
  const [rows, setRows] = useState<Row[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [reconciling, setReconciling] = useState(false);
  const [reconcileResult, setReconcileResult] = useState<Row | null>(null);
  const [traceChat, setTraceChat] = useState<string | null>(null);
  const [traceData, setTraceData] = useState<Row | null>(null);
  const [traceLoading, setTraceLoading] = useState(false);

  async function load(nextState = stateFilter) {
    setLoading(true);
    setError("");
    try {
      const qs = new URLSearchParams({ state: nextState, limit: "40" });
      setRows(await api("ops/actions?" + qs.toString()));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load(stateFilter);
  }, [stateFilter]);

  async function runReconcile() {
    setReconciling(true);
    setReconcileResult(null);
    try {
      const res = await api("ops/reconcile", {});
      setReconcileResult(res);
      await load(stateFilter);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setReconciling(false);
    }
  }

  async function openTrace(chatId: string) {
    setTraceChat(chatId);
    setTraceData(null);
    setTraceLoading(true);
    try {
      setTraceData(await api("ops/traces/" + chatId));
    } catch (e) {
      setTraceData({ error: (e as Error).message });
    } finally {
      setTraceLoading(false);
    }
  }

  return (
    <div className="space-y-4 animate-rise">
      <section className={cx(cardClass, "flex flex-wrap items-center justify-between gap-3 p-4 md:px-5")}>
        <div className={cx(pillGroup, "flex-wrap")} role="group" aria-label="按状态筛选行动">
          {FILTERS.map(([code, label]) => (
            <button
              key={code}
              type="button"
              onClick={() => setStateFilter(code)}
              aria-current={stateFilter === code ? "page" : undefined}
              className={cx(pillItem, "h-8 px-3 text-xs")}
            >
              {label}
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            disabled={reconciling}
            onClick={() => void runReconcile()}
          >
            <Icon name="refresh" className="size-3.5" />
            {reconciling ? "正在对账…" : "执行对账扫描"}
          </Button>
        </div>
      </section>

      {reconcileResult && (
        <div className="rounded-xl border border-hairline-soft bg-surface px-4 py-3 text-xs text-ink-muted shadow-card">
          对账扫描完成：检查过期未决行动{" "}
          <b className="tabular text-ink">{reconcileResult.scanned}</b> 笔
          {reconcileResult.results?.length > 0 && (
            <span className="ml-2">
              （{reconcileResult.results.map((r: Row) => `${r.before}→${r.after}`).join("，")}）
            </span>
          )}
        </div>
      )}

      {error && <ErrorState message={error} retry={() => void load()} />}
      {loading && <LoadingState>正在读取 PostgreSQL 行动账本…</LoadingState>}

      {!loading && !error && !rows.length && (
        <section className={cardClass}>
          <EmptyState icon="layers" title="该状态下暂无行动账本记录。" />
        </section>
      )}

      {!loading && !error && rows.length > 0 && (
        <div className="space-y-3">
          {rows.map((r) => (
            <article
              key={r.action_ref}
              className={cx(
                cardClass,
                "p-4 transition-all duration-200 hover:shadow-card-hover md:px-5",
              )}
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span
                      className={cx(
                        "rounded-xs px-2 py-0.5 font-mono text-[11px] font-semibold",
                        BADGE_TONE[r.state] || "bg-surface-2 text-ink",
                      )}
                    >
                      {r.state}
                    </span>
                    <h3 className="text-sm font-semibold">
                      {r.title}
                      {r.variant_label ? ` · ${r.variant_label}` : ""}
                    </h3>
                    <span className="tabular rounded-full bg-canvas px-2 py-0.5 text-xs text-ink-muted">
                      v{r.version} · {r.quantity ?? "—"} 件 · {money(r.amount_cents)}
                    </span>
                  </div>
                  <p className="tabular text-xs text-ink-muted">
                    {r.owner} / {r.shop} · action{" "}
                    <span className="font-mono">{r.action_ref.slice(0, 8)}</span> · hash{" "}
                    <span className="font-mono">{r.hash_prefix}</span> · 尝试 {r.attempts} 次 ·{" "}
                    {dateText(r.created)}
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  {r.application && (
                    <span className="tabular rounded-md bg-success-soft px-2.5 py-1 font-mono text-xs font-medium text-success">
                      回执 #{r.application}
                    </span>
                  )}
                  {r.chat_id && (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void openTrace(r.chat_id)}
                    >
                      <Icon name="terminal" className="size-3.5" />
                      查看 Trace
                    </Button>
                  )}
                </div>
              </div>

              <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-hairline-soft pt-3">
                <StatePipeline state={r.state} />
                {r.reason && (
                  <p className="max-w-md truncate text-xs text-ink-muted">原因：{r.reason}</p>
                )}
              </div>

              {r.last_error && (
                <p className="mt-2 rounded-md bg-warning-soft px-3 py-1.5 text-xs text-warning">
                  最近状态说明：{r.last_error.code} · {r.last_error.message}
                </p>
              )}
            </article>
          ))}
        </div>
      )}

      {traceChat && (
        <Modal name={`会话执行 Trace · ${traceChat.slice(0, 8)}`} onClose={() => setTraceChat(null)}>
          <div className="max-h-[75vh] space-y-3 overflow-y-auto p-5">
            {traceLoading && <LoadingState>正在读取完整事件链路…</LoadingState>}
            {traceData?.error && <ErrorState message={traceData.error} />}
            {traceData && !traceData.error && (
              <>
                {traceData.chat && (
                  <div className="rounded-lg bg-canvas p-3 text-xs text-ink-muted">
                    会员 <b className="text-ink">{traceData.chat.owner}</b> · 商店{" "}
                    <b className="font-mono text-ink">{traceData.chat.shop}</b> · 共{" "}
                    <b className="tabular text-ink">{traceData.events?.length || 0}</b> 条持久化事件
                  </div>
                )}
                <ol className="space-y-2">
                  {(traceData.events || []).map((ev: Row) => (
                    <li
                      key={ev.id}
                      className="rounded-lg border border-hairline-soft bg-surface p-3"
                    >
                      <Disclosure
                        summary={
                          <span className="flex flex-wrap items-center gap-2 text-xs">
                            <span className="rounded-xs bg-ink px-1.5 py-0.5 font-mono text-[10px] text-white">
                              {ev.kind}
                            </span>
                            {ev.body?.name && (
                              <span className="font-mono font-medium text-ink">
                                {ev.body.name}
                              </span>
                            )}
                            {typeof ev.body?.ms === "number" && (
                              <span className="tabular text-ink-muted">{ev.body.ms} ms</span>
                            )}
                            {ev.body?.message && (
                              <span className="max-w-xs truncate text-ink-muted">
                                {ev.body.message}
                              </span>
                            )}
                          </span>
                        }
                      >
                        <pre className="max-h-60 overflow-auto rounded-md bg-canvas p-2.5 font-mono text-[11px] whitespace-pre-wrap">
                          {JSON.stringify(ev.body, null, 2)}
                        </pre>
                      </Disclosure>
                    </li>
                  ))}
                </ol>
              </>
            )}
          </div>
        </Modal>
      )}
    </div>
  );
}
