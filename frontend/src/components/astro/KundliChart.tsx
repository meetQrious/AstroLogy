import { HOUSE_MEANINGS, houseOfSign, signByNumber } from "../../lib/astro";
import { cn } from "../../lib/utils";

export type ChartPlanet = {
  abbr: string;
  name: string;
  sign: number; // 1..12
  retro: boolean;
};

type Props = {
  variant: "north" | "south";
  lagnaSign: number; // 1..12
  planets: ChartPlanet[];
  title: string;
  activeSign: number | null;
  onActiveSign: (sign: number | null) => void;
};

// North Indian layout: house 1 is the top diamond, houses run anticlockwise.
const NORTH: readonly { points: string; cx: number; cy: number }[] = [
  { points: "200,0 100,100 200,200 300,100", cx: 200, cy: 100 },
  { points: "0,0 200,0 100,100", cx: 100, cy: 42 },
  { points: "0,0 100,100 0,200", cx: 42, cy: 100 },
  { points: "0,200 100,100 200,200 100,300", cx: 100, cy: 200 },
  { points: "0,200 100,300 0,400", cx: 42, cy: 300 },
  { points: "0,400 100,300 200,400", cx: 100, cy: 358 },
  { points: "200,400 100,300 200,200 300,300", cx: 200, cy: 300 },
  { points: "200,400 300,300 400,400", cx: 300, cy: 358 },
  { points: "400,400 300,300 400,200", cx: 358, cy: 300 },
  { points: "400,200 300,300 200,200 300,100", cx: 300, cy: 200 },
  { points: "400,200 300,100 400,0", cx: 358, cy: 100 },
  { points: "400,0 300,100 200,0", cx: 300, cy: 42 },
];

// South Indian layout: signs are fixed, Meena top-left, running clockwise.
const SOUTH: readonly (readonly [number, number])[] = [
  [1, 0], [2, 0], [3, 0], [3, 1], [3, 2], [3, 3], [2, 3], [1, 3], [0, 3], [0, 2], [0, 1], [0, 0],
];

export function KundliChart({ variant, lagnaSign, planets, title, activeSign, onActiveSign }: Props) {
  const inSign = (sign: number) => planets.filter((p) => p.sign === sign);
  const cells = Array.from({ length: 12 }, (_, i) => {
    if (variant === "north") {
      const sign = ((lagnaSign + i - 1) % 12) + 1;
      const n = NORTH[i];
      return { sign, house: i + 1, points: n.points, cx: n.cx, cy: n.cy };
    }
    const sign = i + 1;
    const [col, row] = SOUTH[i];
    const x = col * 100;
    const y = row * 100;
    return {
      sign,
      house: houseOfSign(sign, lagnaSign),
      points: `${x},${y} ${x + 100},${y} ${x + 100},${y + 100} ${x},${y + 100}`,
      cx: x + 50,
      cy: y + 50,
    };
  });
  const active = cells.find((c) => c.sign === activeSign);

  return (
    <div>
      <svg
        viewBox="-4 -4 408 408"
        className="mx-auto w-full max-w-md"
        role="img"
        aria-label={`${title} chart, ${signByNumber(lagnaSign).sa} Lagna`}
        onMouseLeave={() => onActiveSign(null)}
      >
        <defs>
          <radialGradient id="house-glow">
            <stop offset="0%" stopColor="var(--primary)" stopOpacity="0.45" />
            <stop offset="100%" stopColor="var(--primary)" stopOpacity="0.06" />
          </radialGradient>
        </defs>
        {cells.map((c, i) => {
          const here = inSign(c.sign);
          const isActive = c.sign === activeSign;
          const rows = [here.slice(0, 3), here.slice(3, 6), here.slice(6)].filter((r) => r.length);
          return (
            <g
              key={c.sign}
              className="cursor-pointer"
              tabIndex={0}
              aria-label={`House ${c.house}, ${signByNumber(c.sign).sa}`}
              onMouseEnter={() => onActiveSign(c.sign)}
              onFocus={() => onActiveSign(c.sign)}
              onBlur={() => onActiveSign(null)}
            >
              <polygon
                points={c.points}
                pathLength={1}
                strokeDasharray={1}
                style={{ animationDelay: `${i * 60}ms` }}
                className={cn(
                  "animate-draw stroke-primary/60 transition-[fill,stroke-width] duration-300 outline-none",
                  isActive ? "stroke-primary [stroke-width:2.5]" : "[stroke-width:1.2]",
                )}
                fill={isActive ? "url(#house-glow)" : "transparent"}
              />
              <text
                x={c.cx}
                y={c.cy - (rows.length ? 16 : 0)}
                textAnchor="middle"
                dominantBaseline="central"
                className={cn("text-[12px] transition-colors", isActive ? "fill-primary" : "fill-nebula")}
              >
                {variant === "north"
                  ? c.house === 1
                    ? `Asc · ${c.sign}`
                    : c.sign
                  : `${signByNumber(c.sign).en.slice(0, 3)}${c.house === 1 ? " · Asc" : ""}`}
              </text>
              {rows.map((row, r) => (
                <text
                  key={r}
                  x={c.cx}
                  y={c.cy + 2 + r * 15}
                  textAnchor="middle"
                  dominantBaseline="central"
                  style={{ animationDelay: `${700 + i * 45}ms`, transformBox: "fill-box" }}
                  className="origin-center animate-pop fill-foreground text-[13px] font-medium"
                >
                  {row.map((p) => `${p.abbr}${p.retro ? "*" : ""}`).join(" ")}
                </text>
              ))}
            </g>
          );
        })}
        {variant === "south" && (
          <text
            x="200"
            y="200"
            textAnchor="middle"
            dominantBaseline="central"
            className="fill-primary font-display text-[26px]"
          >
            {title}
          </text>
        )}
      </svg>
      <p className="mt-3 min-h-10 text-center text-sm text-muted-foreground" aria-live="polite">
        {active ? (
          <>
            <span className="text-primary">House {active.house}</span> · {signByNumber(active.sign).glyph}
            {"\uFE0E"} {signByNumber(active.sign).sa} ({signByNumber(active.sign).en}) ·{" "}
            {HOUSE_MEANINGS[active.house - 1]}
          </>
        ) : (
          "Hover a house to see what it governs. * marks a retrograde planet."
        )}
      </p>
    </div>
  );
}
