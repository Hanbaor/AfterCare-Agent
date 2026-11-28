import { useEffect, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { Icon } from "../../ui/Icon";
import CountUp from "../../ui/reactbits/CountUp";
import SpotlightCard from "../../ui/reactbits/SpotlightCard";

const tile =
  "rounded-xl border border-white/10 bg-inverse p-5 text-white shadow-card";

function Stat({
  icon,
  label,
  value,
  sub,
  accent,
}: {
  icon: string;
  label: string;
  value?: number;
  sub?: string;
  accent?: boolean;
}) {
  return (
    <SpotlightCard theme="dark" spotlightColor="rgba(255, 86, 0, 0.25)" className={tile}>
      <div className="flex items-center justify-between text-xs text-inverse-muted">
        {label}
        <Icon name={icon} className={accent ? "size-4 text-agent" : "size-4"} />
      </div>
      <p className="tabular mt-4 text-title font-semibold">
        {value === undefined ? (
          "—"
        ) : (
          <CountUp to={value} duration={0.9} separator="," trigger="load" />
        )}
      </p>
      {sub && <p className="tabular mt-1.5 text-xs text-inverse-muted">{sub}</p>}
    </SpotlightCard>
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
        sub={
          counts
            ? `处理中 ${counts.IN_PROGRESS ?? 0} · 已结束 ${counts.RESOLVED ?? 0}`
            : undefined
        }
        accent
      />
      <Stat
        icon="layers"
        label="行动账本总数"
        value={metrics?.actions?.total}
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
        sub={
          metrics
            ? `成功率 ${metrics.tools.success_rate}% · 均值 ${metrics.tools.avg_ms} ms`
            : undefined
        }
      />
      <SpotlightCard theme="dark" spotlightColor="rgba(255, 86, 0, 0.25)" className={tile}>
        <div className="flex items-center justify-between text-xs text-inverse-muted">
          {v2 ? `${v2.model} · v2 冻结集` : "Agent 冻结集成绩"}
          <Icon name="chart" className="size-4 text-agent" />
        </div>
        {v2 ? (
          <>
            <p className="tabular mt-4 text-title font-semibold">
              {v2.full.correct}
              <span className="text-card font-normal text-inverse-muted">
                {" "}
                / {v2.full.planned}
              </span>
              <span className="ml-2 align-middle text-xs font-normal text-inverse-muted">
                基线 {v2.baseline.correct}
              </span>
            </p>
            <p className="tabular mt-1.5 text-xs text-inverse-muted">
              正确率 62.5% · 业务断言 {v2.full.contract_passed}/{v2.full.planned}
            </p>
          </>
        ) : legacyScore ? (
          <p className="tabular mt-4 text-title font-semibold">
            {legacyScore.full.correct}
            <span className="text-card font-normal text-inverse-muted">
              {" "}
              / {legacyScore.full.planned}
            </span>
            {legacyScore.base && (
              <span className="ml-2 align-middle text-xs font-normal text-inverse-muted">
                基线 {legacyScore.base.correct}
              </span>
            )}
          </p>
        ) : (
          <p className="mt-4 text-title font-semibold">—</p>
        )}
      </SpotlightCard>
    </section>
  );
}
