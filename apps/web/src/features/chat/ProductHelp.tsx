import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useRef, useState } from "react";
import { money, type Enquiry } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { cx } from "../../ui/cx";
import { chipClass } from "./cards";

type Turn = { q: string; a: string };
type Variant = {
  sku: string;
  label?: string;
  price_cents: number;
  stock: number;
};
export function ProductHelp({
  context,
  onService,
}: {
  context: Enquiry;
  onService: () => void;
}) {
  const [turns, setTurns] = useState<Turn[]>([]),
    [text, setText] = useState(""),
    [busy, setBusy] = useState(false);
  const feed = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (feed.current) feed.current.scrollTop = feed.current.scrollHeight;
  }, [turns, busy]);
  async function ask(raw: string) {
    const q = raw.trim();
    if (!q || busy) return;
    setBusy(true);
    setText("");
    let a: string;
    try {
      const r = await authFetch("/api/catalog/" + context.productId);
      if (!r.ok) throw Error();
      const product = await r.json();
      const variants: Variant[] = product.variants || [];
      const variant = variants.find((v) => v.sku === context.sku);
      if (/退|售后|保修|订单|换货|人工/.test(q))
        a =
          "买过这件商品？点下方「登录咨询客服」，可以查你的订单、退货资格或联系人工。";
      else if (/自提|发货|运费|配送|送到|快递/.test(q))
        a =
          "体验店提供到店自提，运费为 0 元。下单后打开「我的订单」，在对应订单点「确认提货」。";
      else if (
        /价格|多少钱|几元|售价|库存|现货|有货|有几件|规格|款式|贵|便宜/.test(q)
      ) {
        const rows =
          variant && !/所有|全部|哪些|其他|对比/.test(q) ? [variant] : variants;
        a =
          product.name +
          "当前的商城记录：\n" +
          rows
            .map(
              (v) =>
                (v.label || v.sku) +
                "　" +
                money(v.price_cents) +
                "，" +
                (v.stock > 0 ? "可购 " + v.stock + " 件" : "暂时售罄"),
            )
            .join("\n");
      } else
        a =
          "当前商品资料可核对规格、售价、可购数量和自提方式。这个问题还需要客服协助，请点下方「登录咨询客服」。";
    } catch {
      a = "商品目录暂时无法读取，可以稍后再问。";
    }
    setTurns((t) => [...t, { q, a }]);
    setBusy(false);
  }
  const bubble = "bubble my-3 w-fit max-w-[88%] rounded-lg px-4 py-3 text-sm whitespace-pre-wrap";
  return (
    <div className="messenger flex min-h-0 flex-1 flex-col">
      <div className="context-chip flex shrink-0 items-center gap-2.5 border-b border-hairline-soft px-4 py-2">
        <Art name={context.name} className="size-9 rounded-sm" />
        <div className="min-w-0">
          <small className="block text-xs text-ink-muted">正在咨询的商品</small>
          <b className="block truncate text-sm font-medium">
            {context.name}
            {context.variantLabel || context.sku
              ? " · " + (context.variantLabel || context.sku)
              : ""}
          </b>
        </div>
      </div>
      <div className="chat-feed min-h-0 flex-1 overflow-y-auto bg-canvas p-4" ref={feed} role="log">
        <div className="welcome-care">
          <small className="text-xs text-ink-muted">商品信息速查</small>
          <h3 className="mt-1 text-card">先看看这件商品</h3>
          <p className="mt-1 text-sm text-ink-muted">
            这里可速查公开价格与库存。登录后可继续咨询商城客服、比较商品或核对本人订单。
          </p>
        </div>
        {turns.map((t, i) => (
          <div key={i}>
            <div className={cx(bubble, "mine ml-auto bg-ink text-white")}>
              <small className="mb-1 block text-xs text-inverse-muted">我</small>
              <p>{t.q}</p>
            </div>
            <div className={cx(bubble, "border border-hairline-soft bg-surface")}>
              <small className="mb-1 block text-xs text-ink-muted">商品信息</small>
              <p>{t.a}</p>
            </div>
          </div>
        ))}
        {busy && <p className="my-3 text-sm text-ink-muted">正在读取商品信息…</p>}
      </div>
      <div className="compose shrink-0 border-t border-hairline-soft p-3">
        <div className="suggestions scroll-hidden mb-2 flex gap-1.5 overflow-x-auto">
          {["当前规格多少钱？", "还有现货吗？", "怎么自提？"].map((s) => (
            <button className={chipClass} disabled={busy} key={s} onClick={() => ask(s)}>
              {s}
            </button>
          ))}
        </div>
        <div className="rounded-lg border border-hairline transition-colors focus-within:border-ink">
          <textarea
            aria-label="商品问题"
            rows={2}
            className="block w-full resize-none rounded-t-lg bg-transparent px-3.5 py-3 text-sm placeholder:text-ink-subtle focus:outline-none"
            maxLength={300}
            value={text}
            placeholder="问问这件商品…"
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                void ask(text);
              }
            }}
          />
          <div className="send-row flex items-center justify-between gap-3 px-2 pb-2">
            <Button size="sm" variant="ghost" className="plain" onClick={onService}>
              登录咨询客服
            </Button>
            <Button size="sm" disabled={busy || !text.trim()} onClick={() => ask(text)}>
              发送
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
