import { useEffect, useRef, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { cardClass, Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";
import { pillGroup, pillItem } from "../../ui/Tabs";
import { Support } from "../support/Support";
import { ReviewQueue } from "../merchant/MerchantCenter";
import { ActionLedger } from "./ActionLedger";
import { Observability } from "./Observability";
import { Overview } from "./Overview";
import { QualityConsole } from "./QualityConsole";
import { RecoveryLab } from "./RecoveryLab";
import { Reports } from "./Reports";

const TABS = {
  merchants: "商家入驻审核",
  tickets: "人工工单",
  observability: "运行监控",
  ledger: "行动账本",
  lab: "故障演练",
  events: "任务记录",
  reports: "评测报告",
  quality: "顾客反馈",
};

const SELF_MANAGED = new Set(["tickets", "merchants", "quality", "observability", "ledger", "lab"]);

const KIND_TONE: Record<string, string> = {
  action: "bg-success-soft text-success",
  proposal: "bg-agent-soft text-agent-ink",
  decision: "bg-ink text-white",
  tool: "bg-canvas text-ink",
  model_context: "bg-surface-2 text-ink-muted",
  model_grounding: "bg-warning-soft text-warning",
  protocol_error: "bg-danger-soft text-danger",
};

export function Console({ api }: { api: Api }) {
  const [tab, T] = useState("tickets"),
    [rows, R] = useState<Row[]>([]),
    [v2Eval, setV2Eval] = useState<Row | null>(null),
    [eventKind, setEventKind] = useState("ALL"),
    [error, E] = useState(""),
    [pending, setPending] = useState(false);
  const generation = useRef(0);

  async function load(t: string) {
    if (SELF_MANAGED.has(t)) {
      setPending(false);
      return;
    }
    const request = ++generation.current;
    setPending(true);
    try {
      const next = await api("ops/" + t);
      if (t === "reports") {
        api("ops/metrics")
          .then((m) => {
            if (request === generation.current) setV2Eval(m.v2_eval || null);
          })
          .catch(() => {});
      }
      if (request === generation.current) {
        R(next);
        E("");
      }
    } catch (e) {
      if (request === generation.current) E(String(e));
    } finally {
      if (request === generation.current) setPending(false);
    }
  }

  useEffect(() => {
    void load(tab);
  }, [tab]);

  const eventKinds = ["ALL", ...Array.from(new Set(rows.map((r) => String(r.kind || "")).filter(Boolean)))];
  const visibleEvents =
    eventKind === "ALL" ? rows : rows.filter((r) => String(r.kind) === eventKind);

  return (
    <main className="page-container space-y-5 pt-6 pb-16 md:pt-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <small className="text-sm font-medium text-ink-muted">操作员工作区</small>
          <h1 className="mt-1 text-headline md:text-title">运行与人工工单</h1>
        </div>
        <nav className={cx(pillGroup, "flex-wrap rounded-2xl! md:rounded-full!")} aria-label="控制台分区">
          {Object.entries(TABS).map(([k, v]) => (
            <button
              key={k}
              className={pillItem}
              aria-current={tab === k ? "page" : undefined}
              aria-pressed={tab === k}
              onClick={() => {
                if (k !== tab) {
                  generation.current++;
                  R([]);
                  E("");
                  setEventKind("ALL");
                  setPending(!SELF_MANAGED.has(k));
                  T(k);
                }
              }}
            >
              {v}
            </button>
          ))}
        </nav>
      </div>
      <Overview api={api} />
      {error && <ErrorState message={error} />}
      {pending && <LoadingState>正在加载记录…</LoadingState>}
      {!SELF_MANAGED.has(tab) && !pending && !error && !rows.length && !(tab === "reports" && v2Eval) && (
        <section className={cardClass}>
          <EmptyState
            icon={tab === "reports" ? "chart" : "list"}
            title={tab === "reports" ? "尚无正式评测结果。" : "暂无记录。"}
          />
        </section>
      )}
      {tab === "observability" && <Observability api={api} />}
      {tab === "ledger" && <ActionLedger api={api} />}
      {tab === "lab" && <RecoveryLab api={api} />}
      {tab === "reports" && (rows.length > 0 || v2Eval) && <Reports rows={rows} v2={v2Eval} />}
      {tab === "merchants" && <ReviewQueue api={api} embedded />}
      {tab === "tickets" && <Support api={api} operator />}
      {tab === "quality" && <QualityConsole api={api} />}
      {tab === "events" && rows.length > 0 && (
        <div className="space-y-3 animate-rise">
          <div className={cx(cardClass, "flex flex-wrap items-center gap-1.5 p-3 md:px-4")}>
            {eventKinds.map((kind) => (
              <button
                key={kind}
                type="button"
                onClick={() => setEventKind(kind)}
                className={cx(
                  "rounded-full px-3 py-1 font-mono text-xs transition-colors",
                  eventKind === kind
                    ? "bg-ink text-white"
                    : "bg-canvas text-ink-muted hover:text-ink",
                )}
              >
                {kind === "ALL" ? `全部 (${rows.length})` : kind}
              </button>
            ))}
          </div>
          <div className={cx(cardClass, "divide-y divide-hairline-soft")}>
            {visibleEvents.map((r, i) => (
              <article key={r.id ?? i} className="p-4 md:px-5">
                <Disclosure
                  summary={
                    <span className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
                      <span
                        className={cx(
                          "rounded-xs px-2 py-0.5 font-mono text-[11px] font-medium",
                          KIND_TONE[String(r.kind)] || "bg-surface-2 text-ink",
                        )}
                      >
                        {r.kind ?? "event"}
                      </span>
                      <h3 className="text-sm font-medium">
                        {r.body?.name ?? r.subject ?? r.kind ?? "评测结果"}
                      </h3>
                      {typeof r.body?.ms === "number" && (
                        <span className="tabular text-xs text-ink-subtle">{r.body.ms} ms</span>
                      )}
                      <small className="tabular text-xs font-normal text-ink-muted">
                        {r.created} · {r.owner} / {r.shop}
                      </small>
                    </span>
                  }
                >
                  <pre className="max-h-80 overflow-auto rounded-md bg-canvas p-3 font-mono text-xs whitespace-pre-wrap">
                    {JSON.stringify(r.facts ?? r.body ?? r, null, 2)}
                  </pre>
                </Disclosure>
              </article>
            ))}
          </div>
        </div>
      )}
    </main>
  );
}
