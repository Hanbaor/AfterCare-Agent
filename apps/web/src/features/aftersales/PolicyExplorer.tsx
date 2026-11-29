import { useEffect, useState } from "react";
import { apiUrl } from "../../lib/endpoint";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";
import { pillGroup, pillItem } from "../../ui/Tabs";
import { emitLive2D } from "../live2d/live2dBus";

type Retrieval = {
  final_rank: number;
  rrf_score: number;
  lexical_rank: number | null;
  lexical_hits: number;
  matched_terms: string[];
  vector_rank: number | null;
  vector_similarity: number | null;
};

type PolicyClause = {
  clause: string;
  doc: string;
  title: string;
  body: string;
  version: string;
  category: string;
  effective_from: string;
  effective_to: string;
  content_hash: string;
  retrieval: Retrieval;
};

type ExplorerResponse = {
  query: string;
  shop: string;
  version: string;
  category: string;
  as_of: string;
  query_terms: string[];
  model: string;
  fusion: string;
  elapsed_ms: number;
  items: PolicyClause[];
};

const PRESETS = [
  "7天无理由退货条件是什么",
  "无线耳机右边没声音怎么退",
  "超过退货期限怎么办",
  "退货申请登记后退款多久到账",
  "可以只退一部分数量吗",
];

const CATEGORY_LABELS: Record<string, string> = {
  "*": "全品类通用",
  digital: "数码配件",
  daily: "日常随行",
  home: "居家用品",
};

function ScoreBar({
  label,
  valueText,
  ratio,
  accent,
}: {
  label: string;
  valueText: string;
  ratio: number;
  accent?: boolean;
}) {
  const clamped = Math.max(0, Math.min(100, Math.round(ratio * 100)));
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-xs">
        <span className="text-ink-muted">{label}</span>
        <span className="tabular font-medium text-ink">{valueText}</span>
      </div>
      <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
        <div
          className={cx(
            "h-full rounded-full transition-all duration-500",
            accent ? "bg-agent" : "bg-ink",
          )}
          style={{ width: `${clamped}%` }}
        />
      </div>
    </div>
  );
}

export function PolicyExplorer({ defaultShop = "mall" }: { defaultShop?: string }) {
  const [query, setQuery] = useState(PRESETS[0]);
  const [shop, setShop] = useState(defaultShop === "reference" ? "reference" : "mall");
  const [category, setCategory] = useState("");
  const [data, setData] = useState<ExplorerResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function runSearch(nextQuery = query, nextShop = shop, nextCategory = category) {
    const trimmed = nextQuery.trim();
    if (!trimmed) return;
    setLoading(true);
    setError("");
    emitLive2D({
      mood: "rag",
      text: `正在用本地 512 维 BGE 向量与 Jieba 双路检索「${trimmed}」…`,
      speakMs: 1800,
    });
    try {
      const qs = new URLSearchParams({
        q: trimmed,
        shop: nextShop,
        category: nextCategory,
        limit: "5",
      });
      const r = await fetch(apiUrl("/api/policy-explorer?" + qs.toString()));
      const body = await r.json();
      if (!r.ok) throw new Error(String(body.detail || "检索失败"));
      setData(body);
      const top = body.items?.[0];
      if (top) {
        emitLive2D({
          mood: "done",
          badge: "检索完成",
          text: `检索完成（${body.elapsed_ms} ms）！最相关条款是 ${top.clause}「${top.title}」，RRF 得分 ${top.retrieval.rrf_score}～`,
          speakMs: 2600,
        });
      }
    } catch (e) {
      setError((e as Error).message);
      emitLive2D({ mood: "alert", text: "政策检索遇到了一点小问题，请稍后重试哦～" });
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void runSearch(PRESETS[0], shop, category);
  }, [shop, category]);

  const maxRrf = Math.max(
    0.001,
    ...(data?.items.map((item) => item.retrieval.rrf_score) ?? [0.032]),
  );

  return (
    <main className="page-container space-y-6 pt-6 pb-20 md:pt-10">
      <section
        className="relative isolate overflow-hidden rounded-2xl border border-hairline bg-surface p-6 shadow-card md:p-8"
        style={{
          background:
            "radial-gradient(55% 85% at 90% 10%, rgba(30, 125, 255, 0.12) 0%, transparent 65%), linear-gradient(135deg, #ffffff 0%, #f5f9ff 100%)",
        }}
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-2 rounded-full border border-hairline bg-white/90 px-3 py-1 text-xs font-semibold text-agent-ink">
              <i className="size-2 rounded-full bg-agent" />
              Hybrid RAG · 本地 BGE ONNX + Jieba 词法 + RRF 融合
            </span>
            <h1 className="mt-3 text-headline text-ink md:text-title">售后政策混合检索实验室</h1>
            <p className="mt-2 text-sm text-ink-muted md:text-base">
              实时透视每一条售后条款是如何通过中文词项交集与 512 维本地 BGE 向量双路召回，再经 RRF（k=60）融合排序并绑定内容指纹。
            </p>
          </div>
          <LinkButton href="/orders" variant="secondary">
            去订单核对资格 →
          </LinkButton>
        </div>

        <form
          className="mt-6 flex flex-col gap-2.5 md:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            void runSearch();
          }}
        >
          <input
            type="search"
            className={cx(inputClass, "h-11 w-full shrink-0 bg-white md:flex-1")}
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="输入任意售后问题，例如：耳机故障怎么申请退货"
            aria-label="政策检索词"
          />
          <select
            className={cx(selectClass, "h-11 w-full shrink-0 bg-white md:w-40")}
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            aria-label="政策品类范围"
          >
            <option value="">全品类范围</option>
            <option value="digital">数码配件</option>
            <option value="daily">日常随行</option>
            <option value="home">居家用品</option>
          </select>
          <Button
            type="submit"
            variant="agent"
            disabled={loading}
            className="h-11 shrink-0 px-6"
          >
            <Icon name="search" className="size-4" />
            {loading ? "检索中…" : "混合检索"}
          </Button>
        </form>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-1.5">
            {PRESETS.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => {
                  setQuery(sample);
                  void runSearch(sample, shop, category);
                }}
                className={cx(
                  "rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                  query === sample
                    ? "border-agent bg-agent text-white"
                    : "border-hairline bg-white text-ink-muted hover:border-agent hover:text-agent-ink",
                )}
              >
                {sample}
              </button>
            ))}
          </div>
          <div className={pillGroup} role="group" aria-label="选择商店规则">
            {[
              ["mall", "拾物商城"],
              ["reference", "参考商店"],
            ].map(([code, label]) => (
              <button
                key={code}
                type="button"
                onClick={() => setShop(code)}
                aria-current={shop === code ? "page" : undefined}
                className={cx(pillItem, "h-8 px-3 text-xs")}
              >
                {label}
              </button>
            ))}
          </div>
        </div>
      </section>

      {data && (
        <section className={cx(cardClass, "flex flex-wrap items-center justify-between gap-4 p-4 md:px-6")}>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-ink-muted">
            <span className="inline-flex items-center gap-1.5 font-medium text-ink">
              <Icon name="activity" className="size-4 text-agent" />
              耗时 <b className="tabular">{data.elapsed_ms} ms</b>
            </span>
            <span>模型：{data.model}</span>
            <span>
              版本：<b className="font-mono text-ink">{data.version}</b>
            </span>
            <span>
              生效日：<b className="tabular text-ink">{data.as_of}</b>
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-xs">
            <span className="text-ink-muted">Jieba 分词：</span>
            {data.query_terms.length ? (
              data.query_terms.map((term) => (
                <span
                  key={term}
                  className="rounded-xs bg-canvas px-2 py-0.5 font-mono text-[11px] text-ink"
                >
                  {term}
                </span>
              ))
            ) : (
              <span className="text-ink-subtle">无词项（仅语义路）</span>
            )}
          </div>
        </section>
      )}

      {error && <ErrorState message={error} retry={() => void runSearch()} />}
      {loading && <LoadingState>正在执行本地 BGE 向量推理与双路 RRF 融合…</LoadingState>}

      {!loading && !error && data && !data.items.length && (
        <section className={cardClass}>
          <EmptyState icon="policy" title="当前筛选条件下没有命中政策条款。" />
        </section>
      )}

      {!loading && !error && data && data.items.length > 0 && (
        <div className="space-y-4">
          {data.items.map((item) => {
            const ret = item.retrieval;
            return (
              <article
                key={item.clause}
                className={cx(
                  cardClass,
                  "animate-rise p-5 transition-all duration-200 hover:shadow-card-hover md:p-6",
                )}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="tabular grid size-7 place-items-center rounded-full bg-ink text-xs font-semibold text-white">
                      #{ret.final_rank}
                    </span>
                    <span className="rounded-xs bg-agent-soft px-2 py-0.5 font-mono text-xs font-semibold text-agent-ink">
                      {item.clause}
                    </span>
                    <h2 className="text-base font-semibold">{item.title}</h2>
                    <span className="rounded-full bg-canvas px-2.5 py-0.5 text-xs text-ink-muted">
                      {CATEGORY_LABELS[item.category] || item.category}
                    </span>
                  </div>
                  <span className="font-mono text-xs text-ink-subtle">
                    SHA-256 · {item.content_hash.slice(0, 12)}
                  </span>
                </div>

                <p className="mt-3 text-sm leading-relaxed text-ink">{item.body}</p>

                <div className="mt-4 grid gap-4 rounded-lg bg-canvas/75 p-4 md:grid-cols-3">
                  <ScoreBar
                    label="RRF 融合得分 (k=60)"
                    valueText={ret.rrf_score.toFixed(5)}
                    ratio={ret.rrf_score / maxRrf}
                    accent
                  />
                  <ScoreBar
                    label={
                      ret.vector_rank
                        ? `BGE 向量余弦相似度 · 第 ${ret.vector_rank} 名`
                        : "BGE 向量余弦相似度"
                    }
                    valueText={
                      ret.vector_similarity !== null
                        ? ret.vector_similarity.toFixed(4)
                        : "未入前 8"
                    }
                    ratio={ret.vector_similarity ?? 0}
                  />
                  <div className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-ink-muted">词法路命中</span>
                      <span className="tabular font-medium text-ink">
                        {ret.lexical_rank
                          ? `第 ${ret.lexical_rank} 名 · ${ret.lexical_hits} 词`
                          : "未命中（靠语义召回）"}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1 pt-0.5">
                      {ret.matched_terms.length ? (
                        ret.matched_terms.map((t) => (
                          <span
                            key={t}
                            className="rounded-xs bg-surface px-1.5 py-0.5 font-mono text-[11px] text-ink"
                          >
                            {t}
                          </span>
                        ))
                      ) : (
                        <span className="text-xs text-ink-subtle">纯语义向量补召回</span>
                      )}
                    </div>
                  </div>
                </div>

                <footer className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-ink-subtle">
                  <span>
                    来源文档：{item.doc} · 规则版本：{item.version}
                  </span>
                  <span className="tabular">
                    有效期：{item.effective_from} 至 {item.effective_to}
                  </span>
                </footer>
              </article>
            );
          })}
        </div>
      )}
    </main>
  );
}
