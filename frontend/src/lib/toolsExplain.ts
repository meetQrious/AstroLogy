import type { DoshaItem, SaturnPhaseKind } from "../types";

/** Plain-English life area for each Vedic house (1..12). */
export const HOUSE_LIFE_AREA: Record<number, string> = {
  1: "Self, energy & health",
  2: "Money, savings & family",
  3: "Skills, courage & siblings",
  4: "Home, peace & property",
  5: "Studies, creativity & love",
  6: "Work routine, fitness & debts",
  7: "Marriage & partnerships",
  8: "Sudden changes & deep growth",
  9: "Luck, mentors & higher learning",
  10: "Career, status & reputation",
  11: "Income, goals & friendships",
  12: "Rest, savings & foreign travel",
};

/** Short, friendly 1-sentence tooltips for technical terms. */
export const TERM_GLOSSARY = {
  sadeSati:
    "A 7.5-year phase when Saturn travels near your birth Moon sign. It teaches patience, discipline, and long-term maturity.",
  dhaiya:
    "A shorter 2.5-year Saturn check-in phase (4th or 8th from your Moon) that nudges home balance or careful planning.",
  doubleTransit:
    "When both Jupiter (growth) and Saturn (effort) spotlight the same life area — major milestones often happen here.",
  retrograde:
    "From Earth, the planet appears to move backward. In astrology, this signals a time to review, refine, and rethink.",
  dosha:
    "A stress pattern in a birth chart — not a curse. It simply highlights habits worth balancing for smoother results.",
  yoga:
    "A supportive combination of planets that gives natural strengths, luck, or resilience in specific areas of life.",
  cancelled:
    "Other protective planets in your chart cancel or strongly soften this pattern, so its impact is minimal.",
  moolank:
    "Your Driver number (from your birth day). Shows your core personality, instincts, and how you naturally act.",
  bhagyank:
    "Your Conductor / Life Path number (from your full birth date). Shows the direction your life grows toward.",
  personalYear:
    "The yearly theme for your current calendar year — highlights what energy works best for you this year.",
  kua:
    "A Feng Shui birth-year number used to complete the Lo Shu Grid and understand supportive personal direction.",
  loShu:
    "A classic 3×3 energy map built from the digits of your birth date. Repeated digits show strengths; empty boxes show lessons.",
  chaldean:
    "The traditional sound-vibration name system (primary score used in Vedic numerology).",
  pythagorean:
    "The modern A–Z letter numbering system (shown alongside Chaldean for cross-checking).",
} as const;

export const SADE_SATI_ACTIONS: Record<
  SaturnPhaseKind | "none",
  { doList: string[]; avoidList: string[]; headline: string }
> = {
  rising: {
    headline: "Preparation & decluttering phase — build strong habits early.",
    doList: [
      "Track spending closely and build a steady emergency fund",
      "Prioritize sleep, calm routines, and clearing pending tasks",
    ],
    avoidList: [
      "Big impulsive loans or risky get-rich-quick bets",
      "Ignoring burnout or pushing past physical limits",
    ],
  },
  peak: {
    headline: "The main test & growth window — patience pays off hugely.",
    doList: [
      "Stay consistent with honest work, health checkups, and calm boundaries",
      "Take decisions slowly and lean on trusted mentors or family",
    ],
    avoidList: [
      "Reacting emotionally during work or family disagreements",
      "Switching careers or relationships purely out of frustration",
    ],
  },
  setting: {
    headline: "Wrap-up & reward phase — lessons turn into real stability.",
    doList: [
      "Speak thoughtfully with family and organize long-term savings",
      "Finish projects you started over the last few years",
    ],
    avoidList: [
      "Harsh words in close conversations",
      "Complacency right before the finish line",
    ],
  },
  dhaiya_4: {
    headline: "A 2.5-year nudge to balance work ambition with peace at home.",
    doList: [
      "Spend intentional time on home comfort, family, and work–life balance",
      "Review property or vehicle decisions carefully before signing",
    ],
    avoidList: [
      "Carrying office stress straight into home life",
      "Rushing major real-estate or job changes without a backup plan",
    ],
  },
  dhaiya_8: {
    headline: "A 2.5-year careful-planning phase — slow and steady wins.",
    doList: [
      "Keep health routines regular and drive/travel mindfully",
      "Double-check legal, tax, and financial paperwork",
    ],
    avoidList: [
      "Shortcuts, shady deals, or high-leverage speculation",
      "Bottling up stress instead of talking it through",
    ],
  },
  none: {
    headline: "Smooth sailing from Saturn — a supportive window to grow.",
    doList: [
      "Use this lighter period to learn new skills and launch long-term goals",
      "Build savings and healthy habits while energy feels steady",
    ],
    avoidList: [
      "Taking good timing for granted or procrastinating on important plans",
      "Overcommitting to too many goals at once",
    ],
  },
};

export const DOSHA_PLAIN_IMPACT: Record<string, string> = {
  mangal: "Patience in close relationships, communication tone & marriage timing",
  kaal_sarp: "Intense drive, occasional sudden ups & downs, and needing steady routines",
  pitra: "Respecting elders, patience with authority figures & family responsibilities",
  guru_chandal: "Independent beliefs, big ambition & choosing mentors wisely",
  kemadruma: "Emotional self-reliance and building a supportive inner circle",
  grahan: "Mental clarity, confidence under stress & steady sleep habits",
};

export function doshaHumanStatus(d: DoshaItem): string {
  if (!d.present) return "Not in your chart";
  if (d.cancelled) return "Balanced out (safe)";
  if (d.severity === "low") return "Mild pattern";
  if (d.severity === "high") return "Active — worth balancing";
  return "Moderate — easy to balance";
}

export const YOGA_CATEGORY_HELP: Record<string, string> = {
  wisdom: "Supports smart judgment, respect, teaching & inner calm",
  career: "Supports speaking, studies, leadership & career progress",
  wealth: "Supports financial initiative, savings & asset growth",
  power: "Supports courage, discipline, command & steady success",
  resilience: "Turns early obstacles into long-term breakthroughs",
};

export const LO_SHU_CELL_META: Record<
  number,
  { tag: string; area: string; singleTip: string; repeatedTip: string }
> = {
  1: {
    tag: "Career",
    area: "Communication & self-expression",
    singleTip: "You express yourself clearly and stay adaptable in conversations.",
    repeatedTip: "Strong communicator — watch out for overthinking before acting.",
  },
  2: {
    tag: "Heart",
    area: "Empathy, intuition & partnerships",
    singleTip: "Naturally caring and sensitive to other people's feelings.",
    repeatedTip: "Deeply intuitive — protect your peace so others' moods don't drain you.",
  },
  3: {
    tag: "Wisdom",
    area: "Planning, learning & imagination",
    singleTip: "Balanced curiosity and steady mental growth.",
    repeatedTip: "Very creative mind — turn ideas into written checklists so they ship.",
  },
  4: {
    tag: "Money",
    area: "Discipline, wealth & practical order",
    singleTip: "Good sense of organization and grounded money habits.",
    repeatedTip: "Super methodical — remember to stay flexible when plans shift.",
  },
  5: {
    tag: "Balance",
    area: "Stability, adaptability & center",
    singleTip: "Acts as a natural bridge — helps you bounce back from change.",
    repeatedTip: "Very versatile and energetic — channel it into focused goals.",
  },
  6: {
    tag: "Support",
    area: "Home harmony, mentors & travel",
    singleTip: "Attracts helpful people and appreciates comfort & quality.",
    repeatedTip: "Very protective and generous — set healthy boundaries with family duties.",
  },
  7: {
    tag: "Insight",
    area: "Trust, research & spiritual reflection",
    singleTip: "Learns deeply from real-life experience and inner reflection.",
    repeatedTip: "Strong analytical instinct — balance caution with trusting good people.",
  },
  8: {
    tag: "Focus",
    area: "Patience, detail & steady finance",
    singleTip: "Handles responsibility well with a practical, realistic outlook.",
    repeatedTip: "Intensely driven and detail-focused — take regular breaks to stay light.",
  },
  9: {
    tag: "Fame",
    area: "Ambition, energy & recognition",
    singleTip: "Warm, idealistic, and motivated to make a meaningful mark.",
    repeatedTip: "High drive and visibility — pair passion with calm patience.",
  },
};

export const PLANE_PLAIN_LABELS: Record<string, string> = {
  mental: "Memory & Thinking",
  emotional: "Heart & Intuition",
  practical: "Getting Things Done",
  thought: "Planning & Ideas",
  will: "Determination & Grit",
  action: "Taking Quick Action",
  golden: "Success & Leadership (Golden Yog)",
  silver: "Property & Stability (Silver Yog)",
};

/** Compute human-readable time remaining until an ISO YYYY-MM-DD end date. */
export function formatTimeRemaining(endIso: string, asOfIso: string): string {
  const end = new Date(`${endIso}T00:00:00`);
  const now = new Date(`${asOfIso}T00:00:00`);
  const diffDays = Math.round((end.getTime() - now.getTime()) / (1000 * 60 * 60 * 24));
  if (diffDays <= 0) return "Ending now";
  if (diffDays < 45) return `${diffDays} days left`;
  const months = Math.round(diffDays / 30.44);
  if (months < 18) return `${months} month${months === 1 ? "" : "s"} left`;
  const years = (months / 12).toFixed(1).replace(/\.0$/, "");
  return `About ${years} years left`;
}

/** Percentage (0..100) elapsed between start and end relative to asOf date. */
export function phaseProgressPercent(startIso: string, endIso: string, asOfIso: string): number {
  const start = new Date(`${startIso}T00:00:00`).getTime();
  const end = new Date(`${endIso}T00:00:00`).getTime();
  const now = new Date(`${asOfIso}T00:00:00`).getTime();
  if (end <= start) return 100;
  return Math.max(0, Math.min(100, Math.round(((now - start) / (end - start)) * 100)));
}
