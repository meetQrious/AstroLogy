import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock,
  MapPin,
  Moon,
  Search,
  Sparkles,
  Sunrise,
  Sunset,
} from "lucide-react";
import { toast } from "sonner";

import {
  getAuspiciousDates,
  getDailyPanchang,
  getHinduCalendar,
  getPanchangFestivals,
  listBirthProfiles,
  searchPlaces,
} from "../api/client";
import { cn, formatDateDMY } from "../lib/utils";
import type {
  AuspiciousDatesResponse,
  CalendarSystem,
  ChoghadiyaSlot,
  DailyPanchangResponse,
  FestivalCategory,
  FestivalsListResponse,
  HinduCalendarResponse,
  MuhuratCategory,
  PlaceCandidate,
  UserProfile,
} from "../types";
import { AppHeader } from "./astro/AppHeader";
import { CosmicLoader, OrbitSpinner } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";

interface PanchangPageProps {
  user: UserProfile;
  onLogout: () => void;
}

type PanchangTab = "today" | "choghadiya" | "calendar" | "muhurat";

interface SavedCity {
  place_name: string;
  lat: number;
  lon: number;
  tz: number;
}

const CITY_STORAGE_KEY = "astrology_panchang_city";

const DEFAULT_CITY: SavedCity = {
  place_name: "Ahmedabad, Gujarat, India",
  lat: 23.0225,
  lon: 72.5714,
  tz: 5.5,
};

const TABS: readonly (readonly [PanchangTab, string])[] = [
  ["today", "Today's Panchang"],
  ["choghadiya", "Choghadiya"],
  ["calendar", "Calendar & Festivals"],
  ["muhurat", "Auspicious Dates"],
];

const MUHURAT_CATEGORIES: readonly (readonly [MuhuratCategory, string])[] = [
  ["marriage", "Marriage"],
  ["griha_pravesh", "Housewarming"],
  ["vehicle", "Vehicle"],
  ["business", "Business"],
  ["naming", "Naming"],
];

const FESTIVAL_FILTERS: readonly (readonly [FestivalCategory | "all", string])[] = [
  ["all", "All"],
  ["festival", "Festivals"],
  ["vrat", "Vrats"],
  ["holiday", "Holidays"],
  ["lunar", "Lunar"],
];

const WEEKDAYS_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"] as const;

function todayIso(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}`;
}

function shiftIsoDate(iso: string, deltaDays: number): string {
  const [y, m, d] = iso.split("-").map(Number);
  const dt = new Date(y, m - 1, d + deltaDays);
  return `${dt.getFullYear()}-${String(dt.getMonth() + 1).padStart(2, "0")}-${String(dt.getDate()).padStart(2, "0")}`;
}

function chogBadge(quality: ChoghadiyaSlot["quality"]) {
  if (quality === "good") {
    return {
      pill: "border-emerald-600/30 bg-emerald-50 text-emerald-800",
      dot: "bg-emerald-600",
      label: "Good",
    };
  }
  if (quality === "neutral") {
    return {
      pill: "border-sky-600/30 bg-sky-50 text-sky-800",
      dot: "bg-sky-600",
      label: "Neutral",
    };
  }
  return {
    pill: "border-rose-600/30 bg-rose-50 text-rose-800",
    dot: "bg-rose-600",
    label: "Avoid",
  };
}

function festivalBadge(category: FestivalCategory) {
  switch (category) {
    case "festival":
      return "border-primary/35 bg-primary/10 text-primary";
    case "vrat":
      return "border-amber-600/35 bg-amber-50 text-amber-800";
    case "holiday":
      return "border-emerald-600/30 bg-emerald-50 text-emerald-800";
    default:
      return "border-border bg-muted/70 text-muted-foreground";
  }
}

export function PanchangPage({ user, onLogout }: PanchangPageProps) {
  const [tab, setTab] = useState<PanchangTab>("today");
  const [selectedDate, setSelectedDate] = useState<string>(todayIso);
  const [system, setSystem] = useState<CalendarSystem>("amanta");

  const [city, setCity] = useState<SavedCity>(() => {
    try {
      const raw = localStorage.getItem(CITY_STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as SavedCity;
        if (parsed.place_name && Number.isFinite(parsed.lat) && Number.isFinite(parsed.lon)) {
          return parsed;
        }
      }
    } catch {
      // ignore invalid storage
    }
    return DEFAULT_CITY;
  });
  const [cityPickerOpen, setCityPickerOpen] = useState(false);
  const [cityQuery, setCityQuery] = useState("");
  const [cityResults, setCityResults] = useState<PlaceCandidate[]>([]);
  const [searchingCity, setSearchingCity] = useState(false);

  const [calYear, setCalYear] = useState<number>(() => Number(todayIso().slice(0, 4)));
  const [calMonth, setCalMonth] = useState<number>(() => Number(todayIso().slice(5, 7)));
  const [festivalFilter, setFestivalFilter] = useState<FestivalCategory | "all">("all");
  const [muhuratCategory, setMuhuratCategory] = useState<MuhuratCategory>("marriage");
  const [chogPeriod, setChogPeriod] = useState<"day" | "night">("day");

  const [daily, setDaily] = useState<DailyPanchangResponse | null>(null);
  const [calendarData, setCalendarData] = useState<HinduCalendarResponse | null>(null);
  const [festivalsData, setFestivalsData] = useState<FestivalsListResponse | null>(null);
  const [muhuratData, setMuhuratData] = useState<AuspiciousDatesResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [nowTick, setNowTick] = useState<number>(() => Date.now());

  // Client-side memory cache for snappy tab/date switching
  const cacheRef = useRef<Map<string, unknown>>(new Map());
  const topRef = useRef<HTMLDivElement>(null);

  // One-time default from user's first saved profile if no city saved yet
  useEffect(() => {
    if (localStorage.getItem(CITY_STORAGE_KEY)) return;
    void listBirthProfiles()
      .then((list) => {
        const first = list[0];
        if (!first) return;
        const fromProfile: SavedCity = {
          place_name: first.place_name,
          lat: first.latitude,
          lon: first.longitude,
          tz: first.timezone_offset,
        };
        setCity(fromProfile);
        localStorage.setItem(CITY_STORAGE_KEY, JSON.stringify(fromProfile));
      })
      .catch(() => {
        // non-fatal; keeps Ahmedabad default
      });
  }, []);

  // Live minute ticker for Choghadiya "Running Now" countdown
  useEffect(() => {
    const id = window.setInterval(() => setNowTick(Date.now()), 30_000);
    return () => window.clearInterval(id);
  }, []);

  const locParams = useMemo(
    () => ({
      place_name: city.place_name,
      lat: city.lat,
      lon: city.lon,
      tz: city.tz,
      system,
    }),
    [city, system],
  );
  const locKey = `${city.lat.toFixed(2)}:${city.lon.toFixed(2)}:${city.tz}:${system}`;

  const loadDaily = useCallback(async () => {
    const key = `daily:${selectedDate}:${locKey}`;
    const hit = cacheRef.current.get(key) as DailyPanchangResponse | undefined;
    if (hit) {
      setDaily(hit);
      return;
    }
    setLoading(true);
    try {
      const res = await getDailyPanchang(selectedDate, locParams);
      cacheRef.current.set(key, res);
      setDaily(res);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not load daily Panchang.");
    } finally {
      setLoading(false);
    }
  }, [selectedDate, locKey, locParams]);

  const loadCalendarAndFestivals = useCallback(async () => {
    const calKey = `cal:${calYear}-${calMonth}:${locKey}`;
    const festKey = `fest:${calYear}:${locKey}`;
    const hitCal = cacheRef.current.get(calKey) as HinduCalendarResponse | undefined;
    const hitFest = cacheRef.current.get(festKey) as FestivalsListResponse | undefined;
    if (hitCal && hitFest) {
      setCalendarData(hitCal);
      setFestivalsData(hitFest);
      return;
    }
    setLoading(true);
    try {
      const [cRes, fRes] = await Promise.all([
        hitCal ? Promise.resolve(hitCal) : getHinduCalendar(calYear, calMonth, locParams),
        hitFest ? Promise.resolve(hitFest) : getPanchangFestivals(calYear, locParams),
      ]);
      cacheRef.current.set(calKey, cRes);
      cacheRef.current.set(festKey, fRes);
      setCalendarData(cRes);
      setFestivalsData(fRes);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not load Hindu calendar.");
    } finally {
      setLoading(false);
    }
  }, [calYear, calMonth, locKey, locParams]);

  const loadMuhurat = useCallback(async () => {
    const key = `muhurat:${muhuratCategory}:${calYear}-${calMonth}:${locKey}`;
    const hit = cacheRef.current.get(key) as AuspiciousDatesResponse | undefined;
    if (hit) {
      setMuhuratData(hit);
      return;
    }
    setLoading(true);
    try {
      const res = await getAuspiciousDates(muhuratCategory, calYear, calMonth, locParams);
      cacheRef.current.set(key, res);
      setMuhuratData(res);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Could not load auspicious dates.");
    } finally {
      setLoading(false);
    }
  }, [muhuratCategory, calYear, calMonth, locKey, locParams]);

  useEffect(() => {
    if (tab === "today" || tab === "choghadiya") {
      void loadDaily();
    } else if (tab === "calendar") {
      void loadCalendarAndFestivals();
    } else {
      void loadMuhurat();
    }
  }, [tab, loadDaily, loadCalendarAndFestivals, loadMuhurat]);

  async function handleCitySearch() {
    if (cityQuery.trim().length < 2) return;
    setSearchingCity(true);
    try {
      const res = await searchPlaces(cityQuery.trim());
      setCityResults(res);
      if (res.length === 1) {
        applyCity(res[0]);
      } else if (res.length === 0) {
        toast.info("No exact city match found. Try adding state or country.");
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "City search failed.");
    } finally {
      setSearchingCity(false);
    }
  }

  function applyCity(candidate: PlaceCandidate) {
    const next: SavedCity = {
      place_name: candidate.place_name,
      lat: candidate.latitude,
      lon: candidate.longitude,
      tz: candidate.timezone_offset,
    };
    setCity(next);
    localStorage.setItem(CITY_STORAGE_KEY, JSON.stringify(next));
    setCityResults([]);
    setCityQuery("");
    setCityPickerOpen(false);
    toast.success(`Location set to ${candidate.place_name}`);
  }

  function stepMonth(delta: number) {
    let m = calMonth + delta;
    let y = calYear;
    if (m < 1) {
      m = 12;
      y -= 1;
    } else if (m > 12) {
      m = 1;
      y += 1;
    }
    setCalMonth(m);
    setCalYear(y);
  }

  // Active live Choghadiya slot when viewing today
  const activeChogInfo = useMemo(() => {
    if (!daily) return null;
    const all = [...daily.day_choghadiya, ...daily.night_choghadiya];
    for (const slot of all) {
      const s = Date.parse(slot.start_iso);
      const e = Date.parse(slot.end_iso);
      if (nowTick >= s && nowTick < e) {
        const minsLeft = Math.max(1, Math.round((e - nowTick) / 60_000));
        return { slot, minsLeft };
      }
    }
    return null;
  }, [daily, nowTick]);

  const filteredFestivals = useMemo(() => {
    if (!festivalsData) return [];
    const list = festivalsData.festivals.filter((f) => {
      if (festivalFilter !== "all" && f.category !== festivalFilter) return false;
      return true;
    });
    const inMonth = list.filter((f) => Number(f.date.slice(5, 7)) === calMonth);
    return inMonth.length > 0 ? inMonth : list.slice(0, 12);
  }, [festivalsData, festivalFilter, calMonth]);

  const leadingEmptyCells = useMemo(() => {
    if (!calendarData || calendarData.days.length === 0) return 0;
    const first = calendarData.days[0].date;
    const [y, m, d] = first.split("-").map(Number);
    return new Date(y, m - 1, d).getDay();
  }, [calendarData]);

  const todayStr = todayIso();

  return (
    <div className="min-h-screen pb-16" ref={topRef}>
      <AppHeader email={user.email} onLogout={onLogout} />
      <main className="mx-auto mt-8 max-w-5xl space-y-6 px-4 animate-fade-up">
        {/* Heading + Location + Lunar System */}
        <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
          <div>
            <p className="eyebrow">
              {daily
                ? `Vikram Samvat ${daily.hindu_date.vikram_samvat} · ${daily.hindu_date.lunar_month} · ${daily.hindu_date.paksha}`
                : "Daily Vedic Almanac"}
            </p>
            <h1 className="mt-1 font-display text-4xl font-semibold text-gold sm:text-5xl">
              Panchang
            </h1>
            <p className="mt-1 text-sm text-muted-foreground">
              Tithi, Nakshatra, Yoga, Karana, Choghadiya, Hindu calendar, festivals &amp; muhurat.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setCityPickerOpen((v) => !v)}
              className="btn-ghost max-w-[260px] px-3.5 py-2 text-xs font-medium"
            >
              <MapPin className="size-3.5 shrink-0 text-primary" />
              <span className="truncate">{city.place_name.split(",")[0]}</span>
            </button>
            <div className="inline-flex rounded-full border border-border bg-card p-0.5 text-xs">
              {(["amanta", "purnimanta"] as const).map((sys) => (
                <button
                  key={sys}
                  type="button"
                  onClick={() => setSystem(sys)}
                  className={cn(
                    "cursor-pointer rounded-full px-3 py-1.5 capitalize transition-colors",
                    system === sys
                      ? "bg-primary font-medium text-primary-foreground"
                      : "text-muted-foreground hover:text-primary",
                  )}
                >
                  {sys}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Collapsible City Search */}
        {cityPickerOpen && (
          <GlowCard className="p-4">
            <div className="flex items-stretch gap-2">
              <div className="relative min-w-0 flex-1">
                <Search className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground" />
                <input
                  type="text"
                  placeholder="Search city (e.g., Surat, Mumbai, London)…"
                  value={cityQuery}
                  onChange={(e) => setCityQuery(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter") {
                      e.preventDefault();
                      void handleCitySearch();
                    }
                  }}
                  className="field pl-10"
                />
              </div>
              <button
                type="button"
                onClick={() => void handleCitySearch()}
                disabled={searchingCity || cityQuery.trim().length < 2}
                className="btn-gold shrink-0 px-5 py-2 text-sm"
              >
                {searchingCity ? <OrbitSpinner className="size-4" /> : "Search"}
              </button>
            </div>
            {cityResults.length > 0 && (
              <ul className="mt-2 divide-y divide-border overflow-hidden rounded-xl border border-border bg-card text-sm">
                {cityResults.map((c) => (
                  <li key={`${c.place_name}-${c.latitude}-${c.longitude}`}>
                    <button
                      type="button"
                      onClick={() => applyCity(c)}
                      className="flex w-full cursor-pointer items-center justify-between gap-2 px-3.5 py-2 text-left hover:bg-primary/10"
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
            <p className="mt-2 text-xs text-muted-foreground">
              Current: {city.place_name} ({city.lat.toFixed(2)}°, {city.lon.toFixed(2)}° · UTC
              {city.tz >= 0 ? `+${city.tz}` : city.tz})
            </p>
          </GlowCard>
        )}

        {/* Main Navigation Tabs + Date Controls */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div
            role="tablist"
            aria-label="Panchang views"
            className="no-scrollbar inline-flex max-w-full overflow-x-auto rounded-full border border-border bg-card p-1 shadow-[var(--shadow-soft)]"
          >
            {TABS.map(([key, label]) => (
              <button
                key={key}
                type="button"
                role="tab"
                aria-selected={tab === key}
                onClick={() => setTab(key)}
                className={cn(
                  "shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-all",
                  tab === key
                    ? "bg-primary font-medium text-primary-foreground shadow-[0_0_16px_-4px_var(--primary)]"
                    : "text-muted-foreground hover:text-primary",
                )}
              >
                {label}
              </button>
            ))}
          </div>

          {(tab === "today" || tab === "choghadiya") && (
            <div className="flex flex-wrap items-center gap-1.5">
              <div className="inline-flex rounded-full border border-border bg-card p-1 text-xs">
                {(
                  [
                    [-1, "Prev"],
                    [0, "Today"],
                    [1, "Next"],
                  ] as const
                ).map(([offset, label]) => {
                  const target =
                    offset === 0 ? todayStr : shiftIsoDate(selectedDate, offset);
                  const active = offset === 0 && selectedDate === todayStr;
                  return (
                    <button
                      key={label}
                      type="button"
                      onClick={() => setSelectedDate(target)}
                      className={cn(
                        "cursor-pointer rounded-full px-3 py-1 transition-colors",
                        active
                          ? "bg-primary/15 font-medium text-primary"
                          : "text-muted-foreground hover:text-primary",
                      )}
                    >
                      {label}
                    </button>
                  );
                })}
              </div>
              <input
                type="date"
                value={selectedDate}
                onChange={(e) => {
                  if (e.target.value) setSelectedDate(e.target.value);
                }}
                aria-label="Choose Panchang date"
                className="field w-auto py-1.5 text-xs"
              />
            </div>
          )}
        </div>

        {/* Loading State */}
        {loading && !daily && (tab === "today" || tab === "choghadiya") ? (
          <div className="flex min-h-[38vh] items-center justify-center">
            <CosmicLoader compact label="Calculating astronomical Panchang" />
          </div>
        ) : null}

        {/* TAB 1: TODAY'S PANCHANG */}
        {tab === "today" && daily && (
          <div className={cn("space-y-6 transition-opacity", loading && "opacity-60")}>
            {/* Today's Festivals Banner */}
            {daily.festivals.length > 0 && (
              <GlowCard className="border-primary/30 bg-primary/5 p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <Sparkles className="size-4 shrink-0 text-primary" />
                  <span className="text-xs font-medium tracking-wider text-primary uppercase">
                    Today&apos;s Observances:
                  </span>
                  {daily.festivals.map((f) => (
                    <span
                      key={f.name}
                      className={cn(
                        "rounded-full border px-2.5 py-0.5 text-xs font-medium",
                        festivalBadge(f.category),
                      )}
                    >
                      {f.name}
                    </span>
                  ))}
                </div>
              </GlowCard>
            )}

            {/* Sunrise / Sunset / Moon Strip */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <GlowCard className="p-4">
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Sunrise className="size-4 text-amber-600" /> Sunrise
                </p>
                <p className="mt-1 font-display text-2xl font-semibold text-foreground">
                  {daily.sunrise}
                </p>
              </GlowCard>
              <GlowCard className="p-4">
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Sunset className="size-4 text-rose-600" /> Sunset
                </p>
                <p className="mt-1 font-display text-2xl font-semibold text-foreground">
                  {daily.sunset}
                </p>
              </GlowCard>
              <GlowCard className="p-4">
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Clock className="size-4 text-primary" /> Day Duration
                </p>
                <p className="mt-1 font-display text-2xl font-semibold text-foreground">
                  {daily.day_duration}
                </p>
              </GlowCard>
              <GlowCard className="p-4">
                <p className="flex items-center gap-1.5 text-xs text-muted-foreground">
                  <Moon className="size-4 text-primary" /> Moonrise / Set
                </p>
                <p className="mt-1.5 text-sm font-medium text-foreground">
                  {daily.moonrise ?? "—"} / {daily.moonset ?? "—"}
                </p>
              </GlowCard>
            </div>

            {/* 5 Core Panchang Limbs */}
            <GlowCard className="p-6">
              <div className="mb-4 flex flex-wrap items-end justify-between gap-2">
                <div>
                  <p className="eyebrow">Panchang Angas · {daily.weekday}</p>
                  <h2 className="mt-1 font-display text-2xl font-semibold text-foreground">
                    Five Core Limbs
                  </h2>
                </div>
                <span className="text-xs text-muted-foreground">
                  Moon: {daily.hindu_date.moon_rashi} · Sun: {daily.hindu_date.sun_rashi}
                </span>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {[
                  {
                    label: "Tithi",
                    main: `${daily.tithi.paksha?.split(" ")[0] ?? ""} ${daily.tithi.name}`.trim(),
                    sub: `Ends ${daily.tithi.ends_at}`,
                    next: daily.tithi.next_name ? `Next: ${daily.tithi.next_name}` : undefined,
                  },
                  {
                    label: "Nakshatra",
                    main: daily.nakshatra.name,
                    sub: `Ends ${daily.nakshatra.ends_at}`,
                    next: daily.nakshatra.next_name
                      ? `Next: ${daily.nakshatra.next_name}`
                      : undefined,
                  },
                  {
                    label: "Yoga",
                    main: daily.yoga.name,
                    sub: `Ends ${daily.yoga.ends_at}`,
                    next: daily.yoga.next_name ? `Next: ${daily.yoga.next_name}` : undefined,
                  },
                  {
                    label: "1st Karana",
                    main: daily.karana.name,
                    sub: `Ends ${daily.karana.ends_at}`,
                    next: daily.karana.next_name ? `Next: ${daily.karana.next_name}` : undefined,
                  },
                  ...(daily.second_karana
                    ? [
                        {
                          label: "2nd Karana",
                          main: daily.second_karana.name,
                          sub: `Ends ${daily.second_karana.ends_at}`,
                          next: daily.second_karana.next_name
                            ? `Next: ${daily.second_karana.next_name}`
                            : undefined,
                        },
                      ]
                    : []),
                  {
                    label: "Hindu Month & Year",
                    main: daily.hindu_date.lunar_month,
                    sub: `Vikram ${daily.hindu_date.vikram_samvat} · Shaka ${daily.hindu_date.shaka_samvat}`,
                    next: `${system.charAt(0).toUpperCase() + system.slice(1)} system`,
                  },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-xl border border-border bg-muted/45 p-4"
                  >
                    <p className="text-[11px] font-medium tracking-wider text-primary uppercase">
                      {item.label}
                    </p>
                    <p className="mt-1 font-display text-2xl leading-tight font-semibold text-foreground">
                      {item.main}
                    </p>
                    <p className="mt-1 text-xs font-medium text-muted-foreground">{item.sub}</p>
                    {item.next && (
                      <p className="mt-0.5 text-[11px] text-muted-foreground/85">{item.next}</p>
                    )}
                  </div>
                ))}
              </div>
            </GlowCard>

            {/* Auspicious vs Inauspicious Windows */}
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <GlowCard className="border-emerald-600/25 bg-emerald-50/60 p-5">
                <p className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-emerald-800 uppercase">
                  <Sparkles className="size-3.5" /> Auspicious Timing
                </p>
                <div className="mt-3 rounded-xl border border-emerald-600/25 bg-card/85 p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-display text-2xl font-semibold text-foreground">
                      {daily.abhijit_muhurat.name}
                    </span>
                    <span className="rounded-full border border-emerald-600/30 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                      Good
                    </span>
                  </div>
                  <p className="mt-1 text-base font-medium text-emerald-900">
                    {daily.abhijit_muhurat.start} – {daily.abhijit_muhurat.end}
                  </p>
                  {daily.abhijit_muhurat.note && (
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      {daily.abhijit_muhurat.note}
                    </p>
                  )}
                </div>
              </GlowCard>

              <GlowCard className="border-rose-600/25 bg-rose-50/50 p-5">
                <p className="flex items-center gap-1.5 text-xs font-medium tracking-wider text-rose-800 uppercase">
                  <AlertTriangle className="size-3.5" /> Inauspicious Timings
                </p>
                <div className="mt-3 space-y-2.5">
                  {[daily.rahu_kaal, daily.yamaganda, daily.gulika_kaal].map((w) => (
                    <div
                      key={w.name}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-600/20 bg-card/85 px-4 py-2.5"
                    >
                      <span className="text-sm font-medium text-foreground">{w.name}</span>
                      <span className="text-sm font-medium text-rose-800">
                        {w.start} – {w.end}
                      </span>
                    </div>
                  ))}
                </div>
              </GlowCard>
            </div>
          </div>
        )}

        {/* TAB 2: CHOGHADIYA */}
        {tab === "choghadiya" && daily && (
          <div className={cn("space-y-5 transition-opacity", loading && "opacity-60")}>
            {/* Live Running Slot Banner */}
            {activeChogInfo && (
              <GlowCard className="border-primary/35 bg-primary/5 p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="eyebrow">Running Right Now</p>
                    <h2 className="mt-1 font-display text-3xl font-semibold text-foreground">
                      {activeChogInfo.slot.name} Choghadiya
                      <span className="ml-2 text-base font-sans font-normal text-muted-foreground">
                        ({activeChogInfo.slot.period === "day" ? "Day" : "Night"} · Ruler{" "}
                        {activeChogInfo.slot.ruler})
                      </span>
                    </h2>
                    <p className="mt-1 text-sm text-muted-foreground">
                      {activeChogInfo.slot.start} – {activeChogInfo.slot.end} · Ends in{" "}
                      <span className="font-medium text-foreground">
                        {activeChogInfo.minsLeft} min
                      </span>
                    </p>
                  </div>
                  <span
                    className={cn(
                      "rounded-full border px-4 py-1 text-sm font-medium",
                      chogBadge(activeChogInfo.slot.quality).pill,
                    )}
                  >
                    {chogBadge(activeChogInfo.slot.quality).label}
                  </span>
                </div>
              </GlowCard>
            )}

            <div className="flex items-center justify-between gap-2">
              <div className="inline-flex rounded-full border border-border bg-card p-1 text-sm">
                {(
                  [
                    ["day", `Day (${daily.sunrise} – ${daily.sunset})`],
                    ["night", `Night (${daily.sunset} – ${daily.next_sunrise})`],
                  ] as const
                ).map(([p, label]) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => setChogPeriod(p)}
                    className={cn(
                      "cursor-pointer rounded-full px-3.5 py-1.5 text-xs transition-colors sm:text-sm",
                      chogPeriod === p
                        ? "bg-primary font-medium text-primary-foreground"
                        : "text-muted-foreground hover:text-primary",
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              {(chogPeriod === "day" ? daily.day_choghadiya : daily.night_choghadiya).map(
                (slot) => {
                  const badge = chogBadge(slot.quality);
                  const isNow =
                    activeChogInfo?.slot.start_iso === slot.start_iso &&
                    activeChogInfo?.slot.period === slot.period;
                  return (
                    <GlowCard
                      key={`${slot.period}-${slot.index}`}
                      className={cn(
                        "p-4",
                        isNow && "border-primary ring-2 ring-primary/25",
                      )}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className={cn("size-2.5 rounded-full", badge.dot)} />
                          <span className="font-display text-2xl font-semibold text-foreground">
                            {slot.name}
                          </span>
                        </div>
                        <span
                          className={cn(
                            "rounded-full border px-2 py-0.5 text-[10px] font-medium",
                            badge.pill,
                          )}
                        >
                          {isNow ? "NOW" : badge.label}
                        </span>
                      </div>
                      <p className="mt-2 text-sm font-medium text-foreground">
                        {slot.start} – {slot.end}
                      </p>
                      <p className="mt-0.5 text-xs text-muted-foreground">
                        Ruler: {slot.ruler} · Slot {slot.index}/8
                      </p>
                    </GlowCard>
                  );
                },
              )}
            </div>
          </div>
        )}

        {/* TAB 3: HINDU CALENDAR & FESTIVALS */}
        {tab === "calendar" && (
          <div className="space-y-6">
            <GlowCard className="p-5 sm:p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">
                    {calendarData
                      ? `${calendarData.lunar_months_covered.join(" / ")} · VS ${calendarData.vikram_samvat}`
                      : "Hindu Calendar"}
                  </p>
                  <h2 className="mt-0.5 font-display text-3xl font-semibold text-foreground">
                    {calendarData?.month_label ?? `${calYear}-${calMonth}`}
                  </h2>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => stepMonth(-1)}
                    className="btn-ghost p-2"
                    aria-label="Previous month"
                  >
                    <ChevronLeft className="size-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setCalYear(Number(todayStr.slice(0, 4)));
                      setCalMonth(Number(todayStr.slice(5, 7)));
                    }}
                    className="btn-ghost px-3 py-1.5 text-xs"
                  >
                    This Month
                  </button>
                  <button
                    type="button"
                    onClick={() => stepMonth(1)}
                    className="btn-ghost p-2"
                    aria-label="Next month"
                  >
                    <ChevronRight className="size-4" />
                  </button>
                </div>
              </div>

              {loading && !calendarData ? (
                <div className="py-12">
                  <CosmicLoader compact label="Building Hindu calendar" />
                </div>
              ) : (
                <>
                  <div className="grid grid-cols-7 gap-1.5 text-center text-[11px] font-medium tracking-wider text-muted-foreground uppercase">
                    {WEEKDAYS_SHORT.map((d) => (
                      <div key={d} className="py-1">
                        {d}
                      </div>
                    ))}
                  </div>
                  <div className="mt-1 grid grid-cols-7 gap-1.5">
                    {Array.from({ length: leadingEmptyCells }).map((_, idx) => (
                      <div key={`empty-${idx}`} className="min-h-[68px]" />
                    ))}
                    {calendarData?.days.map((cell) => {
                      const isToday = cell.date === todayStr;
                      const isSelected = cell.date === selectedDate;
                      const hasFest = cell.festivals.some(
                        (f) => f.category === "festival" || f.category === "holiday",
                      );
                      return (
                        <button
                          key={cell.date}
                          type="button"
                          onClick={() => {
                            setSelectedDate(cell.date);
                            setTab("today");
                            topRef.current?.scrollIntoView({ behavior: "smooth" });
                          }}
                          className={cn(
                            "flex min-h-[70px] cursor-pointer flex-col items-start justify-between rounded-xl border p-2 text-left transition-all hover:border-primary/50 hover:bg-primary/5",
                            isSelected
                              ? "border-primary bg-primary/10"
                              : isToday
                                ? "border-primary/60 bg-amber-50/60"
                                : "border-border bg-card/80",
                          )}
                        >
                          <div className="flex w-full items-center justify-between gap-1">
                            <span
                              className={cn(
                                "text-sm font-semibold",
                                isToday ? "text-primary" : "text-foreground",
                              )}
                            >
                              {cell.day}
                            </span>
                            <div className="flex items-center gap-0.5">
                              {cell.is_purnima && (
                                <span
                                  title="Purnima (Full Moon)"
                                  className="size-2 rounded-full bg-amber-500"
                                />
                              )}
                              {cell.is_amavasya && (
                                <span
                                  title="Amavasya (New Moon)"
                                  className="size-2 rounded-full bg-slate-700"
                                />
                              )}
                              {cell.is_ekadashi && (
                                <span
                                  title="Ekadashi Vrat"
                                  className="size-2 rounded-full bg-emerald-600"
                                />
                              )}
                              {hasFest && (
                                <span
                                  title="Festival / Holiday"
                                  className="size-2 rounded-full bg-primary"
                                />
                              )}
                            </div>
                          </div>
                          <div className="w-full">
                            <p className="truncate text-[10px] leading-tight text-muted-foreground">
                              {cell.tithi_short}
                            </p>
                            {cell.festivals[0] && (
                              <p className="mt-0.5 truncate text-[9px] font-medium text-primary">
                                {cell.festivals[0].name}
                              </p>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>

                  {/* Legend */}
                  <div className="mt-4 flex flex-wrap gap-4 border-t border-border/60 pt-3 text-[11px] text-muted-foreground">
                    <span className="flex items-center gap-1.5">
                      <span className="size-2 rounded-full bg-amber-500" /> Purnima
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="size-2 rounded-full bg-slate-700" /> Amavasya
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="size-2 rounded-full bg-emerald-600" /> Ekadashi
                    </span>
                    <span className="flex items-center gap-1.5">
                      <span className="size-2 rounded-full bg-primary" /> Festival / Holiday
                    </span>
                  </div>
                </>
              )}
            </GlowCard>

            {/* Festivals & Holidays Directory */}
            <GlowCard className="p-6">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">Observances · {calYear}</p>
                  <h2 className="mt-0.5 font-display text-2xl font-semibold text-foreground">
                    Festivals, Vrats &amp; Holidays
                  </h2>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {FESTIVAL_FILTERS.map(([cat, label]) => (
                    <button
                      key={cat}
                      type="button"
                      onClick={() => setFestivalFilter(cat)}
                      className={cn(
                        "cursor-pointer rounded-full border px-3 py-1 text-xs transition-colors",
                        festivalFilter === cat
                          ? "border-primary bg-primary text-primary-foreground"
                          : "border-border bg-card text-muted-foreground hover:text-primary",
                      )}
                    >
                      {label}
                    </button>
                  ))}
                </div>
              </div>

              {filteredFestivals.length === 0 ? (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No observances match this filter.
                </p>
              ) : (
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  {filteredFestivals.map((f) => (
                    <button
                      key={`${f.date}-${f.name}`}
                      type="button"
                      onClick={() => {
                        setSelectedDate(f.date);
                        setTab("today");
                        topRef.current?.scrollIntoView({ behavior: "smooth" });
                      }}
                      className="cursor-pointer rounded-xl border border-border bg-muted/40 p-4 text-left transition-colors hover:border-primary/45 hover:bg-primary/5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <span className="font-medium text-foreground">{f.name}</span>
                        <span
                          className={cn(
                            "shrink-0 rounded-full border px-2 py-0.5 text-[10px] capitalize",
                            festivalBadge(f.category),
                          )}
                        >
                          {f.category}
                        </span>
                      </div>
                      <p className="mt-1 text-xs font-medium text-primary">
                        {formatDateDMY(f.date)} · {f.weekday}
                        {f.tithi_label ? ` · ${f.tithi_label}` : ""}
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-muted-foreground">
                        {f.description}
                      </p>
                    </button>
                  ))}
                </div>
              )}
            </GlowCard>
          </div>
        )}

        {/* TAB 4: AUSPICIOUS DATES (SHUBH MUHURAT) */}
        {tab === "muhurat" && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex flex-wrap gap-1.5">
                {MUHURAT_CATEGORIES.map(([cat, label]) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setMuhuratCategory(cat)}
                    className={cn(
                      "cursor-pointer rounded-full border px-3.5 py-1.5 text-xs font-medium transition-colors sm:text-sm",
                      muhuratCategory === cat
                        ? "border-primary bg-primary text-primary-foreground shadow-[0_0_16px_-4px_var(--primary)]"
                        : "border-border bg-card text-muted-foreground hover:text-primary",
                    )}
                  >
                    {label}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => stepMonth(-1)}
                  className="btn-ghost p-2"
                  aria-label="Previous month"
                >
                  <ChevronLeft className="size-4" />
                </button>
                <span className="min-w-[110px] text-center text-sm font-medium text-foreground">
                  {muhuratData?.month_label ?? `${calYear}-${calMonth}`}
                </span>
                <button
                  type="button"
                  onClick={() => stepMonth(1)}
                  className="btn-ghost p-2"
                  aria-label="Next month"
                >
                  <ChevronRight className="size-4" />
                </button>
              </div>
            </div>

            {loading && !muhuratData ? (
              <div className="flex min-h-[30vh] items-center justify-center">
                <CosmicLoader compact label="Scanning favorable muhurats" />
              </div>
            ) : muhuratData && muhuratData.dates.length > 0 ? (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {muhuratData.dates.map((item) => (
                  <GlowCard key={item.date} className="flex flex-col justify-between p-5">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="font-display text-2xl font-semibold text-foreground">
                            {formatDateDMY(item.date)}
                          </p>
                          <p className="text-xs text-muted-foreground">{item.weekday}</p>
                        </div>
                        <span className="rounded-full border border-emerald-600/30 bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
                          {item.quality_score}%
                        </span>
                      </div>

                      <div className="mt-3 rounded-xl border border-emerald-600/20 bg-emerald-50/60 px-3 py-2 text-xs">
                        <span className="block text-[10px] tracking-wider text-emerald-800 uppercase">
                          Best Window (Rahu-Kaal Safe)
                        </span>
                        <span className="font-medium text-emerald-950">
                          {item.window_start} – {item.window_end}
                        </span>
                      </div>

                      <p className="mt-2.5 text-xs leading-relaxed text-muted-foreground">
                        {item.reason}
                      </p>
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setSelectedDate(item.date);
                        setTab("today");
                        topRef.current?.scrollIntoView({ behavior: "smooth" });
                      }}
                      className="btn-ghost mt-4 w-full py-1.5 text-xs"
                    >
                      <CalendarDays className="size-3.5" /> View Full Panchang
                    </button>
                  </GlowCard>
                ))}
              </div>
            ) : (
              <GlowCard className="p-8 text-center">
                <p className="font-display text-2xl font-semibold text-foreground">
                  No major muhurat dates in {muhuratData?.month_label ?? "this month"}
                </p>
                <p className="mt-1 text-sm text-muted-foreground">
                  For Marriage, classical rules also skip Kharmas (mid-Dec to mid-Jan &amp;
                  mid-Mar to mid-Apr). Try checking the next month!
                </p>
                <button
                  type="button"
                  onClick={() => stepMonth(1)}
                  className="btn-gold mt-4 px-5 py-2 text-sm"
                >
                  Check Next Month
                </button>
              </GlowCard>
            )}
          </div>
        )}
      </main>
    </div>
  );
}
