import { useEffect, useRef, useState } from "react";
import { apiUrl } from "../lib/endpoint";
import { isSandbox, navigateApp } from "../lib/sandbox";
import { money } from "../lib/types";
import { Art } from "../ui/Art";
import { cx } from "../ui/cx";
import { inputClass } from "../ui/Field";
import { Icon, Spinner } from "../ui/Icon";

type Hit = { id: number; name: string; category: string; price_cents: number | null };

/** Header search with live suggestions; submitting still goes to the full results page. */
export function SearchBox() {
  const [text, setText] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [total, setTotal] = useState(0);
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cursor, setCursor] = useState(-1);
  const box = useRef<HTMLFormElement>(null);

  useEffect(() => {
    const keyword = text.trim();
    setCursor(-1);
    if (!keyword) {
      setHits([]);
      setBusy(false);
      return;
    }
    const abort = new AbortController();
    setBusy(true);
    const timer = window.setTimeout(() => {
      fetch(
        apiUrl(
          "/api/catalog/browse?" +
            new URLSearchParams({ keyword, category: "全部", sort: "featured", page: "1" }),
        ),
        { signal: abort.signal },
      )
        .then((r) => r.json())
        .then((d) => {
          setHits((d.items || []).slice(0, 5));
          setTotal(d.total || 0);
          setBusy(false);
        })
        .catch(() => {});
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

  const show = open && !!text.trim();
  return (
    <form
      ref={box}
      className="global-search relative min-w-0 flex-1 md:w-64 md:flex-none"
      action="/"
      onSubmit={(event) => {
        if (cursor >= 0 && hits[cursor]) {
          event.preventDefault();
          setOpen(false);
          navigateApp("/products/" + hits[cursor].id);
        } else if (isSandbox) {
          event.preventDefault();
          setOpen(false);
          navigateApp(text.trim() ? "/?q=" + encodeURIComponent(text.trim()) : "/");
        }
      }}
    >
      <input
        className={cx(inputClass, "h-9! rounded-full! pr-9 pl-4!")}
        aria-label="全站商品搜索"
        type="search"
        name="q"
        autoComplete="off"
        placeholder="搜索耳机、台灯、书包…"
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
        <div className="absolute inset-x-0 top-11 z-50 min-w-72 animate-drop overflow-hidden rounded-xl border border-hairline-soft bg-surface shadow-overlay max-md:-right-16">
          {!hits.length && !busy && (
            <p className="px-4 py-5 text-center text-sm text-ink-muted">没有找到「{text.trim()}」</p>
          )}
          {hits.map((hit, index) => (
            <a
              key={hit.id}
              href={"/products/" + hit.id}
              className={cx(
                "flex items-center gap-3 px-3 py-2 transition-colors hover:bg-canvas",
                cursor === index && "bg-canvas",
              )}
            >
              <Art name={hit.name} className="size-10 rounded-sm" />
              <span className="min-w-0 flex-1">
                <b className="block truncate text-sm font-medium">{hit.name}</b>
                <small className="block text-xs text-ink-muted">{hit.category}</small>
              </span>
              <span className="tabular text-sm font-semibold">{money(hit.price_cents)}</span>
            </a>
          ))}
          {hits.length > 0 && (
            <button className="block w-full border-t border-hairline-soft px-4 py-2.5 text-left text-xs font-medium text-ink-muted hover:text-ink">
              查看全部 {total.toLocaleString()} 件结果 →
            </button>
          )}
        </div>
      )}
    </form>
  );
}
