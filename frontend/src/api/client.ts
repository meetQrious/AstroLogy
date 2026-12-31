import type {
  AuspiciousDatesResponse,
  BirthProfile,
  BirthProfileInput,
  CalendarSystem,
  DailyPanchangResponse,
  DoshaYogaScanResponse,
  FestivalCategory,
  FestivalsListResponse,
  HinduCalendarResponse,
  HoroscopeOverviewResponse,
  HoroscopePeriod,
  HoroscopeResponse,
  KundaliMatchListItem,
  MuhuratCategory,
  KundaliMatchResponse,
  KundaliSession,
  MatchPersonInput,
  NumerologyRequest,
  NumerologyResponse,
  PastEventFeedbackItem,
  PlaceCandidate,
  RealMilestoneItem,
  SadeSatiReportResponse,
  UserProfile,
} from "../types";

const TOKEN_KEY = "astrology_access_token";
const NO_REFRESH_PATHS = new Set([
  "/api/auth/login",
  "/api/auth/register",
  "/api/auth/refresh",
  "/api/auth/logout",
]);

let refreshInFlight: Promise<string | null> | null = null;
let sessionExpiredHandler: (() => void) | null = null;

export function setOnSessionExpired(handler: (() => void) | null): void {
  sessionExpiredHandler = handler;
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

/**
 * Exchange the HttpOnly refresh cookie for a fresh access token.
 * Concurrent 401 callers share a single in-flight refresh request.
 */
export async function refreshAccessToken(): Promise<string | null> {
  if (refreshInFlight) {
    return refreshInFlight;
  }

  refreshInFlight = (async () => {
    try {
      const response = await fetch("/api/auth/refresh", {
        method: "POST",
        credentials: "include",
      });
      if (!response.ok) {
        return null;
      }
      const data = (await response.json()) as { access_token?: string };
      if (!data?.access_token) {
        return null;
      }
      setStoredToken(data.access_token);
      return data.access_token;
    } catch {
      return null;
    } finally {
      refreshInFlight = null;
    }
  })();

  return refreshInFlight;
}

async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  allowRetry = true,
): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, {
    ...init,
    headers,
    credentials: "include",
  });

  if (response.status === 401 && allowRetry && !NO_REFRESH_PATHS.has(path)) {
    const newToken = await refreshAccessToken();
    if (newToken) {
      return apiFetch<T>(path, init, false);
    }
    setStoredToken(null);
    sessionExpiredHandler?.();
    throw new Error("Session expired. Please sign in again.");
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const errBody = await response.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      }
    } catch {
      // Ignore JSON parse failure on non-JSON error bodies
    }
    throw new Error(detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return response.json() as Promise<T>;
}

export async function registerUser(email: string, password: string): Promise<string> {
  const data = await apiFetch<{ access_token: string }>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setStoredToken(data.access_token);
  return data.access_token;
}

export async function loginUser(email: string, password: string): Promise<string> {
  const data = await apiFetch<{ access_token: string }>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setStoredToken(data.access_token);
  return data.access_token;
}

export async function logoutUser(): Promise<void> {
  try {
    await fetch("/api/auth/logout", {
      method: "POST",
      credentials: "include",
    });
  } catch {
    // Always clear client state even if network fails
  } finally {
    setStoredToken(null);
  }
}

export function fetchCurrentUser(): Promise<UserProfile> {
  return apiFetch<UserProfile>("/api/auth/me");
}

export function listBirthProfiles(): Promise<BirthProfile[]> {
  return apiFetch<BirthProfile[]>("/api/profiles");
}

export function createBirthProfile(payload: BirthProfileInput): Promise<BirthProfile> {
  return apiFetch<BirthProfile>("/api/profiles", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateBirthProfile(
  profileId: string,
  payload: Partial<BirthProfileInput>,
): Promise<BirthProfile> {
  return apiFetch<BirthProfile>(`/api/profiles/${profileId}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteBirthProfile(profileId: string): Promise<void> {
  return apiFetch<void>(`/api/profiles/${profileId}`, {
    method: "DELETE",
  });
}

export function searchPlaces(
  query: string,
  birthDate?: string,
  birthTime?: string,
): Promise<PlaceCandidate[]> {
  const params = new URLSearchParams({ q: query });
  if (birthDate) params.set("birth_date", birthDate);
  if (birthTime) params.set("birth_time", birthTime);
  return apiFetch<PlaceCandidate[]>(`/api/places/search?${params.toString()}`);
}

export function createKundaliSession(
  profileId: string,
  uncertaintyMinutes = 30,
): Promise<KundaliSession> {
  return apiFetch<KundaliSession>("/api/kundali/sessions", {
    method: "POST",
    body: JSON.stringify({
      profile_id: profileId,
      uncertainty_minutes: uncertaintyMinutes,
    }),
  });
}

export function listProfileSessions(profileId: string): Promise<KundaliSession[]> {
  return apiFetch<KundaliSession[]>(`/api/kundali/profiles/${profileId}/sessions`);
}

export function sendKundaliChat(sessionId: string, message: string): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/chat`, {
    method: "POST",
    body: JSON.stringify({ message }),
  });
}

export function shiftKundaliTime(
  sessionId: string,
  shiftMinutes: number,
  reason?: string,
): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/shift`, {
    method: "POST",
    body: JSON.stringify({ shift_minutes: shiftMinutes, reason }),
  });
}

export function confirmKundaliSession(sessionId: string): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/confirm`, {
    method: "POST",
  });
}

export function refreshKundaliSession(sessionId: string): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/refresh`, {
    method: "POST",
  });
}

export function verifyKundaliEvents(
  sessionId: string,
  events: PastEventFeedbackItem[],
): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/verify-events`, {
    method: "POST",
    body: JSON.stringify({ events }),
  });
}

export function matchKundaliMilestones(
  sessionId: string,
  milestones: RealMilestoneItem[],
): Promise<KundaliSession> {
  return apiFetch<KundaliSession>(`/api/kundali/sessions/${sessionId}/match-milestones`, {
    method: "POST",
    body: JSON.stringify({ milestones }),
  });
}

export function createKundaliMatch(payload: {
  boy: MatchPersonInput;
  girl: MatchPersonInput;
  save_profiles?: boolean;
}): Promise<KundaliMatchResponse> {
  return apiFetch<KundaliMatchResponse>("/api/matches", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listKundaliMatches(): Promise<KundaliMatchListItem[]> {
  return apiFetch<KundaliMatchListItem[]>("/api/matches");
}

export function getKundaliMatch(matchId: string): Promise<KundaliMatchResponse> {
  return apiFetch<KundaliMatchResponse>(`/api/matches/${matchId}`);
}

export function refreshKundaliMatch(matchId: string): Promise<KundaliMatchResponse> {
  return apiFetch<KundaliMatchResponse>(`/api/matches/${matchId}/refresh`, {
    method: "POST",
  });
}

export function deleteKundaliMatch(matchId: string): Promise<void> {
  return apiFetch<void>(`/api/matches/${matchId}`, {
    method: "DELETE",
  });
}

export function getHoroscopeOverview(
  period: HoroscopePeriod,
  dateOffset = 0,
): Promise<HoroscopeOverviewResponse> {
  const params = new URLSearchParams({
    period,
    date_offset: String(dateOffset),
  });
  return apiFetch<HoroscopeOverviewResponse>(`/api/horoscope/overview?${params.toString()}`);
}

export function getHoroscope(
  period: HoroscopePeriod,
  options: { sign?: number; profileId?: string; dateOffset?: number },
): Promise<HoroscopeResponse> {
  const params = new URLSearchParams();
  if (options.profileId) {
    params.set("profile_id", options.profileId);
  } else if (options.sign !== undefined) {
    params.set("sign", String(options.sign));
  }
  if (options.dateOffset) {
    params.set("date_offset", String(options.dateOffset));
  }
  return apiFetch<HoroscopeResponse>(`/api/horoscope/${period}?${params.toString()}`);
}

export interface PanchangLocationParams {
  place_name?: string;
  lat?: number;
  lon?: number;
  tz?: number;
  system?: CalendarSystem;
}

function appendLocationParams(params: URLSearchParams, loc: PanchangLocationParams) {
  if (loc.place_name) params.set("place_name", loc.place_name);
  if (loc.lat !== undefined) params.set("lat", String(loc.lat));
  if (loc.lon !== undefined) params.set("lon", String(loc.lon));
  if (loc.tz !== undefined) params.set("tz", String(loc.tz));
  if (loc.system) params.set("system", loc.system);
}

export function getDailyPanchang(
  dateStr: string,
  loc: PanchangLocationParams,
): Promise<DailyPanchangResponse> {
  const params = new URLSearchParams({ date: dateStr });
  appendLocationParams(params, loc);
  return apiFetch<DailyPanchangResponse>(`/api/panchang/daily?${params.toString()}`);
}

export function getHinduCalendar(
  year: number,
  month: number,
  loc: PanchangLocationParams,
): Promise<HinduCalendarResponse> {
  const params = new URLSearchParams({ year: String(year), month: String(month) });
  appendLocationParams(params, loc);
  return apiFetch<HinduCalendarResponse>(`/api/panchang/calendar?${params.toString()}`);
}

export function getPanchangFestivals(
  year: number,
  loc: PanchangLocationParams,
  options: { month?: number; category?: FestivalCategory } = {},
): Promise<FestivalsListResponse> {
  const params = new URLSearchParams({ year: String(year) });
  appendLocationParams(params, loc);
  if (options.month !== undefined) params.set("month", String(options.month));
  if (options.category) params.set("category", options.category);
  return apiFetch<FestivalsListResponse>(`/api/panchang/festivals?${params.toString()}`);
}

export function getAuspiciousDates(
  category: MuhuratCategory,
  year: number,
  month: number,
  loc: PanchangLocationParams,
): Promise<AuspiciousDatesResponse> {
  const params = new URLSearchParams({
    category,
    year: String(year),
    month: String(month),
  });
  appendLocationParams(params, loc);
  return apiFetch<AuspiciousDatesResponse>(`/api/panchang/auspicious?${params.toString()}`);
}

export function getSadeSatiReport(profileId: string): Promise<SadeSatiReportResponse> {
  return apiFetch<SadeSatiReportResponse>(`/api/tools/sade-sati/${profileId}`);
}

export function getDoshaYogaScan(profileId: string): Promise<DoshaYogaScanResponse> {
  return apiFetch<DoshaYogaScanResponse>(`/api/tools/dosha-yoga/${profileId}`);
}

export function calculateNumerology(payload: NumerologyRequest): Promise<NumerologyResponse> {
  return apiFetch<NumerologyResponse>("/api/tools/numerology", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
