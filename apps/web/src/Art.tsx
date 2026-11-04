import { useId } from "react";

const art: Record<string, React.ReactNode> = {
  无线耳机: (
    <>
      <path
        d="M56 112V90a62 60 0 0 1 124 0v26"
        fill="none"
        stroke="var(--ink)"
        strokeWidth="16"
      />
      <path
        d="M56 108V91a62 60 0 0 1 124 0"
        fill="none"
        stroke="var(--light)"
        strokeWidth="7"
      />
      <path
        d="M58 96v31m121-31v31"
        fill="none"
        stroke="#c5cbc4"
        strokeWidth="8"
      />
      {[53, 165].map((x, i) => (
        <g key={x} transform={`rotate(${i ? 12 : -12} ${x + 10} 130)`}>
          <rect
            x={x - 5}
            y="102"
            width="33"
            height="58"
            rx="15"
            fill="var(--ink)"
          />
          <rect x={x} y="100" width="19" height="58" rx="9" fill="var(--mid)" />
          <path d={`M${x + 5} 111v31`} stroke="var(--light)" strokeWidth="3" />
        </g>
      ))}
    </>
  ),
  保温杯: (
    <>
      <rect x="88" y="49" width="61" height="116" rx="15" fill="var(--mid)" />
      <rect x="88" y="42" width="61" height="30" rx="8" fill="var(--ink)" />
      <path d="M98 77v70" stroke="var(--light)" strokeWidth="6" />
      <path d="M94 61h49" stroke="#fff" opacity=".45" strokeWidth="2" />
    </>
  ),
  便携音箱: (
    <>
      <rect x="43" y="64" width="154" height="85" rx="24" fill="var(--ink)" />
      <rect x="48" y="61" width="146" height="81" rx="23" fill="var(--mid)" />
      {Array.from({ length: 12 }, (_, i) => (
        <path
          key={i}
          d={`M${65 + i * 10} 78v49`}
          stroke="var(--light)"
          strokeWidth="4"
          strokeDasharray="2 4"
        />
      ))}
      <rect x="103" y="66" width="32" height="4" rx="2" fill="var(--ink)" />
    </>
  ),
  台灯: (
    <>
      <ellipse cx="111" cy="157" rx="44" ry="8" fill="var(--ink)" />
      <path
        d="M109 153V88l38-27"
        fill="none"
        stroke="var(--mid)"
        strokeWidth="9"
      />
      <path d="M115 63q21-27 43-5l14 31-63-3z" fill="var(--mid)" />
      <ellipse cx="140" cy="88" rx="31" ry="5" fill="#ffecb8" />
    </>
  ),
  书包: (
    <>
      <path
        d="M101 52q0-28 31-17l5 18"
        fill="none"
        stroke="var(--ink)"
        strokeWidth="8"
      />
      <rect x="74" y="48" width="95" height="113" rx="27" fill="var(--mid)" />
      <rect x="84" y="105" width="75" height="46" rx="12" fill="var(--ink)" />
      <path
        d="M94 116h55M87 89q-1-30 24-31"
        fill="none"
        stroke="var(--light)"
        strokeWidth="3"
      />
    </>
  ),
  机械键盘: (
    <g transform="rotate(-8 120 102)">
      <rect x="34" y="76" width="174" height="72" rx="8" fill="var(--ink)" />
      <rect x="32" y="71" width="174" height="71" rx="8" fill="var(--mid)" />
      {Array.from({ length: 30 }, (_, i) => (
        <rect
          key={i}
          x={41 + (i % 10) * 16}
          y={78 + Math.floor(i / 10) * 14}
          width="13"
          height="10"
          rx="2"
          fill="var(--light)"
        />
      ))}
      <rect x="79" y="121" width="78" height="10" rx="3" fill="var(--light)" />
    </g>
  ),
  充电器: (
    <>
      <path d="M107 66V36m29 30V36" stroke="#859287" strokeWidth="8" />
      <rect x="82" y="58" width="76" height="92" rx="16" fill="var(--mid)" />
      <rect x="88" y="63" width="12" height="80" rx="6" fill="var(--light)" />
      <rect x="113" y="126" width="22" height="7" rx="3" fill="var(--ink)" />
    </>
  ),
  笔记本: (
    <g transform="rotate(-12 120 102)">
      <rect x="77" y="40" width="87" height="122" rx="7" fill="var(--ink)" />
      <path d="M83 47h73v105H83z" fill="var(--light)" />
      <rect x="76" y="33" width="83" height="120" rx="5" fill="var(--mid)" />
      <path d="M88 36v114m53-116v116" stroke="var(--ink)" strokeWidth="4" />
      <path d="M99 67h31m-31 8h17" stroke="var(--light)" strokeWidth="2" />
    </g>
  ),
  雨伞: (
    <>
      <path
        d="M120 43v102q-1 27-22 12"
        fill="none"
        stroke="var(--ink)"
        strokeWidth="6"
      />
      <path
        d="M43 99Q55 49 120 44q65 5 77 55-20-12-37 0-17-12-39 0-17-12-40 0-17-12-38 0"
        fill="var(--mid)"
      />
      <path
        d="M81 98q11-42 39-54 26 17 40 55"
        fill="var(--light)"
        opacity=".65"
      />
    </>
  ),
  鼠标: (
    <g transform="rotate(15 120 103)">
      <rect x="83" y="38" width="77" height="122" rx="38" fill="var(--ink)" />
      <rect x="84" y="37" width="72" height="116" rx="36" fill="var(--mid)" />
      <path d="M120 38v51" stroke="var(--light)" strokeWidth="2" />
      <rect x="116" y="54" width="9" height="23" rx="4" fill="var(--ink)" />
    </g>
  ),
  收纳盒: (
    <>
      <path d="m45 82 87-25 62 27-86 30z" fill="var(--light)" />
      <path d="m46 84 62 28v45L46 129z" fill="var(--ink)" />
      <path d="m108 112 87-28v46l-87 28z" fill="var(--mid)" />
      <path
        d="m131 117 36-11"
        stroke="var(--ink)"
        strokeWidth="7"
        strokeLinecap="round"
      />
    </>
  ),
  毛毯: (
    <>
      <path d="m45 109 94-39 57 29-92 43z" fill="var(--light)" />
      <path d="m45 109 59 33 92-43v18l-92 43-59-34z" fill="var(--mid)" />
      <path d="m47 102 88-39 59 29-89 41z" fill="var(--mid)" />
      <path
        d="m65 96 60 28m-42-36 61 28m-43-37 62 29"
        stroke="var(--light)"
        strokeWidth="6"
      />
    </>
  ),
};
const tones = [
  ["#e2eee8", "#285e55", "#6d9b8b", "#c4d8bf"],
  ["#f2e8db", "#794d37", "#b77b5e", "#e4bb98"],
  ["#e6e9f1", "#434b68", "#7986a2", "#c8cddd"],
  ["#f1ecd8", "#6b6039", "#ab975c", "#e7d8a9"],
];
export function Art({
  name,
  large = false,
}: {
  name: string;
  large?: boolean;
}) {
  const id = useId();
  const n = Object.keys(art).indexOf(name);
  const [bg, ink, mid, light] = tones[Math.max(n, 0) % 4];
  return (
    <div
      aria-hidden="true"
      className={"product-art" + (large ? " large" : "")}
      style={
        {
          "--paper": bg,
          "--ink": ink,
          "--mid": mid,
          "--light": light,
        } as React.CSSProperties
      }
    >
      <svg viewBox="0 0 240 190">
        <defs>
          <radialGradient id={id}>
            <stop stopColor={ink} stopOpacity=".25" />
            <stop offset="1" stopColor={ink} stopOpacity="0" />
          </radialGradient>
        </defs>
        <ellipse cx="123" cy="164" rx="77" ry="12" fill={`url(#${id})`} />
        <g transform="rotate(-7 120 105)">{art[name] ?? art["收纳盒"]}</g>
      </svg>
    </div>
  );
}
