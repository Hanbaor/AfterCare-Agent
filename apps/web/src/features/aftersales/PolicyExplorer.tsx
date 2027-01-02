import { useEffect, useState } from "react";
import { authFetch } from "../../lib/nativeAuth";
import { Button, LinkButton } from "../../ui/Button";
import { cardClass } from "../../ui/Card";
import { cx } from "../../ui/cx";
import { inputClass, selectClass } from "../../ui/Field";
import { Icon } from "../../ui/Icon";
import { EmptyState, ErrorState, LoadingState } from "../../ui/States";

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
  items: PolicyClause[];
};

const PRESETS = [
  "7天无理由退货条件是什么",
  "监听耳机右边没声音怎么退",
  "超过退货期限怎么办",
  "退货审核通过后退款多久到账",
  "可以只退一部分数量吗",
];

const CATEGORY_LABELS: Record<string, string> = {
  "*": "全品类通用",
  digital: "音频与效果器",
  daily: "吉他、贝斯与配件",
  home: "键盘、管弦与打击乐",
};

export function PolicyExplorer({ defaultShop = "mall" }: { defaultShop?: string }) {
  const [query, setQuery] = useState(PRESETS[0]);
  const shop = defaultShop === "reference" ? "reference" : "mall";
  const [category, setCategory] = useState("");
  const [data, setData] = useState<ExplorerResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  async function runSearch(nextQuery = query, nextCategory = category) {
    const trimmed = nextQuery.trim();
    if (!trimmed) return;
    setLoading(true);
    setError("");
    try {
      const qs = new URLSearchParams({
        q: trimmed,
        shop,
        category: nextCategory,
        limit: "6",
      });
      const r = await authFetch("/api/policy-explorer?" + qs.toString());
      const body = await r.json();
      if (!r.ok) throw new Error(String(body.detail || "查询失败"));
      setData(body);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void runSearch(PRESETS[0], category);
  }, [category]);

  return (
    <main className="page-container space-y-6 pt-6 pb-24 md:pt-10">
      <section className="overflow-hidden rounded-2xl bg-[#171513] p-6 text-white md:p-8">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl">
            <h1 className="text-2xl font-bold tracking-tight md:text-3xl">CC Shop 售后政策与保障</h1>
            <p className="mt-2 text-sm text-white/75">
              输入关键词快速查询 7 天试音退货、乐器质保、物流验损与退款时效条款。
            </p>
          </div>
          <LinkButton href="/orders" variant="secondary" className="border-transparent">
            前往订单核对资格 →
          </LinkButton>
        </div>

        <form
          className="mt-5 flex flex-col gap-2.5 md:flex-row"
          onSubmit={(e) => {
            e.preventDefault();
            void runSearch(query, category);
          }}
        >
          <div className="relative flex-1">
            <Icon
              name="search"
              className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-ink-subtle"
            />
            <input
              className={cx(inputClass, "border-transparent bg-surface pl-10 text-ink")}
              placeholder="输入售后问题，例如：琴体磕碰如何退货、退款多久到账…"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <select
            aria-label="筛选适用范围"
            className={cx(selectClass, "w-full border-transparent bg-surface text-ink md:w-44")}
            value={category}
            onChange={(e) => setCategory(e.target.value)}
          >
            <option value="">全品类范围</option>
            <option value="daily">吉他、贝斯与配件</option>
            <option value="home">键盘、管弦与打击乐</option>
            <option value="digital">音频与效果器</option>
          </select>
          <Button type="submit" variant="secondary" className="border-transparent bg-white! text-[#171513]! hover:bg-white/90!" disabled={loading}>
            {loading ? "查询中…" : "查询条款"}
          </Button>
        </form>

        <div className="mt-4 flex flex-wrap gap-2">
          {PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              onClick={() => {
                setQuery(preset);
                void runSearch(preset, category);
              }}
              className={cx(
                "rounded-full border px-3 py-1 text-xs transition-colors",
                query === preset
                  ? "border-white bg-white! text-[#171513]! font-semibold"
                  : "border-white/25 bg-white/10 text-white! hover:bg-white/20",
              )}
            >
              {preset}
            </button>
          ))}
        </div>
      </section>

      {error ? (
        <ErrorState message={error} retry={() => void runSearch(query, category)} />
      ) : loading ? (
        <LoadingState>正在查询适用条款…</LoadingState>
      ) : !data?.items.length ? (
        <EmptyState
          icon="policy"
          title="暂未找到直接匹配的条款"
          description="请换一个关键词，或在右下角咨询在线客服。"
        />
      ) : (
        <div className="space-y-4">
          {data.items.map((item) => (
            <article
              key={item.clause}
              className={cx(cardClass, "rounded-2xl border-[#ece9e2] p-5 md:p-6")}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-[#faf9f6] border border-[#ece9e2] px-2.5 py-0.5 font-mono text-xs font-semibold text-ink">
                    {item.clause}
                  </span>
                  <h2 className="text-base font-semibold text-ink">{item.title}</h2>
                  <span className="rounded-full bg-canvas px-2.5 py-0.5 text-xs text-ink-muted">
                    {CATEGORY_LABELS[item.category] || item.category}
                  </span>
                </div>
                <span className="tabular text-xs text-ink-subtle">
                  有效期 {item.effective_from} 至 {item.effective_to}
                </span>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-ink-2">{item.body}</p>
            </article>
          ))}
        </div>
      )}
    </main>
  );
}
