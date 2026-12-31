import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { CalendarDays, ChevronDown, MapPin, Pencil, Search, Sparkles, Trash2, X } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import {
  createBirthProfile,
  createKundaliSession,
  deleteBirthProfile,
  listBirthProfiles,
  searchPlaces,
  updateBirthProfile,
} from "../api/client";
import { approxLagnaSignFromProfile, signByIndex } from "../lib/astro";
import { cn, formatDateDMY } from "../lib/utils";
import type { BirthProfile, PlaceCandidate, UserProfile } from "../types";
import { AppHeader } from "./astro/AppHeader";
import { KundliGenerating, OrbitSpinner } from "./astro/CosmicLoader";
import { GlowCard } from "./astro/GlowCard";

interface DashboardPageProps {
  user: UserProfile;
  onLogout: () => void;
}

const labelCls = "mb-1.5 block text-sm text-muted-foreground";

export function DashboardPage({ user, onLogout }: DashboardPageProps) {
  const navigate = useNavigate();
  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [generatingName, setGeneratingName] = useState<string | null>(null);
  const [editingProfile, setEditingProfile] = useState<BirthProfile | null>(null);
  const [profileToDelete, setProfileToDelete] = useState<BirthProfile | null>(null);
  const [deleting, setDeleting] = useState(false);
  const formRef = useRef<HTMLDivElement>(null);

  // Minimum required Kundali inputs
  const [name, setName] = useState("");
  const [birthDate, setBirthDate] = useState("1995-06-15");
  const [birthTime, setBirthTime] = useState("14:30");
  const [uncertaintyMinutes, setUncertaintyMinutes] = useState("30");
  const [placeName, setPlaceName] = useState("Ahmedabad, Gujarat, India");

  // Auto-resolved or optional advanced fields
  const [placeSuggestions, setPlaceSuggestions] = useState<PlaceCandidate[]>([]);
  const [searchingPlace, setSearchingPlace] = useState(false);
  const [selectedPlace, setSelectedPlace] = useState<PlaceCandidate | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [latitude, setLatitude] = useState("");
  const [longitude, setLongitude] = useState("");
  const [timezoneOffset, setTimezoneOffset] = useState("");
  const [ayanamsa, setAyanamsa] = useState("LAHIRI");
  const [notes, setNotes] = useState("");

  const loadProfiles = useCallback(async () => {
    try {
      setError(null);
      const data = await listBirthProfiles();
      setProfiles(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load birth profiles.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadProfiles();
  }, [loadProfiles]);

  useEffect(() => {
    if (!profileToDelete || deleting) return;
    function handleKey(e: KeyboardEvent) {
      if (e.key === "Escape") {
        setProfileToDelete(null);
      }
    }
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [profileToDelete, deleting]);

  function applyPlaceCandidate(candidate: PlaceCandidate) {
    setSelectedPlace(candidate);
    setPlaceName(candidate.place_name);
    setLatitude(String(candidate.latitude));
    setLongitude(String(candidate.longitude));
    setTimezoneOffset(String(candidate.timezone_offset));
    setPlaceSuggestions([]);
  }

  async function handlePlaceSearch() {
    if (placeName.trim().length < 2) return;
    setSearchingPlace(true);
    setError(null);
    try {
      const results = await searchPlaces(placeName.trim(), birthDate, birthTime);
      setPlaceSuggestions(results);
      if (results.length === 1) {
        applyPlaceCandidate(results[0]);
      } else if (results.length === 0) {
        toast.info("No exact place match found — try adding state or country.");
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to search birth place.";
      setError(msg);
      toast.error(msg);
    } finally {
      setSearchingPlace(false);
    }
  }

  function startEditing(profile: BirthProfile) {
    setEditingProfile(profile);
    setError(null);
    setName(profile.name);
    setBirthDate(profile.birth_date);
    setBirthTime(profile.birth_time.slice(0, 5));
    setPlaceName(profile.place_name);
    setLatitude(String(profile.latitude));
    setLongitude(String(profile.longitude));
    setTimezoneOffset(String(profile.timezone_offset));
    setAyanamsa(profile.ayanamsa);
    setNotes(profile.notes ?? "");
    setSelectedPlace(null);
    setPlaceSuggestions([]);
    formRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }

  function cancelEditing() {
    setEditingProfile(null);
    setError(null);
    setName("");
    setBirthDate("1995-06-15");
    setBirthTime("14:30");
    setPlaceName("Ahmedabad, Gujarat, India");
    setLatitude("");
    setLongitude("");
    setTimezoneOffset("");
    setAyanamsa("LAHIRI");
    setNotes("");
    setSelectedPlace(null);
    setPlaceSuggestions([]);
  }

  async function handleSubmitProfile(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    setGeneratingName(name.trim() || "Native");
    try {
      const normalizedTime = birthTime.length === 5 ? `${birthTime}:00` : birthTime;
      const latNum = latitude ? Number(latitude) : selectedPlace?.latitude;
      const lonNum = longitude ? Number(longitude) : selectedPlace?.longitude;
      const tzNum = timezoneOffset ? Number(timezoneOffset) : selectedPlace?.timezone_offset;

      if (editingProfile) {
        const updated = await updateBirthProfile(editingProfile.id, {
          name,
          birth_date: birthDate,
          birth_time: normalizedTime,
          place_name: placeName,
          latitude: latNum,
          longitude: lonNum,
          timezone_offset: tzNum,
          ayanamsa,
          notes: notes.trim(),
        });
        setProfiles((prev) => prev.map((item) => (item.id === updated.id ? updated : item)));
        setEditingProfile(null);
        toast.success(`Updated details for ${updated.name}`);
        navigate(`/kundli/${updated.id}`);
        return;
      }

      const created = await createBirthProfile({
        name,
        birth_date: birthDate,
        birth_time: normalizedTime,
        place_name: placeName,
        latitude: latNum,
        longitude: lonNum,
        timezone_offset: tzNum,
        ayanamsa,
        notes: notes.trim() || undefined,
      });
      setProfiles((prev) => [created, ...prev]);

      const session = await createKundaliSession(
        created.id,
        Number(uncertaintyMinutes) || 30,
      );
      navigate(`/kundli/${created.id}`, { state: { session, fresh: true } });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to save profile & generate Kundali.";
      setError(msg);
      setGeneratingName(null);
      toast.error(msg);
    } finally {
      setSubmitting(false);
    }
  }

  async function confirmDelete() {
    if (!profileToDelete) return;
    setDeleting(true);
    try {
      setError(null);
      await deleteBirthProfile(profileToDelete.id);
      setProfiles((prev) => prev.filter((item) => item.id !== profileToDelete.id));
      if (editingProfile?.id === profileToDelete.id) {
        cancelEditing();
      }
      toast.success(`Deleted ${profileToDelete.name}`);
      setProfileToDelete(null);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to delete birth profile.";
      setError(msg);
      toast.error(msg);
    } finally {
      setDeleting(false);
    }
  }

  const step = (n: string, heading: string, hint: string) => (
    <div>
      <p className="font-display text-4xl leading-none text-sun">{n}</p>
      <h2 className="mt-1 text-2xl font-semibold">{heading}</h2>
      <p className="mt-1 text-sm text-muted-foreground">{hint}</p>
    </div>
  );
  const rowCls =
    "grid gap-5 border-t border-border py-7 md:grid-cols-[13rem_minmax(0,1fr)] md:gap-10";

  if (generatingName) {
    return (
      <>
        <AppHeader email={user.email} onLogout={onLogout} />
        <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
          <KundliGenerating name={generatingName} duration={3200} />
        </main>
      </>
    );
  }

  return (
    <>
      <AppHeader email={user.email} onLogout={onLogout} />
      <main className="mx-auto max-w-5xl space-y-10 px-4 py-10 sm:px-6">
        <section className="animate-fade-up">
          <div className="flex items-end justify-between gap-3">
            <div>
              <p className="eyebrow">Your charts</p>
              <h2 className="mt-1 text-3xl font-semibold">Saved Birth Profiles</h2>
            </div>
            <span className="shrink-0 text-sm text-muted-foreground">
              {profiles.length} saved
            </span>
          </div>

          {loading ? (
            <div className="mt-5 flex items-center gap-3 rounded-2xl border border-border bg-card/70 p-6 text-sm text-muted-foreground">
              <OrbitSpinner className="size-4 text-primary" /> Loading saved profiles…
            </div>
          ) : (
            <ul className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {profiles.map((p, i) => {
                const sign = signByIndex(
                  approxLagnaSignFromProfile(p.birth_date, p.birth_time, p.longitude),
                );
                const tzStr = `UTC${p.timezone_offset >= 0 ? "+" : ""}${p.timezone_offset}`;
                return (
                  <li
                    key={p.id}
                    style={{ animationDelay: `${80 + i * 70}ms` }}
                    className="group relative animate-fade-up overflow-hidden rounded-2xl border border-border bg-card p-4 shadow-[var(--shadow-soft)] transition-all duration-300 hover:-translate-y-1 hover:border-primary/50 hover:shadow-[var(--shadow-gold)]"
                  >
                    <span
                      aria-hidden
                      className="pointer-events-none absolute -top-6 -right-4 font-display text-[7rem] leading-none text-sun/20 transition-transform duration-700 group-hover:scale-110 group-hover:-rotate-12"
                    >
                      {`${sign.glyph}\uFE0E`}
                    </span>
                    <div className="relative">
                      <p className="eyebrow">
                        {p.ayanamsa} · {tzStr}
                      </p>
                      <p className="truncate font-display text-3xl font-semibold">{p.name}</p>
                      <div className="mt-2 space-y-1 text-sm text-muted-foreground">
                        <p className="flex items-center gap-2">
                          <CalendarDays className="size-4 shrink-0 text-primary/70" />
                          {formatDateDMY(p.birth_date)} · {p.birth_time.slice(0, 5)}
                        </p>
                        <p className="flex items-center gap-2">
                          <MapPin className="size-4 shrink-0 text-primary/70" />
                          <span className="min-w-0 truncate">{p.place_name}</span>
                        </p>
                      </div>
                      {p.notes && (
                        <p className="mt-2 line-clamp-2 border-t border-border/60 pt-2 text-xs text-muted-foreground">
                          {p.notes}
                        </p>
                      )}
                      <div className="mt-4 flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() => navigate(`/kundli/${p.id}`)}
                          className="btn-gold flex-1 py-2 text-sm"
                        >
                          <Sparkles className="size-4" /> Open Kundali
                        </button>
                        <button
                          type="button"
                          aria-label={`Edit ${p.name}`}
                          title="Edit birth details"
                          onClick={() => startEditing(p)}
                          className="cursor-pointer rounded-full border border-border p-2 text-muted-foreground transition-colors hover:border-primary hover:bg-primary/10 hover:text-primary"
                        >
                          <Pencil className="size-4" />
                        </button>
                        <button
                          type="button"
                          aria-label={`Delete ${p.name}`}
                          onClick={() => setProfileToDelete(p)}
                          className="cursor-pointer rounded-full border border-border p-2 text-muted-foreground transition-colors hover:border-destructive hover:bg-destructive/10 hover:text-destructive"
                        >
                          <Trash2 className="size-4" />
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
              {profiles.length === 0 && (
                <li className="rounded-2xl border border-dashed border-border p-8 text-center text-muted-foreground sm:col-span-2 lg:col-span-3">
                  No saved profiles yet. Prepare your first Kundali below to see it here.
                </li>
              )}
            </ul>
          )}
        </section>

        <div ref={formRef}>
          <GlowCard
            className="animate-fade-up px-6 pt-7 sm:px-10"
            style={{ animationDelay: "150ms" }}
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <p className="eyebrow">{editingProfile ? "Update details" : "New chart"}</p>
                <h1 className="mt-1 text-5xl font-semibold">
                  {editingProfile ? `Edit ${editingProfile.name}` : "Prepare Kundali"}
                </h1>
                <p className="mt-2 mb-7 text-muted-foreground">
                  {editingProfile
                    ? "Fix any birth detail below — coordinates and Kundali chart recalculate automatically."
                    : "Three short steps — coordinates and timezone are found for you."}
                </p>
              </div>
              {editingProfile && (
                <button
                  type="button"
                  onClick={cancelEditing}
                  className="btn-ghost px-4 py-2 text-sm"
                >
                  Cancel Edit
                </button>
              )}
            </div>

            <form onSubmit={handleSubmitProfile}>
            <div className={rowCls}>
              {step("01", "Who", "The person this chart is for.")}
              <label>
                <span className={labelCls}>Full Name</span>
                <input
                  className="field"
                  required
                  placeholder="e.g. Aarav Patel"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
            </div>

            <div className={rowCls}>
              {step("02", "When", "An approximate time is fine — you can refine it later.")}
              <div className="grid gap-4 sm:grid-cols-3">
                <label>
                  <span className={labelCls}>Birth Date</span>
                  <input
                    className="field"
                    type="date"
                    required
                    value={birthDate}
                    onChange={(e) => setBirthDate(e.target.value)}
                  />
                </label>
                <label>
                  <span className={labelCls}>Birth Time (or approx.)</span>
                  <input
                    className="field"
                    type="time"
                    required
                    value={birthTime}
                    onChange={(e) => setBirthTime(e.target.value)}
                  />
                </label>
                <label>
                  <span className={labelCls}>Time Certainty</span>
                  <select
                    className="field"
                    value={uncertaintyMinutes}
                    onChange={(e) => setUncertaintyMinutes(e.target.value)}
                  >
                    <option value="0">Exact recorded time</option>
                    <option value="15">Within 15 minutes (±15 min)</option>
                    <option value="30">Within 30 minutes (±30 min)</option>
                    <option value="60">Within an hour (±1 hr)</option>
                    <option value="120">Uncertain (±2 hours)</option>
                  </select>
                </label>
              </div>
            </div>

            <div className={rowCls}>
              {step("03", "Where", "City and country of birth.")}
              <div className="space-y-4">
                <div>
                  <label htmlFor="place" className={labelCls}>
                    Place of Birth (City, Country)
                  </label>
                  <div className="flex gap-2">
                    <input
                      id="place"
                      className="field"
                      required
                      value={placeName}
                      onChange={(e) => {
                        const nextPlace = e.target.value;
                        setPlaceName(nextPlace);
                        setSelectedPlace(null);
                        if (editingProfile && nextPlace.trim() !== editingProfile.place_name) {
                          setLatitude("");
                          setLongitude("");
                          setTimezoneOffset("");
                        }
                      }}
                      placeholder="e.g. Ahmedabad, India"
                    />
                    <button
                      type="button"
                      onClick={() => void handlePlaceSearch()}
                      disabled={searchingPlace}
                      className="btn-ghost shrink-0 px-4 text-sm"
                    >
                      {searchingPlace ? (
                        <OrbitSpinner className="size-4" />
                      ) : (
                        <Search className="size-4" />
                      )}
                      Lookup
                    </button>
                  </div>

                  {placeSuggestions.length > 0 && (
                    <div className="mt-2 space-y-1.5 rounded-xl border border-border bg-secondary/40 p-2">
                      {placeSuggestions.map((cand) => (
                        <button
                          key={`${cand.place_name}-${cand.latitude}-${cand.longitude}`}
                          type="button"
                          onClick={() => applyPlaceCandidate(cand)}
                          className="flex w-full cursor-pointer items-center justify-between gap-3 rounded-lg px-3 py-2 text-left text-sm transition-colors hover:bg-primary/10"
                        >
                          <span className="font-medium text-foreground">{cand.place_name}</span>
                          <span className="shrink-0 text-xs text-muted-foreground">
                            {cand.latitude.toFixed(2)}, {cand.longitude.toFixed(2)} (UTC
                            {cand.timezone_offset >= 0 ? "+" : ""}
                            {cand.timezone_offset})
                          </span>
                        </button>
                      ))}
                    </div>
                  )}

                  <p className="mt-2 min-h-5 text-xs text-primary">
                    {searchingPlace
                      ? "Locating the birthplace on the globe…"
                      : selectedPlace
                        ? `Resolved: ${selectedPlace.latitude.toFixed(2)}, ${selectedPlace.longitude.toFixed(2)} · UTC${selectedPlace.timezone_offset >= 0 ? "+" : ""}${selectedPlace.timezone_offset} (${selectedPlace.timezone_name})`
                        : "Press Lookup to resolve coordinates & timezone, or submit directly."}
                  </p>
                </div>

                <div>
                  <button
                    type="button"
                    onClick={() => setShowAdvanced((v) => !v)}
                    aria-expanded={showAdvanced}
                    className="flex cursor-pointer items-center gap-1.5 text-sm text-nebula transition-colors hover:text-primary"
                  >
                    <ChevronDown
                      className={cn("size-4 transition-transform duration-300", showAdvanced && "rotate-180")}
                    />
                    Optional: Ayanamsa, coordinates &amp; notes
                  </button>

                  {showAdvanced && (
                    <div className="mt-3 space-y-4 animate-fade-up">
                      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                        <label>
                          <span className={labelCls}>Ayanamsa</span>
                          <select
                            className="field"
                            value={ayanamsa}
                            onChange={(e) => setAyanamsa(e.target.value)}
                          >
                            <option value="LAHIRI">Lahiri (Chitrapaksha)</option>
                            <option value="RAMAN">Raman</option>
                            <option value="KRISHNAMURTI">KP (Krishnamurti)</option>
                            <option value="TROPICAL">Tropical (Western)</option>
                          </select>
                        </label>
                        <label>
                          <span className={labelCls}>UTC Offset (opt.)</span>
                          <input
                            className="field"
                            type="number"
                            step="0.25"
                            min={-12}
                            max={14}
                            value={timezoneOffset}
                            onChange={(e) => setTimezoneOffset(e.target.value)}
                            placeholder="Auto"
                          />
                        </label>
                        <label>
                          <span className={labelCls}>Latitude (opt.)</span>
                          <input
                            className="field"
                            type="number"
                            step="any"
                            min={-90}
                            max={90}
                            value={latitude}
                            onChange={(e) => setLatitude(e.target.value)}
                            placeholder="Auto"
                          />
                        </label>
                        <label>
                          <span className={labelCls}>Longitude (opt.)</span>
                          <input
                            className="field"
                            type="number"
                            step="any"
                            min={-180}
                            max={180}
                            value={longitude}
                            onChange={(e) => setLongitude(e.target.value)}
                            placeholder="Auto"
                          />
                        </label>
                      </div>
                      <label className="block">
                        <span className={labelCls}>Notes (optional)</span>
                        <textarea
                          className="field min-h-12 resize-y"
                          placeholder="Any birth-time context or key events…"
                          value={notes}
                          onChange={(e) => setNotes(e.target.value)}
                        />
                      </label>
                    </div>
                  )}
                </div>
              </div>
            </div>

            {error && (
              <div className="mb-4 rounded-xl border border-destructive/30 bg-destructive/10 px-4 py-3 text-sm text-destructive">
                {error}
              </div>
            )}

            <div className="flex flex-col items-center gap-3 border-t border-border py-7 sm:flex-row sm:justify-between">
              <p className="text-sm text-muted-foreground">
                {editingProfile
                  ? "Saving regenerates the Kundali chart, summary, and past events."
                  : "Your chart, summary and past events appear on the next page."}
              </p>
              <div className="flex w-full flex-wrap items-center justify-end gap-2 sm:w-auto">
                {editingProfile && (
                  <button
                    type="button"
                    onClick={cancelEditing}
                    className="btn-ghost px-5 py-3 text-sm"
                  >
                    Cancel
                  </button>
                )}
                <button
                  type="submit"
                  disabled={submitting}
                  className="btn-gold w-full px-8 py-3.5 text-base sm:w-auto"
                >
                  {submitting ? <OrbitSpinner /> : <Sparkles className="size-4" />}
                  {editingProfile ? "Save Changes & View Kundali" : "Prepare Kundali & Summary"}
                </button>
              </div>
            </div>
          </form>
        </GlowCard>
        </div>
      </main>

      {profileToDelete && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="delete-profile-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-foreground/30 p-4 backdrop-blur-xs"
          onClick={() => {
            if (!deleting) setProfileToDelete(null);
          }}
        >
          <div
            className="w-full max-w-md rounded-2xl border border-border bg-card p-6 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex size-10 shrink-0 items-center justify-center rounded-full border border-rose-200 bg-rose-50 text-rose-700">
                  <Trash2 className="size-5" />
                </span>
                <div>
                  <h3 id="delete-profile-title" className="font-display text-2xl font-semibold text-foreground">
                    Delete profile?
                  </h3>
                  <p className="text-xs text-muted-foreground">This action cannot be undone.</p>
                </div>
              </div>
              <button
                type="button"
                aria-label="Close dialog"
                disabled={deleting}
                onClick={() => setProfileToDelete(null)}
                className="cursor-pointer rounded-full p-1 text-muted-foreground transition-colors hover:bg-secondary hover:text-foreground disabled:opacity-50"
              >
                <X className="size-4" />
              </button>
            </div>

            <div className="mt-4 rounded-xl border border-border bg-secondary/40 px-3.5 py-2.5 text-sm">
              <p className="font-medium text-foreground">{profileToDelete.name}</p>
              <p className="mt-0.5 text-xs text-muted-foreground">
                {formatDateDMY(profileToDelete.birth_date)} · {profileToDelete.birth_time.slice(0, 5)} ·{" "}
                {profileToDelete.place_name}
              </p>
            </div>

            <p className="mt-3 text-sm text-muted-foreground">
              All saved Kundali sessions and notes linked to this profile will also be permanently removed.
            </p>

            <div className="mt-6 flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={deleting}
                onClick={() => setProfileToDelete(null)}
                className="btn-ghost px-4 py-2 text-sm disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={deleting}
                onClick={() => void confirmDelete()}
                className="inline-flex cursor-pointer items-center gap-2 rounded-full bg-rose-600 px-5 py-2 text-sm font-medium text-white shadow-sm transition-colors hover:bg-rose-700 disabled:opacity-60"
              >
                {deleting ? <OrbitSpinner className="size-4" /> : <Trash2 className="size-4" />}
                {deleting ? "Deleting…" : "Delete Profile"}
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
