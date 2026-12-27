import { useEffect, useRef, useState } from "react";
import { authFetch } from "../lib/nativeAuth";
import { money } from "../lib/types";
import { Art } from "../ui/Art";
import { cx } from "../ui/cx";
import { inputClass } from "../ui/Field";
import { Icon, Spinner } from "../ui/Icon";

type Hit = {
  id: number;
  name: string;
  category: string;
  price_cents: number | null;
  image_url?: string | null;
  semantic?: boolean;
};

const TRENDING_QUERIES = [
  "Gibson Les Paul",
  "Nord Stage 4",
  "Neumann U87",
  "深夜宿舍静音练琴",
  "居家录音人声话筒",
  "Yamaha HS8",
  "古筝",
  "手碟",
  "小号",
  "无线话筒",
];

/** Header search with trending tags, live keyword hits, and pgvector Hybrid Semantic fallback. */
export function SearchBox() {
  const [text, setText] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [total, setTotal] = useState(0);
  const [isSemantic, setIsSemantic] = useState(false);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cursor, setCursor] = useState(-1);
  const box = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const keyword = text.trim();
    setCursor(-1);
    if (!keyword) {
      setHits([]);
      setTotal(0);
      setIsSemantic(false);
      setBusy(false);
      return;
    }
    const abort = new AbortController();
    setBusy(true);
    const timer = window.setTimeout(async () => {
      try {
        const res = await authFetch(
          "/api/catalog/browse?" +
            new URLSearchParams({ keyword, category: "全部", sort: "featured", page: "1" }),
          { signal: abort.signal },
        );
        const d = res.ok ? await res.json() : { items: [], total: 0 };
        const exactHits: Hit[] = (d.items || []).slice(0, 5);
        if (exactHits.length >= 3) {
          setHits(exactHits);
          setTotal(d.total || exactHits.length);
          setIsSemantic(false);
          setBusy(false);
          return;
        }
        // Fallback/enrich with pgvector BGE Hybrid Semantic Search for natural-language vibe queries!
        const semRes = await authFetch(
          "/api/catalog/semantic-search?" +
            new URLSearchParams({ q: keyword, limit: "5" }),
          { signal: abort.signal },
        );
        const sem = semRes.ok ? await semRes.json() : { items: [] };
        const seen = new Set(exactHits.map((h) => h.id));
        const merged = [
          ...exactHits,
          ...((sem.items || []) as Hit[])
            .filter((x) => !seen.has(x.id))
            .map((x) => ({ ...x, semantic: true })),
        ].slice(0, 5);
        setHits(merged);
        setTotal(Math.max(d.total || 0, merged.length));
        setIsSemantic(merged.some((x) => x.semantic));
      } catch {
        if (!abort.signal.aborted) {
          setHits([]);
          setTotal(0);
          setIsSemantic(false);
        }
      } finally {
        if (!abort.signal.aborted) setBusy(false);
      }
    }, 180);
    return () => {
      abort.abort();
      window.clearTimeout(timer);
    };
  }, [text]);

  useEffect(() => {
    const away = (event: MouseEvent) => {
      if (!box.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", away);
    return () => document.removeEventListener("mousedown", away);
  }, []);

  const hasText = !!text.trim();
  const show = open;

  return (
    <form
      ref={box}
      className="global-search relative min-w-0 flex-1 md:w-64 md:flex-none"
      action="/"
      onSubmit={(event) => {
        if (cursor >= 0 && hits[cursor]) {
          event.preventDefault();
          location.assign("/products/" + hits[cursor].id);
        }
      }}
    >
      <input
        className={cx(inputClass, "h-9! rounded-full! pr-9 pl-4!")}
        aria-label="全站商品搜索"
        role="combobox"
        aria-expanded={show}
        aria-controls="cc-search-listbox"
        aria-activedescendant={cursor >= 0 && hits[cursor] ? `cc-search-opt-${hits[cursor].id}` : undefined}
        type="search"
        name="q"
        autoComplete="off"
        placeholder="搜型号或场景（如：深夜静音练琴、Gibson）…"
        value={text}
        onFocus={() => setOpen(true)}
        onChange={(event) => {
          setText(event.target.value);
          setOpen(true);
        }}
        onKeyDown={(event) => {
          if (event.key === "Escape") setOpen(false);
          if (event.key === "ArrowDown") {
            event.preventDefault();
            setCursor((c) => Math.min(c + 1, hits.length - 1));
          }
          if (event.key === "ArrowUp") {
            event.preventDefault();
            setCursor((c) => Math.max(c - 1, -1));
          }
        }}
      />
      <button
        aria-label="提交商品搜索"
        className="absolute inset-y-0 right-0 grid w-10 place-items-center text-ink-muted hover:text-ink"
      >
        {busy ? <Spinner className="size-3.5" /> : <Icon name="search" className="size-4" />}
      </button>

      {show && (
        <div
          id="cc-search-listbox"
          role="listbox"
          className="absolute inset-x-0 top-11 z-50 min-w-72 animate-drop overflow-hidden rounded-2xl border border-[#ece9e2] bg-surface shadow-overlay max-md:inset-x-0"
        >
          {!hasText ? (
            <div className="p-3.5">
              <div className="mb-2 flex items-center justify-between text-[11px] font-medium text-ink-muted">
                <span>热门搜索与场景</span>
                <span>支持自然语言语义检索</span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {TRENDING_QUERIES.map((tag) => (
                  <button
                    key={tag}
                    type="button"
                    onClick={() => {
                      setText(tag);
                      setOpen(true);
                    }}
                    className="rounded-full border border-[#e6e3dc] bg-[#faf9f6] px-2.5 py-1 text-xs text-ink-2 transition-colors hover:border-ink hover:text-ink"
                  >
                    {tag}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {isSemantic && hits.length > 0 && (
                <div className="flex items-center justify-between border-b border-hairline-soft bg-[#faf9f6] px-3.5 py-1.5 text-[11px] text-ink-muted">
                  <span className="font-medium text-ink">AI 语义匹配推荐</span>
                  <span>按场景意图检索</span>
                </div>
              )}
              {!hits.length && !busy && (
                <p className="px-4 py-5 text-center text-sm text-ink-muted">没有找到「{text.trim()}」</p>
              )}
              {hits.map((hit, index) => (
                <a
                  key={hit.id}
                  id={`cc-search-opt-${hit.id}`}
                  role="option"
                  aria-selected={cursor === index}
                  href={"/products/" + hit.id}
                  className={cx(
                    "flex items-center gap-3 px-3.5 py-2.5 transition-colors hover:bg-[#faf9f6]",
                    cursor === index && "bg-[#faf9f6]",
                  )}
                >
                  <Art name={hit.name} src={hit.image_url} className="size-11 rounded-lg bg-[#f4f1eb] object-contain" />
                  <span className="min-w-0 flex-1">
                    <b className="block truncate text-sm font-medium text-ink">{hit.name}</b>
                    <small className="block text-xs text-ink-muted">{hit.category}</small>
                  </span>
                  <span className="tabular shrink-0 text-sm font-semibold text-ink">{money(hit.price_cents)}</span>
                </a>
              ))}
              {hits.length > 0 && (
                <button className="block w-full border-t border-hairline-soft px-4 py-2.5 text-left text-xs font-medium text-ink-muted hover:bg-[#faf9f6] hover:text-ink">
                  查看全部 {total.toLocaleString("zh-CN")} 件相关商品 →
                </button>
              )}
            </>
          )}
        </div>
      )}
    </form>
  );
}
