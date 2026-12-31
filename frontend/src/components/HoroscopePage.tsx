import { useCallback, useEffect, useRef, useState } from "react";
import {
  Briefcase,
  ChevronDown,
  Clock,
  Heart,
  HeartPulse,
  Sparkles,
  User,
  Wallet,
} from "lucide-react";
import { toast } from "sonner";

import { getHoroscope, getHoroscopeOverview, listBirthProfiles } from "../api/client";
import { SIGNS } from "../lib/astro";
import { cn } from "../lib/utils";
import type {
  BirthProfile,
  CategoryForecast,
  HoroscopeOverviewResponse,
  HoroscopePeriod,
  HoroscopeResponse,
  UserProfile,
} from "../types";
import { AppHeader } from "./astro/AppHeader";
import { CosmicLoader } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";

interface HoroscopePageProps {
  user: UserProfile;
  onLogout: () => void;
}

const PERIOD_TABS: readonly (readonly [HoroscopePeriod, string])[] = [
  ["daily", "Daily"],
  ["weekly", "Weekly"],
  ["monthly", "Monthly"],
  ["yearly", "Yearly"],
];

const DAILY_OFFSETS: readonly (readonly [number, string])[] = [
  [-1, "Yesterday"],
  [0, "Today"],
  [1, "Tomorrow"],
];

function scoreTone(score: number) {
  if (score >= 80) {
    return {
      bar: "bg-emerald-600",
      badge: "border-emerald-600/30 bg-emerald-50 text-emerald-800",
      ring: "stroke-emerald-600",
    };
  }
  if (score >= 65) {
    return {
      bar: "bg-primary",
      badge: "border-primary/35 bg-primary/10 text-primary",
      ring: "stroke-primary",
    };
  }
  return {
    bar: "bg-amber-600",
    badge: "border-amber-600/35 bg-amber-50 text-amber-800",
    ring: "stroke-amber-600",
  };
}

function OverallRing({ score }: { score: number }) {
  const r = 46;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - Math.max(0, Math.min(100, score)) / 100);
  const tone = scoreTone(score);

  return (
    <div className="relative flex size-28 shrink-0 items-center justify-center">
      <svg viewBox="0 0 112 112" className="size-full -rotate-90">
        <circle cx="56" cy="56" r={r} fill="none" strokeWidth="9" className="stroke-border/70" />
        <circle
          cx="56"
          cy="56"
          r={r}
          fill="none"
          strokeWidth="9"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={offset}
          className={cn(tone.ring, "transition-all duration-700 ease-out")}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-display text-3xl leading-none font-semibold text-gold">
          {score}%
        </span>
        <span className="mt-0.5 text-[10px] tracking-wider text-muted-foreground uppercase">
          Outlook
        </span>
      </div>
    </div>
  );
}

function CategoryCard({
  title,
  icon,
  data,
  accentClass,
}: {
  title: string;
  icon: React.ReactNode;
  data: CategoryForecast;
  accentClass: string;
}) {
  const tone = scoreTone(data.score);
  return (
    <GlowCard className="p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <span
            className={cn(
              "flex size-9 items-center justify-center rounded-xl border",
              accentClass,
            )}
          >
            {icon}
          </span>
          <div>
            <h3 className="font-display text-xl leading-none font-semibold text-foreground">
              {title}
            </h3>
            <p className="mt-1 text-xs text-muted-foreground">{data.label}</p>
          </div>
        </div>
        <span className={cn("rounded-full border px-2.5 py-0.5 text-xs font-medium", tone.badge)}>
          {data.score}%
        </span>
      </div>
      <div className="mt-3.5 h-2 w-full overflow-hidden rounded-full bg-border/60">
        <div
          className={cn("h-full rounded-full transition-all duration-700", tone.bar)}
          style={{ width: `${data.score}%` }}
        />
      </div>
      <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{data.summary}</p>
    </GlowCard>
  );
}

export function HoroscopePage({ user, onLogout }: HoroscopePageProps) {
  const [period, setPeriod] = useState<HoroscopePeriod>("daily");
  const [dateOffset, setDateOffset] = useState<number>(0);
  const [selectedSign, setSelectedSign] = useState<number>(0);
  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");

  const [detail, setDetail] = useState<HoroscopeResponse | null>(null);
  const [overview, setOverview] = useState<HoroscopeOverviewResponse | null>(null);
  const [loadingDetail, setLoadingDetail] = useState<boolean>(true);
  const [showTransits, setShowTransits] = useState<boolean>(false);

  // Client-side memory cache so switching tabs/signs never re-hits the server unnecessarily
  const detailCache = useRef<Map<string, HoroscopeResponse>>(new Map());
  const overviewCache = useRef<Map<string, HoroscopeOverviewResponse>>(new Map());
  const topRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    void listBirthProfiles()
      .then((list) => setProfiles(list))
      .catch(() => {
        // Non-fatal; users can still browse all 12 signs directly
      });
  }, []);

  const loadHoroscope = useCallback(
    async (
      targetPeriod: HoroscopePeriod,
      targetOffset: number,
      targetSign: number,
      profileId: string,
    ) => {
      const ovKey = `${targetPeriod}:${targetOffset}`;
      const cachedOv = overviewCache.current.get(ovKey);
      if (cachedOv) {
        setOverview(cachedOv);
      } else {
        void getHoroscopeOverview(targetPeriod, targetOffset)
          .then((ov) => {
            overviewCache.current.set(ovKey, ov);
            setOverview(ov);
          })
          .catch(() => {
            // Non-fatal overview fetch
          });
      }

      const dKey = profileId
        ? `${targetPeriod}:${targetOffset}:p:${profileId}`
        : `${targetPeriod}:${targetOffset}:s:${targetSign}`;
      const cachedDetail = detailCache.current.get(dKey);
      if (cachedDetail) {
        setDetail(cachedDetail);
        if (profileId) setSelectedSign(cachedDetail.rashi_index);
        setLoadingDetail(false);
        return;
      }

      setLoadingDetail(true);
      try {
        const res = await getHoroscope(
          targetPeriod,
          profileId
            ? { profileId, dateOffset: targetOffset }
            : { sign: targetSign, dateOffset: targetOffset },
        );
        detailCache.current.set(dKey, res);
        detailCache.current.set(`${targetPeriod}:${targetOffset}:s:${res.rashi_index}`, res);
        setDetail(res);
        setSelectedSign(res.rashi_index);
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Could not load horoscope.");
      } finally {
        setLoadingDetail(false);
      }
    },
    [],
  );

  useEffect(() => {
    void loadHoroscope(period, dateOffset, selectedSign, selectedProfileId);
  }, [period, dateOffset, selectedSign, selectedProfileId, loadHoroscope]);

  function handlePickSign(idx: number) {
    setSelectedProfileId("");
    setSelectedSign(idx);
    topRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function handlePickPeriod(next: HoroscopePeriod) {
    setPeriod(next);
    if (next !== "daily") setDateOffset(0);
  }

  const pred = detail?.prediction;

  return (
    <div className="min-h-screen pb-16" ref={topRef}>
      <AppHeader email={user.email} onLogout={onLogout} />
      <main className="mx-auto mt-8 max-w-5xl space-y-6 px-4 animate-fade-up">
        {/* Page Heading + Profile Shortcut */}
        <div className="flex flex-col items-center justify-between gap-4 text-center sm:flex-row sm:text-left">
          <div>
            <p className="eyebrow">Vedic Moon Sign (Rashi) · Live Gochar</p>
            <h1 className="mt-1 font-display text-4xl font-semibold text-gold sm:text-5xl">
              Horoscope
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Daily, weekly, monthly, and yearly guidance across all 12 zodiac signs.
            </p>
          </div>
          {profiles.length > 0 && (
            <div className="flex items-center gap-2">
              <User className="size-4 text-primary/75" />
              <select
                value={selectedProfileId}
                onChange={(e) => setSelectedProfileId(e.target.value)}
                aria-label="Select saved profile Moon sign"
                className="field max-w-[210px] py-2 text-sm"
              >
                <option value="">Browse all 12 signs</option>
                {profiles.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}&apos;s Moon Sign
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* 12 Zodiac Sign Picker */}
        <div className="no-scrollbar flex gap-2 overflow-x-auto pb-1 sm:grid sm:grid-cols-6 sm:overflow-visible">
          {SIGNS.map((sign, idx) => {
            const active = selectedSign === idx;
            return (
              <button
                key={sign.sa}
                type="button"
                onClick={() => handlePickSign(idx)}
                className={cn(
                  "flex shrink-0 cursor-pointer items-center gap-2 rounded-2xl border px-3 py-2 text-left transition-all duration-200",
                  active
                    ? "border-primary bg-primary text-primary-foreground shadow-[var(--shadow-gold)]"
                    : "border-border bg-card/85 text-foreground hover:border-primary/45 hover:bg-primary/5",
                )}
              >
                <span className="font-display text-2xl leading-none">{`${sign.glyph}\uFE0E`}</span>
                <span className="min-w-0">
                  <span className="block truncate text-xs font-semibold leading-tight">
                    {sign.en}
                  </span>
                  <span
                    className={cn(
                      "block truncate text-[10px]",
                      active ? "text-primary-foreground/80" : "text-muted-foreground",
                    )}
                  >
                    {sign.sa}
                  </span>
                </span>
              </button>
            );
          })}
        </div>

        {/* Timeframe Switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div
            role="tablist"
            aria-label="Horoscope timeframe"
            className="inline-flex rounded-full border border-border bg-card p-1 shadow-[var(--shadow-soft)]"
          >
            {PERIOD_TABS.map(([key, label]) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={period === key}
                onClick={() => handlePickPeriod(key)}
                className={cn(
                  "cursor-pointer rounded-full px-4 py-1.5 text-sm transition-all",
                  period === key
                    ? "bg-primary font-medium text-primary-foreground shadow-[0_0_16px_-4px_var(--primary)]"
                    : "text-muted-foreground hover:text-primary",
                )}
              >
                {label}
              </button>
            ))}
          </div>

          {period === "daily" && (
            <div className="inline-flex rounded-full border border-border bg-card p-1 text-xs">
              {DAILY_OFFSETS.map(([offset, label]) => (
                <button
                  key={offset}
                  type="button"
                  onClick={() => setDateOffset(offset)}
                  className={cn(
                    "cursor-pointer rounded-full px-3 py-1 transition-colors",
                    dateOffset === offset
                      ? "bg-primary/15 font-medium text-primary"
                      : "text-muted-foreground hover:text-primary",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Main Horoscope Forecast */}
        {loadingDetail && !detail ? (
          <div className="flex min-h-[38vh] items-center justify-center">
            <CosmicLoader compact label="Reading current planetary transits" />
          </div>
        ) : detail && pred ? (
          <div className={cn("space-y-6 transition-opacity", loadingDetail && "opacity-60")}>
            {/* Hero Summary + Lucky Details */}
            <GlowCard className="p-6 sm:p-8">
              <div className="flex flex-col items-center gap-6 md:flex-row md:items-start">
                <OverallRing score={pred.overall_score} />
                <div className="min-w-0 flex-1 text-center md:text-left">
                  <div className="mb-2 flex flex-wrap items-center justify-center gap-2 md:justify-start">
                    <span className="eyebrow">{detail.date_label}</span>
                    <span className="rounded-full border border-border bg-muted/60 px-2.5 py-0.5 text-[11px] font-medium text-foreground">
                      {pred.lucky.mood}
                    </span>
                    <span className="rounded-full border border-border px-2.5 py-0.5 text-[11px] text-muted-foreground">
                      {pred.generated_by === "gemini" ? "Gemini AI" : "Built-in Engine"}
                    </span>
                    {pred.special_flags?.map((flag) => {
                      const isCaution =
                        /chandrashtama|sade sati|dhaiya|ashtama/i.test(flag);
                      return (
                        <span
                          key={flag}
                          className={cn(
                            "rounded-full border px-2.5 py-0.5 text-[11px] font-medium",
                            isCaution
                              ? "border-amber-600/35 bg-amber-50 text-amber-800"
                              : "border-emerald-600/30 bg-emerald-50 text-emerald-800",
                          )}
                        >
                          {flag}
                        </span>
                      );
                    })}
                  </div>
                  <h2 className="font-display text-3xl font-semibold text-gold sm:text-4xl">
                    {pred.headline}
                  </h2>
                  <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
                    {pred.overview}
                  </p>

                  {/* Lucky Pills Row */}
                  <div className="mt-5 grid grid-cols-2 gap-2.5 sm:grid-cols-4">
                    <div className="rounded-xl border border-border bg-muted/45 px-3 py-2.5 text-left">
                      <span className="block text-[10px] tracking-wider text-muted-foreground uppercase">
                        Lucky Number
                      </span>
                      <span className="mt-0.5 block font-display text-2xl leading-none font-semibold text-foreground">
                        {pred.lucky.number}
                      </span>
                    </div>
                    <div className="rounded-xl border border-border bg-muted/45 px-3 py-2.5 text-left">
                      <span className="block text-[10px] tracking-wider text-muted-foreground uppercase">
                        Lucky Color
                      </span>
                      <span className="mt-1 flex items-center gap-2 text-sm font-medium text-foreground">
                        <span
                          className="size-4 shrink-0 rounded-full border border-black/10"
                          style={{ backgroundColor: pred.lucky.color_hex }}
                        />
                        <span className="truncate">{pred.lucky.color_name}</span>
                      </span>
                    </div>
                    <div className="rounded-xl border border-border bg-muted/45 px-3 py-2.5 text-left">
                      <span className="block text-[10px] tracking-wider text-muted-foreground uppercase">
                        Ruling Planet
                      </span>
                      <span className="mt-1 block text-sm font-medium text-foreground">
                        {pred.lucky.ruling_planet}
                      </span>
                    </div>
                    <div className="rounded-xl border border-border bg-muted/45 px-3 py-2.5 text-left">
                      <span className="flex items-center gap-1 text-[10px] tracking-wider text-muted-foreground uppercase">
                        <Clock className="size-3" /> Best Time
                      </span>
                      <span className="mt-1 block text-xs font-medium text-foreground">
                        {pred.lucky.auspicious_time}
                      </span>
                    </div>
                  </div>
                </div>
              </div>

              {pred.fallback_reason && (
                <p className="mt-4 rounded-xl border border-amber-600/30 bg-amber-50 px-4 py-2 text-xs text-amber-900">
                  {pred.fallback_reason}
                </p>
              )}
            </GlowCard>

            {/* 4 Life Area Cards */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <CategoryCard
                title="Love & Relationships"
                icon={<Heart className="size-4 text-rose-700" />}
                accentClass="border-rose-600/25 bg-rose-50"
                data={pred.love}
              />
              <CategoryCard
                title="Career & Work"
                icon={<Briefcase className="size-4 text-primary" />}
                accentClass="border-primary/25 bg-primary/10"
                data={pred.career}
              />
              <CategoryCard
                title="Health & Wellness"
                icon={<HeartPulse className="size-4 text-emerald-700" />}
                accentClass="border-emerald-600/25 bg-emerald-50"
                data={pred.health}
              />
              <CategoryCard
                title="Finance & Money"
                icon={<Wallet className="size-4 text-amber-800" />}
                accentClass="border-amber-600/25 bg-amber-50"
                data={pred.finance}
              />
            </div>

            {/* Tip + Remedy */}
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div className="rounded-2xl border border-primary/25 bg-primary/5 p-5">
                <p className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-primary uppercase">
                  <Sparkles className="size-3.5" /> Quick Tip
                </p>
                <p className="mt-2 text-sm leading-relaxed text-foreground">{pred.tip_of_period}</p>
              </div>
              <div className="rounded-2xl border border-emerald-600/25 bg-emerald-50/75 p-5">
                <p className="text-xs font-medium tracking-wider text-emerald-800 uppercase">
                  Simple Vedic Remedy
                </p>
                <p className="mt-2 text-sm leading-relaxed text-foreground">{pred.remedy}</p>
              </div>
            </div>

            {/* Collapsible Gochar Transits */}
            <div className="rounded-2xl border border-border bg-card/75 px-5 py-3">
              <button
                type="button"
                onClick={() => setShowTransits((v) => !v)}
                className="flex w-full cursor-pointer items-center justify-between text-xs font-medium text-muted-foreground hover:text-primary"
              >
                <span>
                  See planetary transits behind {detail.english_name}&apos;s forecast (Gochar ·{" "}
                  {detail.ayanamsa})
                </span>
                <ChevronDown
                  className={cn("size-4 transition-transform", showTransits && "rotate-180")}
                />
              </button>
              {showTransits && (
                <div className="mt-3 space-y-3 border-t border-border/60 pt-3">
                  {pred.basis_notes && pred.basis_notes.length > 0 && (
                    <ul className="space-y-1 rounded-xl border border-primary/20 bg-primary/5 px-3.5 py-2.5 text-xs leading-relaxed text-foreground">
                      {pred.basis_notes.map((note) => (
                        <li key={note} className="flex gap-2">
                          <span className="text-primary">•</span>
                          <span>{note}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                  <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 md:grid-cols-5">
                    {detail.transits.map((t) => (
                      <div
                        key={t.planet}
                        className="rounded-xl border border-border bg-muted/45 px-3 py-2 text-xs"
                      >
                        <span className="font-medium text-foreground">
                          {t.planet}
                          {t.retrograde ? " (R)" : ""}
                        </span>
                        <span className="block text-muted-foreground">
                          House {t.house_from_sign} · {t.sign_name.split(" ")[0]}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ) : null}

        {/* All 12 Zodiac Signs Overview Grid */}
        {overview && (
          <section className="space-y-4 pt-2">
            <div className="flex flex-wrap items-end justify-between gap-2">
              <div>
                <p className="eyebrow">All 12 Zodiac Signs</p>
                <h2 className="mt-1 font-display text-3xl font-semibold text-foreground">
                  {overview.period_type.charAt(0).toUpperCase() + overview.period_type.slice(1)}{" "}
                  Snapshot
                </h2>
              </div>
              <span className="text-xs text-muted-foreground">{overview.date_label}</span>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {overview.signs.map((card) => {
                const glyph = SIGNS[card.rashi_index]?.glyph ?? "✦";
                const tone = scoreTone(card.overall_score);
                const isSelected = card.rashi_index === selectedSign;
                return (
                  <button
                    key={card.rashi_index}
                    type="button"
                    onClick={() => handlePickSign(card.rashi_index)}
                    className={cn(
                      "cursor-pointer rounded-2xl border p-4 text-left transition-all hover:-translate-y-0.5 hover:shadow-[var(--shadow-soft)]",
                      isSelected
                        ? "border-primary bg-primary/5"
                        : "border-border bg-card/85 hover:border-primary/40",
                    )}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2.5">
                        <span className="font-display text-3xl leading-none text-primary">
                          {`${glyph}\uFE0E`}
                        </span>
                        <div>
                          <p className="font-medium text-foreground">{card.english_name}</p>
                          <p className="text-[11px] text-muted-foreground">{card.sanskrit_name}</p>
                        </div>
                      </div>
                      <span
                        className={cn(
                          "rounded-full border px-2 py-0.5 text-xs font-medium",
                          tone.badge,
                        )}
                      >
                        {card.overall_score}%
                      </span>
                    </div>

                    <p className="mt-2.5 line-clamp-2 text-xs leading-relaxed text-muted-foreground">
                      {card.headline}
                    </p>

                    <div className="mt-3 flex items-center justify-between border-t border-border/60 pt-2.5 text-[11px] text-muted-foreground">
                      <span className="flex items-center gap-1.5">
                        <span
                          className="size-3 rounded-full border border-black/10"
                          style={{ backgroundColor: card.lucky_color_hex }}
                        />
                        {card.lucky_color}
                      </span>
                      <span className="font-medium text-foreground">Lucky #{card.lucky_number}</span>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
