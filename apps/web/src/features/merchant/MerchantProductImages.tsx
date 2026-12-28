import { useEffect, useRef, useState } from "react";
import type { Api } from "../../lib/types";
import { Art } from "../../ui/Art";
import { Button } from "../../ui/Button";
import { ErrorState, LoadingState } from "../../ui/States";
import type { ProductImage } from "../store/catalog";

export function MerchantProductImages({ api, product, close }: {
  api: Api;
  product: { id: number; name: string };
  close: () => void;
}) {
  const path = `merchant/products/${product.id}/images`;
  const [images, setImages] = useState<ProductImage[]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [revision, reload] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  const panel = useRef<HTMLElement>(null);

  useEffect(() => { panel.current?.focus(); }, []);

  useEffect(() => {
    let active = true;
    setError("");
    api(path)
      .then((result) => { if (active) setImages(result.images); })
      .catch((err) => { if (active) setError(err.message); });
    return () => { active = false; };
  }, [api, path, revision]);

  async function update(action: string, body: Blob | Record<string, never>, success: string) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const result = await api(path + action, body);
      setImages(result.images);
      setNotice(success);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section ref={panel} tabIndex={-1} className="merchant-order-detail space-y-3" aria-label="商品图片管理">
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2>商品图片</h2>
          <small className="text-ink-muted">{product.name}</small>
        </div>
        <Button variant="ghost" size="sm" onClick={close} disabled={busy}>关闭</Button>
      </div>
      <p className="text-sm text-ink-muted">最多 5 张，单张不超过 3 MB。支持 JPG、PNG、WebP。商品上架后买家可见。</p>
      {error && <ErrorState message={error} retry={images ? undefined : () => reload(revision + 1)} />}
      {!images && !error && <LoadingState>正在读取图片</LoadingState>}
      {images && (
        <>
          {images.length ? (
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
              {images.map((image, index) => (
                <li key={image.id} className="min-w-0 space-y-1 rounded-md border border-hairline p-2">
                  <Art name={product.name} src={image.thumbnail_url} />
                  <p className="text-xs font-medium">{index ? `商品图 ${index + 1}` : "商品主图"}</p>
                  <div className="flex flex-wrap gap-1">
                    {index > 0 && <Button variant="secondary" size="sm" disabled={busy}
                      aria-label={`将商品图 ${index + 1} 设为主图`}
                      onClick={() => void update("/" + image.id + "/cover", {}, "已更新主图。")}>设为主图</Button>}
                    <Button variant="ghost" size="sm" disabled={busy}
                      aria-label={index ? `移除商品图 ${index + 1}` : "移除商品主图"}
                      onClick={() => void update("/" + image.id + "/remove", {}, "已移除图片。")}>移除</Button>
                  </div>
                </li>
              ))}
            </ul>
          ) : <p className="text-sm">暂无商品图片。</p>}
          <div className="flex flex-wrap items-center gap-3">
            <input
              className="sr-only"
              ref={input}
              type="file"
              tabIndex={-1}
              aria-label="选择商品图片文件"
              accept="image/jpeg,image/png,image/webp"
              disabled={busy || images.length >= 5}
              onChange={(event) => {
                const picture = event.currentTarget.files?.[0];
                event.currentTarget.value = "";
                if (picture) void update("", picture, "图片已保存。");
              }}
            />
            <Button size="sm" disabled={busy || images.length >= 5} onClick={() => input.current?.click()}>
              {busy ? "正在保存…" : "上传商品图片"}
            </Button>
            <small className="text-ink-muted">{images.length} / 5 张</small>
          </div>
        </>
      )}
      {notice && <p className="merchant-notice" role="status">{notice}</p>}
    </section>
  );
}
