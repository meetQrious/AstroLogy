import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  Calendar,
  ChevronDown,
  ChevronUp,
  LogOut,
  MapPin,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";

import {
  createBirthProfile,
  createKundaliSession,
  deleteBirthProfile,
  listBirthProfiles,
  listProfileSessions,
  refreshKundaliSession,
  searchPlaces,
} from "../api/client";
import type {
  BirthProfile,
  KundaliSession,
  PlaceCandidate,
  UserProfile,
} from "../types";
import { KundaliWorkspace } from "./KundaliWorkspace";

interface DashboardPageProps {
  user: UserProfile;
  onLogout: () => void;
}

export function DashboardPage({ user, onLogout }: DashboardPageProps) {
  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [activeSession, setActiveSession] = useState<KundaliSession | null>(null);
  const [openingProfileId, setOpeningProfileId] = useState<string | null>(null);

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

  async function handlePlaceSearch() {
    if (placeName.trim().length < 2) return;
    setSearchingPlace(true);
    setError(null);
    try {
      const results = await searchPlaces(placeName.trim(), birthDate, birthTime);
      setPlaceSuggestions(results);
      if (results.length === 1) {
        applyPlaceCandidate(results[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to search birth place.");
    } finally {
      setSearchingPlace(false);
    }
  }

  function applyPlaceCandidate(candidate: PlaceCandidate) {
    setSelectedPlace(candidate);
    setPlaceName(candidate.place_name);
    setLatitude(String(candidate.latitude));
    setLongitude(String(candidate.longitude));
    setTimezoneOffset(String(candidate.timezone_offset));
    setPlaceSuggestions([]);
  }

  async function handleCreateAndGenerate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await createBirthProfile({
        name,
        birth_date: birthDate,
        birth_time: birthTime.length === 5 ? `${birthTime}:00` : birthTime,
        place_name: placeName,
        latitude: latitude ? Number(latitude) : selectedPlace?.latitude,
        longitude: longitude ? Number(longitude) : selectedPlace?.longitude,
        timezone_offset: timezoneOffset
          ? Number(timezoneOffset)
          : selectedPlace?.timezone_offset,
        ayanamsa,
        notes: notes.trim() || undefined,
      });
      setProfiles((prev) => [created, ...prev]);

      const session = await createKundaliSession(
        created.id,
        Number(uncertaintyMinutes) || 30,
      );
      setActiveSession(session);
      setName("");
      setNotes("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate Kundali.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleOpenKundali(profileId: string) {
    setError(null);
    setOpeningProfileId(profileId);
    try {
      const existing = await listProfileSessions(profileId);
      if (existing.length > 0) {
        const refreshed = await refreshKundaliSession(existing[0].id);
        setActiveSession(refreshed);
      } else {
        const created = await createKundaliSession(profileId, 30);
        setActiveSession(created);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to open Kundali.");
    } finally {
      setOpeningProfileId(null);
    }
  }

  async function handleDelete(profileId: string) {
    try {
      setError(null);
      await deleteBirthProfile(profileId);
      setProfiles((prev) => prev.filter((item) => item.id !== profileId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete birth profile.");
    }
  }

  return (
    <div className="dashboard-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-icon">
            <Sparkles size={18} />
          </span>
          <div>
            <strong>AstroLogy</strong>
            <span className="brand-sub">Kundali & AI Rectification</span>
          </div>
        </div>
        <div className="topbar-actions">
          <span className="user-pill">{user.email}</span>
          <button type="button" className="ghost-btn" onClick={onLogout}>
            <LogOut size={15} />
            Sign Out
          </button>
        </div>
      </header>

      {activeSession ? (
        <KundaliWorkspace
          session={activeSession}
          onSessionUpdate={(updated) => {
            setActiveSession(updated);
            void loadProfiles();
          }}
          onBack={() => setActiveSession(null)}
        />
      ) : (
        <main className="dashboard-main">
          <section className="panel">
            <div className="panel-header">
              <div>
                <h2>Prepare Kundali</h2>
                <p>Enter minimum birth details — coordinates & timezone resolve automatically.</p>
              </div>
            </div>

            <form className="profile-form" onSubmit={handleCreateAndGenerate}>
              <div className="form-grid">
                <label>
                  Full Name
                  <input
                    type="text"
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="e.g. Aarav Patel"
                  />
                </label>

                <label>
                  Birth Date
                  <input
                    type="date"
                    required
                    value={birthDate}
                    onChange={(e) => setBirthDate(e.target.value)}
                  />
                </label>

                <label>
                  Birth Time (or approx.)
                  <input
                    type="time"
                    required
                    value={birthTime}
                    onChange={(e) => setBirthTime(e.target.value)}
                  />
                </label>

                <label>
                  Time Certainty
                  <select
                    value={uncertaintyMinutes}
                    onChange={(e) => setUncertaintyMinutes(e.target.value)}
                  >
                    <option value="0">Exact recorded time</option>
                    <option value="15">Approximate (±15 min)</option>
                    <option value="30">Approximate (±30 min)</option>
                    <option value="60">Rough estimate (±1 hour)</option>
                    <option value="120">Uncertain (±2 hours)</option>
                  </select>
                </label>
              </div>

              <label>
                Place of Birth (City, Country)
                <div className="place-input-row">
                  <input
                    type="text"
                    required
                    value={placeName}
                    onChange={(e) => {
                      setPlaceName(e.target.value);
                      setSelectedPlace(null);
                    }}
                    placeholder="e.g. Ahmedabad, India"
                  />
                  <button
                    type="button"
                    className="ghost-btn"
                    onClick={handlePlaceSearch}
                    disabled={searchingPlace}
                  >
                    <Search size={14} />
                    {searchingPlace ? "Finding..." : "Lookup"}
                  </button>
                </div>
              </label>

              {placeSuggestions.length > 0 && (
                <div className="place-suggestions">
                  {placeSuggestions.map((cand) => (
                    <button
                      key={`${cand.place_name}-${cand.latitude}`}
                      type="button"
                      className="place-suggestion-btn"
                      onClick={() => applyPlaceCandidate(cand)}
                    >
                      <span>{cand.place_name}</span>
                      <span className="muted-text">
                        {cand.latitude.toFixed(2)}, {cand.longitude.toFixed(2)} (UTC
                        {cand.timezone_offset >= 0 ? "+" : ""}
                        {cand.timezone_offset})
                      </span>
                    </button>
                  ))}
                </div>
              )}

              {selectedPlace && (
                <p className="resolved-pill">
                  Resolved: {selectedPlace.latitude.toFixed(2)},{" "}
                  {selectedPlace.longitude.toFixed(2)} · UTC
                  {selectedPlace.timezone_offset >= 0 ? "+" : ""}
                  {selectedPlace.timezone_offset} ({selectedPlace.timezone_name})
                </p>
              )}

              <button
                type="button"
                className="link-toggle"
                onClick={() => setShowAdvanced((v) => !v)}
              >
                {showAdvanced ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                {showAdvanced
                  ? "Hide advanced options"
                  : "Optional: Ayanamsa & manual coordinates"}
              </button>

              {showAdvanced && (
                <div className="form-grid">
                  <label>
                    Ayanamsa
                    <select value={ayanamsa} onChange={(e) => setAyanamsa(e.target.value)}>
                      <option value="LAHIRI">Lahiri (Chitrapaksha)</option>
                      <option value="RAMAN">Raman</option>
                      <option value="KRISHNAMURTI">KP (Krishnamurti)</option>
                      <option value="TROPICAL">Tropical (Western)</option>
                    </select>
                  </label>
                  <label>
                    UTC Offset (optional)
                    <input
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
                    Latitude (optional)
                    <input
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
                    Longitude (optional)
                    <input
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
              )}

              <label>
                Notes (optional)
                <textarea
                  rows={2}
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Any birth-time context or key events..."
                />
              </label>

              {error && <div className="error-banner">{error}</div>}

              <button type="submit" className="primary-btn" disabled={submitting}>
                <Sparkles size={16} />
                {submitting ? "Preparing Kundali..." : "Prepare Kundali & Summary"}
              </button>
            </form>
          </section>

          <section className="panel">
            <div className="panel-header">
              <h2>Saved Birth Profiles</h2>
              <p>{profiles.length} saved</p>
            </div>

            {loading ? (
              <p className="muted-text">Loading profiles...</p>
            ) : profiles.length === 0 ? (
              <div className="empty-state">
                <Sparkles size={24} />
                <p>No birth profiles yet. Enter details on the left to generate your first Kundali.</p>
              </div>
            ) : (
              <div className="profile-list">
                {profiles.map((profile) => (
                  <article key={profile.id} className="profile-card">
                    <div className="profile-card-top">
                      <div>
                        <h3>{profile.name}</h3>
                        <span className="badge">{profile.ayanamsa}</span>
                      </div>
                      <div className="profile-card-actions">
                        <button
                          type="button"
                          className="primary-btn btn-sm"
                          disabled={openingProfileId === profile.id}
                          onClick={() => handleOpenKundali(profile.id)}
                        >
                          <Sparkles size={13} />
                          {openingProfileId === profile.id ? "Opening..." : "Open Kundali"}
                        </button>
                        <button
                          type="button"
                          className="icon-danger-btn"
                          title="Delete profile"
                          onClick={() => handleDelete(profile.id)}
                        >
                          <Trash2 size={15} />
                        </button>
                      </div>
                    </div>
                    <div className="profile-meta">
                      <span>
                        <Calendar size={14} /> {profile.birth_date} ·{" "}
                        {profile.birth_time.slice(0, 5)} (UTC
                        {profile.timezone_offset >= 0 ? "+" : ""}
                        {profile.timezone_offset})
                      </span>
                      <span>
                        <MapPin size={14} /> {profile.place_name} ({profile.latitude.toFixed(2)},{" "}
                        {profile.longitude.toFixed(2)})
                      </span>
                    </div>
                    {profile.notes && <p className="profile-notes">{profile.notes}</p>}
                  </article>
                ))}
              </div>
            )}
          </section>
        </main>
      )}
    </div>
  );
}
