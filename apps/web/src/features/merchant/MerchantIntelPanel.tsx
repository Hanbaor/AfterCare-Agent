import { useEffect, useState } from "react";

import { money, type Api } from "../../lib/types";
import { Button } from "../../ui/Button";

interface IntelData {
  store_name: string;
  sku_count: number;
  product_count: number;
  total_stock: number;
  out_of_stock_count: number;
  low_stock_count: number;
  low_stock_items: Array<{
    product_id: number;
    name: string;
    sku_code: string;
    variant: string;
    stock: number;
    price_cents: number;
  }>;
  watch_demand_total: number;
  watch_signals: Array<{
    product_id: number;
    name: string;
    watchers: number;
    restock_watchers: number;
  }>;
  review_count: number;
  review_avg: number;
  active_a2a_count: number;
  coala_sop_count: number;
  upcoming_trials?: Array<{
    id: string;
    buyer_owner: string;
    product_id: number;
    product_name: string;
    preferred_date: string;
    time_slot: string;
  }>;
  agentic_share_of_search?: {
    share_pct: number;
    total_hits: number;
    total_slots: number;
    intents_won: number;
    intents_total: number;
    won_intents: Array<{
      intent: string;
      best_rank: number;
      hits_in_top5: number;
      top_product: string;
    }>;
    opportunity_intents: string[];
  };
  recommendations: string[];
}

export function MerchantIntelPanel({
  api,
  onAskCopilot,
}: {
  api: Api;
  onAskCopilot?: (brief?: string) => void;
}) {
  const [data, setData] = useState<IntelData | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState("");

  async function refresh() {
    setLoading(true);
    setErr("");
    try {
      const res = (await api("merchant/intelligence")) as IntelData;
      setData(res);
    } catch (e) {
      setErr((e as Error).message || "诊断数据暂时不可用");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
  }, []);

  if (loading && !data) {
    return (
      <section className="rounded-xl border border-hairline bg-surface p-5 text-xs text-ink-muted">
        正在汇总本店 AI 经营诊断与需求雷达…
      </section>
    );
  }
  if (!data) {
    return err ? (
      <section className="flex items-center justify-between gap-3 rounded-xl border border-hairline bg-surface p-4 text-xs text-ink-muted">
        <span>AI 经营诊断与需求雷达暂未就绪：{err}</span>
        <Button size="sm" variant="secondary" onClick={() => void refresh()}>重试</Button>
      </section>
    ) : null;
  }

  return (
    <section className="space-y-4 rounded-xl border border-hairline bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold tracking-wider text-ink-muted uppercase">
            AI 经营诊断与需求雷达 · 本店数据实时计算
          </p>
          <h2 className="mt-0.5 text-base font-semibold text-ink">
            {data.store_name} · 智能库存与买家意向
          </h2>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant="ghost" onClick={() => void refresh()}>
            刷新诊断
          </Button>
          {onAskCopilot && (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => {
                const topLow = data.low_stock_items.slice(0, 2).map((x) => `${x.name}(余${x.stock}件)`).join("、");
                const topWatch = data.watch_signals.slice(0, 2).map((w) => `${w.name}(${w.watchers}人订阅)`).join("、");
                const brief = `请结合本店当前实时数据起草一份具体的补货与转化方案：${topLow ? `低库存重点 SKU：${topLow}；` : ""}${topWatch ? `买家高意向降价/到货订阅：${topWatch}；` : ""}${data.agentic_share_of_search ? `当前 AI 导购 Top-5 曝光份额为 ${data.agentic_share_of_search.share_pct}%（命中 ${data.agentic_share_of_search.intents_won}/${data.agentic_share_of_search.intents_total} 类买家场景）；` : ""}请给出补货优先级、AI 曝光优化与促销建议。`;
                onAskCopilot(brief);
              }}
            >
              让 Copilot 出补货方案 ›
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-lg border border-hairline-soft bg-canvas p-3">
          <p className="text-[11px] text-ink-muted">在售商品 / 总库存</p>
          <p className="tabular mt-1 text-lg font-semibold text-ink">
            {data.product_count} 款 · {data.total_stock} 件
          </p>
        </div>
        <div className="rounded-lg border border-hairline-soft bg-canvas p-3">
          <p className="text-[11px] text-ink-muted">低库存预警（≤ 5 件）</p>
          <p className="tabular mt-1 text-lg font-semibold text-ink">
            {data.low_stock_count} 个规格
            {data.out_of_stock_count > 0 && (
              <span className="ml-1.5 text-xs text-danger">({data.out_of_stock_count} 断货)</span>
            )}
          </p>
        </div>
        <div className="rounded-lg border border-hairline-soft bg-canvas p-3">
          <p className="text-[11px] text-ink-muted">买家降价/到货订阅</p>
          <p className="tabular mt-1 text-lg font-semibold text-ink">
            {data.watch_demand_total} 人次关注
          </p>
        </div>
        <div className="rounded-lg border border-hairline-soft bg-canvas p-3">
          <p className="text-[11px] text-ink-muted">乐手实评口碑 / 门店规范</p>
          <p className="tabular mt-1 text-lg font-semibold text-ink">
            {data.review_count > 0 ? `${data.review_avg} ★` : "—"} · {data.coala_sop_count} 条规范
          </p>
        </div>
      </div>

      {data.agentic_share_of_search && (
        <div className="rounded-lg border border-hairline-soft bg-canvas p-3.5 text-xs space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="font-semibold text-ink">
              AI 导购曝光份额
            </span>
            <span className="tabular font-semibold text-ink">
              {data.agentic_share_of_search.share_pct}% · 占 {data.agentic_share_of_search.total_hits}/{data.agentic_share_of_search.total_slots} 推荐位（覆盖 {data.agentic_share_of_search.intents_won}/{data.agentic_share_of_search.intents_total} 类意图）
            </span>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {data.agentic_share_of_search.won_intents.map((w) => (
              <span
                key={w.intent}
                className="rounded-full bg-surface border border-[#e2dfd8] px-2.5 py-0.5 text-[11px] text-ink"
              >
                {w.intent} · Top #{w.best_rank}
              </span>
            ))}
            {data.agentic_share_of_search.opportunity_intents.slice(0, 2).map((opp) => (
              <span
                key={opp}
                className="rounded-full bg-surface px-2.5 py-0.5 text-[11px] text-ink-muted"
              >
                可拓展：{opp}
              </span>
            ))}
          </div>
        </div>
      )}

      {data.recommendations.length > 0 && (
        <ul className="space-y-1.5 rounded-lg bg-[#faf8f4] px-4 py-3 text-xs text-ink-2">
          {data.recommendations.map((rec, i) => (
            <li key={i} className="flex items-start gap-2">
              <span className="mt-1 size-1.5 shrink-0 rounded-full bg-ink" />
              <span>{rec}</span>
            </li>
          ))}
        </ul>
      )}

      {data.upcoming_trials && data.upcoming_trials.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold text-ink">近期线下到店试音预约 ({data.upcoming_trials.length})</h3>
          <ul className="divide-y divide-hairline-soft rounded-lg border border-hairline-soft bg-canvas px-3 text-xs">
            {data.upcoming_trials.map((t) => (
              <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
                <span className="font-medium text-ink">{t.product_name}</span>
                <span className="tabular text-ink-muted">
                  乐手 {t.buyer_owner} · {t.preferred_date} {t.time_slot}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {(data.low_stock_items.length > 0 || data.watch_signals.length > 0) && (
        <div className="grid gap-4 lg:grid-cols-2">
          {data.low_stock_items.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">优先补货 SKU</h3>
              <ul className="divide-y divide-hairline-soft rounded-lg border border-hairline-soft bg-canvas px-3 text-xs">
                {data.low_stock_items.slice(0, 4).map((it) => (
                  <li key={it.sku_code} className="flex items-center justify-between gap-2 py-2">
                    <span className="min-w-0 truncate text-ink">
                      {it.name} <span className="text-ink-muted">· {it.variant}</span>
                    </span>
                    <span className="tabular shrink-0 font-semibold text-ink">
                      余 {it.stock} 件 · {money(it.price_cents)}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {data.watch_signals.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold text-ink">买家高意向订阅商品</h3>
              <ul className="divide-y divide-hairline-soft rounded-lg border border-hairline-soft bg-canvas px-3 text-xs">
                {data.watch_signals.slice(0, 4).map((w) => (
                  <li key={w.product_id} className="flex items-center justify-between gap-2 py-2">
                    <span className="min-w-0 truncate text-ink">{w.name}</span>
                    <span className="tabular shrink-0 rounded-full bg-surface px-2 py-0.5 font-medium text-ink">
                      {w.watchers} 人已设提醒
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
