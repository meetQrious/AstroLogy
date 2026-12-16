import { FormEvent, useCallback, useEffect, useState } from "react";
import { Calendar, LogOut, MapPin, Plus, Sparkles, Trash2 } from "lucide-react";

import {
  createBirthProfile,
  deleteBirthProfile,
  listBirthProfiles,
} from "../api/client";
import type { BirthProfile, UserProfile } from "../types";

interface DashboardPageProps {
  user: UserProfile;
  onLogout: () => void;
}

export function DashboardPage({ user, onLogout }: DashboardPageProps) {
  const [profiles, setProfiles] = useState<BirthProfile[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const [name, setName] = useState("");
  const [birthDate, setBirthDate] = useState("1995-06-15");
  const [birthTime, setBirthTime] = useState("14:30");
  const [placeName, setPlaceName] = useState("Ahmedabad, India");
  const [latitude, setLatitude] = useState("23.0225");
  const [longitude, setLongitude] = useState("72.5714");
  const [timezoneOffset, setTimezoneOffset] = useState("5.5");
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

  async function handleCreate(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const created = await createBirthProfile({
        name,
        birth_date: birthDate,
        birth_time: birthTime.length === 5 ? `${birthTime}:00` : birthTime,
        place_name: placeName,
        latitude: Number(latitude),
        longitude: Number(longitude),
        timezone_offset: Number(timezoneOffset),
        ayanamsa,
        notes: notes.trim() || undefined,
      });
      setProfiles((prev) => [created, ...prev]);
      setName("");
      setNotes("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save birth profile.");
    } finally {
      setSubmitting(false);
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
            <span className="brand-sub">Workspace</span>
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

      <main className="dashboard-main">
        <section className="panel">
          <div className="panel-header">
            <h2>New Birth Profile</h2>
            <p>Save natal birth details to build charts, dashas, and readings.</p>
          </div>

          <form className="profile-form" onSubmit={handleCreate}>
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
                Place of Birth
                <input
                  type="text"
                  required
                  value={placeName}
                  onChange={(e) => setPlaceName(e.target.value)}
                  placeholder="City, Country"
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
                Birth Time
                <input
                  type="time"
                  required
                  value={birthTime}
                  onChange={(e) => setBirthTime(e.target.value)}
                />
              </label>

              <label>
                Latitude
                <input
                  type="number"
                  step="any"
                  min={-90}
                  max={90}
                  required
                  value={latitude}
                  onChange={(e) => setLatitude(e.target.value)}
                />
              </label>

              <label>
                Longitude
                <input
                  type="number"
                  step="any"
                  min={-180}
                  max={180}
                  required
                  value={longitude}
                  onChange={(e) => setLongitude(e.target.value)}
                />
              </label>

              <label>
                UTC Offset (hours)
                <input
                  type="number"
                  step="0.25"
                  min={-12}
                  max={14}
                  required
                  value={timezoneOffset}
                  onChange={(e) => setTimezoneOffset(e.target.value)}
                />
              </label>

              <label>
                Ayanamsa
                <select value={ayanamsa} onChange={(e) => setAyanamsa(e.target.value)}>
                  <option value="LAHIRI">Lahiri (Chitrapaksha)</option>
                  <option value="RAMAN">Raman</option>
                  <option value="KRISHNAMURTI">KP (Krishnamurti)</option>
                  <option value="TROPICAL">Tropical (Western)</option>
                </select>
              </label>
            </div>

            <label>
              Notes (optional)
              <textarea
                rows={2}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Any chart notes or rectification context..."
              />
            </label>

            {error && <div className="error-banner">{error}</div>}

            <button type="submit" className="primary-btn" disabled={submitting}>
              <Plus size={16} />
              {submitting ? "Saving..." : "Save Birth Profile"}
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
              <p>No birth profiles yet. Add your first profile on the left.</p>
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
                    <button
                      type="button"
                      className="icon-danger-btn"
                      title="Delete profile"
                      onClick={() => handleDelete(profile.id)}
                    >
                      <Trash2 size={15} />
                    </button>
                  </div>
                  <div className="profile-meta">
                    <span>
                      <Calendar size={14} /> {profile.birth_date} · {profile.birth_time} (UTC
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
    </div>
  );
}
