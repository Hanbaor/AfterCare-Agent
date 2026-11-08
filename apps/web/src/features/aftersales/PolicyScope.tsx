import type { Row } from "../../lib/types";

export function PolicyScope({ source }: { source: Row }) {
  const categories: Record<string, string> = {
    "*": "通用条款",
    digital: "数码配件",
    daily: "日常随行",
    home: "居家用品",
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
