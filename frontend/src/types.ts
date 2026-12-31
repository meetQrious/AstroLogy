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

// ── Astro Tools (Sade Sati & Transits, Dosha & Yoga, Numerology) ────────────

export type SaturnPhaseKind = "rising" | "peak" | "setting" | "dhaiya_4" | "dhaiya_8";
export type SaturnPhaseStatus = "past" | "active" | "upcoming";

export interface SaturnPhaseItem {
  kind: SaturnPhaseKind;
  label: string;
  saturn_sign: string;
  house_from_moon: number;
  start_date: string;
  end_date: string;
  duration_months: number;
  status: SaturnPhaseStatus;
  guidance: string;
}

export interface SadeSatiCycle {
  cycle_number: number;
  start_date: string;
  end_date: string;
  status: SaturnPhaseStatus;
  phases: SaturnPhaseItem[];
}

export interface PersonalTransitItem {
  planet: string;
  current_sign: string;
  house_from_lagna: number;
  house_from_moon: number;
  retrograde: boolean;
  dignity?: string | null;
  mood: "supportive" | "neutral" | "caution";
  note: string;
}

export interface SadeSatiReportResponse {
  profile_id: string;
  profile_name: string;
  birth_date: string;
  moon_rashi: string;
  lagna_rashi: string;
  ayanamsa: string;
  as_of_date: string;
  cached: boolean;
  current_status: "none" | "sade_sati" | "dhaiya";
  current_label: string;
  current_summary: string;
  current_phase?: SaturnPhaseItem | null;
  saturn_current_sign: string;
  saturn_retrograde: boolean;
  jupiter_current_sign: string;
  double_transit_houses_from_lagna: number[];
  cycles: SadeSatiCycle[];
  dhaiya_periods: SaturnPhaseItem[];
  personal_transits: PersonalTransitItem[];
}

export interface DoshaItem {
  key: string;
  name: string;
  present: boolean;
  cancelled: boolean;
  severity: "none" | "low" | "moderate" | "high";
  subtype?: string | null;
  houses_involved: number[];
  planets_involved: string[];
  meaning: string;
  cancellation_reason?: string | null;
  remedies: string[];
}

export interface YogaItem {
  key: string;
  name: string;
  category: "wealth" | "career" | "wisdom" | "power" | "resilience";
  strength: "strong" | "moderate";
  houses_involved: number[];
  planets_involved: string[];
  meaning: string;
}

export interface DoshaYogaScanResponse {
  profile_id: string;
  profile_name: string;
  lagna_rashi: string;
  moon_rashi: string;
  ayanamsa: string;
  active_yogas_count: number;
  active_doshas_count: number;
  cancelled_doshas_count: number;
  highlights: string[];
  doshas: DoshaItem[];
  yogas: YogaItem[];
}

export type NumerologyGender = "male" | "female";

export interface NumerologyRequest {
  profile_id?: string | null;
  birth_date?: string | null;
  full_name?: string | null;
  gender?: NumerologyGender | null;
  include_kua?: boolean;
  check_names?: string[];
}

export interface CoreNumberDetail {
  number: number;
  compound?: number | null;
  planet: string;
  title: string;
  element: string;
  summary: string;
  strengths: string[];
  lucky_colors: string[];
  lucky_days: string[];
  friendly_numbers: number[];
  avoid_numbers: number[];
}

export interface LoShuCell {
  number: number;
  row: number;
  col: number;
  count: number;
  display: string;
  status: "missing" | "single" | "repeated";
  planet: string;
  element: string;
}

export interface LoShuPlane {
  key: string;
  name: string;
  kind: "horizontal" | "vertical" | "diagonal";
  numbers: number[];
  present_numbers: number[];
  status: "complete" | "partial" | "empty";
  percentage: number;
  meaning: string;
}

export interface NumberInsight {
  number: number;
  count: number;
  planet: string;
  meaning: string;
  remedy?: string | null;
}

export interface NameNumerologyResult {
  name: string;
  rank: number;
  chaldean_compound: number;
  chaldean_single: number;
  chaldean_planet: string;
  pythagorean_compound: number;
  pythagorean_single: number;
  harmony_score: number;
  compatibility_label: "Excellent" | "Good" | "Balanced" | "Needs Care";
  summary: string;
  is_best_pick: boolean;
}

export interface NumerologyResponse {
  subject_name: string;
  birth_date: string;
  gender?: NumerologyGender | null;
  personal_year_for: number;
  moolank: CoreNumberDetail;
  bhagyank: CoreNumberDetail;
  personal_year: CoreNumberDetail;
  kua_number?: number | null;
  kua_planet?: string | null;
  driver_conductor_relation: "Friendly" | "Balanced" | "Challenging";
  driver_conductor_score: number;
  driver_conductor_summary: string;
  lo_shu_cells: LoShuCell[];
  lo_shu_planes: LoShuPlane[];
  missing_numbers: NumberInsight[];
  repeated_numbers: NumberInsight[];
  primary_name_result?: NameNumerologyResult | null;
  name_checks: NameNumerologyResult[];
}
