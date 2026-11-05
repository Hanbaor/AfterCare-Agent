import catalog from "./media/collection.webp";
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
export function Art({
  name,
  large = false,
}: {
  name: string;
  large?: boolean;
}) {
  const i = name.includes("耳机")
    ? 0
    : range.findIndex((family) => name.includes(family));
  if (i < 0)
    return (
      <div className="product-art unknown-art" aria-hidden="true">
        拾物
      </div>
    );
  return (
    <div
      aria-hidden="true"
      className={"product-art photo-art" + (large ? " large" : "")}
      style={{
        backgroundImage: "url(" + catalog + ")",
        backgroundPosition:
          ((i % 4) * 100) / 3 + "% " + Math.floor(i / 4) * 50 + "%",
      }}
    />
  );
}
