import { useState } from "react";
import catalog from "../media/collection.webp";
import smartBand from "../media/xiaomi-smart-band-10.jpg";
import { cx } from "./cx";

export const range = [
  "无线耳机",
  "保温杯",
  "便携音箱",
  "台灯",
  "书包",
  "机械键盘",
  "充电器",
  "笔记本",
  "雨伞",
  "鼠标",
  "收纳盒",
  "毛毯",
];
export const captions = [
  "头戴聆听 · 随身音频",
  "随行饮水 · 日常器物",
  "桌面聆听 · 随身音频",
  "桌面照明 · 家居器物",
  "日常通勤 · 随身收纳",
  "桌面输入 · 办公器物",
  "随身供电 · 数码配件",
  "纸间记录 · 日常文具",
  "晴雨随行 · 出行器物",
  "桌面输入 · 数码配件",
  "桌面整理 · 家居收纳",
  "柔软织物 · 日常家居",
];

/** Show the product photo when available, with the demo catalog art as a fallback. */
export function Art({
  name,
  src,
  eager = false,
  className,
}: {
  name: string;
  src?: string | null;
  eager?: boolean;
  className?: string;
}) {
  const [failed, setFailed] = useState<string>();
  const rounded = !/rounded-/.test(className ?? "") && "rounded-md";
  const reference = !src && name.includes("小米手环 10");
  const photo = reference ? smartBand : src;
  if (photo && failed !== photo) {
    return <img src={photo} alt="" loading={eager ? "eager" : "lazy"} decoding="async"
      onError={() => setFailed(photo)}
      className={cx("product-art aspect-square w-full",
        reference ? "market-band-photo object-cover" : "bg-surface-2 object-contain", rounded, className)} />;
  }
  const i = photo ? -1 : name.includes("耳机")
    ? 0
    : name.includes("双肩包") ? range.indexOf("书包")
    : name.includes("蓝牙键盘") ? range.indexOf("机械键盘")
    : range.findIndex((family) => name.includes(family));
  if (i < 0)
    return (
      <div
        aria-hidden="true"
        className={cx(
          "product-art grid aspect-square place-items-center bg-surface-2 text-xs text-ink-muted",
          rounded,
          className,
        )}
      >
        暂无图片
      </div>
    );
  return (
    <div
      aria-hidden="true"
      className={cx(
        "product-art photo-art aspect-square bg-inverse bg-no-repeat",
        rounded,
        className,
      )}
      style={{
        backgroundImage: "url(" + catalog + ")",
        backgroundSize: "400% 300%",
        backgroundPosition:
          ((i % 4) * 100) / 3 + "% " + Math.floor(i / 4) * 50 + "%",
      }}
    />
  );
}
