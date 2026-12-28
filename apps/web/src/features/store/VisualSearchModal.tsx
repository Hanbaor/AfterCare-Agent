import { useRef, useState } from "react";

import { authFetch } from "../../lib/nativeAuth";
import { money } from "../../lib/types";
import { Art, condenserMicStudio, electricGuitar, violinOutfit } from "../../ui/Art";
import { Button } from "../../ui/Button";

const DEMO_SAMPLES = [
  { label: "电吉他示例", url: electricGuitar, filename: "sample_electric_guitar.webp" },
  { label: "电容话筒示例", url: condenserMicStudio, filename: "sample_condenser_mic.webp" },
  { label: "小提琴示例", url: violinOutfit, filename: "sample_violin.webp" },
];

interface VisualMatch {
  id: number;
  name: string;
  brand: string;
  category: string;
  price_cents: number;
  image_url: string;
  product_url: string;
  semantic_score?: number;
}

interface VisualSearchResult {
  recognition: {
    instrument_type: string;
    brand_guess: string;
    category: string;
    visual_traits: string[];
    search_query: string;
    confidence: number;
    model?: string;
  };
  matches: VisualMatch[];
  companions: Array<{
    id: number;
    name: string;
    brand: string;
    price_cents: number;
    image_url: string;
    product_url: string;
    relation_badge: string;
  }>;
  elapsed_ms: number;
}

export function VisualSearchModal({
  open,
  onClose,
  onApplyKeyword,
}: {
  open: boolean;
  onClose: () => void;
  onApplyKeyword?: (kw: string) => void;
}) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [preview, setPreview] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<VisualSearchResult | null>(null);

  if (!open) return null;

  async function handleFile(file: File | undefined) {
    if (!file) return;
    if (file.size > 5 * 1024 * 1024) {
      setError("图片体积请控制在 5 MB 以内");
      return;
    }
    setError("");
    setResult(null);
    setBusy(true);
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === "string") setPreview(reader.result);
    };
    reader.readAsDataURL(file);

    try {
      const headers: Record<string, string> = {};
      try {
        const mr = await authFetch("/api/me", { credentials: "same-origin" });
        if (mr.ok) {
          const md = (await mr.json()) as { csrf?: string; context_tag?: string };
          if (md.csrf) headers["X-CSRF"] = md.csrf;
          if (md.context_tag) headers["X-AfterCare-Context"] = md.context_tag;
        }
      } catch {
        // anonymous visual search allowed
      }
      const fd = new FormData();
      fd.append("file", file);
      const resp = await authFetch("/api/vision/visual-search", {
        method: "POST",
        credentials: "same-origin",
        headers,
        body: fd,
      });
      if (!resp.ok) {
        const errData = (await resp.json().catch(() => null)) as { detail?: string } | null;
        throw new Error(errData?.detail || `识图检索失败 (${resp.status})`);
      }
      const data = (await resp.json()) as VisualSearchResult;
      setResult(data);
    } catch (e) {
      setError((e as Error).message || "拍照识琴暂时不可用，请稍后重试");
    } finally {
      setBusy(false);
    }
  }

  async function handleSample(url: string, filename: string) {
    if (busy) return;
    setError("");
    setBusy(true);
    try {
      const r = await fetch(url);
      if (!r.ok) throw new Error("示例图加载失败");
      const blob = await r.blob();
      const file = new File([blob], filename, { type: blob.type || "image/webp" });
      await handleFile(file);
    } catch (e) {
      setError((e as Error).message || "示例图识别失败");
      setBusy(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-ink/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="拍照识琴 · 多模态以图搜琴"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
    >
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto overflow-x-hidden rounded-2xl border border-hairline bg-surface p-4 sm:p-5 shadow-xl space-y-4">
        <div className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-muted">
              Qwen3-VL × pgvector · Multimodal RAG
            </p>
            <h2 className="mt-0.5 text-lg font-semibold text-ink">拍照识琴 · 以图搜同款</h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="关闭"
            className="rounded-lg px-2.5 py-1 text-sm text-ink-muted hover:bg-canvas hover:text-ink"
          >
            ✕
          </button>
        </div>

        <div className="rounded-xl border border-dashed border-[#d5d0c5] bg-[#faf9f6] p-4 text-center">
          <input
            ref={inputRef}
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="hidden"
            onChange={(e) => void handleFile(e.target.files?.[0])}
          />
          {preview ? (
            <div className="flex flex-col items-center gap-3 sm:flex-row sm:text-left">
              <img
                src={preview}
                alt="待识别乐器照片"
                className="size-24 shrink-0 rounded-lg border border-[#e6e2d8] bg-[#f4f1eb] object-cover"
              />
              <div className="flex-1 space-y-1.5">
                <p className="text-xs font-medium text-ink">
                  {busy ? "Qwen3-VL 正在解析琴体外观与型号特征…" : "已完成多模态图像解析"}
                </p>
                {result && (
                  <div className="flex flex-wrap gap-1.5">
                    <span className="rounded-full bg-ink px-2.5 py-0.5 text-[11px] font-medium text-white">
                      {result.recognition.instrument_type}
                    </span>
                    {result.recognition.brand_guess && (
                      <span className="rounded-full border border-[#dfd9cd] bg-white px-2.5 py-0.5 text-[11px] text-ink">
                        品牌特征：{result.recognition.brand_guess}
                      </span>
                    )}
                    {result.recognition.visual_traits.slice(0, 3).map((t) => (
                      <span
                        key={t}
                        className="rounded-full border border-[#e6e2d8] bg-white px-2 py-0.5 text-[11px] text-ink-muted"
                      >
                        {t}
                      </span>
                    ))}
                  </div>
                )}
                <div className="pt-1 flex flex-wrap gap-2">
                  <Button size="sm" variant="secondary" disabled={busy} onClick={() => inputRef.current?.click()}>
                    换一张照片
                  </Button>
                  {result && onApplyKeyword && (
                    <Button
                      size="sm"
                      variant="ghost"
                      onClick={() => {
                        onApplyKeyword(result.recognition.instrument_type);
                        onClose();
                      }}
                    >
                      用识别结果筛选目录 ›
                    </Button>
                  )}
                </div>
              </div>
            </div>
          ) : (
            <div className="py-4 space-y-2.5">
              <p className="text-sm font-medium text-ink">上传任意乐器或音频设备照片（JPG / PNG / WebP）</p>
              <p className="text-xs text-ink-muted">
                AI 视觉模型自动识别品类、工艺特征，并从 608 款现货与 HippoRAG 2 图谱中匹配同款与搭配。
              </p>
              <div className="flex flex-wrap items-center justify-center gap-2">
                <Button size="sm" onClick={() => inputRef.current?.click()}>
                  选择照片开始识琴
                </Button>
                <span className="text-[11px] text-ink-muted">或试一试：</span>
                {DEMO_SAMPLES.map((s) => (
                  <button
                    key={s.label}
                    type="button"
                    disabled={busy}
                    onClick={() => void handleSample(s.url, s.filename)}
                    className="rounded-full border border-[#dfd9cd] bg-white px-2.5 py-1 text-[11px] font-medium text-ink transition-colors hover:border-ink"
                  >
                    {s.label}
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {error && (
          <p role="alert" className="rounded-lg bg-danger-soft px-3.5 py-2.5 text-xs text-danger">
            {error}
          </p>
        )}

        {result && result.matches.length > 0 && (
          <div className="space-y-2.5">
            <div className="flex items-center justify-between text-xs">
              <strong className="text-ink">现货同款与相似推荐 ({result.matches.length})</strong>
              <span className="tabular text-ink-muted">{result.elapsed_ms} ms</span>
            </div>
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-3">
              {result.matches.map((m) => (
                <a
                  key={m.id}
                  href={m.product_url}
                  className="flex flex-col overflow-hidden rounded-xl border border-[#ece9e2] bg-white hover:border-ink transition-colors"
                >
                  <div className="aspect-square w-full bg-[#f4f1eb]">
                    <Art name={m.name} src={m.image_url || undefined} className="h-full w-full object-cover" />
                  </div>
                  <div className="p-2.5 text-xs">
                    <p className="text-[10px] text-ink-muted">{m.brand}</p>
                    <p className="mt-0.5 line-clamp-2 font-medium text-ink">{m.name}</p>
                    <p className="mt-1 tabular font-semibold text-ink">{money(m.price_cents)}</p>
                  </div>
                </a>
              ))}
            </div>
          </div>
        )}

        {result && result.companions.length > 0 && (
          <div className="space-y-2 border-t border-hairline-soft pt-3">
            <p className="text-xs font-semibold text-ink">HippoRAG 2 图谱推荐搭配</p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
              {result.companions.map((c) => (
                <a
                  key={c.id}
                  href={c.product_url}
                  className="flex min-w-0 items-center gap-2 overflow-hidden rounded-lg border border-[#ece9e2] bg-[#faf9f6] p-2 text-xs hover:border-ink"
                >
                  <div className="size-10 shrink-0 overflow-hidden rounded bg-[#f4f1eb]">
                    <Art name={c.name} src={c.image_url || undefined} className="h-full w-full object-cover" />
                  </div>
                  <div className="min-w-0">
                    <span className="text-[10px] text-ink-muted">{c.relation_badge}</span>
                    <p className="truncate font-medium text-ink">{c.name}</p>
                    <p className="tabular text-[11px] font-semibold text-ink">{money(c.price_cents)}</p>
                  </div>
                </a>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
