import { useEffect, useRef, useState } from "react";
import { Art } from "./Art";
import { money, type Enquiry } from "./retail-types";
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
      const r = await fetch("/api/catalog/" + context.productId);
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
  return (
    <div className="messenger">
      <div className="context-chip">
        <Art name={context.name} />
        <small>正在咨询的商品</small>
        <b>
          {context.name}
          {context.variantLabel || context.sku
            ? " · " + (context.variantLabel || context.sku)
            : ""}
        </b>
      </div>
      <div className="chat-feed" ref={feed} role="log">
        <div className="welcome-care">
          <small>商品信息速查</small>
          <h3>先看看这件商品</h3>
          <p>
            这里可速查公开价格与库存。登录后可继续咨询商城客服、比较商品或核对本人订单。
          </p>
        </div>
        {turns.map((t, i) => (
          <div key={i}>
            <div className="bubble mine">
              <small>我</small>
              <p>{t.q}</p>
            </div>
            <div className="bubble">
              <small>商品信息</small>
              <p>{t.a}</p>
            </div>
          </div>
        ))}
        {busy && <p>正在读取商品信息…</p>}
      </div>
      <div className="compose">
        <div className="suggestions">
          {["当前规格多少钱？", "还有现货吗？", "怎么自提？"].map((s) => (
            <button disabled={busy} key={s} onClick={() => ask(s)}>
              {s}
            </button>
          ))}
        </div>
        <textarea
          aria-label="商品问题"
          maxLength={300}
          value={text}
          placeholder="问问这件商品…"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void ask(text);
            }
          }}
        />
        <div className="send-row">
          <button className="plain" onClick={onService}>
            登录咨询客服
          </button>
          <button disabled={busy || !text.trim()} onClick={() => ask(text)}>
            发送
          </button>
        </div>
      </div>
    </div>
  );
}
