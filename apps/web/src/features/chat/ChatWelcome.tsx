import { Icon, AgentMark } from "../../ui/Icon";
import type { Enquiry } from "../../lib/types";

const tile =
  "flex flex-col items-start gap-2 rounded-xl border border-hairline-soft bg-surface p-3.5 text-sm font-medium shadow-card transition-all duration-150 hover:border-hairline hover:shadow-card-hover disabled:opacity-40";

export function ChatWelcome({
  ctx,
  busy,
  onPrefill,
  onPick,
  onSend,
}: {
  ctx?: Enquiry;
  busy: boolean;
  onPrefill: (text: string) => void;
  onPick: () => void;
  onSend: (text: string) => void;
}) {
  return (
    <div className="welcome-care mx-auto max-w-lg pt-7 pb-4">
      <AgentMark className="size-10 [&_svg]:size-5" />
      <h3 className="mt-3 text-headline">
        {ctx?.item ? "这件商品怎么了？" : "你好，有什么可以帮你？"}
      </h3>
      <p className="mt-1.5 text-sm text-ink-muted">
        {ctx?.item
          ? "已关联该订单商品，直接描述问题即可。"
          : ctx
            ? "可直接咨询商品或售后问题。"
            : "选琴、查订单、看物流或办售后，直接问就行。"}
      </p>
      <div className="service-shortcuts mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
        <button
          className={tile}
          disabled={busy}
          onClick={() => onPrefill("帮我推荐 6000 元以内现货吉他或录音接口")}
        >
          <Icon name="cart" />
          商品选购
        </button>
        <button className={tile} disabled={busy} onClick={onPick}>
          <Icon name="orders" />
          订单咨询
        </button>
        <a className={tile} href="/returns">
          <Icon name="return" />
          售后进度
        </a>
        <a
          className={tile}
          href={"/support" + (ctx?.item ? "?item=" + encodeURIComponent(ctx.item) : "")}
        >
          <Icon name="repair" />
          人工服务
        </a>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-4">
        <button
          className="more-service-entry text-sm font-medium underline-offset-4 hover:underline disabled:opacity-40"
          disabled={busy}
          onClick={() => onSend("你能提供哪些服务？")}
        >
          查看全部客服服务 →
        </button>
        <a
          href="/policy"
          className="text-xs text-ink-muted underline-offset-4 transition-colors hover:text-ink hover:underline"
        >
          售后政策 ↗
        </a>
      </div>
      <div className="care-common mt-6 overflow-hidden rounded-xl border border-hairline-soft bg-surface shadow-card">
        <b className="block border-b border-hairline-soft bg-canvas/50 px-4 py-3 text-sm font-medium">
          猜你想问
        </b>
        {["预算 8000 帮我配一套家庭录音和吉他装备", "从上海静安寺去木鸣吉他工坊自提怎么走？", "退货需要满足什么条件？"].map((text) => (
          <button
            key={text}
            onClick={() => onPrefill(text)}
            className="flex w-full items-center justify-between gap-3 border-b border-hairline-soft px-4 py-3 text-left text-sm transition-colors last:border-b-0 hover:bg-canvas"
          >
            {text}
            <Icon name="chevronRight" className="size-4 text-ink-subtle" />
          </button>
        ))}
      </div>
    </div>
  );
}
