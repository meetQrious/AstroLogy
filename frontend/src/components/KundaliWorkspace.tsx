import { type FormEvent, Fragment, type ReactNode, useEffect, useMemo, useRef, useState } from "react";
import { ArrowLeft, CircleCheck, Clock, Pencil, Plus, RefreshCw, Search, Send, Sparkles, X } from "lucide-react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import { toast } from "sonner";

import {
  confirmKundaliSession,
  createKundaliSession,
  listBirthProfiles,
  listProfileSessions,
  matchKundaliMilestones,
  refreshKundaliSession,
  searchPlaces,
  sendKundaliChat,
  shiftKundaliTime,
  updateBirthProfile,
  verifyKundaliEvents,
} from "../api/client";
import { parsePastEventItem, planetAbbr, planetGlyph } from "../lib/astro";
import { cn, formatDateDMY } from "../lib/utils";
import type {
  BirthProfile,
  KundaliSession,
  MilestoneTopic,
  PastEventFeedbackItem,
  PastEventStatus,
  PlaceCandidate,
  RealMilestoneItem,
  UserProfile,
} from "../types";
import { AppHeader } from "./astro/AppHeader";
import { CosmicLoader, KundliGenerating, StarDots } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";
import { type ChartPlanet, KundliChart } from "./astro/KundliChart";

interface KundaliRouteState {
  session?: KundaliSession;
  fresh?: boolean;
}

function Segmented<T extends string>({
  value,
  onChange,
  options,
  label,
}: {
  value: T;
  onChange: (v: T) => void;
  options: readonly (readonly [T, string])[];
  label: string;
}) {
  return (
    <div
      role="tablist"
      aria-label={label}
      className="no-scrollbar inline-flex max-w-full overflow-x-auto rounded-full border border-border bg-card p-1"
    >
      {options.map(([v, text]) => (
        <button
          key={v}
          type="button"
          role="tab"
          aria-selected={value === v}
          onClick={() => onChange(v)}
          className={cn(
            "shrink-0 cursor-pointer rounded-full px-3.5 py-1.5 text-sm whitespace-nowrap transition-all duration-300",
            value === v
              ? "bg-primary font-medium text-primary-foreground shadow-[0_0_18px_-4px_var(--primary)]"
              : "text-muted-foreground hover:text-primary",
          )}
        >
          {text}
        </button>
      ))}
    </div>
  );
}

function renderInlineBold(text: string): ReactNode {
  const parts = text.split(/\*\*(.+?)\*\*/g);
  return parts.map((part, idx) =>
    idx % 2 === 1 ? <strong key={idx}>{part}</strong> : <Fragment key={idx}>{part}</Fragment>,
  );
}

function FormattedMessage({ content }: { content: string }) {
  const lines = content.split("\n");
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];

  const flushBullets = (keyPrefix: string) => {
    if (bullets.length === 0) return;
    blocks.push(
      <ul key={`${keyPrefix}-ul`} className="mt-1.5 list-disc space-y-1 pl-4">
        {bullets.map((item, idx) => (
          <li key={idx}>{renderInlineBold(item)}</li>
        ))}
      </ul>,
    );
    bullets = [];
  };

  lines.forEach((rawLine, idx) => {
    const trimmed = rawLine.trim();
    if (!trimmed) {
      flushBullets(`empty-${idx}`);
      return;
    }

    const bulletMatch = trimmed.match(/^(?:•|-|\*)\s+(.*)$/);
    if (bulletMatch) {
      bullets.push(bulletMatch[1]);
      return;
    }

    flushBullets(`line-${idx}`);
    const headingMatch = trimmed.match(/^#{1,4}\s+(.*)$/);
    if (headingMatch) {
      blocks.push(
        <p key={`h-${idx}`} className="mt-1 font-medium text-foreground">
          {renderInlineBold(headingMatch[1])}
        </p>,
      );
      return;
    }

    blocks.push(
      <p key={`p-${idx}`} className={idx > 0 ? "mt-1.5" : undefined}>
        {renderInlineBold(trimmed)}
      </p>,
    );
  });

  flushBullets("end");
  return <div className="space-y-0.5 text-sm leading-relaxed">{blocks}</div>;
}

const QUICK_TOPICS: readonly { label: string; prompt: string }[] = [
  { label: "Profession", prompt: "What does my current Kundali say about my profession?" },
  {
    label: "Marriage & Years",
    prompt: "What does my current Kundali say about marriage — love or arranged, and which years?",
  },
  { label: "Education", prompt: "Which education stream fits my current Kundali?" },
  { label: "Financial Status", prompt: "What is my financial status and property outlook?" },
  { label: "Kids / Family", prompt: "What does my Kundali say about children and family?" },
  { label: "Current Dasha", prompt: "Which Dasha period is active right now?" },
];

export function KundaliWorkspace({
  user,
  onLogout,
}: {
  user: UserProfile;
  onLogout: () => void;
}) {
  const { profileId } = useParams<{ profileId: string }>();
  const location = useLocation();
  const navigate = useNavigate();
  const routeState = (location.state as KundaliRouteState | null) ?? null;

  const [session, setSession] = useState<KundaliSession | null>(routeState?.session ?? null);
  const [profile, setProfile] = useState<BirthProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(!routeState?.session);
  const [loadName, setLoadName] = useState<string>(routeState?.session?.profile_name ?? "Native");
  const [notFound, setNotFound] = useState(false);

  const [editingDetails, setEditingDetails] = useState(false);
  const [savingDetails, setSavingDetails] = useState(false);
  const [searchingEditPlace, setSearchingEditPlace] = useState(false);
  const [editName, setEditName] = useState("");
  const [editBirthDate, setEditBirthDate] = useState("");
  const [editBirthTime, setEditBirthTime] = useState("");
  const [editPlaceName, setEditPlaceName] = useState("");
  const [editPlaceSuggestions, setEditPlaceSuggestions] = useState<PlaceCandidate[]>([]);
  const [editSelectedPlace, setEditSelectedPlace] = useState<PlaceCandidate | null>(null);
  const [editLat, setEditLat] = useState("");
  const [editLon, setEditLon] = useState("");
  const [editTz, setEditTz] = useState("");
  const [editAyanamsa, setEditAyanamsa] = useState("LAHIRI");
  const [editNotes, setEditNotes] = useState("");

  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [thinking, setThinking] = useState(false);
  const [draft, setDraft] = useState("");
  const [variant, setVariant] = useState<"north" | "south">("north");
  const [division, setDivision] = useState<"d1" | "d9">("d1");
  const [tab, setTab] = useState<"events" | "themes" | "planets" | "dasha">("events");
  const [activeSign, setActiveSign] = useState<number | null>(null);
  const [eventFeedback, setEventFeedback] = useState<
    Record<number, { status?: PastEventStatus; note: string }>
  >({});
  const [milestones, setMilestones] = useState<RealMilestoneItem[]>([
    { year_or_date: "", topic: "education", note: "" },
    { year_or_date: "", topic: "profession", note: "" },
  ]);
  const chatEnd = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (routeState?.session && routeState.session.profile_id === profileId) {
      setSession(routeState.session);
      setLoading(false);
      void listBirthProfiles()
        .then((list) => {
          const found = list.find((p) => p.id === profileId) ?? null;
          if (found) setProfile(found);
        })
        .catch(() => {
          // Non-fatal; Edit button falls back cleanly once loaded
        });
      return;
    }
    if (!profileId) {
      setNotFound(true);
      setLoading(false);
      return;
    }

    let cancelled = false;
    async function loadOrInitSession() {
      setLoading(true);
      setNotFound(false);
      try {
        const profiles = await listBirthProfiles();
        const found = profiles.find((p) => p.id === profileId);
        if (!found) {
          if (!cancelled) setNotFound(true);
          return;
        }
        if (!cancelled) {
          setProfile(found);
          setLoadName(found.name);
        }

        const existing = await listProfileSessions(found.id);
        const active =
          existing.length > 0
            ? await refreshKundaliSession(existing[0].id)
            : await createKundaliSession(found.id, 30);

        if (!cancelled) setSession(active);
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Failed to load Kundali.");
        if (!cancelled) setNotFound(true);
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void loadOrInitSession();
    return () => {
      cancelled = true;
    };
  }, [profileId, routeState?.session]);

  useEffect(() => {
    if (session && (session.messages.length > 1 || thinking)) {
      chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }
  }, [session?.messages.length, thinking, session]);

  const parsedEvents = useMemo(
    () => (session ? session.summary.testable_past_events.map(parsePastEventItem) : []),
    [session],
  );

  useEffect(() => {
    setEventFeedback({});
  }, [session?.id, session?.iteration]);

  function setCardStatus(index: number, status: PastEventStatus) {
    setEventFeedback((prev) => ({
      ...prev,
      [index]: {
        status: prev[index]?.status === status ? undefined : status,
        note: prev[index]?.note ?? "",
      },
    }));
  }

  function setCardNote(index: number, note: string) {
    setEventFeedback((prev) => ({
      ...prev,
      [index]: {
        status: prev[index]?.status,
        note,
      },
    }));
  }

  async function handleMatchMilestonesSubmit(event: FormEvent) {
    event.preventDefault();
    if (!session || busy) return;
    const valid = milestones
      .map((m) => ({
        year_or_date: m.year_or_date.trim(),
        topic: m.topic,
        note: m.note.trim(),
      }))
      .filter((m) => m.year_or_date.length >= 4);

    if (valid.length === 0) {
      toast.info("Enter at least one year or date (e.g. 2022 or 2026-05).");
      return;
    }

    setBusy(true);
    try {
      const updated = await matchKundaliMilestones(session.id, valid);
      setSession(updated);
      toast.success(
        updated.iteration > session.iteration
          ? `Matched milestones & shifted to ${updated.current_birth_time.slice(0, 5)}`
          : "Matched milestones & refreshed Past Events on your chart",
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to match milestones.");
    } finally {
      setBusy(false);
    }
  }

  async function handleVerifyEventsSubmit() {
    if (!session || busy) return;
    const payload: PastEventFeedbackItem[] = [];
    parsedEvents.forEach((ev, idx) => {
      const fb = eventFeedback[idx];
      const trimmedNote = fb?.note.trim() ?? "";
      if (!fb?.status && !trimmedNote) return;
      payload.push({
        period: ev.period,
        title: ev.title,
        predicted_text: ev.text,
        status: fb?.status ?? "incorrect",
        user_note: trimmedNote || undefined,
      });
    });

    if (payload.length === 0) {
      toast.info("Mark at least one event or add a note before rectifying.");
      return;
    }

    setBusy(true);
    try {
      const updated = await verifyKundaliEvents(session.id, payload);
      setSession(updated);
      setEventFeedback({});
      toast.success(
        updated.iteration > session.iteration
          ? `Chart rectified to ${updated.current_birth_time.slice(0, 5)} with updated Past Events`
          : "All verified past events align with your current chart",
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to apply past-event feedback.");
    } finally {
      setBusy(false);
    }
  }

  function openEditDetails() {
    if (!session) return;
    setEditName(profile?.name ?? session.profile_name);
    setEditBirthDate(profile?.birth_date ?? session.original_birth_date);
    setEditBirthTime((profile?.birth_time ?? session.original_birth_time).slice(0, 5));
    setEditPlaceName(profile?.place_name ?? session.chart.place_name);
    setEditLat(String(profile?.latitude ?? session.chart.latitude));
    setEditLon(String(profile?.longitude ?? session.chart.longitude));
    setEditTz(String(profile?.timezone_offset ?? session.chart.timezone_offset));
    setEditAyanamsa(profile?.ayanamsa ?? session.chart.ayanamsa);
    setEditNotes(profile?.notes ?? "");
    setEditSelectedPlace(null);
    setEditPlaceSuggestions([]);
    setEditingDetails(true);
  }

  async function handleEditPlaceLookup() {
    if (editPlaceName.trim().length < 2) return;
    setSearchingEditPlace(true);
    try {
      const results = await searchPlaces(editPlaceName.trim(), editBirthDate, editBirthTime);
      setEditPlaceSuggestions(results);
      if (results.length === 1) {
        const cand = results[0];
        setEditSelectedPlace(cand);
        setEditPlaceName(cand.place_name);
        setEditLat(String(cand.latitude));
        setEditLon(String(cand.longitude));
        setEditTz(String(cand.timezone_offset));
        setEditPlaceSuggestions([]);
      } else if (results.length === 0) {
        toast.info("No exact place match found — try adding state or country.");
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to search birth place.");
    } finally {
      setSearchingEditPlace(false);
    }
  }

  async function handleSaveEditedDetails(event: FormEvent) {
    event.preventDefault();
    if (!session || savingDetails) return;
    const targetProfileId = profile?.id ?? session.profile_id;
    setSavingDetails(true);
    setBusy(true);
    try {
      const normalizedTime = editBirthTime.length === 5 ? `${editBirthTime}:00` : editBirthTime;
      const updatedProfile = await updateBirthProfile(targetProfileId, {
        name: editName,
        birth_date: editBirthDate,
        birth_time: normalizedTime,
        place_name: editPlaceName,
        latitude: editLat ? Number(editLat) : editSelectedPlace?.latitude,
        longitude: editLon ? Number(editLon) : editSelectedPlace?.longitude,
        timezone_offset: editTz ? Number(editTz) : editSelectedPlace?.timezone_offset,
        ayanamsa: editAyanamsa,
        notes: editNotes.trim(),
      });
      setProfile(updatedProfile);

      const sessions = await listProfileSessions(updatedProfile.id);
      const latest =
        sessions.length > 0
          ? sessions[0]
          : await createKundaliSession(updatedProfile.id, session.uncertainty_minutes);
      setSession(latest);
      setEventFeedback({});
      setEditingDetails(false);
      toast.success(`Updated ${updatedProfile.name} and recalculated Kundali`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to update birth details.");
    } finally {
      setSavingDetails(false);
      setBusy(false);
    }
  }

  async function handleRefresh() {
    if (!session || busy) return;
    setBusy(true);
    try {
      const updated = await refreshKundaliSession(session.id);
      setSession(updated);
      toast.success("Kundali summary refreshed");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to refresh summary.");
    } finally {
      setBusy(false);
    }
  }

  async function handleQuickShift(minutes: number) {
    if (!session || busy) return;
    setBusy(true);
    try {
      const updated = await shiftKundaliTime(session.id, minutes);
      setSession(updated);
      toast.info(
        `Tested ${minutes > 0 ? "+" : ""}${minutes} min (${updated.current_birth_time.slice(0, 5)})`,
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to shift birth time.");
    } finally {
      setBusy(false);
    }
  }

  async function handleConfirm() {
    if (!session || confirming) return;
    setConfirming(true);
    try {
      const updated = await confirmKundaliSession(session.id);
      setSession(updated);
      toast.success(
        `Birth time ${updated.current_birth_time.slice(0, 5)} saved for ${updated.profile_name}`,
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to confirm Kundali.");
    } finally {
      setConfirming(false);
    }
  }

  async function submitChat(text: string) {
    const q = text.trim();
    if (!session || !q || thinking) return;
    setDraft("");
    setThinking(true);
    try {
      const updated = await sendKundaliChat(session.id, q);
      setSession(updated);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setThinking(false);
    }
  }

  if (loading) {
    return (
      <>
        <AppHeader email={user.email} onLogout={onLogout} />
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
          <KundliGenerating name={loadName} duration={2400} />
        </main>
      </>
    );
  }

  if (notFound || !session) {
    return (
      <>
        <AppHeader email={user.email} onLogout={onLogout} />
        <main className="mx-auto max-w-md px-4 py-24 text-center">
          <h1 className="text-4xl font-semibold">This chart is no longer here</h1>
          <p className="mt-2 text-muted-foreground">
            The birth profile could not be found or was deleted.
          </p>
          <Link to="/profiles" className="btn-gold mt-6 px-6 py-3">
            Back to profiles
          </Link>
        </main>
      </>
    );
  }

  const chart = session.chart;
  const chartPlanets: ChartPlanet[] = chart.planets.map((p) => ({
    abbr: planetAbbr(p.name),
    name: p.name,
    retro: p.retrograde,
    sign: (division === "d1" ? p.rashi_index : p.navamsa_rashi_index) + 1,
  }));
  const chartLagna =
    (division === "d1" ? chart.lagna.rashi_index : chart.lagna.navamsa_rashi_index) + 1;
  const rows = [chart.lagna, ...chart.planets];
  const moon = chart.planets.find((p) => p.name === "Moon") ?? chart.lagna;

  const stats: readonly (readonly [string, string])[] = [
    ["Lagna", `${chart.lagna.rashi_name.split(" ")[0]} ${chart.lagna.degree_formatted}`],
    ["Moon sign", moon.rashi_name.split(" ")[0]],
    ["D9 Lagna", chart.lagna.navamsa_rashi_name.split(" ")[0]],
    ["Ayanamsa", chart.ayanamsa],
  ];

  const latestAssistant = [...session.messages].reverse().find((m) => m.role === "assistant");
  const followUpChips = (latestAssistant?.follow_up_questions ?? []).slice(0, 3);

  const todayIso = new Date().toISOString().slice(0, 10);

  return (
    <>
      <AppHeader email={user.email} onLogout={onLogout} />
      <main className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
        <GlowCard className="grid animate-fade-up grid-cols-[minmax(0,1fr)] gap-8 p-6 sm:p-9 lg:grid-cols-[minmax(0,1fr)_24rem]">
          <div className="flex min-w-0 flex-col">
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                onClick={() => navigate("/profiles")}
                className="btn-ghost px-4 py-1.5 text-sm"
              >
                <ArrowLeft className="size-4" /> Profiles
              </button>
              <button
                type="button"
                onClick={() => (editingDetails ? setEditingDetails(false) : openEditDetails())}
                className="btn-ghost px-3.5 py-1.5 text-sm"
              >
                {editingDetails ? <X className="size-4" /> : <Pencil className="size-3.5" />}
                {editingDetails ? "Close Edit" : "Edit Details"}
              </button>
              <span
                className={cn(
                  "rounded-full border px-3 py-1 text-xs font-medium tracking-wide uppercase",
                  session.status === "confirmed"
                    ? "border-chart-5/50 text-chart-5"
                    : "animate-glow border-primary/40 text-primary",
                )}
              >
                {session.status === "confirmed" ? "Confirmed" : "Rectifying"}
              </span>
              <span
                title={session.summary.fallback_reason ?? undefined}
                className="inline-flex items-center gap-1.5 rounded-full border border-nebula/30 bg-nebula/5 px-3 py-1 text-xs text-nebula"
              >
                <Sparkles className="size-3.5" />
                {session.summary.generated_by === "gemini" ? "Gemini AI" : "Built-in Engine"}
              </span>
              {session.total_shift_minutes !== 0 && (
                <span className="rounded-full border border-sun/50 bg-sun/15 px-3 py-1 text-xs font-medium text-foreground">
                  Shift: {session.total_shift_minutes > 0 ? "+" : ""}
                  {session.total_shift_minutes} min
                </span>
              )}
            </div>

            {session.summary.fallback_reason && (
              <p className="mt-2 rounded-xl border border-sun/40 bg-sun/10 px-3 py-1.5 text-xs text-muted-foreground">
                {session.summary.fallback_reason}
              </p>
            )}

            <h1 className="mt-5 truncate text-6xl leading-tight font-semibold text-gold">
              {session.profile_name}
            </h1>
            <p className="text-sm text-muted-foreground">
              {formatDateDMY(session.current_birth_date)} · {session.current_birth_time.slice(0, 5)} ·{" "}
              {chart.place_name} · Iteration #{session.iteration}
            </p>

            {editingDetails && (
              <form
                onSubmit={handleSaveEditedDetails}
                className="mt-4 space-y-3 rounded-2xl border border-primary/40 bg-secondary/50 p-4 animate-fade-up"
              >
                <p className="eyebrow">Correct Birth Details</p>
                <div className="grid gap-3 sm:grid-cols-3">
                  <label>
                    <span className="mb-1 block text-xs text-muted-foreground">Full Name</span>
                    <input
                      className="field py-1.5 text-sm"
                      required
                      value={editName}
                      onChange={(e) => setEditName(e.target.value)}
                    />
                  </label>
                  <label>
                    <span className="mb-1 block text-xs text-muted-foreground">Birth Date</span>
                    <input
                      className="field py-1.5 text-sm"
                      type="date"
                      required
                      value={editBirthDate}
                      onChange={(e) => setEditBirthDate(e.target.value)}
                    />
                  </label>
                  <label>
                    <span className="mb-1 block text-xs text-muted-foreground">Birth Time</span>
                    <input
                      className="field py-1.5 text-sm"
                      type="time"
                      required
                      value={editBirthTime}
                      onChange={(e) => setEditBirthTime(e.target.value)}
                    />
                  </label>
                </div>

                <div>
                  <span className="mb-1 block text-xs text-muted-foreground">Birth Place</span>
                  <div className="flex gap-2">
                    <input
                      className="field py-1.5 text-sm"
                      required
                      value={editPlaceName}
                      onChange={(e) => {
                        const next = e.target.value;
                        setEditPlaceName(next);
                        setEditSelectedPlace(null);
                        if (next.trim() !== (profile?.place_name ?? session.chart.place_name)) {
                          setEditLat("");
                          setEditLon("");
                          setEditTz("");
                        }
                      }}
                    />
                    <button
                      type="button"
                      onClick={() => void handleEditPlaceLookup()}
                      disabled={searchingEditPlace}
                      className="btn-ghost shrink-0 px-3 py-1.5 text-xs"
                    >
                      <Search className="size-3.5" />
                      {searchingEditPlace ? "…" : "Lookup"}
                    </button>
                  </div>
                  {editPlaceSuggestions.length > 0 && (
                    <div className="mt-1.5 space-y-1 rounded-xl border border-border bg-card p-1.5">
                      {editPlaceSuggestions.map((cand) => (
                        <button
                          key={`${cand.place_name}-${cand.latitude}-${cand.longitude}`}
                          type="button"
                          onClick={() => {
                            setEditSelectedPlace(cand);
                            setEditPlaceName(cand.place_name);
                            setEditLat(String(cand.latitude));
                            setEditLon(String(cand.longitude));
                            setEditTz(String(cand.timezone_offset));
                            setEditPlaceSuggestions([]);
                          }}
                          className="flex w-full cursor-pointer items-center justify-between rounded-lg px-2.5 py-1.5 text-left text-xs hover:bg-primary/10"
                        >
                          <span className="font-medium text-foreground">{cand.place_name}</span>
                          <span className="text-muted-foreground">
                            UTC{cand.timezone_offset >= 0 ? "+" : ""}
                            {cand.timezone_offset}
                          </span>
                        </button>
                      ))}
                    </div>
                  )}
                </div>

                <div className="grid gap-3 sm:grid-cols-2">
                  <label>
                    <span className="mb-1 block text-xs text-muted-foreground">Ayanamsa</span>
                    <select
                      className="field py-1.5 text-sm"
                      value={editAyanamsa}
                      onChange={(e) => setEditAyanamsa(e.target.value)}
                    >
                      <option value="LAHIRI">Lahiri (Chitrapaksha)</option>
                      <option value="RAMAN">Raman</option>
                      <option value="KRISHNAMURTI">KP (Krishnamurti)</option>
                      <option value="TROPICAL">Tropical (Western)</option>
                    </select>
                  </label>
                  <label>
                    <span className="mb-1 block text-xs text-muted-foreground">Notes</span>
                    <input
                      className="field py-1.5 text-sm"
                      placeholder="Optional life events or context…"
                      value={editNotes}
                      onChange={(e) => setEditNotes(e.target.value)}
                    />
                  </label>
                </div>

                <div className="flex flex-wrap justify-end gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => setEditingDetails(false)}
                    className="btn-ghost px-3.5 py-1.5 text-xs"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={savingDetails}
                    className="btn-gold px-4 py-1.5 text-xs"
                  >
                    <Sparkles className="size-3.5" />
                    {savingDetails ? "Recalculating…" : "Save & Recalculate Chart"}
                  </button>
                </div>
              </form>
            )}

            <p className="eyebrow mt-6">Kundali Summary</p>
            <p className="mt-2 font-display text-2xl leading-snug">
              {session.summary.core_personality}
            </p>
            <p className="mt-3 rounded-xl border border-border bg-secondary/40 px-3.5 py-2.5 text-xs text-muted-foreground">
              {session.summary.rectification_note}
            </p>

            <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {stats.map(([dt, dd], i) => (
                <div
                  key={dt}
                  style={{ animationDelay: `${160 + i * 80}ms` }}
                  className="animate-fade-up rounded-xl border border-border bg-secondary/50 px-3 py-2.5 transition-all hover:-translate-y-0.5 hover:border-sun"
                >
                  <dt className="eyebrow">{dt}</dt>
                  <dd className="mt-0.5 font-display text-xl">{dd}</dd>
                </div>
              ))}
            </dl>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <span className="eyebrow mr-1">Deep Tools:</span>
              <Link
                to={`/tools/sade-sati?profile=${session.profile_id}`}
                className="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-primary transition-colors hover:border-primary/50 hover:bg-primary/5"
              >
                Sade Sati & Transits
              </Link>
              <Link
                to={`/tools/dosha-yoga?profile=${session.profile_id}`}
                className="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-primary transition-colors hover:border-primary/50 hover:bg-primary/5"
              >
                Doshas & Yogas
              </Link>
              <Link
                to={`/tools/numerology?profile=${session.profile_id}`}
                className="rounded-full border border-border bg-card px-3 py-1 text-xs font-medium text-primary transition-colors hover:border-primary/50 hover:bg-primary/5"
              >
                Numerology & Lo Shu
              </Link>
            </div>

            <div className="mt-auto flex flex-wrap items-center gap-2 pt-7">
              <button
                type="button"
                onClick={() => void handleRefresh()}
                disabled={busy}
                className="btn-ghost px-3.5 py-2 text-sm"
              >
                <RefreshCw className={cn("size-4", busy && "animate-spin")} /> Refresh
              </button>
              <button
                type="button"
                onClick={() => void handleQuickShift(-15)}
                disabled={busy}
                className="btn-ghost px-3.5 py-2 text-sm"
              >
                <Clock className="size-4" /> -15m
              </button>
              <button
                type="button"
                onClick={() => void handleQuickShift(15)}
                disabled={busy}
                className="btn-ghost px-3.5 py-2 text-sm"
              >
                <Clock className="size-4" /> +15m
              </button>
              <button
                type="button"
                disabled={busy || confirming || session.status === "confirmed"}
                onClick={() => void handleConfirm()}
                className="btn-gold px-5 py-2.5 text-sm"
              >
                <CircleCheck className="size-4" />
                {session.status === "confirmed"
                  ? "Chart Confirmed"
                  : confirming
                    ? "Saving…"
                    : "Confirm & Save Time"}
              </button>
            </div>
          </div>

          <div className="relative rounded-2xl border border-border bg-secondary/40 p-4">
            {busy && (
              <div className="absolute inset-0 z-10 flex items-center justify-center rounded-[inherit] bg-night/90 backdrop-blur-sm">
                <CosmicLoader compact label="Recasting the chart" />
              </div>
            )}
            <div className="flex flex-wrap justify-center gap-2">
              <Segmented
                label="Chart style"
                value={variant}
                onChange={setVariant}
                options={[
                  ["north", "North Indian"],
                  ["south", "South Indian"],
                ]}
              />
              <Segmented
                label="Chart division"
                value={division}
                onChange={setDivision}
                options={[
                  ["d1", "D1 Rashi"],
                  ["d9", "D9 Navamsa"],
                ]}
              />
            </div>
            <div className="mt-4">
              <KundliChart
                key={`${variant}-${division}-${session.iteration}`}
                variant={variant}
                lagnaSign={chartLagna}
                planets={chartPlanets}
                title={division === "d1" ? "D1 Rashi" : "D9 Navamsa"}
                activeSign={activeSign}
                onActiveSign={setActiveSign}
              />
            </div>
          </div>
        </GlowCard>

        <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
          <GlowCard className="animate-fade-up p-6 sm:p-8" style={{ animationDelay: "150ms" }}>
            <Segmented
              label="Details"
              value={tab}
              onChange={setTab}
              options={[
                ["events", "Past Events"],
                ["themes", "Key Themes"],
                ["planets", "Planets (9 Grahas)"],
                ["dasha", "Vimshottari Dasha"],
              ]}
            />

            {tab === "events" && (
              <section className="mt-6">
                <h2 className="text-3xl font-semibold">Past Events to Verify</h2>
                <p className="mt-1 text-sm text-muted-foreground">
                  Mark each period as Correct, Half Right, or Incorrect and add what actually
                  happened to rectify the chart and regenerate past events.
                </p>
                <ol className="mt-5 grid gap-4 sm:grid-cols-2">
                  {parsedEvents.map((e, i) => {
                    const fb = eventFeedback[i];
                    const status = fb?.status;
                    const note = fb?.note ?? "";
                    return (
                      <li
                        key={`${e.period}-${i}`}
                        style={{ animationDelay: `${i * 100}ms` }}
                        className={cn(
                          "group flex animate-fade-up flex-col rounded-2xl border bg-card p-5 transition-all duration-300 hover:border-primary/50 hover:shadow-[var(--shadow-gold)]",
                          status === "correct"
                            ? "border-chart-5/60"
                            : status === "incorrect"
                              ? "border-ember/60"
                              : status === "partial" || e.active
                                ? "border-sun"
                                : "border-border",
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <p className="font-display text-3xl text-primary">{e.period}</p>
                          <span
                            className={cn(
                              "size-2.5 shrink-0 rounded-full border border-primary transition-all",
                              e.active && "animate-glow bg-primary",
                            )}
                          />
                        </div>
                        <p className="mt-1 text-xs font-medium tracking-wide text-nebula">
                          {e.title}
                        </p>
                        <p className="mt-2 flex-1 text-sm leading-relaxed text-muted-foreground">
                          {e.text}
                        </p>

                        <div className="mt-4 space-y-2 border-t border-border/60 pt-3">
                          <div className="flex flex-wrap gap-1.5">
                            {(
                              [
                                ["correct", "Correct", "border-chart-5/70 bg-chart-5/15 text-chart-5"],
                                ["partial", "Half Right", "border-sun bg-sun/15 text-foreground"],
                                ["incorrect", "Incorrect", "border-ember/70 bg-ember/15 text-ember"],
                              ] as const
                            ).map(([val, label, activeCls]) => (
                              <button
                                key={val}
                                type="button"
                                disabled={busy}
                                onClick={() => setCardStatus(i, val)}
                                className={cn(
                                  "cursor-pointer rounded-full border px-2.5 py-1 text-[11px] font-medium transition-colors",
                                  status === val
                                    ? activeCls
                                    : "border-border bg-secondary/40 text-muted-foreground hover:border-primary/40 hover:text-foreground",
                                )}
                              >
                                {label}
                              </button>
                            ))}
                          </div>
                          <input
                            type="text"
                            disabled={busy}
                            value={note}
                            onChange={(ev) => setCardNote(i, ev.target.value)}
                            placeholder="What actually happened? (e.g. job change, marriage, stayed home)"
                            aria-label={`Actual event note for ${e.period}`}
                            className="field w-full px-3 py-1.5 text-xs"
                          />
                        </div>
                      </li>
                    );
                  })}
                </ol>

                {parsedEvents.length > 0 && (
                  <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-secondary/35 px-4 py-3">
                    <p className="text-xs text-muted-foreground">
                      {Object.values(eventFeedback).filter((f) => f.status || f.note.trim()).length}{" "}
                      of {parsedEvents.length} period(s) reviewed
                    </p>
                    <div className="flex items-center gap-2">
                      {Object.keys(eventFeedback).length > 0 && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => setEventFeedback({})}
                          className="btn-ghost px-3 py-1.5 text-xs"
                        >
                          Clear
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={
                          busy ||
                          Object.values(eventFeedback).every((f) => !f.status && !f.note.trim())
                        }
                        onClick={() => void handleVerifyEventsSubmit()}
                        className="btn-gold px-4 py-2 text-xs"
                      >
                        <Sparkles className="size-3.5" />
                        {busy ? "Rectifying…" : "Rectify & Regenerate Past Events"}
                      </button>
                    </div>
                  </div>
                )}

                <form
                  onSubmit={handleMatchMilestonesSubmit}
                  className="mt-6 space-y-3 rounded-2xl border border-border bg-secondary/25 p-4"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <p className="eyebrow">Real-Life Anchor</p>
                      <h3 className="text-lg font-semibold">Check Your Actual Dated Milestones</h3>
                      <p className="text-xs text-muted-foreground">
                        Enter real dates from your life (e.g. graduation, first job, marriage,
                        move) to verify Dasha, Pratyantardasha &amp; Gochar transits directly.
                      </p>
                    </div>
                    {milestones.length < 6 && (
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() =>
                          setMilestones((prev) => [
                            ...prev,
                            { year_or_date: "", topic: "general", note: "" },
                          ])
                        }
                        className="btn-ghost px-3 py-1.5 text-xs"
                      >
                        <Plus className="size-3.5" /> Add Row
                      </button>
                    )}
                  </div>

                  <div className="space-y-2">
                    {milestones.map((m, idx) => (
                      <div key={idx} className="grid gap-2 sm:grid-cols-[7.5rem_11rem_minmax(0,1fr)_auto]">
                        <input
                          type="text"
                          disabled={busy}
                          placeholder="YYYY or YYYY-MM"
                          value={m.year_or_date}
                          onChange={(ev) =>
                            setMilestones((prev) =>
                              prev.map((row, r) =>
                                r === idx ? { ...row, year_or_date: ev.target.value } : row,
                              ),
                            )
                          }
                          aria-label={`Milestone year or date ${idx + 1}`}
                          className="field px-2.5 py-1.5 text-xs"
                        />
                        <select
                          disabled={busy}
                          value={m.topic}
                          onChange={(ev) =>
                            setMilestones((prev) =>
                              prev.map((row, r) =>
                                r === idx
                                  ? { ...row, topic: ev.target.value as MilestoneTopic }
                                  : row,
                              ),
                            )
                          }
                          aria-label={`Milestone category ${idx + 1}`}
                          className="field px-2.5 py-1.5 text-xs"
                        >
                          <option value="education">Education / Degree</option>
                          <option value="profession">Career / Job</option>
                          <option value="marriage">Marriage / Partner</option>
                          <option value="relocation">Relocation / Move</option>
                          <option value="finance">Finance / Property</option>
                          <option value="health">Health</option>
                          <option value="general">Other</option>
                        </select>
                        <input
                          type="text"
                          disabled={busy}
                          placeholder="e.g. Married in May 2026 / Joined IT job"
                          value={m.note}
                          onChange={(ev) =>
                            setMilestones((prev) =>
                              prev.map((row, r) =>
                                r === idx ? { ...row, note: ev.target.value } : row,
                              ),
                            )
                          }
                          aria-label={`Milestone description ${idx + 1}`}
                          className="field px-2.5 py-1.5 text-xs"
                        />
                        {milestones.length > 1 && (
                          <button
                            type="button"
                            disabled={busy}
                            onClick={() =>
                              setMilestones((prev) => prev.filter((_, r) => r !== idx))
                            }
                            aria-label={`Remove milestone ${idx + 1}`}
                            className="btn-ghost px-2 py-1.5 text-xs"
                          >
                            <X className="size-3.5" />
                          </button>
                        )}
                      </div>
                    ))}
                  </div>

                  <div className="flex justify-end">
                    <button type="submit" disabled={busy} className="btn-gold px-4 py-2 text-xs">
                      <Sparkles className="size-3.5" />
                      {busy ? "Matching…" : "Match Chart to My Milestones"}
                    </button>
                  </div>
                </form>
              </section>
            )}

            {tab === "themes" && (
              <section className="mt-6">
                <h2 className="text-3xl font-semibold">Key Themes</h2>
                <ul className="mt-4 divide-y divide-border">
                  {session.summary.strengths_and_themes.map((t, i) => (
                    <li
                      key={`${t}-${i}`}
                      style={{ animationDelay: `${i * 80}ms` }}
                      className="flex animate-fade-up gap-4 py-4 leading-relaxed text-muted-foreground transition-colors hover:text-foreground"
                    >
                      <span className="font-display text-2xl leading-none text-sun">
                        {String(i + 1).padStart(2, "0")}
                      </span>
                      <span>{t}</span>
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {tab === "planets" && (
              <div className="mt-5 overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="text-xs tracking-wider text-muted-foreground uppercase">
                    <tr>
                      {["Planet", "Sign (Deg)", "H", "Nakshatra", "D9"].map((h) => (
                        <th key={h} className="px-3 py-2 font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((p) => {
                      const sign =
                        (division === "d1" ? p.rashi_index : p.navamsa_rashi_index) + 1;
                      return (
                        <tr
                          key={p.name}
                          onMouseEnter={() => setActiveSign(sign)}
                          onMouseLeave={() => setActiveSign(null)}
                          className={cn(
                            "border-t border-border transition-colors hover:bg-primary/5",
                            activeSign === sign && "bg-primary/5",
                          )}
                        >
                          <td className="px-3 py-3 whitespace-nowrap">
                            <span className="mr-2 inline-block w-4 text-center text-primary">
                              {`${planetGlyph(p.name)}\uFE0E`}
                            </span>
                            {p.name}
                            {p.retrograde && <span className="text-ember"> (R)</span>}
                          </td>
                          <td className="px-3 py-3 whitespace-nowrap">
                            {p.rashi_name.split(" ")[0]} {p.degree_formatted}
                          </td>
                          <td className="px-3 py-3">{p.house}</td>
                          <td className="px-3 py-3 whitespace-nowrap">
                            {p.nakshatra} ({p.pada})
                          </td>
                          <td className="px-3 py-3">{p.navamsa_rashi_name.split(" ")[0]}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {tab === "dasha" && (
              <ol className="mt-5 grid gap-2 sm:grid-cols-2">
                {chart.mahadashas.map((d, i) => {
                  const current = d.is_current;
                  const sub = current ? d.antardashas.find((s) => s.is_current) : undefined;
                  const startMs = Date.parse(d.start_date);
                  const endMs = Date.parse(d.end_date);
                  const nowMs = Date.now();
                  const pct =
                    endMs > startMs
                      ? Math.max(0, Math.min(100, Math.round(((nowMs - startMs) / (endMs - startMs)) * 100)))
                      : 0;
                  const isPast = d.end_date < todayIso && !current;
                  return (
                    <li
                      key={`${d.lord}-${d.start_date}`}
                      style={{ animationDelay: `${i * 60}ms` }}
                      className={cn(
                        "animate-fade-up rounded-xl border px-4 py-3 text-sm transition-colors hover:border-primary/60",
                        current ? "border-sun bg-primary/5 sm:col-span-2" : "border-border",
                        isPast && "opacity-60",
                      )}
                    >
                      <div className="flex items-center justify-between gap-3">
                        <span className="font-medium">
                          {d.lord} Mahadasha {current && <span className="eyebrow ml-2">Now</span>}
                        </span>
                        <span className="text-xs text-muted-foreground">
                          {formatDateDMY(d.start_date)} – {formatDateDMY(d.end_date)}
                        </span>
                      </div>
                      {current && (
                        <>
                          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-secondary">
                            <div
                              className="h-full rounded-full bg-primary transition-[width] duration-1000"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                          {sub && (
                            <p className="mt-1.5 text-xs text-muted-foreground">
                              Active Antardasha: {sub.lord} ({formatDateDMY(sub.start_date)} →{" "}
                              {formatDateDMY(sub.end_date)})
                            </p>
                          )}
                          {d.antardashas.length > 0 && (
                            <div className="mt-2.5 flex flex-wrap gap-1.5">
                              {d.antardashas.map((a) => (
                                <span
                                  key={`${a.lord}-${a.start_date}`}
                                  className={cn(
                                    "rounded-full border px-2.5 py-0.5 text-[11px]",
                                    a.is_current
                                      ? "border-primary bg-primary/15 font-medium text-primary"
                                      : "border-border bg-card/70 text-muted-foreground",
                                  )}
                                >
                                  {a.lord} ({formatDateDMY(a.start_date)})
                                </span>
                              ))}
                            </div>
                          )}
                        </>
                      )}
                    </li>
                  );
                })}
              </ol>
            )}
          </GlowCard>

          <GlowCard
            className="flex animate-fade-up flex-col p-5 sm:p-6 lg:sticky lg:top-24 lg:max-h-[calc(100vh-7rem)]"
            style={{ animationDelay: "250ms" }}
          >
            <div className="border-b border-border/60 pb-3">
              <p className="eyebrow">Ask the astrologer</p>
              <h2 className="mt-1 text-3xl font-semibold">Rectification Chat</h2>
              <p className="mt-0.5 text-xs text-muted-foreground">
                Tell AI what matched or ask anything about your chart.
              </p>
            </div>

            <div
              className="thin-scroll mt-3 min-h-44 flex-1 space-y-3 overflow-y-auto pr-1"
              aria-live="polite"
            >
              {session.messages.map((m) => (
                <div
                  key={m.id}
                  className={cn("flex animate-fade-up", m.role === "user" && "justify-end")}
                >
                  <div
                    className={cn(
                      "max-w-[92%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
                      m.role === "user"
                        ? "rounded-br-sm bg-primary text-primary-foreground shadow-sm"
                        : "rounded-bl-sm border border-border bg-secondary/45",
                    )}
                  >
                    {m.role === "assistant" && (
                      <p className="eyebrow mb-1">
                        AstroLogy AI · Chart #{m.chart_iteration}
                        {m.time_shift_minutes !== 0
                          ? ` (${m.time_shift_minutes > 0 ? "+" : ""}${m.time_shift_minutes}m)`
                          : ""}
                      </p>
                    )}
                    <FormattedMessage content={m.content} />
                  </div>
                </div>
              ))}
              {thinking && (
                <div className="flex animate-fade-up">
                  <div className="flex items-center gap-3 rounded-2xl rounded-bl-sm border border-border bg-secondary/45 px-4 py-3 text-sm text-muted-foreground">
                    <StarDots /> Consulting the chart…
                  </div>
                </div>
              )}
              <div ref={chatEnd} />
            </div>

            <div className="mt-3 space-y-2 border-t border-border/60 pt-3">
              {followUpChips.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {followUpChips.map((q) => (
                    <button
                      key={q}
                      type="button"
                      disabled={thinking}
                      onClick={() => void submitChat(q)}
                      className="cursor-pointer rounded-xl border border-primary/25 bg-primary/5 px-2.5 py-1 text-left text-[11px] leading-snug text-primary transition-colors hover:border-primary hover:bg-primary/10 disabled:opacity-50"
                    >
                      {q}
                    </button>
                  ))}
                </div>
              )}

              <div className="flex flex-wrap gap-1.5">
                {QUICK_TOPICS.map((t) => (
                  <button
                    key={t.label}
                    type="button"
                    disabled={thinking}
                    onClick={() => void submitChat(t.prompt)}
                    className="cursor-pointer rounded-full border border-border bg-card px-2.5 py-1 text-[11px] text-muted-foreground transition-all duration-200 hover:border-primary hover:bg-primary/5 hover:text-primary disabled:opacity-50"
                  >
                    {t.label}
                  </button>
                ))}
              </div>

              <form
                className="flex items-center gap-2 pt-1"
                onSubmit={(e: FormEvent) => {
                  e.preventDefault();
                  void submitChat(draft);
                }}
              >
                <input
                  className="field flex-1 text-sm"
                  aria-label="Your question"
                  placeholder="Ask career, marriage, kids, 2027…"
                  value={draft}
                  onChange={(e) => setDraft(e.target.value)}
                />
                <button
                  type="submit"
                  disabled={!draft.trim() || thinking}
                  aria-label="Send"
                  className="btn-gold size-11 shrink-0 p-0"
                >
                  <Send className="size-4" />
                </button>
              </form>
            </div>
          </GlowCard>
        </div>
      </main>
    </>
  );
}
