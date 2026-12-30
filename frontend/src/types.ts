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
  special_flags?: string[];
  basis_notes?: string[];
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

export type CalendarSystem = "amanta" | "purnimanta";
export type FestivalCategory = "festival" | "vrat" | "holiday" | "lunar";
export type ChoghadiyaQuality = "good" | "neutral" | "avoid";
export type MuhuratCategory =
  | "marriage"
  | "griha_pravesh"
  | "vehicle"
  | "business"
  | "naming";

export interface PanchangLimb {
  number: number;
  name: string;
  paksha?: string | null;
  ends_at: string;
  ends_at_iso: string;
  next_name?: string | null;
}

export interface PanchangTimeWindow {
  name: string;
  quality: "auspicious" | "inauspicious";
  start: string;
  end: string;
  start_iso: string;
  end_iso: string;
  note?: string | null;
}

export interface ChoghadiyaSlot {
  index: number;
  period: "day" | "night";
  name: string;
  quality: ChoghadiyaQuality;
  ruler: string;
  start: string;
  end: string;
  start_iso: string;
  end_iso: string;
}

export interface HinduDateInfo {
  calendar_system: CalendarSystem;
  lunar_month: string;
  lunar_month_index: number;
  paksha: "Shukla Paksha" | "Krishna Paksha";
  tithi_number: number;
  tithi_name: string;
  vikram_samvat: number;
  shaka_samvat: number;
  adhika_masa: boolean;
  moon_rashi: string;
  sun_rashi: string;
}

export interface FestivalItem {
  date: string;
  weekday: string;
  name: string;
  category: FestivalCategory;
  description: string;
  tithi_label?: string | null;
}

export interface DailyPanchangResponse {
  date: string;
  weekday: string;
  place_name: string;
  latitude: number;
  longitude: number;
  timezone_offset: number;
  ayanamsa: string;
  calendar_system: CalendarSystem;
  cached: boolean;
  sunrise: string;
  sunset: string;
  next_sunrise: string;
  moonrise?: string | null;
  moonset?: string | null;
  day_duration: string;
  hindu_date: HinduDateInfo;
  tithi: PanchangLimb;
  nakshatra: PanchangLimb;
  yoga: PanchangLimb;
  karana: PanchangLimb;
  second_karana?: PanchangLimb | null;
  abhijit_muhurat: PanchangTimeWindow;
  rahu_kaal: PanchangTimeWindow;
  yamaganda: PanchangTimeWindow;
  gulika_kaal: PanchangTimeWindow;
  day_choghadiya: ChoghadiyaSlot[];
  night_choghadiya: ChoghadiyaSlot[];
  festivals: FestivalItem[];
}

export interface CalendarDayCell {
  date: string;
  day: number;
  weekday: string;
  lunar_month: string;
  paksha: "Shukla" | "Krishna";
  tithi_number: number;
  tithi_short: string;
  tithi_full: string;
  nakshatra_name: string;
  is_purnima: boolean;
  is_amavasya: boolean;
  is_ekadashi: boolean;
  festivals: FestivalItem[];
}

export interface HinduCalendarResponse {
  year: number;
  month: number;
  month_label: string;
  place_name: string;
  calendar_system: CalendarSystem;
  vikram_samvat: number;
  shaka_samvat: number;
  lunar_months_covered: string[];
  days: CalendarDayCell[];
  cached: boolean;
}

export interface FestivalsListResponse {
  year: number;
  month?: number | null;
  place_name: string;
  calendar_system: CalendarSystem;
  festivals: FestivalItem[];
  cached: boolean;
}

export interface AuspiciousDateItem {
  date: string;
  weekday: string;
  tithi_name: string;
  paksha: string;
  nakshatra_name: string;
  window_start: string;
  window_end: string;
  quality_score: number;
  reason: string;
}

export interface AuspiciousDatesResponse {
  category: MuhuratCategory;
  category_label: string;
  year: number;
  month: number;
  month_label: string;
  place_name: string;
  calendar_system: CalendarSystem;
  dates: AuspiciousDateItem[];
  cached: boolean;
}
