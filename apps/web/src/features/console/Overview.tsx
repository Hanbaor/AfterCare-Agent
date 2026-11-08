import { useEffect, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { Icon } from "../../ui/Icon";
import CountUp from "../../ui/reactbits/CountUp";
import SpotlightCard from "../../ui/reactbits/SpotlightCard";

const tile = "rounded-xl bg-inverse p-5 text-white";

function Stat({ icon, label, value, accent }: { icon: string; label: string; value?: number; accent?: boolean }) {
  return (
    <SpotlightCard theme="dark" spotlightColor="rgba(255, 86, 0, 0.25)" className={tile}>
      <div className="flex items-center justify-between text-xs text-inverse-muted">
        {label}
        <Icon name={icon} className={accent ? "size-4 text-agent" : "size-4"} />
      </div>
      <p className="tabular mt-4 text-title font-semibold">
        {value === undefined ? "—" : <CountUp to={value} duration={1} separator="," trigger="load" />}
      </p>
    </SpotlightCard>
  );
}

/** Live queue counts plus the latest measured Agent-vs-baseline result. */
export function Overview({ api }: { api: Api }) {
  const [counts, setCounts] = useState<Record<string, number>>();
  const [score, setScore] = useState<Row>();
  useEffect(() => {
    api("ops/ticket-inbox?" + new URLSearchParams({ keyword: "", status: "ALL", category: "ALL", limit: "1" }))
      .then((r) => setCounts(r.counts))
      .catch(() => {});
    api("ops/reports")
      .then((rows: Row[]) => {
        const full = rows.find((r) => r.manifest.variant === "full");
        const base = rows.find(
          (r) =>
            r.manifest.variant !== "full" &&
            r.manifest.evaluated_code_commit === full?.manifest.evaluated_code_commit,
        );
        if (full) setScore({ full, base });
      })
      .catch(() => {});
  }, []);
  return (
    <section className="grid grid-cols-2 gap-3 lg:grid-cols-4" aria-label="运行概览">
      <Stat icon="clock" label="待受理工单" value={counts?.OPEN} accent />
      <Stat icon="message" label="处理中" value={counts?.IN_PROGRESS} />
      <Stat icon="check" label="已结束" value={counts?.RESOLVED} />
      <SpotlightCard theme="dark" spotlightColor="rgba(255, 86, 0, 0.25)" className={tile}>
        <div className="flex items-center justify-between text-xs text-inverse-muted">
          Agent 冻结集成绩
          <Icon name="chart" className="size-4" />
        </div>
        {score ? (
          <p className="tabular mt-4 text-title font-semibold">
            {score.full.correct}
            <span className="text-card font-normal text-inverse-muted"> / {score.full.planned}</span>
            {score.base && (
              <span className="ml-2 align-middle text-xs font-normal text-inverse-muted">
                基线 {score.base.correct}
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
