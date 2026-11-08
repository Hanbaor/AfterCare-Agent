import { useEffect, useRef, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { cardClass, Disclosure } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";
import { pillGroup, pillItem } from "../../ui/Tabs";
import { Support } from "../support/Support";
import { QualityConsole } from "./QualityConsole";
import { Overview } from "./Overview";
import { Reports } from "./Reports";

const TABS = {
  tickets: "人工工单",
  events: "任务记录",
  reports: "评测报告",
  quality: "顾客反馈",
};

export function Console({ api }: { api: Api }) {
  const [tab, T] = useState("tickets"),
    [rows, R] = useState<Row[]>([]),
    [error, E] = useState(""),
    [pending, setPending] = useState(true);
  const generation = useRef(0);
  async function load(t: string) {
    if (t === "quality" || t === "tickets") {
      setPending(false);
      return;
    }
    const request = ++generation.current;
    setPending(true);
    try {
      const next = await api("ops/" + t);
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
    load(tab);
  }, [tab]);
  return (
    <main className="page-container space-y-5 pt-6 pb-16 md:pt-10">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <small className="text-sm font-medium text-ink-muted">操作员工作区</small>
          <h1 className="mt-1 text-headline md:text-title">运行与人工工单</h1>
        </div>
        <nav className={pillGroup} aria-label="控制台分区">
          {Object.entries(TABS).map(([k, v]) => (
            <button
              key={k}
              className={pillItem}
              aria-current={tab === k ? "page" : undefined}
              onClick={() => {
                if (k !== tab) {
                  generation.current++;
                  R([]);
                  E("");
                  setPending(true);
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
      {tab !== "quality" && tab !== "tickets" && !pending && !error && !rows.length && (
        <section className={cardClass}>
          <EmptyState
            icon={tab === "reports" ? "chart" : "list"}
            title={tab === "reports" ? "尚无正式评测结果。" : "暂无记录。"}
          />
        </section>
      )}
      {tab === "reports" && rows.length > 0 && <Reports rows={rows} />}
      {tab === "tickets" && <Support api={api} operator />}
      {tab === "quality" && <QualityConsole api={api} />}
      {tab === "events" && rows.length > 0 && (
        <div className={cx(cardClass, "divide-y divide-hairline-soft")}>
          {rows.map((r, i) => (
            <article key={r.id ?? i} className="p-4 md:px-5">
              <Disclosure
                summary={
                  <span className="flex flex-wrap items-baseline gap-x-3 gap-y-0.5">
                    <h3 className="text-sm font-medium">{r.subject ?? r.kind ?? "评测结果"}</h3>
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
      )}
    </main>
  );
}
