import { SIGNS } from "../../lib/astro";
import { cn } from "../../lib/utils";

/** Slowly turning zodiac ring; the inner star turns the other way. */
export function ZodiacWheel({ className }: { className?: string }) {
  const pt = (r: number, deg: number) => {
    const a = ((deg - 90) * Math.PI) / 180;
    return [200 + r * Math.cos(a), 200 + r * Math.sin(a)] as const;
  };
  const star = Array.from({ length: 12 }, (_, i) => pt(118, i * 150).join(",")).join(" ");

  return (
    <svg viewBox="0 0 400 400" aria-hidden className={cn("text-primary", className)}>
      <g className="origin-center animate-spin-slow" style={{ transformBox: "fill-box" }}>
        <circle cx="200" cy="200" r="196" fill="none" stroke="currentColor" strokeOpacity="0.5" />
        <circle cx="200" cy="200" r="150" fill="none" stroke="currentColor" strokeOpacity="0.35" />
        <circle
          cx="200"
          cy="200"
          r="190"
          fill="none"
          stroke="currentColor"
          strokeOpacity="0.25"
          strokeDasharray="1 7"
        />
        {SIGNS.map((s, i) => {
          const [x1, y1] = pt(150, i * 30);
          const [x2, y2] = pt(196, i * 30);
          const [gx, gy] = pt(173, i * 30 + 15);
          return (
            <g key={s.en}>
              <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="currentColor" strokeOpacity="0.35" />
              <text
                x={gx}
                y={gy}
                textAnchor="middle"
                dominantBaseline="central"
                fontSize="22"
                fill="currentColor"
                transform={`rotate(${i * 30 + 15} ${gx} ${gy})`}
              >
                {`${s.glyph}\uFE0E`}
              </text>
            </g>
          );
        })}
      </g>
      <g className="origin-center animate-spin-rev" style={{ transformBox: "fill-box" }}>
        <circle cx="200" cy="200" r="118" fill="none" stroke="currentColor" strokeOpacity="0.25" />
        <polygon points={star} fill="none" stroke="currentColor" strokeOpacity="0.4" />
      </g>
      <circle cx="200" cy="200" r="34" fill="currentColor" fillOpacity="0.12" />
      <circle cx="200" cy="200" r="14" fill="currentColor" />
    </svg>
  );
}
