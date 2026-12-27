import { authFetch } from "../../lib/nativeAuth";
import { useEffect, useRef, useState } from "react";
import { inputClass } from "../../ui/Field";

type Tip = {
  name: string;
  district: string;
  address: string;
  full_address: string;
  location: string;
};

export function AddressSuggestInput({
  value,
  onChange,
  name,
  placeholder = "输入小区、写字楼或街道名（高德地址联想）",
  required = false,
}: {
  value: string;
  onChange: (next: string) => void;
  name?: string;
  placeholder?: string;
  required?: boolean;
}) {
  const [tips, setTips] = useState<Tip[]>([]);
  const [open, setOpen] = useState(false);
  const wrap = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const q = value.trim();
    if (q.length < 2) {
      setTips([]);
      return;
    }
    const ctrl = new AbortController();
    const timer = window.setTimeout(() => {
      authFetch("/api/shipping/amap/suggest?" + new URLSearchParams({ q }), { signal: ctrl.signal })
        .then((r) => (r.ok ? r.json() : { items: [] }))
        .then((d) => setTips(d.items || []))
        .catch(() => {});
    }, 260);
    return () => {
      ctrl.abort();
      window.clearTimeout(timer);
    };
  }, [value]);

  useEffect(() => {
    const onDoc = (e: MouseEvent) => {
      if (!wrap.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  return (
    <div ref={wrap} className="relative">
      <input
        className={inputClass}
        name={name}
        value={value}
        required={required}
        maxLength={160}
        autoComplete="off"
        placeholder={placeholder}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          onChange(e.target.value);
          setOpen(true);
        }}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      />
      {open && tips.length > 0 && (
        <ul className="absolute inset-x-0 top-full z-40 mt-1 max-h-56 overflow-y-auto rounded-lg border border-hairline bg-surface shadow-overlay">
          {tips.map((t, idx) => (
            <li key={t.name + idx} className="border-b border-hairline-soft last:border-b-0">
              <button
                type="button"
                className="block w-full px-3 py-2 text-left text-xs hover:bg-canvas"
                onClick={() => {
                  onChange(t.full_address);
                  setOpen(false);
                }}
              >
                <b className="block font-medium text-ink">{t.name}</b>
                <span className="text-ink-muted">{t.full_address}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
