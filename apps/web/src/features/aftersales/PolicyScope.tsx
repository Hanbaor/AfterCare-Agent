import type { Row } from "../../lib/types";

export function PolicyScope({ source }: { source: Row }) {
  const categories: Record<string, string> = {
    "*": "通用条款",
    digital: "音频与效果器",
    daily: "吉他、贝斯与配件",
    home: "键盘、管弦与打击乐",
  };
  return (
    <small className="policy-scope mt-1 block text-xs text-ink-subtle">
      适用范围：{categories[source.category] || "以商家条款为准"}
      {source.effective_from && source.effective_to && (
        <> · 生效期 {source.effective_from} 至 {source.effective_to}</>
      )}
      {source.applicability?.date && <> · 本次核验日期 {source.applicability.date}</>}
    </small>
  );
}
