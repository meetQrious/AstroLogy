import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Compass,
  Grid3X3,
  Hash,
  HelpCircle,
  HeartHandshake,
  Lightbulb,
  Orbit,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Star,
  UserCheck,
} from "lucide-react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { toast } from "sonner";

import {
  calculateNumerology,
  getDoshaYogaScan,
  getSadeSatiReport,
  listBirthProfiles,
} from "../api/client";
import {
  doshaHumanStatus,
  DOSHA_PLAIN_IMPACT,
  formatTimeRemaining,
  HOUSE_LIFE_AREA,
  LO_SHU_CELL_META,
  phaseProgressPercent,
  PLANE_PLAIN_LABELS,
  SADE_SATI_ACTIONS,
  TERM_GLOSSARY,
  YOGA_CATEGORY_HELP,
} from "../lib/toolsExplain";
import { cn, formatDateDMY } from "../lib/utils";
import type {
  BirthProfile,
  DoshaYogaScanResponse,
  LoShuCell,
  NumerologyGender,
  NumerologyResponse,
  PersonalTransitItem,
  SadeSatiReportResponse,
  SaturnPhaseStatus,
  UserProfile,
} from "../types";
import { AppHeader } from "./astro/AppHeader";
import { CosmicLoader } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";

type ToolTab = "sade-sati" | "dosha-yoga" | "numerology";

const VALID_TABS: readonly ToolTab[] = ["sade-sati", "dosha-yoga", "numerology"];

function normalizeTab(raw?: string): ToolTab {
  if (raw && (VALID_TABS as readonly string[]).includes(raw)) {
    return raw as ToolTab;
  }
  return "sade-sati";
}

function statusBadgeClasses(status: SaturnPhaseStatus): string {
  if (status === "active") {
    return "border-rose-300 bg-rose-50 text-rose-800";
  }
  if (status === "upcoming") {
    return "border-sky-300 bg-sky-50 text-sky-800";
  }
  return "border-border bg-muted/45 text-muted-foreground";
}

function statusLabel(status: SaturnPhaseStatus): string {
  if (status === "active") return "YOU ARE HERE";
  if (status === "upcoming") return "UPCOMING";
  return "COMPLETED";
}

function compatBadgeClasses(label: "Excellent" | "Good" | "Balanced" | "Needs Care"): string {
  if (label === "Excellent") return "border-emerald-300 bg-emerald-50 text-emerald-800";
  if (label === "Good") return "border-sky-300 bg-sky-50 text-sky-800";
  if (label === "Balanced") return "border-amber-300 bg-amber-50 text-amber-800";
  return "border-rose-300 bg-rose-50 text-rose-800";
}

/** Tiny hover/tap tooltip for explaining astrology & numerology terms in plain English. */
function InfoTip({ text, label }: { text: string; label?: string }) {
  const [open, setOpen] = useState(false);

  return (
    <span
      className="relative inline-flex align-middle"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        onClick={(e) => {
          e.preventDefault();
          e.stopPropagation();
          setOpen((v) => !v);
        }}
        aria-label={label ? `What is ${label}?` : "More info"}
        className="ml-1 inline-flex size-4 cursor-pointer items-center justify-center rounded-full text-muted-foreground transition-colors hover:text-primary"
      >
        <HelpCircle className="size-3.5" />
      </button>
      {open && (
        <span
          role="tooltip"
          className="absolute bottom-full left-1/2 z-40 mb-2 w-60 -translate-x-1/2 rounded-xl border border-border bg-card p-2.5 text-left font-sans text-[11px] leading-relaxed font-normal normal-case tracking-normal text-foreground shadow-lg"
        >
          {text}
        </span>
      )}
    </span>
  );
}

function TransitMiniCard({
  item,
  showDetails,
}: {
  item: PersonalTransitItem;
  showDetails: boolean;
}) {
  const lagnaArea = HOUSE_LIFE_AREA[item.house_from_lagna] ?? `House ${item.house_from_lagna}`;
  const badgeTone =
    item.mood === "supportive"
      ? "border-emerald-200 bg-emerald-50 text-emerald-800"
      : item.mood === "caution"
        ? "border-amber-200 bg-amber-50 text-amber-800"
        : "border-border bg-muted/45 text-muted-foreground";
  const badgeText =
    item.mood === "supportive" ? "Helpful" : item.mood === "caution" ? "Be patient" : "Steady";

  return (
    <div className="rounded-xl border border-border bg-card/90 p-3.5 transition-colors hover:border-primary/40">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="font-display text-xl font-semibold text-foreground">{item.planet}</p>
          <p className="text-xs font-medium text-primary">{lagnaArea}</p>
        </div>
        <span className={cn("shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-medium", badgeTone)}>
          {badgeText}
        </span>
      </div>
      {item.retrograde && (
        <p className="mt-1.5 inline-flex items-center rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[10px] font-medium text-amber-800">
          Review & rethink phase
          <InfoTip text={TERM_GLOSSARY.retrograde} label="Retrograde" />
        </p>
      )}
      <p className="mt-2 text-xs leading-relaxed text-foreground/85">
        {item.mood === "supportive"
          ? `${item.planet} is currently boosting your ${lagnaArea.toLowerCase()}.`
          : item.mood === "caution"
            ? `${item.planet} asks for extra patience around ${lagnaArea.toLowerCase()}.`
            : `${item.planet} brings calm, steady energy to ${lagnaArea.toLowerCase()}.`}
      </p>
      {showDetails && (
        <p className="mt-2 rounded-lg border border-border bg-secondary/40 px-2.5 py-1.5 text-[11px] text-muted-foreground">
          {item.current_sign} · H{item.house_from_lagna} from Lagna · H{item.house_from_moon} from
          Moon
          {item.dignity ? ` · ${item.dignity}` : ""}
          {item.retrograde ? " · Retrograde" : ""}
        </p>
      )}
    </div>
  );
}

export function ToolsPage({
  user,
  onLogout,
}: {
  user: UserProfile;
  onLogout: () => void;
}) {
  const { toolTab } = useParams<{ toolTab?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();

  const activeTab = normalizeTab(toolTab);
  const queryProfileId = searchParams.get("profile") ?? "";

  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [loadingProfiles, setLoadingProfiles] = useState(true);
  const [selectedProfileId, setSelectedProfileId] = useState<string>("");

  // Tab 1: Sade Sati
  const [sadeSati, setSadeSati] = useState<SadeSatiReportResponse | null>(null);
  const [loadingSadeSati, setLoadingSadeSati] = useState(false);
  const [showTransitDetails, setShowTransitDetails] = useState(false);
  const [showNeutralTransits, setShowNeutralTransits] = useState(false);
  const [showFullTimeline, setShowFullTimeline] = useState(false);

  // Tab 2: Dosha & Yoga
  const [scan, setScan] = useState<DoshaYogaScanResponse | null>(null);
  const [loadingScan, setLoadingScan] = useState(false);
  const [showChartProof, setShowChartProof] = useState(false);

  // Tab 3: Numerology
  const [numMode, setNumMode] = useState<"profile" | "date">("profile");
  const [numBirthDate, setNumBirthDate] = useState("1995-07-18");
  const [numFullName, setNumFullName] = useState("");
  const [numGender, setNumGender] = useState<NumerologyGender | "">("");
  const [numCheckNames, setNumCheckNames] = useState("");
  const [numerology, setNumerology] = useState<NumerologyResponse | null>(null);
  const [loadingNum, setLoadingNum] = useState(false);
  const [selectedLoShuDigit, setSelectedLoShuDigit] = useState<number>(5);
  const [showAllPlanes, setShowAllPlanes] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function load() {
      setLoadingProfiles(true);
      try {
        const list = await listBirthProfiles();
        if (cancelled) return;
        setProfiles(list);
        if (queryProfileId && list.some((p) => p.id === queryProfileId)) {
          setSelectedProfileId(queryProfileId);
        } else if (list.length > 0) {
          setSelectedProfileId(list[0].id);
        } else {
          setNumMode("date");
        }
      } catch (err) {
        if (!cancelled) {
          toast.error(err instanceof Error ? err.message : "Could not load saved profiles.");
        }
      } finally {
        if (!cancelled) setLoadingProfiles(false);
      }
    }
    void load();
    return () => {
      cancelled = true;
    };
  }, [queryProfileId]);

  const handleProfileChange = useCallback(
    (nextId: string) => {
      setSelectedProfileId(nextId);
      const next = new URLSearchParams(searchParams);
      if (nextId) next.set("profile", nextId);
      else next.delete("profile");
      setSearchParams(next, { replace: true });
    },
    [searchParams, setSearchParams],
  );

  const switchTab = (tab: ToolTab) => {
    const qs = selectedProfileId ? `?profile=${selectedProfileId}` : "";
    navigate(`/tools/${tab}${qs}`);
  };

  useEffect(() => {
    if (activeTab !== "sade-sati" || !selectedProfileId) return;
    let cancelled = false;
    async function fetchSadeSati() {
      setLoadingSadeSati(true);
      try {
        const data = await getSadeSatiReport(selectedProfileId);
        if (!cancelled) setSadeSati(data);
      } catch (err) {
        if (!cancelled) {
          toast.error(err instanceof Error ? err.message : "Failed to load Sade Sati report.");
        }
      } finally {
        if (!cancelled) setLoadingSadeSati(false);
      }
    }
    void fetchSadeSati();
    return () => {
      cancelled = true;
    };
  }, [activeTab, selectedProfileId]);

  useEffect(() => {
    if (activeTab !== "dosha-yoga" || !selectedProfileId) return;
    let cancelled = false;
    async function fetchScan() {
      setLoadingScan(true);
      try {
        const data = await getDoshaYogaScan(selectedProfileId);
        if (!cancelled) setScan(data);
      } catch (err) {
        if (!cancelled) {
          toast.error(err instanceof Error ? err.message : "Failed to run Dosha & Yoga scan.");
        }
      } finally {
        if (!cancelled) setLoadingScan(false);
      }
    }
    void fetchScan();
    return () => {
      cancelled = true;
    };
  }, [activeTab, selectedProfileId]);

  const runNumerology = useCallback(
    async (opts?: { forceProfileId?: string; silent?: boolean }) => {
      const targetProfileId = opts?.forceProfileId ?? selectedProfileId;
      const compareList = numCheckNames
        .split(/[\n,]/)
        .map((s) => s.trim())
        .filter(Boolean)
        .slice(0, 12);

      if (numMode === "profile" && !targetProfileId) {
        if (!opts?.silent) toast.error("Please select a saved profile or switch to Date Only.");
        return;
      }
      if (numMode === "date" && !numBirthDate) {
        if (!opts?.silent) toast.error("Please enter a birth date.");
        return;
      }

      setLoadingNum(true);
      try {
        const res = await calculateNumerology({
          profile_id: numMode === "profile" ? targetProfileId : undefined,
          birth_date: numMode === "date" ? numBirthDate : undefined,
          full_name: numFullName.trim() || undefined,
          gender: numGender || undefined,
          include_kua: Boolean(numGender),
          check_names: compareList,
        });
        setNumerology(res);
        // Auto-select first missing number (or 5) so the explanation panel is instantly useful
        if (res.missing_numbers.length > 0) {
          setSelectedLoShuDigit(res.missing_numbers[0].number);
        } else {
          setSelectedLoShuDigit(res.moolank.number);
        }
      } catch (err) {
        if (!opts?.silent) {
          toast.error(err instanceof Error ? err.message : "Failed to calculate numerology.");
        }
      } finally {
        setLoadingNum(false);
      }
    },
    [numBirthDate, numCheckNames, numFullName, numGender, numMode, selectedProfileId],
  );

  useEffect(() => {
    if (activeTab !== "numerology" || numMode !== "profile" || !selectedProfileId) return;
    if (numerology && numerology.birth_date) {
      const prof = profiles.find((p) => p.id === selectedProfileId);
      if (prof && numerology.subject_name === prof.name) return;
    }
    void runNumerology({ forceProfileId: selectedProfileId, silent: true });
  }, [activeTab, numMode, numerology, profiles, runNumerology, selectedProfileId]);

  const handleNumerologySubmit = (e: FormEvent) => {
    e.preventDefault();
    void runNumerology();
  };

  // Tab 1 derived helpers
  const actionGuide = sadeSati
    ? SADE_SATI_ACTIONS[sadeSati.current_phase?.kind ?? "none"]
    : SADE_SATI_ACTIONS.none;

  const groupedTransits = useMemo(() => {
    if (!sadeSati) return { supportive: [], caution: [], neutral: [] };
    return {
      supportive: sadeSati.personal_transits.filter((t) => t.mood === "supportive"),
      caution: sadeSati.personal_transits.filter((t) => t.mood === "caution"),
      neutral: sadeSati.personal_transits.filter((t) => t.mood === "neutral"),
    };
  }, [sadeSati]);

  const activeCycle = useMemo(() => {
    if (!sadeSati) return null;
    return (
      sadeSati.cycles.find((c) => c.status === "active") ??
      sadeSati.cycles.find((c) => c.status === "upcoming") ??
      null
    );
  }, [sadeSati]);

  const visibleCycles = useMemo(() => {
    if (!sadeSati) return [];
    if (showFullTimeline || !activeCycle) return sadeSati.cycles;
    return [activeCycle];
  }, [activeCycle, sadeSati, showFullTimeline]);

  // Tab 2 derived balance meter
  const balanceStats = useMemo(() => {
    if (!scan) return { yogaPct: 0, balancedPct: 0, doshaPct: 0 };
    const total = Math.max(
      1,
      scan.active_yogas_count + scan.cancelled_doshas_count + scan.active_doshas_count,
    );
    return {
      yogaPct: Math.round((scan.active_yogas_count / total) * 100),
      balancedPct: Math.round((scan.cancelled_doshas_count / total) * 100),
      doshaPct: Math.round((scan.active_doshas_count / total) * 100),
    };
  }, [scan]);

  // Tab 3 derived helpers
  const loShuOrdered = useMemo(() => {
    if (!numerology) return [];
    return [...numerology.lo_shu_cells].sort((a, b) => a.row - b.row || a.col - b.col);
  }, [numerology]);

  const selectedCell: LoShuCell | null = useMemo(() => {
    if (!numerology) return null;
    return (
      numerology.lo_shu_cells.find((c) => c.number === selectedLoShuDigit) ??
      numerology.lo_shu_cells[0] ??
      null
    );
  }, [numerology, selectedLoShuDigit]);

  const displayedPlanes = useMemo(() => {
    if (!numerology) return [];
    if (showAllPlanes) return numerology.lo_shu_planes;
    const sorted = [...numerology.lo_shu_planes].sort((a, b) => b.percentage - a.percentage);
    const complete = sorted.filter((p) => p.status === "complete");
    const weakest = sorted.filter((p) => p.status === "empty").slice(0, 2);
    const picks = [...complete.slice(0, 3), ...weakest];
    if (picks.length < 3) {
      for (const p of sorted) {
        if (!picks.some((x) => x.key === p.key)) picks.push(p);
        if (picks.length >= 4) break;
      }
    }
    return picks;
  }, [numerology, showAllPlanes]);

  const needsProfile = (activeTab === "sade-sati" || activeTab === "dosha-yoga") && !selectedProfileId;

  return (
    <div className="min-h-screen pb-16">
      <AppHeader email={user.email} onLogout={onLogout} />

      <main className="mx-auto mt-8 max-w-5xl px-4">
        {/* Hero Header */}
        <section>
          <p className="eyebrow flex items-center gap-1.5">
            <Compass className="size-3.5 text-primary" /> Easy-to-Read Vedic Insights
          </p>
          <h1 className="mt-1 font-display text-4xl font-semibold text-gold sm:text-5xl">
            Astro Tools
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-muted-foreground">
            Clear, plain-language breakdowns of your Saturn phase, chart strengths & doshas, and
            personal numerology — with optional astrology details whenever you want to look deeper.
          </p>
        </section>

        {/* Tabs */}
        <div
          role="tablist"
          aria-label="Astro tools"
          className="no-scrollbar mt-6 inline-flex max-w-full overflow-x-auto rounded-full border border-border bg-card p-1 shadow-[var(--shadow-soft)]"
        >
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "sade-sati"}
            onClick={() => switchTab("sade-sati")}
            className={cn(
              "flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-sm whitespace-nowrap transition-all",
              activeTab === "sade-sati"
                ? "bg-primary font-medium text-primary-foreground shadow-[0_0_18px_-4px_var(--primary)]"
                : "text-muted-foreground hover:text-primary",
            )}
          >
            <Orbit className="size-4" /> Sade Sati & Transits
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "dosha-yoga"}
            onClick={() => switchTab("dosha-yoga")}
            className={cn(
              "flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-sm whitespace-nowrap transition-all",
              activeTab === "dosha-yoga"
                ? "bg-primary font-medium text-primary-foreground shadow-[0_0_18px_-4px_var(--primary)]"
                : "text-muted-foreground hover:text-primary",
            )}
          >
            <ShieldAlert className="size-4" /> Dosha & Yoga Scanner
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "numerology"}
            onClick={() => switchTab("numerology")}
            className={cn(
              "flex shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-4 py-2 text-sm whitespace-nowrap transition-all",
              activeTab === "numerology"
                ? "bg-primary font-medium text-primary-foreground shadow-[0_0_18px_-4px_var(--primary)]"
                : "text-muted-foreground hover:text-primary",
            )}
          >
            <Hash className="size-4" /> Numerology & Lo Shu
          </button>
        </div>

        {/* Profile Selector */}
        {activeTab !== "numerology" && (
          <GlowCard className="mt-6 p-4">
            <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
              <div className="flex items-center gap-2 text-sm font-medium text-foreground">
                <UserCheck className="size-4 text-primary" />
                Select Saved Birth Profile
              </div>
              {loadingProfiles ? (
                <span className="text-xs text-muted-foreground">Loading profiles…</span>
              ) : profiles.length === 0 ? (
                <Link to="/profiles" className="btn-gold px-4 py-2 text-xs">
                  Create a Birth Profile
                </Link>
              ) : (
                <select
                  aria-label="Birth profile"
                  value={selectedProfileId}
                  onChange={(e) => handleProfileChange(e.target.value)}
                  className="field max-w-sm py-2 text-sm"
                >
                  {profiles.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name} ({formatDateDMY(p.birth_date)})
                    </option>
                  ))}
                </select>
              )}
            </div>
          </GlowCard>
        )}

        {needsProfile && !loadingProfiles && (
          <GlowCard className="mt-6 p-8 text-center">
            <p className="font-display text-2xl text-foreground">No birth profile selected</p>
            <p className="mt-2 text-sm text-muted-foreground">
              Add a saved birth profile first to check your Saturn phase, transits, and Doshas &
              Yogas — or open Numerology to test any birth date right away.
            </p>
            <div className="mt-5 flex flex-wrap justify-center gap-3">
              <Link to="/profiles" className="btn-gold px-5 py-2.5 text-sm">
                Go to Profiles
              </Link>
              <button
                type="button"
                onClick={() => switchTab("numerology")}
                className="btn-ghost px-5 py-2.5 text-sm"
              >
                Open Numerology
              </button>
            </div>
          </GlowCard>
        )}

        {/* ── TAB 1: SADE SATI & PERSONAL TRANSITS ─────────────────────────── */}
        {activeTab === "sade-sati" && selectedProfileId && (
          <section className="mt-6 space-y-6">
            {loadingSadeSati || !sadeSati ? (
              <div className="flex justify-center py-14">
                <CosmicLoader compact label="Calculating your Saturn phase & transits" />
              </div>
            ) : (
              <>
                {/* Bottom-Line Plain English Summary */}
                <GlowCard
                  className={cn(
                    "p-6",
                    sadeSati.current_status === "sade_sati"
                      ? "border-rose-300 bg-rose-50/70"
                      : sadeSati.current_status === "dhaiya"
                        ? "border-amber-300 bg-amber-50/70"
                        : "border-emerald-300 bg-emerald-50/70",
                  )}
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="max-w-2xl">
                      <p className="eyebrow">
                        Your Bottom Line · As of {formatDateDMY(sadeSati.as_of_date)}
                        <InfoTip
                          text={
                            sadeSati.current_status === "dhaiya"
                              ? TERM_GLOSSARY.dhaiya
                              : TERM_GLOSSARY.sadeSati
                          }
                          label="Sade Sati"
                        />
                      </p>
                      <h2 className="mt-1 font-display text-3xl font-semibold text-foreground">
                        {sadeSati.current_status === "none"
                          ? "Good news — no tough Saturn phase right now"
                          : sadeSati.current_label}
                      </h2>
                      <p className="mt-2 text-sm text-foreground/90">{actionGuide.headline}</p>
                    </div>
                    {sadeSati.current_phase && (
                      <div className="rounded-2xl border border-border bg-card/90 px-4 py-3 text-center">
                        <p className="text-[11px] font-medium text-muted-foreground">
                          Time remaining
                        </p>
                        <p className="font-display text-2xl font-semibold text-primary">
                          {formatTimeRemaining(
                            sadeSati.current_phase.end_date,
                            sadeSati.as_of_date,
                          )}
                        </p>
                        <p className="text-[11px] text-muted-foreground">
                          Ends {formatDateDMY(sadeSati.current_phase.end_date)}
                        </p>
                      </div>
                    )}
                  </div>

                  {/* Active Phase Progress Bar */}
                  {sadeSati.current_phase && (
                    <div className="mt-5 rounded-xl border border-border bg-card/85 p-3.5">
                      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                        <span className="font-medium text-foreground">
                          Started {formatDateDMY(sadeSati.current_phase.start_date)}
                        </span>
                        <span className="font-semibold text-primary">
                          {phaseProgressPercent(
                            sadeSati.current_phase.start_date,
                            sadeSati.current_phase.end_date,
                            sadeSati.as_of_date,
                          )}
                          % complete
                        </span>
                        <span className="font-medium text-foreground">
                          Ends {formatDateDMY(sadeSati.current_phase.end_date)}
                        </span>
                      </div>
                      <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-muted">
                        <div
                          className={cn(
                            "h-full rounded-full transition-all",
                            sadeSati.current_status === "sade_sati"
                              ? "bg-rose-500"
                              : "bg-amber-500",
                          )}
                          style={{
                            width: `${phaseProgressPercent(
                              sadeSati.current_phase.start_date,
                              sadeSati.current_phase.end_date,
                              sadeSati.as_of_date,
                            )}%`,
                          }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Practical Do / Avoid Guide */}
                  <div className="mt-5 grid gap-3 sm:grid-cols-2">
                    <div className="rounded-xl border border-emerald-200 bg-card/90 p-3.5">
                      <p className="flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                        <CheckCircle2 className="size-4" /> What to focus on
                      </p>
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-foreground/85">
                        {actionGuide.doList.map((tip) => (
                          <li key={tip}>{tip}</li>
                        ))}
                      </ul>
                    </div>
                    <div className="rounded-xl border border-amber-200 bg-card/90 p-3.5">
                      <p className="flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                        <AlertTriangle className="size-4" /> What to avoid
                      </p>
                      <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-foreground/85">
                        {actionGuide.avoidList.map((tip) => (
                          <li key={tip}>{tip}</li>
                        ))}
                      </ul>
                    </div>
                  </div>
                </GlowCard>

                {/* Spotlight Life Areas (translated Double Transit) */}
                {sadeSati.double_transit_houses_from_lagna.length > 0 && (
                  <GlowCard className="p-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <p className="eyebrow">
                          This Year&apos;s Spotlight Areas
                          <InfoTip text={TERM_GLOSSARY.doubleTransit} label="Double Transit" />
                        </p>
                        <p className="mt-1 text-sm text-foreground/90">
                          Both growth (Jupiter) and effort (Saturn) are focused on these parts of
                          your life — big milestones are most likely here:
                        </p>
                      </div>
                    </div>
                    <div className="mt-3 flex flex-wrap gap-2">
                      {sadeSati.double_transit_houses_from_lagna.map((h) => (
                        <span
                          key={h}
                          className="inline-flex items-center gap-1.5 rounded-full border border-primary/30 bg-primary/10 px-3.5 py-1.5 text-xs font-medium text-primary"
                        >
                          <Sparkles className="size-3.5" />
                          {HOUSE_LIFE_AREA[h] ?? `House ${h}`}
                        </span>
                      ))}
                    </div>
                  </GlowCard>
                )}

                {/* Grouped 9-Planet Personal Transits */}
                <GlowCard className="p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="eyebrow">Planets Right Now</p>
                      <h3 className="font-display text-2xl font-semibold">
                        What&apos;s Helping You vs What Needs Patience
                      </h3>
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowTransitDetails((v) => !v)}
                      className="btn-ghost px-3.5 py-1.5 text-xs"
                    >
                      {showTransitDetails ? "Hide chart details" : "Show chart details"}
                    </button>
                  </div>

                  <div className="mt-5 grid gap-5 lg:grid-cols-2">
                    <div>
                      <p className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                        <CheckCircle2 className="size-4" /> Working in your favor (
                        {groupedTransits.supportive.length})
                      </p>
                      {groupedTransits.supportive.length === 0 ? (
                        <p className="rounded-xl border border-border bg-secondary/25 p-3 text-xs text-muted-foreground">
                          Most planets are steady right now — consistency brings the best results.
                        </p>
                      ) : (
                        <div className="space-y-2.5">
                          {groupedTransits.supportive.map((t) => (
                            <TransitMiniCard
                              key={t.planet}
                              item={t}
                              showDetails={showTransitDetails}
                            />
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <p className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold text-amber-900">
                        <AlertTriangle className="size-4" /> Slow down & be careful (
                        {groupedTransits.caution.length})
                      </p>
                      {groupedTransits.caution.length === 0 ? (
                        <p className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-xs text-emerald-800">
                          No major planets are causing friction right now!
                        </p>
                      ) : (
                        <div className="space-y-2.5">
                          {groupedTransits.caution.map((t) => (
                            <TransitMiniCard
                              key={t.planet}
                              item={t}
                              showDetails={showTransitDetails}
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  </div>

                  {groupedTransits.neutral.length > 0 && (
                    <div className="mt-5 border-t border-border pt-4">
                      <button
                        type="button"
                        onClick={() => setShowNeutralTransits((v) => !v)}
                        className="inline-flex cursor-pointer items-center gap-1.5 text-xs font-medium text-primary hover:underline"
                      >
                        {showNeutralTransits ? (
                          <ChevronUp className="size-4" />
                        ) : (
                          <ChevronDown className="size-4" />
                        )}
                        {showNeutralTransits ? "Hide" : "Show"} {groupedTransits.neutral.length}{" "}
                        steady / neutral planets
                      </button>
                      {showNeutralTransits && (
                        <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                          {groupedTransits.neutral.map((t) => (
                            <TransitMiniCard
                              key={t.planet}
                              item={t}
                              showDetails={showTransitDetails}
                            />
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </GlowCard>

                {/* Visual Sade Sati Journey Bar & Timeline */}
                <GlowCard className="p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="eyebrow">Your Saturn Journey</p>
                      <h3 className="font-display text-2xl font-semibold">
                        Sade Sati 3-Step Cycle
                      </h3>
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowFullTimeline((v) => !v)}
                      className="btn-ghost px-3.5 py-1.5 text-xs"
                    >
                      {showFullTimeline ? "Show current cycle only" : "Show full 90-year timeline"}
                    </button>
                  </div>

                  <div className="mt-4 space-y-5">
                    {visibleCycles.map((cycle) => (
                      <div
                        key={cycle.cycle_number}
                        className={cn(
                          "rounded-2xl border p-4",
                          cycle.status === "active"
                            ? "border-rose-300 bg-rose-50/40"
                            : "border-border bg-secondary/25",
                        )}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="font-display text-xl font-semibold text-foreground">
                            Cycle {cycle.cycle_number}{" "}
                            <span className="ml-2 font-sans text-xs font-normal text-muted-foreground">
                              {formatDateDMY(cycle.start_date)} → {formatDateDMY(cycle.end_date)}
                            </span>
                          </div>
                          <span
                            className={cn(
                              "rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide",
                              statusBadgeClasses(cycle.status),
                            )}
                          >
                            {statusLabel(cycle.status)}
                          </span>
                        </div>

                        {/* 3-Step Visual Journey Strip */}
                        <div className="mt-4 grid gap-3 md:grid-cols-3">
                          {cycle.phases.map((ph, idx) => (
                            <div
                              key={`${cycle.cycle_number}-${ph.kind}-${ph.start_date}`}
                              className={cn(
                                "relative rounded-xl border bg-card p-3.5",
                                ph.status === "active"
                                  ? "border-rose-400 ring-1 ring-rose-300"
                                  : ph.status === "past"
                                    ? "border-border opacity-80"
                                    : "border-sky-200",
                              )}
                            >
                              <div className="flex items-center justify-between gap-2">
                                <span className="text-xs font-semibold text-foreground">
                                  Step {idx + 1}: {ph.label.split(" (")[0]}
                                </span>
                                <span
                                  className={cn(
                                    "rounded-full border px-2 py-0.5 text-[10px] font-semibold",
                                    statusBadgeClasses(ph.status),
                                  )}
                                >
                                  {ph.status === "active"
                                    ? "NOW"
                                    : ph.status === "upcoming"
                                      ? "NEXT"
                                      : "DONE"}
                                </span>
                              </div>
                              <p className="mt-1 text-[11px] font-medium text-muted-foreground">
                                {formatDateDMY(ph.start_date)} → {formatDateDMY(ph.end_date)} (
                                {ph.duration_months} mo)
                              </p>
                              <p className="mt-2 text-xs leading-relaxed text-foreground/85">
                                {ph.guidance}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </GlowCard>
              </>
            )}
          </section>
        )}

        {/* ── TAB 2: DOSHA & YOGA SCANNER ──────────────────────────────────── */}
        {activeTab === "dosha-yoga" && selectedProfileId && (
          <section className="mt-6 space-y-6">
            {loadingScan || !scan ? (
              <div className="flex justify-center py-14">
                <CosmicLoader compact label="Checking your strengths & doshas" />
              </div>
            ) : (
              <>
                {/* Calm Fear-Free Reassurance + Visual Balance Meter */}
                <GlowCard className="p-6">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="max-w-2xl">
                      <p className="eyebrow flex items-center gap-1">
                        <HeartHandshake className="size-3.5 text-primary" /> Plain-English Big
                        Picture
                      </p>
                      <h2 className="mt-1 font-display text-3xl font-semibold text-foreground">
                        {scan.active_doshas_count === 0
                          ? `${scan.active_yogas_count} strengths support you — no active major doshas!`
                          : `${scan.active_yogas_count} positive strengths balance ${scan.active_doshas_count} area${scan.active_doshas_count === 1 ? "" : "s"} to nurture`}
                      </h2>
                      <p className="mt-2 text-sm text-muted-foreground">
                        Almost every birth chart has 1–2 doshas — they are simply habit nudges,{" "}
                        <strong className="text-foreground">not curses</strong>. When a dosha shows{" "}
                        <em>Balanced out</em>, other protective planets already cancel its stress.
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setShowChartProof((v) => !v)}
                      className="btn-ghost px-3.5 py-1.5 text-xs"
                    >
                      {showChartProof ? "Hide chart proof" : "Show chart proof"}
                    </button>
                  </div>

                  {/* Balance Bar */}
                  <div className="mt-5">
                    <div className="flex h-3.5 w-full overflow-hidden rounded-full bg-muted">
                      {balanceStats.yogaPct > 0 && (
                        <div
                          className="h-full bg-emerald-500 transition-all"
                          style={{ width: `${balanceStats.yogaPct}%` }}
                          title={`${scan.active_yogas_count} Positive Yogas`}
                        />
                      )}
                      {balanceStats.balancedPct > 0 && (
                        <div
                          className="h-full bg-amber-400 transition-all"
                          style={{ width: `${balanceStats.balancedPct}%` }}
                          title={`${scan.cancelled_doshas_count} Balanced Out Doshas`}
                        />
                      )}
                      {balanceStats.doshaPct > 0 && (
                        <div
                          className="h-full bg-rose-400 transition-all"
                          style={{ width: `${balanceStats.doshaPct}%` }}
                          title={`${scan.active_doshas_count} Active Doshas`}
                        />
                      )}
                    </div>
                    <div className="mt-2.5 flex flex-wrap gap-4 text-xs">
                      <span className="inline-flex items-center gap-1.5 text-emerald-800">
                        <span className="size-2.5 rounded-full bg-emerald-500" />
                        <strong>{scan.active_yogas_count}</strong> Strengths (Yogas)
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-amber-800">
                        <span className="size-2.5 rounded-full bg-amber-400" />
                        <strong>{scan.cancelled_doshas_count}</strong> Balanced Out (Safe)
                      </span>
                      <span className="inline-flex items-center gap-1.5 text-rose-800">
                        <span className="size-2.5 rounded-full bg-rose-400" />
                        <strong>{scan.active_doshas_count}</strong> Worth Balancing
                      </span>
                    </div>
                  </div>
                </GlowCard>

                {/* GOOD NEWS FIRST: Auspicious Yogas */}
                <GlowCard className="p-6">
                  <p className="eyebrow">
                    Good News First · Your Strengths
                    <InfoTip text={TERM_GLOSSARY.yoga} label="Yoga" />
                  </p>
                  <h3 className="font-display text-2xl font-semibold">
                    Positive Yogas in Your Chart ({scan.yogas.length})
                  </h3>
                  {scan.yogas.length === 0 ? (
                    <p className="mt-3 text-sm text-muted-foreground">
                      No major textbook yogas stood out in this checklist — everyday planet
                      strengths and hard work still drive strong steady growth.
                    </p>
                  ) : (
                    <div className="mt-4 grid gap-3 md:grid-cols-2">
                      {scan.yogas.map((y) => (
                        <div
                          key={y.key}
                          className="rounded-2xl border border-emerald-200 bg-emerald-50/45 p-4"
                        >
                          <div className="flex items-start justify-between gap-2">
                            <h4 className="flex items-center gap-1.5 font-display text-xl font-semibold text-foreground">
                              <Star className="size-4 shrink-0 text-amber-600" />
                              {y.name}
                            </h4>
                            <span className="shrink-0 rounded-full border border-emerald-300 bg-card px-2.5 py-0.5 text-[11px] font-medium capitalize text-emerald-800">
                              {y.strength === "strong" ? "Strong gift" : "Helpful boost"}
                            </span>
                          </div>
                          <p className="mt-2 text-xs font-medium text-emerald-900">
                            Helps with: {YOGA_CATEGORY_HELP[y.category] ?? y.category}
                          </p>
                          <p className="mt-1 text-xs leading-relaxed text-foreground/85">
                            {y.meaning}
                          </p>
                          {showChartProof && (
                            <p className="mt-2 rounded-lg border border-border bg-card/80 px-2.5 py-1.5 text-[11px] text-muted-foreground">
                              Chart proof: House {y.houses_involved.join(", ")} ·{" "}
                              {y.planets_involved.join(" + ")}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </GlowCard>

                {/* Doshas with Calm Human Labels */}
                <GlowCard className="p-6">
                  <p className="eyebrow">
                    Areas to Understand
                    <InfoTip text={TERM_GLOSSARY.dosha} label="Dosha" />
                  </p>
                  <h3 className="font-display text-2xl font-semibold">
                    Dosha Check & Balance Status
                  </h3>
                  <div className="mt-4 grid gap-4 md:grid-cols-2">
                    {scan.doshas.map((d) => {
                      const tone = !d.present
                        ? "border-emerald-200 bg-emerald-50/40"
                        : d.cancelled
                          ? "border-amber-200 bg-amber-50/40"
                          : "border-rose-200 bg-rose-50/40";
                      const badge = !d.present
                        ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                        : d.cancelled
                          ? "border-amber-300 bg-amber-50 text-amber-900"
                          : "border-rose-300 bg-rose-50 text-rose-800";
                      return (
                        <div key={d.key} className={cn("rounded-2xl border p-4", tone)}>
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <h4 className="font-display text-xl font-semibold text-foreground">
                                {d.name}
                              </h4>
                              {d.subtype && (
                                <p className="text-xs font-medium text-primary">{d.subtype}</p>
                              )}
                            </div>
                            <span
                              className={cn(
                                "inline-flex shrink-0 items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold",
                                badge,
                              )}
                            >
                              {!d.present ? (
                                <ShieldCheck className="size-3.5" />
                              ) : d.cancelled ? (
                                <CheckCircle2 className="size-3.5" />
                              ) : (
                                <AlertTriangle className="size-3.5" />
                              )}
                              {doshaHumanStatus(d)}
                            </span>
                          </div>

                          <p className="mt-2 text-xs font-medium text-foreground">
                            Affects:{" "}
                            <span className="font-normal text-foreground/85">
                              {DOSHA_PLAIN_IMPACT[d.key] ?? "Personal growth & balance"}
                            </span>
                          </p>
                          <p className="mt-1.5 text-xs leading-relaxed text-foreground/80">
                            {d.meaning}
                          </p>

                          {d.cancellation_reason && (
                            <p className="mt-2 rounded-lg border border-amber-200 bg-card/90 px-2.5 py-1.5 text-xs text-amber-900">
                              <strong>Why it&apos;s safe:</strong> {d.cancellation_reason}
                              <InfoTip text={TERM_GLOSSARY.cancelled} label="cancellation" />
                            </p>
                          )}

                          {d.remedies.length > 0 && (
                            <div className="mt-2.5 rounded-lg border border-border bg-card/85 p-2.5">
                              <p className="text-[11px] font-semibold text-foreground">
                                Simple balancing steps:
                              </p>
                              <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-foreground/80">
                                {d.remedies.map((r) => (
                                  <li key={r}>{r}</li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {showChartProof &&
                            (d.houses_involved.length > 0 || d.planets_involved.length > 0) && (
                              <p className="mt-2 rounded-lg border border-border bg-card/80 px-2.5 py-1.5 text-[11px] text-muted-foreground">
                                Chart proof:{" "}
                                {d.houses_involved.length > 0 &&
                                  `House ${d.houses_involved.join(", ")}`}
                                {d.houses_involved.length > 0 && d.planets_involved.length > 0
                                  ? " · "
                                  : ""}
                                {d.planets_involved.length > 0 && d.planets_involved.join(", ")}
                              </p>
                            )}
                        </div>
                      );
                    })}
                  </div>
                </GlowCard>
              </>
            )}
          </section>
        )}

        {/* ── TAB 3: NUMEROLOGY & LO SHU GRID ──────────────────────────────── */}
        {activeTab === "numerology" && (
          <section className="mt-6 space-y-6">
            <GlowCard className="p-6">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">Simple Number & Name Guide</p>
                  <h2 className="font-display text-2xl font-semibold">
                    Numerology, Lo Shu Grid & Name Check
                  </h2>
                </div>
                <div className="inline-flex rounded-full border border-border bg-secondary/40 p-1">
                  <button
                    type="button"
                    disabled={profiles.length === 0}
                    onClick={() => setNumMode("profile")}
                    className={cn(
                      "cursor-pointer rounded-full px-3 py-1 text-xs font-medium transition-colors disabled:opacity-40",
                      numMode === "profile"
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:text-primary",
                    )}
                  >
                    Saved Profile
                  </button>
                  <button
                    type="button"
                    onClick={() => setNumMode("date")}
                    className={cn(
                      "cursor-pointer rounded-full px-3 py-1 text-xs font-medium transition-colors",
                      numMode === "date"
                        ? "bg-primary text-primary-foreground"
                        : "text-muted-foreground hover:text-primary",
                    )}
                  >
                    Date Only
                  </button>
                </div>
              </div>

              <form
                onSubmit={handleNumerologySubmit}
                className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
              >
                {numMode === "profile" ? (
                  <label className="block">
                    <span className="mb-1 block text-xs text-muted-foreground">Birth Profile</span>
                    <select
                      value={selectedProfileId}
                      onChange={(e) => handleProfileChange(e.target.value)}
                      className="field py-2 text-sm"
                    >
                      {profiles.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name} ({formatDateDMY(p.birth_date)})
                        </option>
                      ))}
                    </select>
                  </label>
                ) : (
                  <label className="block">
                    <span className="mb-1 block text-xs text-muted-foreground">Birth Date</span>
                    <input
                      type="date"
                      value={numBirthDate}
                      onChange={(e) => setNumBirthDate(e.target.value)}
                      className="field py-2 text-sm"
                      required
                    />
                  </label>
                )}

                <label className="block">
                  <span className="mb-1 block text-xs text-muted-foreground">
                    Gender (for Kua Number)
                    <InfoTip text={TERM_GLOSSARY.kua} label="Kua number" />
                  </span>
                  <select
                    value={numGender}
                    onChange={(e) => setNumGender(e.target.value as NumerologyGender | "")}
                    className="field py-2 text-sm"
                  >
                    <option value="">Skip Kua</option>
                    <option value="male">Male</option>
                    <option value="female">Female</option>
                  </select>
                </label>

                <label className="block">
                  <span className="mb-1 block text-xs text-muted-foreground">
                    Full Name (optional)
                  </span>
                  <input
                    type="text"
                    value={numFullName}
                    onChange={(e) => setNumFullName(e.target.value)}
                    placeholder="e.g. Aarav Mehta"
                    className="field py-2 text-sm"
                  />
                </label>

                <label className="block">
                  <span className="mb-1 block text-xs text-muted-foreground">
                    Compare Names (comma-separated)
                  </span>
                  <input
                    type="text"
                    value={numCheckNames}
                    onChange={(e) => setNumCheckNames(e.target.value)}
                    placeholder="Aarav, Vivaan, Reyansh"
                    className="field py-2 text-sm"
                  />
                </label>

                <div className="flex items-center justify-end sm:col-span-2 lg:col-span-4">
                  <button
                    type="submit"
                    disabled={loadingNum}
                    className="btn-gold px-5 py-2.5 text-sm"
                  >
                    <Sparkles className="size-4" />
                    {loadingNum ? "Calculating…" : "Calculate Numerology"}
                  </button>
                </div>
              </form>
            </GlowCard>

            {loadingNum && !numerology && (
              <div className="flex justify-center py-12">
                <CosmicLoader compact label="Building your personal number guide" />
              </div>
            )}

            {numerology && (
              <>
                {/* "You in 3 Bullets" Snapshot */}
                <GlowCard className="border-primary/30 bg-primary/5 p-6">
                  <p className="eyebrow">
                    {numerology.subject_name} · {formatDateDMY(numerology.birth_date)}
                  </p>
                  <h3 className="mt-1 font-display text-3xl font-semibold text-foreground">
                    You in 3 Simple Bullets
                  </h3>
                  <div className="mt-4 grid gap-3 md:grid-cols-3">
                    <div className="rounded-xl border border-border bg-card p-3.5">
                      <p className="text-[11px] font-semibold text-primary">
                        How you think & act (Moolank {numerology.moolank.number})
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-foreground/90">
                        {numerology.moolank.summary}
                      </p>
                    </div>
                    <div className="rounded-xl border border-border bg-card p-3.5">
                      <p className="text-[11px] font-semibold text-primary">
                        Your long-term path (Bhagyank {numerology.bhagyank.number})
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-foreground/90">
                        {numerology.bhagyank.summary}
                      </p>
                    </div>
                    <div className="rounded-xl border border-border bg-card p-3.5">
                      <p className="text-[11px] font-semibold text-primary">
                        Your {numerology.personal_year_for} theme (Year{" "}
                        {numerology.personal_year.number})
                      </p>
                      <p className="mt-1 text-xs leading-relaxed text-foreground/90">
                        {numerology.personal_year.summary}
                      </p>
                    </div>
                  </div>
                  <div className="mt-4 flex flex-wrap gap-3 text-xs">
                    <span className="rounded-full border border-border bg-card px-3 py-1">
                      <strong>Lucky colors:</strong> {numerology.moolank.lucky_colors.join(", ")}
                    </span>
                    <span className="rounded-full border border-border bg-card px-3 py-1">
                      <strong>Lucky days:</strong> {numerology.moolank.lucky_days.join(", ")}
                    </span>
                    <span className="rounded-full border border-border bg-card px-3 py-1">
                      <strong>Best numbers:</strong> {numerology.moolank.friendly_numbers.join(", ")}
                    </span>
                    <span
                      className={cn(
                        "rounded-full border px-3 py-1 font-medium",
                        numerology.driver_conductor_relation === "Friendly"
                          ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                          : numerology.driver_conductor_relation === "Challenging"
                            ? "border-rose-300 bg-rose-50 text-rose-800"
                            : "border-amber-300 bg-amber-50 text-amber-800",
                      )}
                    >
                      Path Harmony: {numerology.driver_conductor_score}% (
                      {numerology.driver_conductor_relation})
                    </span>
                  </div>
                </GlowCard>

                {/* Core Numbers Row with Tooltips */}
                <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
                  {[
                    {
                      label: "Moolank (Driver)",
                      tip: TERM_GLOSSARY.moolank,
                      detail: numerology.moolank,
                    },
                    {
                      label: "Bhagyank (Life Path)",
                      tip: TERM_GLOSSARY.bhagyank,
                      detail: numerology.bhagyank,
                    },
                    {
                      label: `${numerology.personal_year_for} Theme`,
                      tip: TERM_GLOSSARY.personalYear,
                      detail: numerology.personal_year,
                    },
                  ].map((item) => (
                    <GlowCard key={item.label} className="p-4">
                      <p className="eyebrow flex items-center">
                        {item.label}
                        <InfoTip text={item.tip} label={item.label} />
                      </p>
                      <div className="mt-1 flex items-baseline justify-between gap-2">
                        <span className="font-display text-4xl font-semibold text-primary">
                          {item.detail.number}
                        </span>
                        <span className="rounded-full border border-border bg-secondary/60 px-2.5 py-0.5 text-xs font-medium text-foreground">
                          {item.detail.planet}
                        </span>
                      </div>
                      <p className="mt-1 text-xs font-medium text-foreground">{item.detail.title}</p>
                    </GlowCard>
                  ))}

                  <GlowCard className="p-4">
                    <p className="eyebrow flex items-center">
                      Kua Number
                      <InfoTip text={TERM_GLOSSARY.kua} label="Kua" />
                    </p>
                    {numerology.kua_number ? (
                      <>
                        <div className="mt-1 flex items-baseline justify-between gap-2">
                          <span className="font-display text-4xl font-semibold text-primary">
                            {numerology.kua_number}
                          </span>
                          <span className="rounded-full border border-border bg-secondary/60 px-2.5 py-0.5 text-xs font-medium text-foreground">
                            {numerology.kua_planet}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-muted-foreground">
                          Added to your grid below
                        </p>
                      </>
                    ) : (
                      <p className="mt-3 text-xs text-muted-foreground">
                        Pick Male or Female above to include your Kua number.
                      </p>
                    )}
                  </GlowCard>
                </div>

                {/* Interactive Clickable Lo Shu Grid + Everyday Strength Planes */}
                <div className="grid gap-6 lg:grid-cols-2">
                  <GlowCard className="p-6">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="eyebrow flex items-center">
                          Tap Any Square to Learn What It Means
                          <InfoTip text={TERM_GLOSSARY.loShu} label="Lo Shu Grid" />
                        </p>
                        <h3 className="flex items-center gap-2 font-display text-2xl font-semibold">
                          <Grid3X3 className="size-5 text-primary" /> Interactive Lo Shu Grid
                        </h3>
                      </div>
                    </div>

                    <div className="mt-4 grid grid-cols-3 gap-2.5">
                      {loShuOrdered.map((cell) => {
                        const meta = LO_SHU_CELL_META[cell.number];
                        const isSelected = selectedCell?.number === cell.number;
                        return (
                          <button
                            key={cell.number}
                            type="button"
                            onClick={() => setSelectedLoShuDigit(cell.number)}
                            className={cn(
                              "relative flex min-h-24 cursor-pointer flex-col items-center justify-center rounded-2xl border p-3 text-center transition-all",
                              cell.status === "missing"
                                ? "border-dashed border-border bg-muted/35 text-muted-foreground hover:border-primary/40"
                                : cell.status === "repeated"
                                  ? "border-primary/50 bg-primary/10 text-primary hover:bg-primary/15"
                                  : "border-emerald-300 bg-emerald-50/70 text-emerald-900 hover:bg-emerald-50",
                              isSelected && "ring-2 ring-primary ring-offset-2",
                            )}
                          >
                            <span className="absolute top-1.5 left-2 text-[9px] font-semibold uppercase tracking-wide opacity-70">
                              {meta.tag}
                            </span>
                            <span className="mt-2 font-display text-3xl font-semibold tracking-wider">
                              {cell.count > 0 ? cell.display : "—"}
                            </span>
                            <span className="mt-0.5 text-[10px] font-medium">
                              {cell.count === 0
                                ? `${cell.number} missing`
                                : cell.count === 1
                                  ? "Balanced"
                                  : `Strong ×${cell.count}`}
                            </span>
                          </button>
                        );
                      })}
                    </div>

                    {/* Clicked Square Explanation Card */}
                    {selectedCell && (
                      <div className="mt-4 rounded-2xl border border-primary/25 bg-secondary/40 p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <p className="flex items-center gap-1.5 text-sm font-semibold text-foreground">
                            <Lightbulb className="size-4 text-primary" />
                            Square {selectedCell.number} — {LO_SHU_CELL_META[selectedCell.number].tag}{" "}
                            ({selectedCell.planet})
                          </p>
                          <span
                            className={cn(
                              "rounded-full border px-2 py-0.5 text-[10px] font-semibold",
                              selectedCell.status === "missing"
                                ? "border-amber-300 bg-amber-50 text-amber-900"
                                : selectedCell.status === "repeated"
                                  ? "border-primary/40 bg-primary/10 text-primary"
                                  : "border-emerald-300 bg-emerald-50 text-emerald-800",
                            )}
                          >
                            {selectedCell.status === "missing"
                              ? "Missing (Growth area)"
                              : selectedCell.status === "repeated"
                                ? `Repeated ×${selectedCell.count} (Extra strong)`
                                : "Present (Balanced)"}
                          </span>
                        </div>
                        <p className="mt-1.5 text-xs text-muted-foreground">
                          Life area: {LO_SHU_CELL_META[selectedCell.number].area}
                        </p>
                        {selectedCell.status === "missing" ? (
                          (() => {
                            const info = numerology.missing_numbers.find(
                              (m) => m.number === selectedCell.number,
                            );
                            return (
                              <>
                                <p className="mt-1.5 text-xs text-foreground/90">{info?.meaning}</p>
                                {info?.remedy && (
                                  <p className="mt-1.5 text-xs text-amber-900">
                                    <strong>Easy tip:</strong> {info.remedy}
                                  </p>
                                )}
                              </>
                            );
                          })()
                        ) : selectedCell.status === "repeated" ? (
                          (() => {
                            const info = numerology.repeated_numbers.find(
                              (r) => r.number === selectedCell.number,
                            );
                            return (
                              <>
                                <p className="mt-1.5 text-xs text-foreground/90">{info?.meaning}</p>
                                <p className="mt-1.5 text-xs text-primary">
                                  <strong>Tip:</strong>{" "}
                                  {LO_SHU_CELL_META[selectedCell.number].repeatedTip}
                                </p>
                              </>
                            );
                          })()
                        ) : (
                          <p className="mt-1.5 text-xs text-foreground/90">
                            {LO_SHU_CELL_META[selectedCell.number].singleTip}
                          </p>
                        )}
                      </div>
                    )}
                  </GlowCard>

                  {/* Simplified Strength Planes */}
                  <GlowCard className="p-6">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <p className="eyebrow">Combined Number Patterns</p>
                        <h3 className="font-display text-2xl font-semibold">
                          Your Strongest & Weakest Lines
                        </h3>
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowAllPlanes((v) => !v)}
                        className="btn-ghost px-3 py-1.5 text-xs"
                      >
                        {showAllPlanes ? "Show top highlights" : "Show all 8 lines"}
                      </button>
                    </div>
                    <div className="mt-4 space-y-3">
                      {displayedPlanes.map((pl) => (
                        <div key={pl.key} className="rounded-xl border border-border bg-card p-3">
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-xs font-semibold text-foreground">
                              {PLANE_PLAIN_LABELS[pl.key] ?? pl.name}
                              <span className="ml-1.5 font-normal text-muted-foreground">
                                ({pl.numbers.join("-")})
                              </span>
                            </span>
                            <span
                              className={cn(
                                "rounded-full border px-2 py-0.5 text-[10px] font-semibold",
                                pl.status === "complete"
                                  ? "border-emerald-300 bg-emerald-50 text-emerald-800"
                                  : pl.status === "partial"
                                    ? "border-amber-300 bg-amber-50 text-amber-800"
                                    : "border-border bg-muted/45 text-muted-foreground",
                              )}
                            >
                              {pl.status === "complete"
                                ? "Complete strength"
                                : pl.status === "partial"
                                  ? `${pl.present_numbers.length}/3 present`
                                  : "Needs focus"}
                            </span>
                          </div>
                          <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                            <div
                              className={cn(
                                "h-full rounded-full transition-all",
                                pl.status === "complete"
                                  ? "bg-emerald-600"
                                  : pl.status === "partial"
                                    ? "bg-amber-500"
                                    : "bg-border",
                              )}
                              style={{ width: `${pl.percentage}%` }}
                            />
                          </div>
                          <p className="mt-1.5 text-[11px] text-muted-foreground">{pl.meaning}</p>
                        </div>
                      ))}
                    </div>
                  </GlowCard>
                </div>

                {/* Plain-English Name Check */}
                {(numerology.primary_name_result || numerology.name_checks.length > 0) && (
                  <GlowCard className="p-6">
                    <p className="eyebrow flex items-center">
                      How well a name fits your birth date
                      <InfoTip text={TERM_GLOSSARY.chaldean} label="Chaldean" />
                    </p>
                    <h3 className="font-display text-2xl font-semibold">Name Harmony Check</h3>
                    <p className="mt-1.5 text-xs text-muted-foreground">
                      <strong>Chaldean</strong> is the main traditional sound score.{" "}
                      <strong>Pythagorean</strong> is the modern A–Z letter score
                      <InfoTip text={TERM_GLOSSARY.pythagorean} label="Pythagorean" />. Score guide:{" "}
                      <strong>85%+</strong> Excellent · <strong>70–84%</strong> Good ·{" "}
                      <strong>55–69%</strong> Balanced · <strong>below 55%</strong> consider
                      tweaking spelling.
                    </p>

                    {numerology.primary_name_result && (
                      <div className="mt-4 rounded-2xl border border-primary/30 bg-primary/5 p-4">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <p className="text-xs text-muted-foreground">Your Entered Name</p>
                            <p className="font-display text-2xl font-semibold text-foreground">
                              {numerology.primary_name_result.name}
                            </p>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="font-display text-2xl font-semibold text-primary">
                              {numerology.primary_name_result.harmony_score}%
                            </span>
                            <span
                              className={cn(
                                "rounded-full border px-2.5 py-0.5 text-xs font-semibold",
                                compatBadgeClasses(
                                  numerology.primary_name_result.compatibility_label,
                                ),
                              )}
                            >
                              {numerology.primary_name_result.compatibility_label}
                            </span>
                          </div>
                        </div>
                        <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-card">
                          <div
                            className="h-full rounded-full bg-primary transition-all"
                            style={{ width: `${numerology.primary_name_result.harmony_score}%` }}
                          />
                        </div>
                        <p className="mt-2 text-xs text-foreground/85">
                          {numerology.primary_name_result.summary}
                        </p>
                      </div>
                    )}

                    {numerology.name_checks.length > 0 && (
                      <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                        {numerology.name_checks.map((item) => (
                          <div
                            key={`${item.rank}-${item.name}`}
                            className={cn(
                              "rounded-xl border p-4",
                              item.is_best_pick
                                ? "border-emerald-300 bg-emerald-50/60"
                                : "border-border bg-card",
                            )}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <div>
                                <span className="text-[11px] font-medium text-muted-foreground">
                                  Rank #{item.rank}
                                </span>
                                <h4 className="font-display text-xl font-semibold text-foreground">
                                  {item.name}
                                </h4>
                              </div>
                              {item.is_best_pick && (
                                <span className="rounded-full border border-emerald-400 bg-emerald-100 px-2 py-0.5 text-[10px] font-semibold text-emerald-900">
                                  Best Match
                                </span>
                              )}
                            </div>
                            <div className="mt-2 flex items-center justify-between gap-2">
                              <span className="text-xs font-semibold text-primary">
                                {item.harmony_score}% Harmony
                              </span>
                              <span
                                className={cn(
                                  "rounded-full border px-2 py-0.5 text-[10px] font-semibold",
                                  compatBadgeClasses(item.compatibility_label),
                                )}
                              >
                                {item.compatibility_label}
                              </span>
                            </div>
                            <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-muted">
                              <div
                                className={cn(
                                  "h-full rounded-full",
                                  item.harmony_score >= 85
                                    ? "bg-emerald-600"
                                    : item.harmony_score >= 70
                                      ? "bg-sky-600"
                                      : "bg-amber-500",
                                )}
                                style={{ width: `${item.harmony_score}%` }}
                              />
                            </div>
                            <p className="mt-2 text-xs text-foreground/85">{item.summary}</p>
                            <p className="mt-1.5 text-[10px] text-muted-foreground">
                              Main (Chaldean): {item.chaldean_single} · Modern (Pythag):{" "}
                              {item.pythagorean_single}
                            </p>
                          </div>
                        ))}
                      </div>
                    )}
                  </GlowCard>
                )}
              </>
            )}
          </section>
        )}
      </main>
    </div>
  );
}
