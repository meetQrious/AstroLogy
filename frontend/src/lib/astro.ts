export type SignInfo = {
  sa: string;
  en: string;
  glyph: string;
  lord: string;
};

export const SIGNS: readonly SignInfo[] = [
  { sa: "Mesha", en: "Aries", glyph: "♈", lord: "Mars" },
  { sa: "Vrishabha", en: "Taurus", glyph: "♉", lord: "Venus" },
  { sa: "Mithuna", en: "Gemini", glyph: "♊", lord: "Mercury" },
  { sa: "Karka", en: "Cancer", glyph: "♋", lord: "Moon" },
  { sa: "Simha", en: "Leo", glyph: "♌", lord: "Sun" },
  { sa: "Kanya", en: "Virgo", glyph: "♍", lord: "Mercury" },
  { sa: "Tula", en: "Libra", glyph: "♎", lord: "Venus" },
  { sa: "Vrishchika", en: "Scorpio", glyph: "♏", lord: "Mars" },
  { sa: "Dhanu", en: "Sagittarius", glyph: "♐", lord: "Jupiter" },
  { sa: "Makara", en: "Capricorn", glyph: "♑", lord: "Saturn" },
  { sa: "Kumbha", en: "Aquarius", glyph: "♒", lord: "Saturn" },
  { sa: "Meena", en: "Pisces", glyph: "♓", lord: "Jupiter" },
];

export const PLANET_META: Record<string, { abbr: string; glyph: string }> = {
  Lagna: { abbr: "Asc", glyph: "↑" },
  Sun: { abbr: "Su", glyph: "☉" },
  Moon: { abbr: "Mo", glyph: "☽" },
  Mars: { abbr: "Ma", glyph: "♂" },
  Mercury: { abbr: "Me", glyph: "☿" },
  Jupiter: { abbr: "Ju", glyph: "♃" },
  Venus: { abbr: "Ve", glyph: "♀" },
  Saturn: { abbr: "Sa", glyph: "♄" },
  Rahu: { abbr: "Ra", glyph: "☊" },
  Ketu: { abbr: "Ke", glyph: "☋" },
};

export const HOUSE_MEANINGS: readonly string[] = [
  "Self, body & temperament",
  "Wealth, speech & family",
  "Courage, siblings & skills",
  "Home, mother & comfort",
  "Children, learning & creativity",
  "Health, service & rivals",
  "Marriage & partnerships",
  "Transformation & hidden matters",
  "Fortune, dharma & teachers",
  "Career & public standing",
  "Gains, friends & wishes",
  "Release, travel abroad & rest",
];

/** Return 1-based SignInfo from 0-based rashi_index (backend) or 1-based sign number. */
export function signByIndex(indexZeroBased: number): SignInfo {
  const idx = ((indexZeroBased % 12) + 12) % 12;
  return SIGNS[idx];
}

export function signByNumber(oneBased: number): SignInfo {
  return signByIndex(oneBased - 1);
}

export function houseOfSign(signOneBased: number, lagnaOneBased: number): number {
  return ((signOneBased - lagnaOneBased + 12) % 12) + 1;
}

export function planetGlyph(name: string): string {
  return PLANET_META[name]?.glyph ?? "✦";
}

export function planetAbbr(name: string): string {
  return PLANET_META[name]?.abbr ?? name.slice(0, 2);
}

/** Deterministic sign index (0..11) from birth date & time for saved profile cards before session loads. */
export function approxLagnaSignFromProfile(
  birthDate: string,
  birthTime: string,
  longitude: number,
): number {
  const parts = birthDate.split("-").map(Number);
  const tParts = birthTime.split(":").map(Number);
  const month = parts[1] || 1;
  const day = parts[2] || 1;
  const hour = (tParts[0] || 0) + (tParts[1] || 0) / 60;
  // Sun advances ~1 sign/month starting Mesha mid-April; Ascendant advances ~1 sign every 2h from sunrise (~6:00).
  const sunApprox = Math.floor((((month - 4 + (day - 14) / 30) % 12) + 12) % 12);
  const hourOffset = Math.floor(((hour - 6 + longitude / 15 - 5.5) / 2 + 12) % 12);
  return ((sunApprox + hourOffset) % 12 + 12) % 12;
}

export interface ParsedPastEvent {
  period: string;
  title: string;
  text: string;
  active: boolean;
}

/** Parse backend past-event strings like "2014–2016 · Rahu/Mercury Antardasha: ..." into structured cards. */
export function parsePastEventItem(raw: string, index: number): ParsedPastEvent {
  const active = /active now/i.test(raw);
  // Pattern 1: "2014–2016 · Rahu/Mercury Antardasha (Active now): Body..."
  const colonIdx = raw.indexOf(":");
  if (colonIdx > 0 && colonIdx < 120) {
    const header = raw.slice(0, colonIdx).trim();
    const body = raw.slice(colonIdx + 1).trim();
    const dotParts = header.split("·").map((s) => s.trim());
    if (dotParts.length >= 2) {
      return {
        period: dotParts[0],
        title: dotParts.slice(1).join(" · "),
        text: body,
        active,
      };
    }
    // Pattern 2: "2014–2016 (Rahu/Mercury Antardasha): Body..."
    const parenMatch = header.match(/^([^(]+)\((.+)\)$/);
    if (parenMatch) {
      return {
        period: parenMatch[1].trim(),
        title: parenMatch[2].trim(),
        text: body,
        active,
      };
    }
    return {
      period: header,
      title: active ? "Current Period" : `Phase ${index + 1}`,
      text: body,
      active,
    };
  }
  return {
    period: `Window ${index + 1}`,
    title: active ? "Active now" : "Chart Signature",
    text: raw,
    active,
  };
}
