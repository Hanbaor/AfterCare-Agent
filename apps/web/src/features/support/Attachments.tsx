import { useRef, useState } from "react";
import { apiCredentials, apiUrl } from "../../lib/endpoint";
import { type Api, type Row } from "../../lib/types";
import { Icon } from "../../ui/Icon";

export function Attachments({
  api,
  ticket,
  rows,
  operator,
  onChanged,
}: {
  api: Api;
  ticket: string;
  rows: Row[];
  operator: boolean;
  onChanged: () => Promise<void>;
}) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [failed, setFailed] = useState<string[]>([]);
  async function upload(files: File[]) {
    if (!files.length || busy) return;
    setBusy(true);
    setError("");
    try {
      if (rows.length + files.length > 5)
        throw Error("每个服务单最多保留 5 张图片，请减少选择数量。");
      const me = await api("me");
      for (const file of files) {
        if (file.size > 3 * 1024 * 1024)
          throw Error(
            file.name +
              " 超过 3 MB，请选择压缩后的图片。已成功上传的图片会保留。",
          );
        if (!["image/png", "image/jpeg", "image/webp"].includes(file.type))
          throw Error("请选择 JPG、PNG 或 WebP 图片。");
        const response = await fetch(
          apiUrl("/api/tickets/" + ticket + "/attachments"),
          {
            method: "POST",
            credentials: apiCredentials(),
            headers: {
              "Content-Type": file.type,
              "X-CSRF": me.csrf,
              "X-AfterCare-Context": me.context_tag,
              "X-File-Name": encodeURIComponent(file.name),
            },
            body: file,
          },
        );
        const result = await response.json();
        if (!response.ok)
          throw Error(result.detail || "图片暂时未上传成功，请重试");
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
      if (input.current) input.current.value = "";
      await onChanged();
    }
  }
  async function remove(id: string) {
    setBusy(true);
    setError("");
    try {
      await api("tickets/" + ticket + "/attachments/" + id + "/remove", {});
      await onChanged();
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  }
  const tile = "size-20 overflow-hidden rounded-md";
  return (
    <section className="care-attachments" aria-label="问题图片">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="text-sm font-medium">
          问题图片 <small className="tabular text-xs font-normal text-ink-muted">{rows.length} / 5</small>
        </h3>
        {!operator && <span className="text-xs text-ink-muted">仅本人及授权客服可查看</span>}
      </div>
      <div className="care-attachment-grid mt-2 flex flex-wrap gap-3">
        {rows.map((r) => (
          <div className="care-attachment w-20" key={r.id}>
            <a
              href={r.url}
              target="_blank"
              rel="noopener"
              aria-label={"查看图片 " + r.name}
              className={tile + " block border border-hairline-soft bg-canvas"}
            >
              {failed.includes(r.id) ? (
                <span className="grid h-full place-items-center p-1 text-center text-[11px] text-ink-muted">
                  图片暂时无法加载
                  <br />
                  请刷新重试
                </span>
              ) : (
                <img
                  src={r.url}
                  alt={r.name}
                  className="size-full object-cover"
                  onError={() => setFailed((v) => [...v, r.id])}
                />
              )}
            </a>
            <small title={r.name} className="mt-1 block truncate text-xs text-ink-muted">
              {r.name}
            </small>
            {!operator && (
              <button
                type="button"
                aria-label={"移除图片 " + r.name}
                disabled={busy}
                className="text-xs text-ink-muted underline-offset-2 hover:underline disabled:opacity-40"
                onClick={() => remove(r.id)}
              >
                移除
              </button>
            )}
          </div>
        ))}
        {!operator && rows.length < 5 && (
          <button
            type="button"
            className={
              "care-upload-button " +
              tile +
              " flex flex-col items-center justify-center gap-1 border border-dashed border-hairline text-ink-muted transition-colors hover:border-ink hover:text-ink disabled:opacity-40"
            }
            disabled={busy}
            onClick={() => input.current?.click()}
          >
            <Icon name="image" className="size-4" />
            <span className="px-1 text-center text-[11px] leading-tight">
              {busy ? "正在上传…" : "上传问题图片"}
            </span>
          </button>
        )}
        {operator && !rows.length && (
          <p className="care-field-help text-xs text-ink-muted">顾客尚未上传图片</p>
        )}
      </div>
      {!operator && (
        <>
          <input
            hidden
            type="file"
            ref={input}
            accept="image/png,image/jpeg,image/webp"
            multiple
            aria-label="选择问题图片"
            onChange={(e) => void upload(Array.from(e.target.files || []))}
          />
          <p className="mt-2 text-xs text-ink-muted">
            可上传商品、包装或故障照片；支持 JPG、PNG、WebP，单张不超过 3 MB。客服会查看图片核实情况。
          </p>
        </>
      )}
      {error && (
        <p role="alert" className="care-attachment-error mt-2 text-xs text-danger">
          {error}
        </p>
      )}
    </section>
  );
}
