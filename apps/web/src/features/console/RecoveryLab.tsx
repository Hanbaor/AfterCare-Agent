import { useState } from "react";
import type { Api, Row } from "../../lib/types";
import { Button } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { Icon } from "../../ui/Icon";
import { ErrorState } from "../../ui/States";
import { emitLive2D } from "../live2d/live2dBus";

const SCENARIOS = [
  {
    id: "receipt-loss",
    badge: "分布式恢复",
    title: "Java 事务已提交，HTTP 回执丢失 → 对账找回",
    summary:
      "真实写入商城事务后丢弃协调端回执（账本停留在 UNKNOWN），再按原 operation_id 查询商城恢复原申请，验证 MySQL 零重复。",
    icon: "zap",
  },
  {
    id: "tamper-guard",
    badge: "安全防线",
    title: "方案内容指纹篡改 & 未批准越权提交拦截",
    summary:
      "生成 v1/v2 两版方案，尝试拿旧版 v1 SHA-256 指纹批准 v2，并尝试跳过确认直接调用 commit，验证后端双重拒绝与零误写。",
    icon: "shield",
  },
  {
    id: "concurrent-idempotency",
    badge: "并发幂等",
    title: "双线程并发 commit → guard 行锁 + 租约保护",
    summary:
      "对同一笔已批准方案并发发起两次提交，验证 PostgreSQL guard 行锁、30 秒租约与商城事务最终仅落库 1 条申请。",
    icon: "layers",
  },
];

const LAYER_LABELS: Record<string, { name: string; tone: string }> = {
  postgres: { name: "PostgreSQL 账本", tone: "bg-ink text-white" },
  mcp: { name: "MCP / 执行层", tone: "bg-agent text-white" },
  merchant: { name: "商城数据库", tone: "bg-success-soft text-success" },
  fault: { name: "故障 / 攻击注入", tone: "bg-danger-soft text-danger" },
};

export function RecoveryLab({ api }: { api: Api }) {
  const [selected, setSelected] = useState(SCENARIOS[0].id);
  const [running, setRunning] = useState(false);
  const [result, setResult] = useState<Row | null>(null);
  const [error, setError] = useState("");

  async function runScenario(id = selected) {
    setSelected(id);
    setRunning(true);
    setError("");
    emitLive2D({
      mood: "alert",
      text: "故障注入演练开始！正在隔离 QA 订单上实时验证三层账本与幂等锁防线…",
      motion: "TapBody",
      speakMs: 2600,
    });
    try {
      const res = await api("ops/recovery-lab/" + id, {});
      setResult(res);
      emitLive2D({
        mood: res.passed ? "done" : "alert",
        text: res.passed
          ? `演练全部断言通过（${res.elapsed_ms} ms）！商城最终记录数 merchant_rows=${res.summary?.merchant_rows}，零重复！`
          : "演练检测到异常，请展开下方步骤检查状态。",
        motion: "TapBody",
        speakMs: 2800,
      });
    } catch (e) {
      setError((e as Error).message);
      emitLive2D({ mood: "alert", text: "故障演练执行失败，请查看错误提示。" });
    } finally {
      setRunning(false);
    }
  }

  return (
    <div className="space-y-5 animate-rise">
      <section
        className={cx(cardClass, "border-hairline p-6 md:p-7")}
        style={{
          background:
            "radial-gradient(55% 85% at 92% 10%, rgba(30, 125, 255, 0.1) 0%, transparent 65%), linear-gradient(135deg, #ffffff 0%, #f5f9ff 100%)",
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-hairline bg-white px-3 py-1 text-xs font-semibold text-agent-ink">
              <Icon name="zap" className="size-3.5 text-agent" />
              真实数据库故障注入与幂等验证 · 仅使用隔离 QA 订单
            </span>
            <h2 className="mt-3 text-card text-ink md:text-headline">
              交互式故障恢复实验室
            </h2>
            <p className="mt-1.5 text-sm text-ink-muted">
              一键在真实 PostgreSQL 行动账本与商城事务库上复现关键工程不变量，不修改演示订单，不消耗模型额度。
            </p>
          </div>
          <Button
            variant="agent"
            disabled={running}
            onClick={() => void runScenario(selected)}
          >
            <Icon name="zap" className="size-4" />
            {running ? "正在执行真实演练…" : "运行当前演练"}
          </Button>
        </div>

        <div className="mt-5 grid gap-3 md:grid-cols-3">
          {SCENARIOS.map((sc) => {
            const active = selected === sc.id;
            return (
              <button
                key={sc.id}
                type="button"
                onClick={() => setSelected(sc.id)}
                className={cx(
                  "rounded-xl border p-4 text-left transition-all duration-150",
                  active
                    ? "border-agent bg-agent-soft/60 shadow-card"
                    : "border-hairline-soft bg-white hover:border-hairline hover:shadow-card",
                )}
              >
                <div className="flex items-center justify-between gap-2">
                  <span
                    className={cx(
                      "rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
                      active ? "bg-agent text-white" : "bg-surface-2 text-ink-muted",
                    )}
                  >
                    {sc.badge}
                  </span>
                  <Icon
                    name={sc.icon}
                    className={cx("size-4", active ? "text-agent" : "text-ink-subtle")}
                  />
                </div>
                <p className="mt-3 text-sm font-semibold text-ink">{sc.title}</p>
                <p className="mt-1.5 text-xs leading-relaxed text-ink-muted">{sc.summary}</p>
              </button>
            );
          })}
        </div>
      </section>

      {error && <ErrorState message={error} retry={() => void runScenario()} />}

      {result && (
        <section className={cx(cardClass, "animate-rise p-5 md:p-6")}>
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-hairline-soft pb-4">
            <div className="flex items-center gap-3">
              <span
                className={cx(
                  "grid size-9 place-items-center rounded-full",
                  result.passed
                    ? "bg-success-soft text-success"
                    : "bg-danger-soft text-danger",
                )}
              >
                <Icon name={result.passed ? "check" : "alert"} className="size-5" strokeWidth={2.2} />
              </span>
              <div>
                <h3 className="text-base font-semibold">{result.title}</h3>
                <p className="tabular text-xs text-ink-muted">
                  后端 <b className="font-mono text-ink">{result.shop}</b> · 总耗时{" "}
                  <b className="text-ink">{result.elapsed_ms} ms</b> · 结论：
                  <b className={result.passed ? "text-success" : "text-danger"}>
                    {result.passed ? "全部断言通过" : "存在异常"}
                  </b>
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {Object.entries(result.summary || {}).map(([k, v]) => (
                <span
                  key={k}
                  className="tabular rounded-md bg-canvas px-2.5 py-1 font-mono text-xs text-ink"
                >
                  {k}={String(v)}
                </span>
              ))}
            </div>
          </div>

          <ol className="mt-5 space-y-3">
            {(result.steps || []).map((st: Row) => {
              const layer = LAYER_LABELS[st.layer] || {
                name: st.layer,
                tone: "bg-surface-2 text-ink",
              };
              return (
                <li
                  key={st.step}
                  className={cx(
                    "grid grid-cols-1 gap-3 rounded-xl border p-4 md:grid-cols-[2.25rem_minmax(0,1fr)_13rem_13rem]",
                    st.status === "fault"
                      ? "border-danger/30 bg-danger-soft/35"
                      : "border-hairline-soft bg-canvas/45",
                  )}
                >
                  <span className="tabular grid size-8 place-items-center rounded-full bg-ink text-xs font-semibold text-white">
                    {st.step}
                  </span>
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className={cx("rounded-xs px-2 py-0.5 text-[11px] font-medium", layer.tone)}>
                        {layer.name}
                      </span>
                      <p className="text-sm font-semibold text-ink">{st.title}</p>
                      <span className="tabular text-xs text-ink-subtle">{st.ms} ms</span>
                    </div>
                    <p className="mt-1 text-xs text-ink-muted">{st.detail}</p>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 text-xs">
                    <span className="block text-[10px] uppercase tracking-wider text-ink-subtle">
                      PostgreSQL 状态
                    </span>
                    <b className="mt-0.5 block font-mono text-ink">{st.pg_state}</b>
                  </div>
                  <div className="rounded-lg bg-surface p-2.5 text-xs">
                    <span className="block text-[10px] uppercase tracking-wider text-ink-subtle">
                      商城事务库状态
                    </span>
                    <b className="mt-0.5 block text-ink">{st.merchant_state}</b>
                  </div>
                </li>
              );
            })}
          </ol>
        </section>
      )}
    </div>
  );
}
