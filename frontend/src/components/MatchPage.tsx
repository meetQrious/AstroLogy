import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  Heart,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import {
  createKundaliMatch,
  deleteKundaliMatch,
  getKundaliMatch,
  listBirthProfiles,
  listKundaliMatches,
  refreshKundaliMatch,
  searchPlaces,
} from "../api/client";
import { planetAbbr } from "../lib/astro";
import { cn } from "../lib/utils";
import type {
  BirthProfile,
  KundaliChartData,
  KundaliMatchListItem,
  KundaliMatchResponse,
  MatchPersonInput,
  PlaceCandidate,
  UserProfile,
} from "../types";
import { AppHeader } from "./astro/AppHeader";
import { CosmicLoader, OrbitSpinner } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";
import { type ChartPlanet, KundliChart } from "./astro/KundliChart";

interface MatchPageProps {
  user: UserProfile;
  onLogout: () => void;
}

interface PartnerDraft {
  profileId: string;
  name: string;
  birthDate: string;
  birthTime: string;
  placeName: string;
  latitude: string;
  longitude: string;
  timezoneOffset: string;
  ayanamsa: string;
  suggestions: PlaceCandidate[];
  searching: boolean;
}

const DEFAULT_BOY: PartnerDraft = {
  profileId: "",
  name: "",
  birthDate: "1995-06-15",
  birthTime: "10:30",
  placeName: "Ahmedabad, Gujarat, India",
  latitude: "",
  longitude: "",
  timezoneOffset: "",
  ayanamsa: "LAHIRI",
  suggestions: [],
  searching: false,
};

const DEFAULT_GIRL: PartnerDraft = {
  profileId: "",
  name: "",
  birthDate: "1997-03-22",
  birthTime: "16:15",
  placeName: "Mumbai, Maharashtra, India",
  latitude: "",
  longitude: "",
  timezoneOffset: "",
  ayanamsa: "LAHIRI",
  suggestions: [],
  searching: false,
};

const labelCls = "mb-1.5 block text-sm text-muted-foreground";

function chartToPlanets(chart: KundaliChartData, division: "d1" | "d9"): ChartPlanet[] {
  const lagnaSign =
    (division === "d1" ? chart.lagna.rashi_index : chart.lagna.navamsa_rashi_index) + 1;
  return [
    { abbr: "Asc", name: "Lagna", sign: lagnaSign, retro: false },
    ...chart.planets.map((p) => ({
      abbr: planetAbbr(p.name),
      name: p.name,
      sign: (division === "d1" ? p.rashi_index : p.navamsa_rashi_index) + 1,
      retro: p.retrograde && p.name !== "Rahu" && p.name !== "Ketu",
    })),
  ];
}

function ScoreRing({ score, max = 36 }: { score: number; max?: number }) {
  const pct = Math.max(0, Math.min(1, score / max));
  const r = 64;
  const circ = 2 * Math.PI * r;
  const strokeDashoffset = circ * (1 - pct);
  const strokeColor =
    score >= 25
      ? "stroke-emerald-600"
      : score >= 18
        ? "stroke-primary"
        : "stroke-rose-600";

  return (
    <div className="relative flex size-40 shrink-0 items-center justify-center">
      <svg viewBox="0 0 160 160" className="size-full -rotate-90">
        <circle
          cx="80"
          cy="80"
          r={r}
          fill="none"
          strokeWidth="11"
          className="stroke-border/60"
        />
        <circle
          cx="80"
          cy="80"
          r={r}
          fill="none"
          strokeWidth="11"
          strokeLinecap="round"
          strokeDasharray={circ}
          strokeDashoffset={strokeDashoffset}
          className={cn(strokeColor, "transition-all duration-1000 ease-out")}
        />
      </svg>
      <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
        <span className="font-display text-4xl font-semibold text-gold leading-none">
          {Number.isInteger(score) ? score : score.toFixed(1)}
        </span>
        <span className="mt-1 text-xs tracking-wider text-muted-foreground uppercase">
          of {max} Gunas
        </span>
      </div>
    </div>
  );
}

function PartnerFormCard({
  role,
  accent,
  draft,
  profiles,
  onChange,
  onSearchPlace,
}: {
  role: "Boy" | "Girl";
  accent: string;
  draft: PartnerDraft;
  profiles: BirthProfile[];
  onChange: (patch: Partial<PartnerDraft>) => void;
  onSearchPlace: () => void;
}) {
  function handlePickProfile(profileId: string) {
    if (!profileId) {
      onChange({ profileId: "" });
      return;
    }
    const found = profiles.find((p) => p.id === profileId);
    if (!found) return;
    onChange({
      profileId: found.id,
      name: found.name,
      birthDate: found.birth_date,
      birthTime: found.birth_time.slice(0, 5),
      placeName: found.place_name,
      latitude: String(found.latitude),
      longitude: String(found.longitude),
      timezoneOffset: String(found.timezone_offset),
      ayanamsa: found.ayanamsa,
      suggestions: [],
    });
  }

  return (
    <GlowCard className="p-6">
      <div className="mb-4 flex items-center justify-between gap-2">
        <div>
          <p className={cn("eyebrow", accent)}>{role}&apos;s Birth Chart</p>
          <h2 className="mt-1 font-display text-2xl font-semibold text-foreground">
            {role === "Boy" ? "Groom Details" : "Bride Details"}
          </h2>
        </div>
        {profiles.length > 0 && (
          <select
            value={draft.profileId}
            onChange={(e) => handlePickProfile(e.target.value)}
            aria-label={`Use saved profile for ${role}`}
            className="field max-w-[170px] py-2 text-xs"
          >
            <option value="">New entry…</option>
            {profiles.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        )}
      </div>

      <div className="space-y-4">
        <div>
          <label className={labelCls}>Full Name</label>
          <input
            type="text"
            required
            placeholder={role === "Boy" ? "e.g., Rohan Sharma" : "e.g., Ananya Patel"}
            value={draft.name}
            onChange={(e) => onChange({ name: e.target.value, profileId: "" })}
            className="field"
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className={labelCls}>Birth Date</label>
            <input
              type="date"
              required
              value={draft.birthDate}
              onChange={(e) => onChange({ birthDate: e.target.value, profileId: "" })}
              className="field"
            />
          </div>
          <div>
            <label className={labelCls}>Birth Time</label>
            <input
              type="time"
              required
              value={draft.birthTime}
              onChange={(e) => onChange({ birthTime: e.target.value, profileId: "" })}
              className="field"
            />
          </div>
        </div>

        <div>
          <label className={labelCls}>Birth Place</label>
          <div className="flex items-stretch gap-2">
            <div className="relative min-w-0 flex-1">
              <MapPin className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-primary/70" />
              <input
                type="text"
                required
                placeholder="City, State, Country"
                value={draft.placeName}
                onChange={(e) =>
                  onChange({
                    placeName: e.target.value,
                    latitude: "",
                    longitude: "",
                    timezoneOffset: "",
                    profileId: "",
                  })
                }
                className="field pl-10"
              />
            </div>
            <button
              type="button"
              onClick={onSearchPlace}
              disabled={draft.searching || draft.placeName.trim().length < 2}
              className="btn-ghost shrink-0 px-4 py-2 text-sm font-medium"
            >
              {draft.searching ? <OrbitSpinner className="size-4" /> : <Search className="size-4" />}
              Find
            </button>
          </div>
          {draft.suggestions.length > 0 && (
            <ul className="mt-2 divide-y divide-border overflow-hidden rounded-xl border border-border bg-card text-sm shadow-[var(--shadow-soft)]">
              {draft.suggestions.map((c) => (
                <li key={`${c.place_name}-${c.latitude}-${c.longitude}`}>
                  <button
                    type="button"
                    onClick={() =>
                      onChange({
                        placeName: c.place_name,
                        latitude: String(c.latitude),
                        longitude: String(c.longitude),
                        timezoneOffset: String(c.timezone_offset),
                        suggestions: [],
                      })
                    }
                    className="flex w-full cursor-pointer items-center justify-between gap-2 px-3.5 py-2.5 text-left transition-colors hover:bg-primary/10"
                  >
                    <span className="truncate text-foreground">{c.place_name}</span>
                    <span className="shrink-0 text-xs text-muted-foreground">
                      UTC{c.timezone_offset >= 0 ? `+${c.timezone_offset}` : c.timezone_offset}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          {draft.latitude && draft.longitude && (
            <p className="mt-1.5 text-xs text-muted-foreground">
              {Number(draft.latitude).toFixed(2)}°, {Number(draft.longitude).toFixed(2)}° · UTC
              {Number(draft.timezoneOffset) >= 0
                ? `+${draft.timezoneOffset}`
                : draft.timezoneOffset}
            </p>
          )}
        </div>
      </div>
    </GlowCard>
  );
}

function MatchResultView({
  match,
  refreshing,
  onRefresh,
  onNewMatch,
}: {
  match: KundaliMatchResponse;
  refreshing: boolean;
  onRefresh: () => void;
  onNewMatch: () => void;
}) {
  const { report } = match;
  const { analysis } = report;
  const [variant, setVariant] = useState<"north" | "south">("north");
  const [division, setDivision] = useState<"d1" | "d9">("d1");
  const [boyActiveSign, setBoyActiveSign] = useState<number | null>(null);
  const [girlActiveSign, setGirlActiveSign] = useState<number | null>(null);

  const boyPlanets = useMemo(
    () => chartToPlanets(match.boy_chart, division),
    [match.boy_chart, division],
  );
  const girlPlanets = useMemo(
    () => chartToPlanets(match.girl_chart, division),
    [match.girl_chart, division],
  );
  const boyLagna =
    (division === "d1"
      ? match.boy_chart.lagna.rashi_index
      : match.boy_chart.lagna.navamsa_rashi_index) + 1;
  const girlLagna =
    (division === "d1"
      ? match.girl_chart.lagna.rashi_index
      : match.girl_chart.lagna.navamsa_rashi_index) + 1;

  const verdictTone =
    report.total_score >= 25
      ? "border-emerald-600/30 bg-emerald-50 text-emerald-800"
      : report.total_score >= 18
        ? "border-primary/35 bg-primary/10 text-primary"
        : "border-rose-600/30 bg-rose-50 text-rose-800";

  return (
    <div className="space-y-6 animate-fade-up">
      {/* Actions row */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button type="button" onClick={onNewMatch} className="btn-ghost px-4 py-2 text-sm">
          <ArrowLeft className="size-4" /> New Comparison
        </button>
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "rounded-full border px-3 py-1 text-xs",
              analysis.generated_by === "gemini"
                ? "border-primary/40 bg-primary/10 text-primary"
                : "border-border bg-card text-muted-foreground",
            )}
          >
            {analysis.generated_by === "gemini" ? "Gemini AI Analysis" : "Built-in Engine"}
          </span>
          <button
            type="button"
            onClick={onRefresh}
            disabled={refreshing}
            className="btn-ghost px-3.5 py-1.5 text-sm"
          >
            <RefreshCw className={cn("size-3.5", refreshing && "animate-spin")} />
            Refresh Analysis
          </button>
        </div>
      </div>

      {/* Hero Score Card */}
      <GlowCard className="p-6 sm:p-8">
        <div className="flex flex-col items-center gap-6 md:flex-row md:items-center">
          <ScoreRing score={report.total_score} max={report.max_score} />
          <div className="min-w-0 flex-1 text-center md:text-left">
            <div className="mb-2 flex flex-wrap items-center justify-center gap-2 md:justify-start">
              <span className={cn("rounded-full border px-3 py-0.5 text-xs font-medium", verdictTone)}>
                {report.verdict}
              </span>
              <span className="rounded-full border border-border px-3 py-0.5 text-xs text-muted-foreground">
                {report.percentage}% Ashtakoota Match
              </span>
              <span
                className={cn(
                  "rounded-full border px-3 py-0.5 text-xs font-medium",
                  report.manglik.compatible
                    ? "border-emerald-600/30 bg-emerald-50 text-emerald-800"
                    : "border-amber-600/35 bg-amber-50 text-amber-800",
                )}
              >
                {report.manglik.compatible ? "Manglik Compatible" : "Manglik Review Needed"}
              </span>
            </div>
            <h1 className="font-display text-3xl font-semibold text-gold sm:text-4xl">
              {match.boy_name} <span className="text-primary">&amp;</span> {match.girl_name}
            </h1>
            <p className="mt-2 text-sm leading-relaxed text-muted-foreground">
              {analysis.verdict_summary}
            </p>
            <div className="mt-4 grid grid-cols-1 gap-2 sm:grid-cols-2">
              <div className="rounded-xl border border-border bg-muted/50 px-3.5 py-2 text-left text-xs">
                <span className="font-medium text-foreground">{match.boy_name}:</span>{" "}
                <span className="text-muted-foreground">{report.boy_moon_summary}</span>
              </div>
              <div className="rounded-xl border border-border bg-muted/50 px-3.5 py-2 text-left text-xs">
                <span className="font-medium text-foreground">{match.girl_name}:</span>{" "}
                <span className="text-muted-foreground">{report.girl_moon_summary}</span>
              </div>
            </div>
          </div>
        </div>
        {analysis.fallback_reason && (
          <p className="mt-4 rounded-xl border border-amber-600/30 bg-amber-50 px-4 py-2 text-xs text-amber-900">
            {analysis.fallback_reason}
          </p>
        )}
      </GlowCard>

      {/* Ashtakoota 8-Guna Breakdown */}
      <GlowCard className="p-6">
        <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
          <div>
            <p className="eyebrow">Ashtakoota Milan</p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-foreground">
              All 8 Gunas Breakdown
            </h2>
          </div>
          <span className="text-xs text-muted-foreground">
            Traditional threshold: 18 / 36 Gunas
          </span>
        </div>

        <div className="divide-y divide-border/70">
          {report.gunas.map((g) => {
            const pct = g.max_points > 0 ? Math.round((g.obtained_points / g.max_points) * 100) : 0;
            const barCls =
              g.status === "favorable"
                ? "bg-emerald-600"
                : g.status === "moderate"
                  ? "bg-primary"
                  : "bg-rose-600";
            const badgeCls =
              g.status === "favorable"
                ? "border-emerald-600/30 bg-emerald-50 text-emerald-800"
                : g.status === "moderate"
                  ? "border-primary/35 bg-primary/10 text-primary"
                  : "border-rose-600/30 bg-rose-50 text-rose-800";

            return (
              <div key={g.key} className="py-4 first:pt-2 last:pb-1">
                <div className="grid grid-cols-1 items-center gap-3 md:grid-cols-12">
                  <div className="md:col-span-3">
                    <div className="flex items-baseline gap-2">
                      <span className="font-medium text-foreground">{g.name}</span>
                      <span className="text-xs text-muted-foreground">{g.sanskrit_name}</span>
                    </div>
                    <p className="mt-0.5 text-xs text-muted-foreground">{g.description}</p>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs md:col-span-4">
                    <div className="rounded-lg border border-border bg-muted/45 px-2.5 py-1.5">
                      <span className="block text-[10px] tracking-wider text-muted-foreground uppercase">
                        {match.boy_name}
                      </span>
                      <span className="font-medium text-foreground">{g.boy_value}</span>
                    </div>
                    <div className="rounded-lg border border-border bg-muted/45 px-2.5 py-1.5">
                      <span className="block text-[10px] tracking-wider text-muted-foreground uppercase">
                        {match.girl_name}
                      </span>
                      <span className="font-medium text-foreground">{g.girl_value}</span>
                    </div>
                  </div>

                  <div className="md:col-span-3">
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-medium text-foreground">
                        {Number.isInteger(g.obtained_points)
                          ? g.obtained_points
                          : g.obtained_points.toFixed(1)}{" "}
                        / {g.max_points}
                      </span>
                      <span className={cn("rounded-full border px-2 py-0.5 text-[10px] capitalize", badgeCls)}>
                        {g.dosha_cancelled ? "Cancelled" : g.status}
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-border/60">
                      <div
                        className={cn("h-full rounded-full transition-all duration-700", barCls)}
                        style={{ width: `${Math.max(pct, g.obtained_points === 0 ? 4 : pct)}%` }}
                      />
                    </div>
                  </div>

                  <div className="text-xs leading-relaxed text-muted-foreground md:col-span-2">
                    {g.impact}
                  </div>
                </div>
                {g.has_dosha && g.cancellation_reason && (
                  <p className="mt-2 rounded-lg border border-emerald-600/25 bg-emerald-50 px-3 py-1.5 text-xs text-emerald-900">
                    {g.cancellation_reason}
                  </p>
                )}
              </div>
            );
          })}
        </div>
      </GlowCard>

      {/* Manglik & Dosha Comparison */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <GlowCard className="p-6">
          <div className="mb-4 flex items-center justify-between gap-2">
            <div>
              <p className="eyebrow">Kuja / Mangal Dosha</p>
              <h2 className="mt-1 font-display text-2xl font-semibold text-foreground">
                Manglik Compatibility
              </h2>
            </div>
            {report.manglik.compatible ? (
              <ShieldCheck className="size-6 shrink-0 text-emerald-600" />
            ) : (
              <AlertTriangle className="size-6 shrink-0 text-amber-600" />
            )}
          </div>
          <p className="mb-2 text-sm font-medium text-foreground">{report.manglik.verdict}</p>
          <p className="mb-4 text-xs leading-relaxed text-muted-foreground">
            {report.manglik.summary}
          </p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {(
              [
                [match.boy_name, report.manglik.boy],
                [match.girl_name, report.manglik.girl],
              ] as const
            ).map(([label, info]) => (
              <div
                key={label}
                className="rounded-xl border border-border bg-muted/45 p-3.5 text-xs"
              >
                <p className="font-medium text-foreground">{label}</p>
                <p
                  className={cn(
                    "mt-1 font-medium",
                    info.is_manglik && !info.is_cancelled
                      ? "text-amber-700"
                      : "text-emerald-700",
                  )}
                >
                  {info.status}
                </p>
                <p className="mt-1.5 text-muted-foreground">
                  Mars in House {info.mars_house_from_lagna} ({info.mars_rashi.split(" ")[0]})
                  {info.mars_house_from_moon ? ` · H${info.mars_house_from_moon} from Moon` : ""}
                  {info.mars_house_from_venus ? ` · H${info.mars_house_from_venus} from Venus` : ""}
                </p>
                {info.cancellations.length > 0 && (
                  <ul className="mt-2 list-disc space-y-0.5 pl-4 text-emerald-800">
                    {info.cancellations.map((c) => (
                      <li key={c}>{c}</li>
                    ))}
                  </ul>
                )}
              </div>
            ))}
          </div>
        </GlowCard>

        <GlowCard className="p-6">
          <p className="eyebrow">Dosha &amp; Parihara</p>
          <h2 className="mt-1 mb-4 font-display text-2xl font-semibold text-foreground">
            Dosha Summary &amp; Cancellations
          </h2>
          <div className="space-y-3">
            {report.doshas.map((d) => {
              const tone = !d.present
                ? "border-emerald-600/25 bg-emerald-50/70"
                : d.cancelled
                  ? "border-primary/30 bg-primary/5"
                  : d.severity === "high"
                    ? "border-rose-600/35 bg-rose-50"
                    : "border-amber-600/35 bg-amber-50";
              return (
                <div key={d.name} className={cn("rounded-xl border p-3.5 text-xs", tone)}>
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-foreground">{d.name}</span>
                    <span className="text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
                      {!d.present ? "Clear" : d.cancelled ? "Cancelled" : `${d.severity} risk`}
                    </span>
                  </div>
                  <p className="mt-1 leading-relaxed text-muted-foreground">{d.detail}</p>
                  {d.cancellation_reason && (
                    <p className="mt-1 font-medium text-emerald-800">{d.cancellation_reason}</p>
                  )}
                </div>
              );
            })}
          </div>
          <p className="mt-4 rounded-xl border border-border bg-muted/45 p-3 text-xs leading-relaxed text-muted-foreground">
            <span className="font-medium text-foreground">D9 Navamsa Alignment:</span>{" "}
            {report.navamsa_summary}
          </p>
        </GlowCard>
      </div>

      {/* Side-by-side Kundali Charts */}
      <GlowCard className="p-6">
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="eyebrow">Natal &amp; Navamsa Charts</p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-foreground">
              Side-by-Side Kundali Comparison
            </h2>
          </div>
          <div className="flex flex-wrap gap-2">
            <div className="inline-flex rounded-full border border-border bg-background/60 p-1 text-xs">
              {(["north", "south"] as const).map((v) => (
                <button
                  key={v}
                  type="button"
                  onClick={() => setVariant(v)}
                  className={cn(
                    "cursor-pointer rounded-full px-3 py-1 capitalize transition-colors",
                    variant === v
                      ? "bg-primary font-medium text-primary-foreground"
                      : "text-muted-foreground hover:text-primary",
                  )}
                >
                  {v}
                </button>
              ))}
            </div>
            <div className="inline-flex rounded-full border border-border bg-background/60 p-1 text-xs">
              {(
                [
                  ["d1", "D1 Lagna"],
                  ["d9", "D9 Navamsa"],
                ] as const
              ).map(([d, label]) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => setDivision(d)}
                  className={cn(
                    "cursor-pointer rounded-full px-3 py-1 transition-colors",
                    division === d
                      ? "bg-primary font-medium text-primary-foreground"
                      : "text-muted-foreground hover:text-primary",
                  )}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-8 md:grid-cols-2">
          <div>
            <p className="mb-2 text-center font-display text-xl font-semibold text-foreground">
              {match.boy_name}
              <span className="ml-2 text-xs font-sans font-normal text-muted-foreground">
                {division === "d1"
                  ? match.boy_chart.lagna.rashi_name
                  : match.boy_chart.lagna.navamsa_rashi_name}
              </span>
            </p>
            <KundliChart
              variant={variant}
              lagnaSign={boyLagna}
              planets={boyPlanets}
              title={`${match.boy_name} ${division.toUpperCase()}`}
              activeSign={boyActiveSign}
              onActiveSign={setBoyActiveSign}
            />
          </div>
          <div>
            <p className="mb-2 text-center font-display text-xl font-semibold text-foreground">
              {match.girl_name}
              <span className="ml-2 text-xs font-sans font-normal text-muted-foreground">
                {division === "d1"
                  ? match.girl_chart.lagna.rashi_name
                  : match.girl_chart.lagna.navamsa_rashi_name}
              </span>
            </p>
            <KundliChart
              variant={variant}
              lagnaSign={girlLagna}
              planets={girlPlanets}
              title={`${match.girl_name} ${division.toUpperCase()}`}
              activeSign={girlActiveSign}
              onActiveSign={setGirlActiveSign}
            />
          </div>
        </div>
      </GlowCard>

      {/* Full Narrative Analysis */}
      <GlowCard className="p-6 sm:p-8">
        <div className="mb-5 flex items-start gap-3">
          <Sparkles className="mt-1 size-5 shrink-0 text-primary" />
          <div>
            <p className="eyebrow">Full Compatibility Analysis</p>
            <h2 className="mt-1 font-display text-2xl font-semibold text-gold sm:text-3xl">
              {analysis.headline}
            </h2>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <div className="rounded-xl border border-emerald-600/25 bg-emerald-50/75 p-4">
            <h3 className="mb-2 flex items-center gap-2 text-sm font-medium text-emerald-800">
              <CheckCircle2 className="size-4" /> Key Strengths
            </h3>
            <ul className="space-y-2 text-sm leading-relaxed text-foreground/90">
              {analysis.relationship_strengths.map((s) => (
                <li key={s} className="flex gap-2">
                  <span className="text-emerald-600">•</span>
                  <span>{s}</span>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-xl border border-amber-600/25 bg-amber-50/75 p-4">
            <h3 className="mb-2 flex items-center gap-2 text-sm font-medium text-amber-800">
              <AlertTriangle className="size-4" /> Areas Needing Care
            </h3>
            <ul className="space-y-2 text-sm leading-relaxed text-foreground/90">
              {analysis.potential_challenges.map((c) => (
                <li key={c} className="flex gap-2">
                  <span className="text-amber-600">•</span>
                  <span>{c}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-2">
          {(
            [
              ["Emotional Bond & Affinity", analysis.emotional_compatibility],
              ["Communication & Values", analysis.communication_and_values],
              ["Family, Health & Longevity", analysis.family_and_longevity],
              ["Current Dasha Harmony", analysis.dasha_harmony],
            ] as const
          ).map(([title, body]) => (
            <div key={title} className="rounded-xl border border-border bg-muted/45 p-4">
              <h3 className="mb-1.5 text-xs font-medium tracking-wider text-primary uppercase">
                {title}
              </h3>
              <p className="text-sm leading-relaxed text-muted-foreground">{body}</p>
            </div>
          ))}
        </div>

        <div className="mt-5 rounded-xl border border-primary/25 bg-primary/5 p-4">
          <h3 className="mb-2 text-xs font-medium tracking-wider text-primary uppercase">
            Practical Guidance &amp; Traditional Remedies
          </h3>
          <ul className="space-y-1.5 text-sm leading-relaxed text-foreground/90">
            {analysis.remedies_and_guidance.map((r) => (
              <li key={r} className="flex gap-2">
                <span className="text-primary">✦</span>
                <span>{r}</span>
              </li>
            ))}
          </ul>
        </div>
      </GlowCard>
    </div>
  );
}

export function MatchPage({ user, onLogout }: MatchPageProps) {
  const { matchId } = useParams<{ matchId: string }>();
  const navigate = useNavigate();

  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [history, setHistory] = useState<KundaliMatchListItem[]>([]);
  const [activeMatch, setActiveMatch] = useState<KundaliMatchResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [saveProfiles, setSaveProfiles] = useState(false);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [sharedAyanamsa, setSharedAyanamsa] = useState("LAHIRI");

  const [boy, setBoy] = useState<PartnerDraft>(DEFAULT_BOY);
  const [girl, setGirl] = useState<PartnerDraft>(DEFAULT_GIRL);

  const loadSidebar = useCallback(async () => {
    const [pList, mList] = await Promise.all([listBirthProfiles(), listKundaliMatches()]);
    setProfiles(pList);
    setHistory(mList);
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function init() {
      setLoading(true);
      try {
        await loadSidebar();
        if (matchId) {
          const data = await getKundaliMatch(matchId);
          if (!cancelled) setActiveMatch(data);
        } else if (!cancelled) {
          setActiveMatch(null);
        }
      } catch (err) {
        if (!cancelled) {
          toast.error(err instanceof Error ? err.message : "Failed to load match data.");
          if (matchId) navigate("/match", { replace: true });
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    void init();
    return () => {
      cancelled = true;
    };
  }, [loadSidebar, matchId, navigate]);

  async function handleSearchPlace(who: "boy" | "girl") {
    const draft = who === "boy" ? boy : girl;
    const setter = who === "boy" ? setBoy : setGirl;
    if (draft.placeName.trim().length < 2) return;
    setter((prev) => ({ ...prev, searching: true }));
    try {
      const results = await searchPlaces(draft.placeName.trim(), draft.birthDate, draft.birthTime);
      if (results.length === 1) {
        const c = results[0];
        setter((prev) => ({
          ...prev,
          placeName: c.place_name,
          latitude: String(c.latitude),
          longitude: String(c.longitude),
          timezoneOffset: String(c.timezone_offset),
          suggestions: [],
          searching: false,
        }));
      } else {
        setter((prev) => ({ ...prev, suggestions: results, searching: false }));
        if (results.length === 0) {
          toast.info(`No exact place match found for ${who}. Try adding state or country.`);
        }
      }
    } catch (err) {
      setter((prev) => ({ ...prev, searching: false }));
      toast.error(err instanceof Error ? err.message : "Place search failed.");
    }
  }

  function buildPersonInput(draft: PartnerDraft): MatchPersonInput {
    if (draft.profileId) {
      return { profile_id: draft.profileId };
    }
    const normalizedTime = draft.birthTime.length === 5 ? `${draft.birthTime}:00` : draft.birthTime;
    return {
      name: draft.name.trim(),
      birth_date: draft.birthDate,
      birth_time: normalizedTime,
      place_name: draft.placeName.trim(),
      latitude: draft.latitude ? Number(draft.latitude) : undefined,
      longitude: draft.longitude ? Number(draft.longitude) : undefined,
      timezone_offset: draft.timezoneOffset ? Number(draft.timezoneOffset) : undefined,
      ayanamsa: sharedAyanamsa,
    };
  }

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const created = await createKundaliMatch({
        boy: buildPersonInput(boy),
        girl: buildPersonInput(girl),
        save_profiles: saveProfiles,
      });
      setActiveMatch(created);
      await loadSidebar();
      navigate(`/match/${created.id}`, { replace: false });
      toast.success(`Matched ${created.boy_name} & ${created.girl_name}: ${created.total_score}/36 Gunas`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not generate Kundali comparison.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRefresh() {
    if (!activeMatch) return;
    setRefreshing(true);
    try {
      const updated = await refreshKundaliMatch(activeMatch.id);
      setActiveMatch(updated);
      await loadSidebar();
      toast.success("Compatibility analysis refreshed.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not refresh analysis.");
    } finally {
      setRefreshing(false);
    }
  }

  async function handleDelete(id: string) {
    try {
      await deleteKundaliMatch(id);
      setHistory((prev) => prev.filter((item) => item.id !== id));
      if (activeMatch?.id === id) {
        setActiveMatch(null);
        navigate("/match", { replace: true });
      }
      toast.success("Match removed.");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not delete match.");
    }
  }

  return (
    <div className="min-h-screen pb-16">
      <AppHeader email={user.email} onLogout={onLogout} />
      <main className="mx-auto mt-8 max-w-5xl px-4">
        {loading ? (
          <div className="flex min-h-[50vh] items-center justify-center">
            <CosmicLoader label="Loading Kundali Matching" />
          </div>
        ) : submitting ? (
          <div className="flex min-h-[55vh] items-center justify-center">
            <CosmicLoader
              label={`Generating & matching ${boy.name || "Boy"} & ${girl.name || "Girl"}`}
            />
          </div>
        ) : activeMatch ? (
          <MatchResultView
            match={activeMatch}
            refreshing={refreshing}
            onRefresh={() => void handleRefresh()}
            onNewMatch={() => {
              setActiveMatch(null);
              navigate("/match");
            }}
          />
        ) : (
          <div className="space-y-8 animate-fade-up">
            <div className="text-center">
              <p className="eyebrow">Ashtakoota Guna Milan · 36 Points</p>
              <h1 className="mt-2 font-display text-4xl font-semibold text-gold sm:text-5xl">
                Kundali Comparison
              </h1>
              <p className="mx-auto mt-2 max-w-xl text-sm text-muted-foreground">
                Enter both birth charts—or pick saved profiles—to generate D1 &amp; D9 Kundalis,
                score all 8 Gunas, verify Manglik &amp; Dosha cancellations, and receive a full
                compatibility analysis.
              </p>
            </div>

            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-6">
              <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
                <PartnerFormCard
                  role="Boy"
                  accent="text-primary"
                  draft={boy}
                  profiles={profiles}
                  onChange={(patch) => setBoy((prev) => ({ ...prev, ...patch }))}
                  onSearchPlace={() => void handleSearchPlace("boy")}
                />
                <PartnerFormCard
                  role="Girl"
                  accent="text-nebula"
                  draft={girl}
                  profiles={profiles}
                  onChange={(patch) => setGirl((prev) => ({ ...prev, ...patch }))}
                  onSearchPlace={() => void handleSearchPlace("girl")}
                />
              </div>

              <div className="flex flex-col items-center gap-4">
                <button
                  type="button"
                  onClick={() => setShowAdvanced((v) => !v)}
                  className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-muted-foreground transition-colors hover:text-primary"
                >
                  <ChevronDown
                    className={cn("size-3.5 transition-transform", showAdvanced && "rotate-180")}
                  />
                  Advanced settings (Ayanamsa: {sharedAyanamsa})
                </button>
                {showAdvanced && (
                  <div className="w-full max-w-sm rounded-2xl border border-border bg-card/85 p-4 text-left shadow-[var(--shadow-soft)]">
                    <label className={labelCls}>Calculation System (Ayanamsa)</label>
                    <select
                      value={sharedAyanamsa}
                      onChange={(e) => setSharedAyanamsa(e.target.value)}
                      className="field"
                    >
                      <option value="LAHIRI">Lahiri — Standard (Recommended)</option>
                      <option value="RAMAN">Raman</option>
                      <option value="KRISHNAMURTI">Krishnamurti (KP)</option>
                      <option value="TROPICAL">Tropical (Western)</option>
                    </select>
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      Applied to both new entries so both charts stay consistent. Leave on Lahiri
                      unless your astrologer asks for another system.
                    </p>
                  </div>
                )}
                <label className="flex cursor-pointer items-center gap-2 text-xs text-muted-foreground">
                  <input
                    type="checkbox"
                    checked={saveProfiles}
                    onChange={(e) => setSaveProfiles(e.target.checked)}
                    className="accent-[var(--primary)]"
                  />
                  Save newly entered birth details to my Profiles
                </label>
                <button
                  type="submit"
                  disabled={submitting}
                  className="btn-gold px-8 py-3.5 text-base shadow-[var(--shadow-gold)]"
                >
                  <Heart className="size-4" /> Generate &amp; Compare Kundalis
                </button>
              </div>
            </form>

            {history.length > 0 && (
              <section className="space-y-3">
                <div className="flex items-center justify-between">
                  <h2 className="font-display text-2xl font-semibold text-foreground">
                    Recent Matches
                  </h2>
                  <span className="text-xs text-muted-foreground">{history.length} saved</span>
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {history.map((item) => (
                    <GlowCard
                      key={item.id}
                      className="flex items-center justify-between gap-3 p-4"
                    >
                      <button
                        type="button"
                        onClick={() => navigate(`/match/${item.id}`)}
                        className="min-w-0 flex-1 cursor-pointer text-left"
                      >
                        <p className="truncate font-medium text-foreground">
                          {item.boy_name} &amp; {item.girl_name}
                        </p>
                        <p className="mt-0.5 text-xs text-muted-foreground">
                          {item.total_score}/{item.max_score} Gunas · {item.verdict}
                        </p>
                      </button>
                      <div className="flex shrink-0 items-center gap-2">
                        <span
                          className={cn(
                            "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                            item.total_score >= 25
                              ? "border-emerald-600/30 bg-emerald-50 text-emerald-800"
                              : item.total_score >= 18
                                ? "border-primary/35 bg-primary/10 text-primary"
                                : "border-rose-600/30 bg-rose-50 text-rose-800",
                          )}
                        >
                          {item.percentage}%
                        </span>
                        <button
                          type="button"
                          onClick={() => void handleDelete(item.id)}
                          className="cursor-pointer rounded-full p-1.5 text-muted-foreground hover:bg-destructive/15 hover:text-destructive"
                          aria-label={`Delete match ${item.boy_name} and ${item.girl_name}`}
                        >
                          <Trash2 className="size-4" />
                        </button>
                      </div>
                    </GlowCard>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
