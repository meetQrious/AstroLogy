export interface UserProfile {
  id: string;
  email: string;
  created_at: string;
}

export interface BirthProfile {
  id: string;
  user_id: string;
  name: string;
  birth_date: string;
  birth_time: string;
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_offset: number;
  ayanamsa: string;
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface BirthProfileInput {
  name: string;
  birth_date: string;
  birth_time: string;
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_offset: number;
  ayanamsa: string;
  notes?: string;
}
