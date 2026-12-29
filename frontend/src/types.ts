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
  latitude?: number;
  longitude?: number;
  timezone_offset?: number;
  ayanamsa: string;
  notes?: string;
}

export interface PlaceCandidate {
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_name: string;
  timezone_offset: number;
}

export interface PlanetPosition {
  name: string;
  sanskrit_name: string;
  longitude: number;
  rashi_index: number;
  rashi_name: string;
  degree_in_sign: number;
  degree_formatted: string;
  house: number;
  nakshatra: string;
  pada: number;
  retrograde: boolean;
  navamsa_rashi_index: number;
  navamsa_rashi_name: string;
}

export interface HouseInfo {
  house_number: number;
  rashi_index: number;
  rashi_name: string;
  planets: string[];
}

export interface AntardashaPeriod {
  lord: string;
  start_date: string;
  end_date: string;
  is_current: boolean;
}

export interface MahadashaPeriod {
  lord: string;
  years: number;
  start_date: string;
  end_date: string;
  is_current: boolean;
  antardashas: AntardashaPeriod[];
}

export interface LagnaTransition {
  shift_minutes: number;
  time_str: string;
  rashi_name: string;
  navamsa_rashi_name: string;
}

export interface KundaliChartData {
  ayanamsa: string;
  ayanamsa_degrees: number;
  calculated_date: string;
  calculated_time: string;
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_offset: number;
  lagna: PlanetPosition;
  planets: PlanetPosition[];
  houses: HouseInfo[];
  navamsa_houses: HouseInfo[];
  mahadashas: MahadashaPeriod[];
  nearby_transitions: LagnaTransition[];
}

export interface KundaliSummary {
  headline: string;
  core_personality: string;
  strengths_and_themes: string[];
  testable_past_events: string[];
  rectification_note: string;
  generated_by: "gemini" | "builtin";
  fallback_reason?: string | null;
}

export interface KundaliMessage {
  id: string;
  role: "assistant" | "user" | "system";
  content: string;
  chart_iteration: number;
  time_shift_minutes: number;
  follow_up_questions: string[];
  created_at: string;
}

export type PastEventStatus = "correct" | "partial" | "incorrect";

export interface PastEventFeedbackItem {
  period: string;
  title: string;
  predicted_text: string;
  status: PastEventStatus;
  user_note?: string;
}

export type MilestoneTopic =
  | "marriage"
  | "profession"
  | "education"
  | "relocation"
  | "finance"
  | "health"
  | "general";

export interface RealMilestoneItem {
  year_or_date: string;
  topic: MilestoneTopic;
  note: string;
}

export interface KundaliSession {
  id: string;
  profile_id: string;
  profile_name: string;
  status: "draft" | "rectifying" | "confirmed";
  iteration: number;
  uncertainty_minutes: number;
  original_birth_date: string;
  original_birth_time: string;
  current_birth_date: string;
  current_birth_time: string;
  total_shift_minutes: number;
  chart: KundaliChartData;
  summary: KundaliSummary;
  messages: KundaliMessage[];
  created_at: string;
  updated_at: string;
}

export interface MatchPersonInput {
  profile_id?: string;
  name?: string;
  birth_date?: string;
  birth_time?: string;
  place_name?: string;
  latitude?: number;
  longitude?: number;
  timezone_offset?: number;
  ayanamsa?: string;
}

export interface MatchPersonSnapshot {
  name: string;
  birth_date: string;
  birth_time: string;
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_offset: number;
  ayanamsa: string;
}

export interface GunaItem {
  key: string;
  name: string;
  sanskrit_name: string;
  max_points: number;
  obtained_points: number;
  boy_value: string;
  girl_value: string;
  status: "favorable" | "moderate" | "challenging";
  description: string;
  impact: string;
  has_dosha: boolean;
  dosha_cancelled: boolean;
  cancellation_reason?: string | null;
}

export interface ManglikPersonDetail {
  status: string;
  is_manglik: boolean;
  is_cancelled: boolean;
  mars_house_from_lagna: number;
  mars_house_from_moon?: number | null;
  mars_house_from_venus?: number | null;
  mars_rashi: string;
  cancellations: string[];
}

export interface ManglikComparison {
  boy: ManglikPersonDetail;
  girl: ManglikPersonDetail;
  compatible: boolean;
  verdict: string;
  summary: string;
}

export interface DoshaCheck {
  name: string;
  present: boolean;
  cancelled: boolean;
  severity: "none" | "low" | "moderate" | "high";
  detail: string;
  cancellation_reason?: string | null;
}

export interface MatchAnalysis {
  headline: string;
  verdict: string;
  verdict_summary: string;
  relationship_strengths: string[];
  potential_challenges: string[];
  emotional_compatibility: string;
  communication_and_values: string;
  family_and_longevity: string;
  dasha_harmony: string;
  remedies_and_guidance: string[];
  generated_by: "gemini" | "builtin";
  fallback_reason?: string | null;
}

export interface KundaliMatchReport {
  total_score: number;
  max_score: number;
  percentage: number;
  verdict: string;
  gunas: GunaItem[];
  manglik: ManglikComparison;
  doshas: DoshaCheck[];
  navamsa_summary: string;
  boy_moon_summary: string;
  girl_moon_summary: string;
  analysis: MatchAnalysis;
}

export interface KundaliMatchResponse {
  id: string;
  boy_profile_id?: string | null;
  girl_profile_id?: string | null;
  boy_name: string;
  girl_name: string;
  boy_input: MatchPersonSnapshot;
  girl_input: MatchPersonSnapshot;
  boy_chart: KundaliChartData;
  girl_chart: KundaliChartData;
  total_score: number;
  max_score: number;
  verdict: string;
  report: KundaliMatchReport;
  created_at: string;
  updated_at: string;
}

export interface KundaliMatchListItem {
  id: string;
  boy_name: string;
  girl_name: string;
  total_score: number;
  max_score: number;
  percentage: number;
  verdict: string;
  manglik_compatible: boolean;
  created_at: string;
  updated_at: string;
}

export type HoroscopePeriod = "daily" | "weekly" | "monthly" | "yearly";

export interface CategoryForecast {
  score: number;
  label: string;
  summary: string;
}

export interface LuckyDetails {
  number: number;
  color_name: string;
  color_hex: string;
  secondary_color: string;
  auspicious_time: string;
  ruling_planet: string;
  mood: string;
}

export interface TransitSummary {
  planet: string;
  sign_name: string;
  house_from_sign: number;
  retrograde: boolean;
}

export interface HoroscopePrediction {
  headline: string;
  overview: string;
  overall_score: number;
  love: CategoryForecast;
  career: CategoryForecast;
  health: CategoryForecast;
  finance: CategoryForecast;
  lucky: LuckyDetails;
  remedy: string;
  tip_of_period: string;
  generated_by: "gemini" | "builtin";
  fallback_reason?: string | null;
}

export interface HoroscopeResponse {
  rashi_index: number;
  sanskrit_name: string;
  english_name: string;
  period_type: HoroscopePeriod;
  period_key: string;
  date_label: string;
  ayanamsa: string;
  cached: boolean;
  transits: TransitSummary[];
  prediction: HoroscopePrediction;
  generated_at: string;
}

export interface HoroscopeSignOverview {
  rashi_index: number;
  sanskrit_name: string;
  english_name: string;
  overall_score: number;
  mood: string;
  headline: string;
  lucky_number: number;
  lucky_color: string;
  lucky_color_hex: string;
  love_score: number;
  career_score: number;
  health_score: number;
  finance_score: number;
  generated_by: "gemini" | "builtin";
  cached: boolean;
}

export interface HoroscopeOverviewResponse {
  period_type: HoroscopePeriod;
  period_key: string;
  date_label: string;
  ayanamsa: string;
  signs: HoroscopeSignOverview[];
}
