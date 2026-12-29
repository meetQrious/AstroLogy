import type {
  BirthProfile,
  BirthProfileInput,
  HoroscopeOverviewResponse,
  HoroscopePeriod,
  HoroscopeResponse,
  KundaliMatchListItem,
  KundaliMatchResponse,
  KundaliSession,
  MatchPersonInput,
  PastEventFeedbackItem,
  PlaceCandidate,
  RealMilestoneItem,
  UserProfile,
} from "../types";

const TOKEN_KEY = "astrology_access_token";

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

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }

  const response = await fetch(path, { ...init, headers });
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
