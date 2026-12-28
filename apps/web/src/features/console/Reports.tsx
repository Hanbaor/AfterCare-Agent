import type { Row } from "../../lib/types";
import { Disclosure, cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";

type Group = { key: string; series: string; manifest: Row; full?: Row; baseline?: Row };

function groupReports(rows: Row[]): Group[] {
  const groups = new Map<string, Group>();
  for (const r of rows) {
    const key = [
      r.series,
      r.manifest.model,
      r.manifest.evaluated_code_commit,
      r.manifest.split,
    ].join("|");
    if (!groups.has(key))
      groups.set(key, { key, series: r.series, manifest: r.manifest });
    const group = groups.get(key)!;
    if (r.manifest.variant === "full") group.full = r;
    else group.baseline = r;
  }
  return [...groups.values()];
}

const planned = (c: Row) =>
  Object.values(c).reduce((a: number, b: any) => a + Number(b), 0);

/** Single-series magnitude bar; the column header names the series. */
function Meter({
  value,
  max,
  strong,
  accent,
  showValue = true,
}: {
  value: number;
  max: number;
  strong: boolean;
  accent?: boolean;
  showValue?: boolean;
}) {
  return (
    <div className="flex items-center gap-2" title={value + " / " + max + " 通过"}>
      <div className="h-2 flex-1 overflow-hidden rounded-full bg-surface-2">
        <i
          className={cx(
            "block h-full rounded-full transition-all duration-500",
            accent ? "bg-agent" : strong ? "bg-ink" : "bg-ink-subtle",
          )}
          style={{ width: max ? (value / max) * 100 + "%" : 0 }}
        />
      </div>
      {showValue && (
        <span className="tabular w-10 shrink-0 text-right text-xs text-ink-muted">
          {value}/{max}
        </span>
      )}
    </div>
  );
}

function Score({ label, r, strong }: { label: string; r?: Row; strong: boolean }) {
  return (
    <div>
      <p className="text-xs text-ink-muted">{label}</p>
      {r ? (
        <>
          <p className="tabular mt-1 text-title font-semibold">
            {r.correct}
            <span className="text-card font-normal text-ink-muted"> / {r.planned}</span>
          </p>
          <div className="mt-2">
            <Meter value={r.correct} max={r.planned} strong={strong} showValue={false} />
          </div>
          <p className="tabular mt-2 text-xs text-ink-muted">
            任务执行 {r.observed} 次 · 模型请求 {r.attempts} 次
            <br />
            token {r.tokens_including_estimates}（含缺失 usage 时的估算）
          </p>
        </>
      ) : (
        <p className="mt-1 text-sm text-ink-muted">本次未运行</p>
      )}
    </div>
  );
}

function Failures({ title, r }: { title: string; r?: Row }) {
  if (!r) return null;
  return (
    <Disclosure summary={"查看失败记录（" + r.failed.length + "）· " + title}>
      <div className="max-h-64 space-y-1.5 overflow-y-auto">
        {r.failed.map((f: Row, j: number) => (
          <p key={j} className="tabular rounded-md bg-canvas/80 px-2.5 py-1.5 text-xs">
            轮次 {f.iteration + 1} · <b className="font-mono text-ink">{f.case}</b> ·{" "}
            {f.reason ?? "业务断言未满足"}
            {f.seconds !== undefined ? ` · ${f.seconds} 秒` : ""}
          </p>
        ))}
      </div>
    </Disclosure>
  );
}

function V2Card({ v2 }: { v2: Row }) {
  return (
    <article className={cx(cardClass, "border-agent/25 p-5 md:p-6")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <span className="rounded-xs bg-agent-soft px-2 py-0.5 text-xs font-semibold text-agent-ink">
            最新冻结集
          </span>
          <small className="tabular text-xs text-ink-muted">
            {v2.series} · {v2.model} · {v2.commit} · {v2.split}
          </small>
        </div>
        <span className="font-mono text-xs text-ink-subtle">
          SHA-256 · {v2.full.report_sha256}
        </span>
      </div>
      <div className="mt-4 grid gap-6 sm:grid-cols-2">
        <div>
          <p className="text-xs text-ink-muted">完整 Agent · 正确处理（断言 + 回复复核）</p>
          <p className="tabular mt-1 text-title font-semibold">
            {v2.full.correct}
            <span className="text-card font-normal text-ink-muted"> / {v2.full.planned}</span>
            <span className="ml-2 text-sm font-medium text-agent-ink">62.5%</span>
          </p>
          <div className="mt-2">
            <Meter value={v2.full.correct} max={v2.full.planned} strong accent showValue={false} />
          </div>
          <p className="tabular mt-2 text-xs text-ink-muted">
            业务断言通过 {v2.full.contract_passed}/{v2.full.planned} · 逐轮回复复核通过{" "}
            {v2.full.reply_passed}/{v2.full.planned}
          </p>
        </div>
        <div>
          <p className="text-xs text-ink-muted">工具调用基线 · 正确处理（断言 + 回复复核）</p>
          <p className="tabular mt-1 text-title font-semibold">
            {v2.baseline.correct}
            <span className="text-card font-normal text-ink-muted">
              {" "}
              / {v2.baseline.planned}
            </span>
            <span className="ml-2 text-sm font-normal text-ink-muted">29.2%</span>
          </p>
          <div className="mt-2">
            <Meter
              value={v2.baseline.correct}
              max={v2.baseline.planned}
              strong={false}
              showValue={false}
            />
          </div>
          <p className="tabular mt-2 text-xs text-ink-muted">
            业务断言通过 {v2.baseline.contract_passed}/{v2.baseline.planned} · 逐轮回复复核通过{" "}
            {v2.baseline.reply_passed}/{v2.baseline.planned}
          </p>
        </div>
      </div>
      <div className="mt-5 space-y-3 border-t border-hairline-soft pt-4">
        <Failures title="DeepSeek-V3.2 完整 Agent 回复复核" r={v2.full} />
        <Failures title="DeepSeek-V3.2 基线回复复核" r={v2.baseline} />
      </div>
    </article>
  );
}

export function Reports({ rows, v2 }: { rows: Row[]; v2?: Row | null }) {
  return (
    <div className="space-y-4 animate-rise">
      {v2 && <V2Card v2={v2} />}
      {groupReports(rows).map((group) => {
        const categories = Object.keys(
          group.full?.by_category || group.baseline?.by_category || {},
        );
        return (
          <article key={group.key} className={cx(cardClass, "p-5 md:p-6")}>
            <small className="tabular block text-xs text-ink-muted">
              {group.series} · {group.manifest.model} ·{" "}
              {group.manifest.evaluated_code_commit.slice(0, 10)} · {group.manifest.split}
            </small>
            <h3 className="sr-only">
              {group.full &&
                "完整 Agent " + group.full.correct + " / " + group.full.planned + " 正确 "}
              {group.baseline &&
                "简单基线 " + group.baseline.correct + " / " + group.baseline.planned + " 正确"}
            </h3>
            <div className="mt-4 grid gap-6 sm:grid-cols-2">
              <Score label="完整 Agent · 正确数" r={group.full} strong />
              <Score label="简单基线 · 正确数" r={group.baseline} strong={false} />
            </div>
            <div className="mt-6 border-t border-hairline-soft pt-4">
              <div className="grid grid-cols-[5.5rem_1fr_1fr] gap-x-4 text-xs text-ink-muted">
                <span>分类</span>
                <span>完整 Agent</span>
                <span>简单基线</span>
              </div>
              <div className="mt-2 space-y-2">
                {categories.map((category) => {
                  const a = group.full?.by_category?.[category];
                  const b = group.baseline?.by_category?.[category];
                  return (
                    <div
                      key={category}
                      className="grid grid-cols-[5.5rem_1fr_1fr] items-center gap-x-4"
                    >
                      <span className="truncate text-sm">{category}</span>
                      {a ? (
                        <Meter value={a.passed ?? 0} max={Number(planned(a))} strong />
                      ) : (
                        <span />
                      )}
                      {b ? (
                        <Meter value={b.passed ?? 0} max={Number(planned(b))} strong={false} />
                      ) : (
                        <span />
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
            <div className="mt-5 space-y-3 border-t border-hairline-soft pt-4">
              <Failures title="完整 Agent" r={group.full} />
              <Failures title="简单基线" r={group.baseline} />
            </div>
          </article>
        );
      })}
    </div>
  );
}
