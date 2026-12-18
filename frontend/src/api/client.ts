import type {
  BirthProfile,
  BirthProfileInput,
  KundaliSession,
  PlaceCandidate,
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
