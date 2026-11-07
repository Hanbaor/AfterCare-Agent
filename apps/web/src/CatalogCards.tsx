import { useState } from "react";
import { Art } from "./Art";
import { money, type Row } from "./retail-types";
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
    <div className="catalog-chat-results">
      <div className="catalog-chat-heading">
        <b>商城在售商品</b>
        <small>本次查询 · 价格与库存以结算核对为准</small>
      </div>
      {!items.length ? (
        <p>本次没有可展示的在售商品，可换个名称或预算再查。</p>
      ) : (
        items.map((p: Row, index: number) => (
          <article className="catalog-chat-card" key={p.id}>
            <a href={p.url}>
              <Art name={p.name} />
            </a>
            <div>
              {items.length > 1 && (
                <span className="catalog-position">第 {index + 1} 款</span>
              )}
              <a href={p.url}>
                <strong>{p.name}</strong>
              </a>
              {p.brand && (
                <small className="catalog-brand">品牌 · {p.brand}</small>
              )}
              <b>
                {p.price_cents == null ? "暂无可售规格" : money(p.price_cents)}
                {(p.matching_variants || p.variants)?.length > 1 ? " 起" : ""}
              </b>
              <small>
                {(p.matching_variants || p.variants || [])
                  .slice(0, 3)
                  .map(
                    (v: Row) =>
                      v.label + " · " + (v.stock > 0 ? "有货" : "暂时缺货"),
                  )
                  .join(" / ")}
              </small>
            </div>
            <footer>
              {items.length > 1 && (
                <label className="compare-checkbox">
                  <input
                    type="checkbox"
                    aria-label={"对比 " + p.name}
                    checked={selected.includes(p.id)}
                    disabled={!selected.includes(p.id) && selected.length >= 3}
                    onChange={(e) =>
                      select((v) =>
                        e.target.checked
                          ? [...v, p.id]
                          : v.filter((id) => id !== p.id),
                      )
                    }
                  />
                  对比
                </label>
              )}
              <button
                onClick={() =>
                  onAction("把“" + p.name + "”加入购物车", {
                    kind: "cart_preview",
                    product_ids: [p.id],
                  })
                }
              >
                加入购物车
              </button>
              <button
                onClick={() =>
                  onAction("查一下“" + p.name + "”的规格和库存", {
                    kind: "product_detail",
                    product_ids: [p.id],
                  })
                }
              >
                问此商品
              </button>
              <a href={p.url}>查看商品</a>
            </footer>
          </article>
        ))
      )}
      {result.id && (
        <div className="product-followups" aria-label="继续问此商品">
          {["有哪些颜色？", "什么牌子的？", "还有货吗？"].map((question) => (
            <button key={question} onClick={() => onAsk("这款" + question)}>
              {question}
            </button>
          ))}
        </div>
      )}
      {items.length > 1 && (
        <button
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
        </button>
      )}
      {result.browse_url && (
        <a className="catalog-chat-more" href={result.browse_url}>
          去商城查看完整搜索结果 →
        </a>
      )}
    </div>
  );
}
