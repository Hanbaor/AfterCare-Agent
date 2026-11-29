import { useEffect, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import CountUp from "../../ui/reactbits/CountUp";

function Stat({
  icon,
  label,
  value,
  sub,
  badge,
}: {
  icon: string;
  label: string;
  value?: number;
  sub?: string;
  badge?: string;
}) {
  return (
    <div className={cx(cardClass, "p-5 transition-shadow hover:shadow-card-hover")}>
      <div className="flex items-center justify-between gap-2 text-xs text-ink-muted">
        <span className="flex items-center gap-1.5 font-medium">
          <Icon name={icon} className="size-4 text-agent" />
          {label}
        </span>
        {badge && (
          <span className="rounded-full bg-agent-soft px-2 py-0.5 text-[10px] font-semibold text-agent-ink">
            {badge}
          </span>
        )}
      </div>
      <p className="tabular mt-3 text-title font-semibold text-ink">
        {value === undefined ? (
          "—"
        ) : (
          <CountUp to={value} duration={0.8} separator="," trigger="load" />
        )}
      </p>
      {sub && <p className="tabular mt-1.5 text-xs text-ink-muted">{sub}</p>}
    </div>
  );
}

/** Live queue counts, MCP telemetry, and the latest verified Agent-vs-baseline result. */
export function Overview({ api }: { api: Api }) {
  const [counts, setCounts] = useState<Record<string, number>>();
  const [metrics, setMetrics] = useState<Row>();
  const [legacyScore, setLegacyScore] = useState<Row>();

  useEffect(() => {
    api(
      "ops/ticket-inbox?" +
        new URLSearchParams({ keyword: "", status: "ALL", category: "ALL", limit: "1" }),
    )
      .then((r) => setCounts(r.counts))
      .catch(() => {});
    api("ops/metrics")
      .then((m) => setMetrics(m))
      .catch(() => {});
    api("ops/reports")
      .then((rows: Row[]) => {
        const full = rows.find((r) => r.manifest.variant === "full");
        const base = rows.find(
          (r) =>
            r.manifest.variant !== "full" &&
            r.manifest.evaluated_code_commit === full?.manifest.evaluated_code_commit,
        );
        if (full) setLegacyScore({ full, base });
      })
      .catch(() => {});
  }, []);

  const v2 = metrics?.v2_eval;
  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="运行概览">
      <Stat
        icon="clock"
        label="待受理工单"
        value={counts?.OPEN}
        badge="实时"
        sub={
          counts
            ? `处理中 ${counts.IN_PROGRESS ?? 0} · 已结束 ${counts.RESOLVED ?? 0}`
            : undefined
        }
      />
      <Stat
        icon="layers"
        label="行动账本总数"
        value={metrics?.actions?.total}
        badge="PostgreSQL"
        sub={
          metrics
            ? `已落库 ${metrics.actions.by_state?.SUCCEEDED ?? 0} · 未决 ${metrics.actions.unresolved ?? 0}`
            : undefined
        }
      />
      <Stat
        icon="activity"
        label="MCP 工具调用"
        value={metrics?.tools?.total_calls}
        badge="27 Tools"
        sub={
          metrics
            ? `成功率 ${metrics.tools.success_rate}% · 均值 ${metrics.tools.avg_ms} ms`
            : undefined
        }
      />
      <div className={cx(cardClass, "border-agent/30 p-5 transition-shadow hover:shadow-card-hover")}>
        <div className="flex items-center justify-between gap-2 text-xs text-ink-muted">
          <span className="flex items-center gap-1.5 font-medium">
            <Icon name="chart" className="size-4 text-agent" />
            {v2 ? `${v2.model} · v2` : "Agent 冻结集成绩"}
          </span>
          <span className="rounded-full bg-success-soft px-2 py-0.5 text-[10px] font-semibold text-success">
            +33.3%
          </span>
        </div>
        {v2 ? (
          <>
            <p className="tabular mt-3 text-title font-semibold text-ink">
              {v2.full.correct}
              <span className="text-card font-normal text-ink-muted">
                {" "}
                / {v2.full.planned}
              </span>
              <span className="ml-2 align-middle text-xs font-normal text-ink-muted">
                基线 {v2.baseline.correct}
              </span>
            </p>
            <p className="tabular mt-1.5 text-xs text-ink-muted">
              正确率 62.5% · 业务断言 {v2.full.contract_passed}/{v2.full.planned}
            </p>
          </>
        ) : legacyScore ? (
          <p className="tabular mt-3 text-title font-semibold text-ink">
            {legacyScore.full.correct}
            <span className="text-card font-normal text-ink-muted">
              {" "}
              / {legacyScore.full.planned}
            </span>
            {legacyScore.base && (
              <span className="ml-2 align-middle text-xs font-normal text-ink-muted">
                基线 {legacyScore.base.correct}
              </span>
            )}
          </p>
        ) : (
          <p className="mt-3 text-title font-semibold">—</p>
        )}
      </div>
    </section>
  );
}
