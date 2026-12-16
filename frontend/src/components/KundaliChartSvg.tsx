import type { HouseInfo } from "../types";

export type ChartStyle = "north" | "south";

interface KundaliChartSvgProps {
  houses: HouseInfo[];
  style: ChartStyle;
  title: string;
}

const PLANET_ABBR: Record<string, string> = {
  Sun: "Su",
  Moon: "Mo",
  Mars: "Ma",
  Mercury: "Me",
  Jupiter: "Ju",
  Venus: "Ve",
  Saturn: "Sa",
  Rahu: "Ra",
  Ketu: "Ke",
};

function formatPlanetLabel(raw: string): string {
  const retro = raw.endsWith("*");
  const base = retro ? raw.slice(0, -1) : raw;
  const abbr = PLANET_ABBR[base] ?? base.slice(0, 2);
  return retro ? `${abbr}*` : abbr;
}

// North Indian chart house centers (houses 1..12) on a 360x360 grid
const NORTH_CENTERS: Record<number, { x: number; y: number; signY: number }> = {
  1: { x: 180, y: 92, signY: 54 },
  2: { x: 90, y: 42, signY: 22 },
  3: { x: 42, y: 92, signY: 66 },
  4: { x: 90, y: 182, signY: 148 },
  5: { x: 42, y: 272, signY: 244 },
  6: { x: 90, y: 320, signY: 300 },
  7: { x: 180, y: 272, signY: 238 },
  8: { x: 270, y: 320, signY: 300 },
  9: { x: 318, y: 272, signY: 244 },
  10: { x: 270, y: 182, signY: 148 },
  11: { x: 318, y: 92, signY: 66 },
  12: { x: 270, y: 42, signY: 22 },
};

// South Indian chart fixed sign boxes (rashi_index 0..11) on a 4x4 360x360 grid
const SOUTH_BOXES: Array<{ col: number; row: number; short: string }> = [
  { col: 1, row: 0, short: "Ari" },
  { col: 2, row: 0, short: "Tau" },
  { col: 3, row: 0, short: "Gem" },
  { col: 3, row: 1, short: "Can" },
  { col: 3, row: 2, short: "Leo" },
  { col: 3, row: 3, short: "Vir" },
  { col: 2, row: 3, short: "Lib" },
  { col: 1, row: 3, short: "Sco" },
  { col: 0, row: 3, short: "Sag" },
  { col: 0, row: 2, short: "Cap" },
  { col: 0, row: 1, short: "Aqu" },
  { col: 0, row: 0, short: "Pis" },
];

export function KundaliChartSvg({ houses, style, title }: KundaliChartSvgProps) {
  if (style === "north") {
    return (
      <svg
        viewBox="0 0 360 360"
        className="kundali-svg"
        role="img"
        aria-label={`North Indian ${title}`}
      >
        <rect
          x="4"
          y="4"
          width="352"
          height="352"
          rx="8"
          fill="#101522"
          stroke="#475569"
          strokeWidth="1.5"
        />
        <line x1="4" y1="4" x2="356" y2="356" stroke="#334155" strokeWidth="1.2" />
        <line x1="356" y1="4" x2="4" y2="356" stroke="#334155" strokeWidth="1.2" />
        <polygon
          points="180,4 356,180 180,356 4,180"
          fill="none"
          stroke="#6366f1"
          strokeWidth="1.3"
        />

        {houses.map((house) => {
          const pos = NORTH_CENTERS[house.house_number];
          const signNum = house.rashi_index + 1;
          const labels = house.planets.map(formatPlanetLabel);
          const line1 = labels.slice(0, 3).join(" ");
          const line2 = labels.slice(3, 6).join(" ");
          return (
            <g key={house.house_number}>
              <text
                x={pos.x}
                y={pos.signY}
                textAnchor="middle"
                fill="#818cf8"
                fontSize="11"
                fontWeight="600"
              >
                {house.house_number === 1 ? `Asc (${signNum})` : signNum}
              </text>
              {line1 && (
                <text
                  x={pos.x}
                  y={pos.y}
                  textAnchor="middle"
                  fill="#f1f5f9"
                  fontSize="12"
                  fontWeight="600"
                >
                  {line1}
                </text>
              )}
              {line2 && (
                <text
                  x={pos.x}
                  y={pos.y + 15}
                  textAnchor="middle"
                  fill="#cbd5e1"
                  fontSize="11"
                  fontWeight="600"
                >
                  {line2}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    );
  }

  const byRashi = new Map<number, HouseInfo>(houses.map((h) => [h.rashi_index, h]));
  const cell = 88;
  const pad = 4;

  return (
    <svg
      viewBox="0 0 360 360"
      className="kundali-svg"
      role="img"
      aria-label={`South Indian ${title}`}
    >
      <rect
        x={pad}
        y={pad}
        width={cell * 4}
        height={cell * 4}
        rx="8"
        fill="#101522"
        stroke="#475569"
        strokeWidth="1.5"
      />
      {SOUTH_BOXES.map((box, rashiIndex) => {
        const x = pad + box.col * cell;
        const y = pad + box.row * cell;
        const info = byRashi.get(rashiIndex);
        const isLagna = info?.house_number === 1;
        const labels = (info?.planets ?? []).map(formatPlanetLabel);
        const line1 = labels.slice(0, 3).join(" ");
        const line2 = labels.slice(3, 6).join(" ");

        return (
          <g key={rashiIndex}>
            <rect
              x={x}
              y={y}
              width={cell}
              height={cell}
              fill={isLagna ? "rgba(99, 102, 241, 0.14)" : "transparent"}
              stroke="#334155"
              strokeWidth="1.2"
            />
            {isLagna && (
              <line x1={x} y1={y + 16} x2={x + 16} y2={y} stroke="#818cf8" strokeWidth="1.5" />
            )}
            <text x={x + 6} y={y + 15} fill="#94a3b8" fontSize="10" fontWeight="600">
              {box.short}
              {isLagna ? " · Asc" : ""}
            </text>
            {line1 && (
              <text
                x={x + cell / 2}
                y={y + 44}
                textAnchor="middle"
                fill="#f1f5f9"
                fontSize="12"
                fontWeight="600"
              >
                {line1}
              </text>
            )}
            {line2 && (
              <text
                x={x + cell / 2}
                y={y + 60}
                textAnchor="middle"
                fill="#cbd5e1"
                fontSize="11"
                fontWeight="600"
              >
                {line2}
              </text>
            )}
          </g>
        );
      })}
      <text
        x="180"
        y="174"
        textAnchor="middle"
        fill="#a5b4fc"
        fontSize="14"
        fontWeight="700"
      >
        {title}
      </text>
      <text x="180" y="194" textAnchor="middle" fill="#94a3b8" fontSize="11">
        South Indian Chart
      </text>
    </svg>
  );
}
