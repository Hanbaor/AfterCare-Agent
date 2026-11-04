import { useState } from "react";
import { money } from "./retail-types";
export function SignalMark() {
  return (
    <svg aria-hidden="true" viewBox="0 0 36 36" className="signal-logo">
      <path
        d="M21 3 5 19h12l-4 6H3l-2 4h15l13-15H17l6-7h11l2-4z"
        fill="currentColor"
      />
    </svg>
  );
}
export function Stage({ price }: { price: number | null }) {
  const [view, set] = useState(0);
  return (
    <section
      className="launch-stage"
      aria-label="拾物无线耳机产品展台"
      data-view={view}
    >
      <div className="stage-frame" aria-hidden="true">
        <div className={"stage-shot stage-full " + (!view ? "on" : "")} />
        <div className={"stage-shot stage-macro " + (view ? "on" : "")} />
      </div>
      <div className="stage-inner">
        <div className="stage-copy" key={view}>
          <div className="stage-label">
            <i />
            {view ? "MATERIAL STUDY" : "AUDIO COLLECTION"}
            <span>/　01</span>
          </div>
          <h1>
            {view ? "近看细节" : "无线耳机"}
            <span>.</span>
          </h1>
          <div className="stage-english">
            {view ? "MATERIAL IN FOCUS" : "WIRELESS AUDIO"}
          </div>
          <p>
            {view
              ? "从耳罩织纹到外壳边缘，换个角度看这件产品。"
              : "拾物音频系列　·　头戴式设计"}
          </p>
          <div className="stage-buy">
            <a href="/products/83000">
              查看商品 <span aria-hidden="true">↗</span>
            </a>
            {price !== null && (
              <span>
                {" "}
                {money(price)} <small>起</small>
              </span>
            )}
          </div>
        </div>
        <div className="stage-controls">
          <span className="frame-counter">
            0{view + 1}
            <i>/ 02</i>
          </span>
          <div role="group" aria-label="产品展示视图">
            <button onClick={() => set(0)} aria-pressed={view === 0}>
              产品全貌
            </button>
            <button onClick={() => set(1)} aria-pressed={view === 1}>
              材质近景
            </button>
          </div>
          <a href="#collection" aria-label="向下浏览商品">
            ↓
          </a>
        </div>
      </div>
    </section>
  );
}
