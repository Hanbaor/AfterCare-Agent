import { Art } from "./Art";
import { money, type Row } from "./retail-types";
export function CatalogCards({
  result,
  onAsk,
}: {
  result: Row;
  onAsk: (text: string) => void;
}) {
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
        items.map((p: Row) => (
          <article className="catalog-chat-card" key={p.id}>
            <a href={p.url}>
              <Art name={p.name} />
            </a>
            <div>
              <a href={p.url}>
                <strong>{p.name}</strong>
              </a>
              <b>
                {money(p.price_cents)}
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
              <button
                onClick={() => onAsk("请查询商品 " + p.id + " 的规格和库存")}
              >
                问此商品
              </button>
              <a href={p.url}>查看商品</a>
            </footer>
          </article>
        ))
      )}
      {result.browse_url && (
        <a className="catalog-chat-more" href={result.browse_url}>
          去商城查看完整搜索结果 →
        </a>
      )}
    </div>
  );
}
