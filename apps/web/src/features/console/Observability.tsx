import { useEffect, useState } from "react";
import type { Api, Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { ErrorState, LoadingState } from "../../ui/States";

const STATE_META: Record<string, { label: string; tone: string }> = {
  SUCCEEDED: { label: "已登记落库", tone: "bg-success text-white" },
  WAITING_APPROVAL: { label: "待本人确认", tone: "bg-agent text-white" },
  APPROVED: { label: "已批准待提交", tone: "bg-ink text-white" },
  SUBMITTING: { label: "提交中", tone: "bg-warning text-white" },
  UNKNOWN: { label: "回执未知", tone: "bg-warning text-white" },
  NEEDS_REVIEW: { label: "需人工核对", tone: "bg-danger text-white" },
  REJECTED: { label: "复核拒绝", tone: "bg-danger-soft text-danger" },
  SUPERSEDED: { label: "已被替代", tone: "bg-surface-2 text-ink-muted" },
  EXPIRED: { label: "已过期", tone: "bg-surface-2 text-ink-muted" },
  CANCELLED: { label: "已撤销", tone: "bg-surface-2 text-ink-muted" },
};

export function Observability({ api }: { api: Api }) {
  const [data, setData] = useState<Row | null>(null);
  const [otel, setOtel] = useState<Row | null>(null);
  const [criticStats, setCriticStats] = useState<{ total: number; passed: number; repaired: number; avg_latency_ms: number } | null>(null);
  const [aceData, setAceData] = useState<{ rules: Row[]; recent_sleep_runs: Row[] } | null>(null);
  const [sleepBusy, setSleepBusy] = useState(false);
  const [ucpInfo, setUcpInfo] = useState<Row | null>(null);
  const [kgStats, setKgStats] = useState<Row | null>(null);
  const [cacheStats, setCacheStats] = useState<Row | null>(null);
  const [camelStats, setCamelStats] = useState<Row | null>(null);
  const [evalRes, setEvalRes] = useState<Row | null>(null);
  const [evalBusy, setEvalBusy] = useState(false);

  async function runSleepCompute() {
    setSleepBusy(true);
    try {
      await api("ops/ace-playbook/sleep-compute", {});
      const refreshed = await api("ops/ace-playbook").catch(() => null);
      if (refreshed) setAceData(refreshed);
    } finally {
      setSleepBusy(false);
    }
  }

  async function voteRule(ruleId: string, direction: "helpful" | "harmful") {
    await api(`ops/ace-playbook/${ruleId}/vote`, { direction }).catch(() => null);
    const refreshed = await api("ops/ace-playbook").catch(() => null);
    if (refreshed) setAceData(refreshed);
  }

  async function runEval() {
    setEvalBusy(true);
    try {
      setEvalRes(await api("ops/run-eval", {}));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setEvalBusy(false);
    }
  }
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      const [m, t, cr, ace] = await Promise.all([
        api("ops/metrics"),
        api("ops/otel-traces?limit=20").catch(() => null),
        api("ops/critic").catch(() => null),
        api("ops/ace-playbook").catch(() => null),
      ]);
      setData(m);
      setOtel(t);
      setCriticStats(cr);
      setAceData(ace);
      fetch("/.well-known/ucp").then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) setUcpInfo(d); }).catch(() => {});
      fetch("/api/kg/stats").then((r) => (r.ok ? r.json() : null)).then((d) => { if (d) setKgStats(d); }).catch(() => {});
      api("ops/cache-stats").then((d) => { if (d) setCacheStats(d); }).catch(() => {});
      api("ops/camel-audit").then((d) => { if (d) setCamelStats(d); }).catch(() => {});
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void load();
  }, []);

  if (loading && !data) return <LoadingState>正在汇聚 PostgreSQL 实时运行指标…</LoadingState>;
  if (error) return <ErrorState message={error} retry={() => void load()} />;
  if (!data) return null;

  const actionsTotal = Math.max(1, data.actions.total);
  const byState: Record<string, number> = data.actions.by_state || {};
  const maxToolMs = Math.max(
    1,
    ...(data.tools.by_tool || []).map((t: Row) => Number(t.p95_ms || t.avg_ms || 1)),
  );
  const budgetPct = Math.min(
    100,
    Math.round((data.budget.tokens / Math.max(1, data.budget.tokens_limit)) * 100),
  );

  return (
    <div className="space-y-5 animate-rise">
      <div className="grid gap-4 md:grid-cols-3">
        <section className={cx(cardClass, "p-5")}>
          <div className="flex items-center justify-between text-xs text-ink-muted">
            <span>MCP 工具调用概览</span>
            <Icon name="activity" className="size-4 text-agent" />
          </div>
          <p className="tabular mt-3 text-headline font-semibold">
            {data.tools.total_calls}
            <span className="ml-1.5 text-sm font-normal text-ink-muted">次</span>
          </p>
          <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-ink-muted">
            <span>
              成功率 <b className="tabular text-ink">{data.tools.success_rate}%</b>
            </span>
            <span>
              均值 <b className="tabular text-ink">{data.tools.avg_ms} ms</b>
            </span>
            <span>
              P95 <b className="tabular text-ink">{data.tools.p95_ms} ms</b>
            </span>
          </div>
        </section>

        <section className={cx(cardClass, "p-5")}>
          <div className="flex items-center justify-between text-xs text-ink-muted">
            <span>模型上下文裁剪收益</span>
            <Icon name="layers" className="size-4 text-ink" />
          </div>
          <p className="tabular mt-3 text-headline font-semibold">
            {data.context_pruning.saved_pct}%
            <span className="ml-1.5 text-sm font-normal text-ink-muted">体积压缩</span>
          </p>
          <p className="tabular mt-3 text-xs text-ink-muted">
            {data.context_pruning.decisions > 0
              ? `单次决策 ${data.context_pruning.avg_raw_bytes.toLocaleString()}B → ${data.context_pruning.avg_pruned_bytes.toLocaleString()}B · 去重 ${data.context_pruning.deduplicated_results} 条工具结果`
              : "尚无模型决策记录（启动真实模型对话后自动采集）"}
          </p>
        </section>

        <section className={cx(cardClass, "p-5")}>
          <div className="flex items-center justify-between text-xs text-ink-muted">
            <span>共享模型预算账本</span>
            <Icon name="shield" className="size-4 text-ink" />
          </div>
          <p className="tabular mt-3 text-headline font-semibold">
            {data.budget.attempts}
            <span className="text-sm font-normal text-ink-muted">
              {" "}
              / {data.budget.attempts_limit} 次
            </span>
          </p>
          <div className="mt-2.5 h-1.5 overflow-hidden rounded-full bg-surface-2">
            <div className="h-full rounded-full bg-ink" style={{ width: `${budgetPct}%` }} />
          </div>
          <p className="tabular mt-2 text-xs text-ink-muted">
            Token {data.budget.tokens.toLocaleString()} /{" "}
            {data.budget.tokens_limit.toLocaleString()} ·{" "}
            {data.budget.cooling ? "冷却中" : "状态正常"}
          </p>
        </section>
      </div>

      <section className={cx(cardClass, "p-5 md:p-6")}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">PostgreSQL 行动账本状态分布</h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              当前激活商店 <b className="font-mono text-ink">{data.system.active_shop}</b> · 迁移版本{" "}
              <b className="font-mono text-ink">{data.system.schema_revision || "—"}</b> · 政策条款{" "}
              <b className="tabular text-ink">{data.system.policy_clauses}</b> 条 · 未决行动{" "}
              <b className="tabular text-ink">{data.actions.unresolved}</b> 笔
            </p>
          </div>
          <Button variant="secondary" size="sm" onClick={() => void load()}>
            <Icon name="refresh" className="size-3.5" />
            刷新指标
          </Button>
        </div>

        <div className="mt-4 flex h-3 overflow-hidden rounded-full bg-surface-2">
          {Object.entries(byState).map(([st, count]) => (
            <div
              key={st}
              title={`${st}: ${count}`}
              className={cx(
                "h-full transition-all duration-500",
                st === "SUCCEEDED"
                  ? "bg-success"
                  : st === "WAITING_APPROVAL"
                    ? "bg-agent"
                    : st === "UNKNOWN" || st === "SUBMITTING"
                      ? "bg-warning"
                      : st === "NEEDS_REVIEW" || st === "REJECTED"
                        ? "bg-danger"
                        : "bg-ink-subtle",
              )}
              style={{ width: `${(count / actionsTotal) * 100}%` }}
            />
          ))}
        </div>

        <div className="mt-4 flex flex-wrap gap-2">
          {Object.entries(byState).length ? (
            Object.entries(byState)
              .sort((a, b) => b[1] - a[1])
              .map(([st, count]) => {
                const meta = STATE_META[st] || {
                  label: st,
                  tone: "bg-surface-2 text-ink",
                };
                return (
                  <span
                    key={st}
                    className="inline-flex items-center gap-2 rounded-full border border-hairline-soft bg-canvas px-3 py-1 text-xs"
                  >
                    <span className={cx("rounded-full px-2 py-0.5 text-[11px] font-medium", meta.tone)}>
                      {meta.label}
                    </span>
                    <span className="font-mono text-[11px] text-ink-muted">{st}</span>
                    <b className="tabular text-ink">{count}</b>
                  </span>
                );
              })
          ) : (
            <p className="text-sm text-ink-muted">暂无行动记录。</p>
          )}
        </div>
      </section>

      <section className={cx(cardClass, "p-5 md:p-6")}>
        <div className="flex items-end justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold">MCP 工具延迟与成功率排行</h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              统计最近 1,000 条真实 MCP 工具调用事件的均值与 P95 耗时
            </p>
          </div>
          <span className="text-xs text-ink-subtle">单位：ms</span>
        </div>

        {data.tools.by_tool.length ? (
          <div className="mt-4 space-y-3">
            {data.tools.by_tool.map((t: Row) => (
              <div
                key={t.name}
                className="grid grid-cols-1 items-center gap-2 border-b border-hairline-soft pb-3 last:border-b-0 last:pb-0 md:grid-cols-[15rem_minmax(0,1fr)_11rem]"
              >
                <div className="min-w-0">
                  <p className="truncate font-mono text-xs font-medium text-ink">{t.name}</p>
                  <p className="tabular text-[11px] text-ink-muted">
                    {t.calls} 次 · 成功率 {t.success_rate}%
                  </p>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-surface-2">
                  <div
                    className={cx(
                      "h-full rounded-full",
                      t.success_rate < 90 ? "bg-warning" : "bg-ink",
                    )}
                    style={{ width: `${Math.max(4, (t.avg_ms / maxToolMs) * 100)}%` }}
                  />
                </div>
                <p className="tabular text-right text-xs text-ink-muted">
                  均值 <b className="text-ink">{t.avg_ms} ms</b> · P95{" "}
                  <b className="text-ink">{t.p95_ms} ms</b>
                </p>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-4 text-sm text-ink-muted">暂无 MCP 工具调用记录。</p>
        )}
      </section>

      {otel && (
        <section className={cx(cardClass, "p-5 space-y-4")}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2 className="text-base font-semibold">OpenTelemetry gen_ai.* 遥测与运行时护栏</h2>
              <p className="mt-0.5 font-mono text-[11px] text-ink-muted">{otel.schema}</p>
            </div>
            <div className="flex flex-wrap gap-3 text-xs text-ink-muted">
              <span>视觉验损 <b className="tabular text-ink">{otel.summary?.vision_inspections ?? 0}</b></span>
              <span>A2A 协商 <b className="tabular text-ink">{otel.summary?.a2a_negotiations ?? 0}</b></span>
              <span>护栏拦截 <b className="tabular text-ink">{otel.summary?.guardrails_blocked ?? 0}</b></span>
            </div>
          </div>

          {otel.spans?.length > 0 && (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-hairline-soft text-ink-muted">
                    <th className="py-2 pr-3 font-medium">Span</th>
                    <th className="py-2 pr-3 font-medium">Model / Tool</th>
                    <th className="py-2 pr-3 font-medium">Tokens / 耗时</th>
                    <th className="py-2 font-medium">状态</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline-soft">
                  {otel.spans.slice(0, 12).map((sp: Row) => (
                    <tr key={sp.span_id}>
                      <td className="py-2 pr-3 font-mono text-[11px] text-ink">{sp.name}</td>
                      <td className="py-2 pr-3 font-mono text-[11px] text-ink-muted">
                        {sp.attributes?.["gen_ai.request.model"] || sp.attributes?.["gen_ai.tool.name"] || "—"}
                      </td>
                      <td className="tabular py-2 pr-3 text-ink-2">
                        {sp.attributes?.["gen_ai.usage.total_tokens"]
                          ? `${sp.attributes["gen_ai.usage.total_tokens"]} tok`
                          : sp.duration_ms != null
                            ? `${sp.duration_ms} ms`
                            : "—"}
                      </td>
                      <td className="py-2">
                        <span className={sp.status === "OK" ? "text-success" : "text-danger"}>{sp.status}</span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    
      <section className={cx(cardClass, "p-5")}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-ink">2026 Agent 能力十二维自测基准</h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              零外部模型成本十二维核验：pgvector 检索、A-MEM 卡片盒联想图谱、CaMeL 信息流能力门禁、MAV 四维并行校验、HippoRAG 2、PASTE + Tier-0、ACE 自进化、语义缓存与 2026 开放协议栈。
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            {criticStats && (
              <span className="tabular rounded-full border border-hairline bg-canvas px-3 py-1 text-xs text-ink-2">
                Critic 实时核验累计 {criticStats.total} 次 · 自动纠偏 {criticStats.repaired} 次 · 均耗 {criticStats.avg_latency_ms} ms
              </span>
            )}
            <Button size="sm" disabled={evalBusy} onClick={() => void runEval()}>
              {evalBusy ? "评测运行中…" : evalRes ? "重新评测" : "运行实时 Agent 评测"}
            </Button>
            {evalRes?.otel_export && (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  const blob = new Blob([JSON.stringify(evalRes.otel_export, null, 2)], {
                    type: "application/json",
                  });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = "cc-shop-otel-gen-ai-eval.json";
                  a.click();
                  URL.revokeObjectURL(url);
                }}
              >
                导出 OTel gen_ai.evaluation JSON
              </Button>
            )}
          </div>
        </div>
        {evalRes && (
          <div className="mt-4 space-y-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2 rounded-xl bg-[#faf9f6] border border-[#ece9e2] px-4 py-3">
              <div>
                <span className="text-xs text-ink-muted">综合就绪度评分</span>
                <strong className="ml-3 tabular text-2xl font-bold text-ink">{evalRes.overall_score} / 100</strong>
              </div>
              <span className="tabular text-xs text-ink-muted">耗时 {evalRes.elapsed_ms} ms</span>
            </div>
            <div className="grid gap-3 md:grid-cols-2 sm:grid-cols-2 lg:grid-cols-3">
              {(evalRes.pillars || []).map((pl: Row) => (
                <div key={pl.id} className="rounded-xl border border-[#ece9e2] bg-surface p-3.5">
                  <div className="flex items-baseline justify-between gap-1">
                    <span className="text-xs font-semibold text-ink">{pl.title}</span>
                    <strong className="tabular text-sm font-bold text-success">{pl.score}%</strong>
                  </div>
                  <p className="mt-1.5 text-[11px] leading-relaxed text-ink-muted">{pl.summary}</p>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className={cx(cardClass, "p-5 space-y-4")}>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base font-semibold text-ink">
              ACE 自进化上下文策略库 &amp; Sleep-Time Compute
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              2026 Agentic Context Engineering + Letta 睡眠计算：离线分析真实评价/试音/订阅/Critic 信号，演化买家与商家 Playbook 并同步 HippoRAG 2 图谱。
            </p>
          </div>
          <Button size="sm" variant="secondary" disabled={sleepBusy} onClick={() => void runSleepCompute()}>
            {sleepBusy ? "睡眠计算执行中…" : "执行 Sleep-Time Compute"}
          </Button>
        </div>

        {aceData?.recent_sleep_runs && aceData.recent_sleep_runs.length > 0 && (
          <div className="rounded-lg border border-hairline-soft bg-canvas px-3.5 py-2.5 text-xs text-ink-2">
            <span className="mr-2 rounded bg-ink px-1.5 py-0.5 text-[10px] font-semibold text-white">
              最近一次睡眠演化
            </span>
            {String(aceData.recent_sleep_runs[0].summary || "")}
            <span className="ml-2 tabular text-ink-muted">
              ({String(aceData.recent_sleep_runs[0].elapsed_ms || 0)} ms)
            </span>
          </div>
        )}

        {aceData?.rules && aceData.rules.length > 0 && (
          <div className="grid gap-2.5 md:grid-cols-2">
            {aceData.rules.slice(0, 8).map((r: Row) => (
              <div key={String(r.id)} className="rounded-lg border border-[#ece9e2] bg-surface p-3 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <span className="rounded bg-canvas px-1.5 py-0.5 text-[10px] font-semibold text-ink">
                    {r.scope === "merchant" ? "商家 Copilot" : "买家 Agent"} · {String(r.category)} · v{String(r.version)}
                  </span>
                  <div className="flex items-center gap-1.5 tabular text-[11px]">
                    <button
                      type="button"
                      onClick={() => void voteRule(String(r.id), "helpful")}
                      className="rounded border border-hairline px-1.5 py-0.5 hover:border-ink"
                    >
                      +1 有用 ({String(r.helpful_count)})
                    </button>
                    <button
                      type="button"
                      onClick={() => void voteRule(String(r.id), "harmful")}
                      className="rounded border border-hairline px-1.5 py-0.5 text-ink-muted hover:border-ink"
                    >
                      -1 ({String(r.harmful_count)})
                    </button>
                  </div>
                </div>
                <p className="leading-relaxed text-ink">{String(r.rule_text)}</p>
                <p className="text-[11px] text-ink-muted">{String(r.evidence_summary)}</p>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className={cx(cardClass, "p-5 space-y-3")}>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-base font-semibold text-ink">
              2026 开放智能体商业协议栈（A2A / UCP / MCP / AP2 / A2UI / HippoRAG 2）
            </h2>
            <p className="mt-0.5 text-xs text-ink-muted">
              面向外部 AI 购物助手与跨店协作的标准机器可读发现入口与实时知识图谱规模。
            </p>
          </div>
          {kgStats && (
            <span className="tabular rounded-full border border-hairline bg-canvas px-3 py-1 text-xs font-medium text-ink">
              KG {String(kgStats.edges || 0)} 边 · UCP {String(ucpInfo?.merchant?.active_catalog_count || 0)} 商品{camelStats ? ` · CaMeL 门禁 ${String(camelStats.total ?? 0)} 次（拦截 ${String(camelStats.blocked ?? 0)}）` : ""}{cacheStats ? ` · 缓存命中 ${String(cacheStats.overall_hit_rate_pct ?? 0)}%（总省 ${String(cacheStats.total_saved_ms ?? 0)}ms｜目录省 ${String(cacheStats.browse?.saved_ms ?? 0)}ms）` : ""}
            </span>
          )}
        </div>
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5 text-xs">
          <a
            href="/.well-known/agent.json"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-[#ece9e2] bg-surface p-3 hover:border-ink transition-colors"
          >
            <div className="font-semibold text-ink">A2A Agent Card v0.3</div>
            <div className="mt-0.5 font-mono text-[11px] text-ink-muted">/.well-known/agent.json</div>
          </a>
          <a
            href="/.well-known/ucp"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-[#ece9e2] bg-surface p-3 hover:border-ink transition-colors"
          >
            <div className="font-semibold text-ink">Google/Shopify UCP v1.0</div>
            <div className="mt-0.5 font-mono text-[11px] text-ink-muted">/.well-known/ucp</div>
          </a>
          <a
            href="/api/ucp/catalog?limit=10"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-[#ece9e2] bg-surface p-3 hover:border-ink transition-colors"
          >
            <div className="font-semibold text-ink">UCP 商品 Feed</div>
            <div className="mt-0.5 font-mono text-[11px] text-ink-muted">/api/ucp/catalog</div>
          </a>
          <a
            href="/api/kg/stats"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-[#ece9e2] bg-surface p-3 hover:border-ink transition-colors"
          >
            <div className="font-semibold text-ink">HippoRAG 2 图谱指标</div>
            <div className="mt-0.5 font-mono text-[11px] text-ink-muted">/api/kg/stats</div>
          </a>
          <a
            href="/.well-known/mcp.json"
            target="_blank"
            rel="noreferrer"
            className="rounded-lg border border-[#ece9e2] bg-surface p-3 hover:border-ink transition-colors"
          >
            <div className="font-semibold text-ink">MCP Streamable HTTP</div>
            <div className="mt-0.5 font-mono text-[11px] text-ink-muted">/.well-known/mcp.json</div>
          </a>
        </div>
      </section>
    </div>
  );
}
