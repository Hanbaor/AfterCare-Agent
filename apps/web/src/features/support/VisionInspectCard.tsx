import { authFetch } from "../../lib/nativeAuth";
import { useRef, useState } from "react";
import { type Api } from "../../lib/types";
import { Button } from "../../ui/Button";
import { StatusTag } from "../../ui/StatusTag";

export type VisionReport = {
  id: string;
  attachment_id?: string | null;
  product_name: string;
  model: string;
  item_match: string;
  damage_detected: boolean;
  severity: string;
  findings: string[];
  policy_assessment: string;
  recommended_action: string;
  confidence: number;
  created_at: string;
};

const MATCH_LABEL: Record<string, { text: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  MATCH: { text: "实物与商品一致", tone: "success" },
  PARTIAL: { text: "部分特征匹配", tone: "warning" },
  MISMATCH: { text: "疑似型号不符", tone: "danger" },
  UNCLEAR: { text: "画面信息有限", tone: "neutral" },
};

const SEV_LABEL: Record<string, { text: string; tone: "success" | "warning" | "danger" | "neutral" }> = {
  NONE: { text: "未见明显损伤", tone: "success" },
  MINOR: { text: "轻微外观损伤", tone: "warning" },
  MODERATE: { text: "中度损伤", tone: "warning" },
  SEVERE: { text: "严重破损", tone: "danger" },
};

const ACT_LABEL: Record<string, string> = {
  APPROVE_RETURN: "建议同意退换货",
  OFFER_PARTIAL_FIX: "建议优先协商调校/配件补偿",
  NEED_MORE_PHOTOS: "建议补充细节/序列号特写",
  MANUAL_REVIEW: "建议转人工技师复核",
};

export function VisionInspectCard({ report }: { report: VisionReport }) {
  const match = MATCH_LABEL[report.item_match] || MATCH_LABEL.UNCLEAR;
  const sev = SEV_LABEL[report.severity] || SEV_LABEL.NONE;
  return (
    <div className="rounded-lg border border-hairline bg-canvas p-3.5 text-xs space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <b className="text-ink">AI 视觉验损报告</b>
          <StatusTag tone={match.tone}>{match.text}</StatusTag>
          <StatusTag tone={sev.tone}>{sev.text}</StatusTag>
        </div>
        <span className="tabular text-[11px] text-ink-muted">
          {report.model.split("/").pop()} · 置信度 {Math.round((report.confidence || 0) * 100)}%
        </span>
      </div>
      {report.findings?.length > 0 && (
        <ul className="space-y-1 text-ink-2">
          {report.findings.map((f, i) => (
            <li key={i}>· {f}</li>
          ))}
        </ul>
      )}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-hairline-soft pt-2">
        <span className="text-ink-muted">{report.policy_assessment}</span>
        <strong className="shrink-0 font-medium text-ink">
          {ACT_LABEL[report.recommended_action] || report.recommended_action}
        </strong>
      </div>
    </div>
  );
}

export function QuickVisionInspect({ api }: { api: Api }) {
  const fileRef = useRef<HTMLInputElement>(null);
  const [productName, setProductName] = useState("");
  const [issue, setIssue] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [report, setReport] = useState<VisionReport | null>(null);

  async function onPick(file?: File) {
    if (!file || busy) return;
    if (file.size > 3 * 1024 * 1024) {
      setError("图片请控制在 3MB 以内");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const me = await api("me");
      const qs = new URLSearchParams();
      if (productName.trim()) qs.set("product_name", productName.trim());
      if (issue.trim()) qs.set("issue", issue.trim());
      const resp = await authFetch("/api/vision/quick-inspect?" + qs.toString(), {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": file.type || "image/jpeg",
          ...(me?.csrf ? { "X-CSRF": me.csrf } : {}),
        },
        body: file,
      });
      const body = await resp.json().catch(() => ({}));
      if (!resp.ok) throw new Error(body.detail || "视觉验损失败");
      setReport(body);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  return (
    <section className="rounded-lg border border-hairline bg-surface p-4 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-ink">拍照 AI 验损预检</h2>
          <p className="text-xs text-ink-muted">上传乐器磕碰、划痕或包装照片，由 Qwen3-VL 视觉模型对照售后条款给出预审参考。</p>
        </div>
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => fileRef.current?.click()}>
          {busy ? "正在识图验损…" : "上传照片检测"}
        </Button>
      </div>
      <div className="grid gap-2 sm:grid-cols-2">
        <input
          className="h-9 rounded-md border border-hairline bg-canvas px-3 text-xs text-ink focus:border-ink focus:outline-none"
          placeholder="乐器型号（选填，如 Martin D-18）"
          value={productName}
          onChange={(e) => setProductName(e.target.value)}
        />
        <input
          className="h-9 rounded-md border border-hairline bg-canvas px-3 text-xs text-ink focus:border-ink focus:outline-none"
          placeholder="问题描述（选填，如 面板运输划痕）"
          value={issue}
          onChange={(e) => setIssue(e.target.value)}
        />
      </div>
      <input
        ref={fileRef}
        type="file"
        hidden
        accept="image/png,image/jpeg,image/webp"
        onChange={(e) => void onPick(e.target.files?.[0])}
      />
      {error && <p role="alert" className="text-xs text-danger">{error}</p>}
      {report && <VisionInspectCard report={report} />}
    </section>
  );
}
