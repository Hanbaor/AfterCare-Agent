import { useState } from "react";
import { money, type Row } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button, buttonClass, textLink } from "../../ui/Button";
import { chipClass } from "./cards";

export function CatalogCards({
  result,
  onAsk,
  onAction,
}: {
  result: Row;
  onAsk: (text: string) => void;
  onAction: (
    text: string,
    intent: { kind: string; product_ids: number[]; quantity?: number },
  ) => void;
}) {
  const [selected, select] = useState<number[]>([]);
  const items = result.items || (result.id ? [result] : []);
  return (
    <div className="catalog-chat-results my-3 animate-rise space-y-2 text-sm">
      <div className="catalog-chat-heading flex flex-wrap items-baseline gap-x-2">
        <b className="font-medium">商城在售商品</b>
        <small className="text-xs text-ink-muted">本次查询 · 价格与库存以结算核对为准</small>
      </div>
      {!items.length ? (
        <p className="text-ink-muted">本次没有可展示的在售商品，可换个名称或预算再查。</p>
      ) : (
        items.map((p: Row, index: number) => (
          <article
            className="catalog-chat-card grid grid-cols-[4.5rem_minmax(0,1fr)] gap-3 rounded-lg border border-hairline-soft bg-surface p-3"
            key={p.id}
          >
            <a href={p.url} tabIndex={-1}>
              <Art name={p.name} />
            </a>
            <div className="min-w-0">
              {items.length > 1 && (
                <span className="catalog-position text-xs text-ink-subtle">第 {index + 1} 款</span>
              )}
              <a href={p.url} className="block hover:underline">
                <strong className="font-medium">{p.name}</strong>
              </a>
              {p.brand && (
                <small className="catalog-brand block text-xs text-ink-muted">品牌 · {p.brand}</small>
              )}
              <b className="tabular mt-0.5 block font-semibold">
                {p.price_cents == null ? "暂无可售规格" : money(p.price_cents)}
                {(p.matching_variants || p.variants)?.length > 1 ? " 起" : ""}
              </b>
              <small className="mt-0.5 block text-xs text-ink-muted">
                {(p.matching_variants || p.variants || [])
                  .slice(0, 3)
                  .map((v: Row) => v.label + " · " + (v.stock > 0 ? "有货" : "暂时缺货"))
                  .join(" / ")}
              </small>
            </div>
            <footer className="col-span-2 flex flex-wrap items-center gap-2 border-t border-hairline-soft pt-2.5">
              {items.length > 1 && (
                <label className="compare-checkbox mr-auto flex items-center gap-1.5 text-xs text-ink-muted">
                  <input
                    type="checkbox"
                    aria-label={"对比 " + p.name}
                    checked={selected.includes(p.id)}
                    disabled={!selected.includes(p.id) && selected.length >= 3}
                    onChange={(e) =>
                      select((v) =>
                        e.target.checked ? [...v, p.id] : v.filter((id) => id !== p.id),
                      )
                    }
                  />
                  对比
                </label>
              )}
              <Button
                size="sm"
                onClick={() =>
                  onAction("把“" + p.name + "”加入购物车", {
                    kind: "cart_preview",
                    product_ids: [p.id],
                  })
                }
              >
                加入购物车
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  onAction("查一下“" + p.name + "”的规格和库存", {
                    kind: "product_detail",
                    product_ids: [p.id],
                  })
                }
              >
                问此商品
              </Button>
              <a className={buttonClass("ghost", "sm")} href={p.url}>
                查看商品
              </a>
            </footer>
          </article>
        ))
      )}
      {result.id && (
        <div className="product-followups flex flex-wrap gap-1.5" aria-label="继续问此商品">
          {["有哪些颜色？", "什么牌子的？", "还有货吗？"].map((question) => (
            <button key={question} className={chipClass} onClick={() => onAsk("这款" + question)}>
              {question}
            </button>
          ))}
        </div>
      )}
      {items.length > 1 && (
        <Button
          variant="secondary"
          size="sm"
          className="compare-selected"
          disabled={selected.length < 2}
          onClick={() =>
            onAction("对比我选中的 " + selected.length + " 件商品", {
              kind: "compare",
              product_ids: selected,
            })
          }
        >
          对比所选（{selected.length}）
        </Button>
      )}
      {result.browse_url && (
        <a className={textLink + " catalog-chat-more block"} href={result.browse_url}>
          去商城查看完整搜索结果 →
        </a>
      )}
    </div>
  );
}
