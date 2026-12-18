/**
 * TransitHub API types — v0.2 (Limpopo launch, roles, admin, profiles, reports).
 * Mirrors docs/API.md + docs/API-V0.2.md (snake_case = wire format).
 */

export type RouteKind = "local" | "long_distance";
export type Crowding = "seats" | "standing" | "full";
export type TripStatus = "scheduled" | "running" | "completed" | "suspended";
export type PassStatus = "active" | "boarded" | "completed" | "cancelled" | "expired";
export type AlertType = "breakdown" | "accident" | "delay" | "diversion" | "info";
export type AlertSeverity = "info" | "warning" | "critical";
export type RegionStatus = "live" | "coming_soon";
export type ReportCategory = "reckless_driving" | "rude_behaviour" | "unsafe_vehicle" | "missed_stop" | "other";
export type ReportStatus = "open" | "resolved";
export type OperatorStatus = "active" | "suspended";
export type AdStatus = "active" | "paused";
export type DriverStatus = "active" | "inactive";

export interface ApiErrorBody {
  error: { code: string; message: string };
}

/* ------------------------------------------------------------------ */
/* Operators, drivers, regions                                         */
/* ------------------------------------------------------------------ */
export interface Operator {
  id: string;
  name: string;
  short_name: string;
  tagline: string;
  color: string;
  kind: "local" | "long_distance" | "mixed";
  description: string;
  operating_area: string;
  province: string;
  since: number;
  rating: number;
  status: OperatorStatus;
}

export interface DriverPublic {
  id: string;
  name: string;
  experience_years: number;
  rating: number;
  bio: string;
  languages: string[];
}

export interface Region {
  id: string;
  name: string;
  status: RegionStatus;
  sort_order: number;
}

/* ------------------------------------------------------------------ */
/* Routes / stops / trips                                              */
/* ------------------------------------------------------------------ */
export interface RouteSummary {
  id: string;
  code: string;
  name: string;
  kind: RouteKind;
  operator_id: string;
  operator_name: string;
  operator_color: string;
  origin: string;
  destination: string;
  via: string[];
  fare_credits: number;
  color: string;
  frequency_minutes: number | null;
  headway_text: string;
  operates: string;
  duration_minutes: number;
  live_buses: number;
  next_departure_minutes: number | null;
  crowding: Crowding | null;
  alert_count: number;
  booking_enabled: boolean;
  booking_note: string | null;
}

export interface RouteStop {
  stop_id: string;
  name: string;
  area: string;
  lat: number;
  lng: number;
  order: number;
  minutes_from_origin: number;
  eta_minutes: number | null;
}

export interface RouteDetail extends RouteSummary {
  description: string;
  first_bus: string;
  last_bus: string;
  days: string;
  stops: RouteStop[];
  path: [number, number][];
  live_trips: LiveTrip[];
  alerts: ServiceAlert[];
}

export interface LiveTrip {
  trip_id: string;
  route_id: string;
  route_code: string;
  route_name: string;
  route_kind: RouteKind;
  route_color: string;
  operator_id: string;
  operator_name: string;
  bus_id: string;
  bus_label: string;
  registration: string;
  driver_name: string;
  driver: DriverPublic;
  operator: Operator;
  status: TripStatus;
  lat: number;
  lng: number;
  bearing: number;
  progress: number;
  current_stop: { stop_id: string; name: string } | null;
  next_stop: { stop_id: string; name: string; eta_minutes: number } | null;
  crowding: Crowding;
  onboard: number;
  capacity: number;
  occupancy_percent: number;
  updated_at: string;
}

export interface ServiceAlert {
  id: string;
  operator_id: string;
  operator_name: string;
  route_id: string | null;
  route_code: string | null;
  trip_id: string | null;
  type: AlertType;
  severity: AlertSeverity;
  title: string;
  message: string;
  source: "operator" | "driver" | "system";
  created_at: string;
  expires_at: string | null;
  active: boolean;
}

export interface LiveResponse {
  server_time: string;
  trips: LiveTrip[];
  alerts: ServiceAlert[];
}

/** Public operator profile page payload. */
export interface OperatorProfile {
  operator: Operator;
  stats: { routes: number; live_buses: number; drivers: number; passengers_today: number };
  routes: RouteSummary[];
  drivers: DriverPublic[];
}

/* ------------------------------------------------------------------ */
/* Wallet / passes                                                     */
/* ------------------------------------------------------------------ */
export interface Transaction {
  id: string;
  type: "welcome" | "topup" | "fare" | "refund";
  amount_credits: number;
  description: string;
  reference: string | null;
  created_at: string;
}

export interface Pass {
  id: string;
  reference: string;
  wallet_id: string;
  trip_id: string;
  route_id: string;
  route_code: string;
  route_name: string;
  route_kind: RouteKind;
  operator_name: string;
  route_color: string;
  boarding_stop_id: string;
  boarding_stop_name: string;
  alighting_stop_id: string;
  alighting_stop_name: string;
  passengers: number;
  unit_fare_credits: number;
  total_credits: number;
  status: PassStatus;
  boarding_code: string;
  created_at: string;
  boarded_at: string | null;
  completed_at: string | null;
  valid_until: string | null;
}

export interface WalletResponse {
  id: string;
  display_name: string;
  credits: number;
  pin_set: boolean;
  created_at: string;
  transactions: Transaction[];
  passes: Pass[];
  active_pass: Pass | null;
}

export interface QuoteRequest {
  trip_id: string;
  boarding_stop_id: string;
  alighting_stop_id: string;
  passengers: number;
}

export interface Quote {
  trip_id: string;
  route_id: string;
  route_code: string;
  route_name: string;
  route_kind: RouteKind;
  boarding_stop_id: string;
  boarding_stop_name: string;
  alighting_stop_id: string;
  alighting_stop_name: string;
  passengers: number;
  unit_fare_credits: number;
  total_credits: number;
  balance_credits: number;
  sufficient: boolean;
  booking_enabled: boolean;
  message: string | null;
}

export interface CreatePassRequest extends QuoteRequest {
  pin: string;
}

export interface CreatePassResponse {
  pass: Pass;
  wallet: WalletResponse;
}

export interface PassDetailResponse {
  pass: Pass;
  trip: LiveTrip | null;
  route: {
    id: string;
    code: string;
    name: string;
    color: string;
    kind: RouteKind;
    operator_name: string;
    stops: { stop_id: string; name: string; area: string; order: number }[];
  };
}

/* ------------------------------------------------------------------ */
/* Ads / reports                                                       */
/* ------------------------------------------------------------------ */
export interface Ad {
  id: string;
  advertiser: string;
  title: string;
  body: string;
  cta_label: string;
  cta_url: string;
  placement: "home_banner";
  status: AdStatus;
  starts_at: string | null;
  ends_at: string | null;
  click_count: number;
  created_at: string;
  updated_at: string;
}

export interface Report {
  id: string;
  reference: string;
  category: ReportCategory;
  message: string;
  status: ReportStatus;
  created_at: string;
  resolved_at: string | null;
  resolution_note: string | null;
  operator_id: string;
  operator_name: string;
  driver_id: string | null;
  driver_name: string | null;
  trip_id: string | null;
  bus_label: string | null;
  route_id: string | null;
  route_code: string | null;
  route_name: string | null;
}

export interface CreateReportRequest {
  category: ReportCategory;
  message: string;
  trip_id?: string | null;
  driver_id?: string | null;
  operator_id?: string | null;
  pass_reference?: string | null;
}

/* ------------------------------------------------------------------ */
/* Driver console                                                      */
/* ------------------------------------------------------------------ */
export interface DriverTrip extends LiveTrip {
  expected_boardings: number;
  expected_passengers: number;
  boarded_passengers: number;
}

export interface DriverManifest {
  trip: LiveTrip;
  route: {
    id: string;
    code: string;
    name: string;
    kind: RouteKind;
    color: string;
    operator_id: string;
    operator_name: string;
    stops: { stop_id: string; name: string; area: string; lat: number; lng: number; order: number }[];
  };
  passes: Pass[];
  walkups: { boardings: number; alightings: number };
  summary: {
    expected_boardings: number;
    expected_alightings: { stop_id: string; stop_name: string; passengers: number }[];
    boarded_passengers: number;
    walkup_boardings: number;
    walkup_alightings: number;
    onboard: number;
    capacity: number;
    occupancy_percent: number;
    crowding: Crowding;
  };
  alerts: ServiceAlert[];
}

export interface DriverIncidentRequest {
  type: Exclude<AlertType, "info">;
  title?: string;
  message: string;
}

/* ------------------------------------------------------------------ */
/* Operator dashboard                                                  */
/* ------------------------------------------------------------------ */
export interface OperatorKpis {
  active_buses: number;
  total_buses: number;
  passengers_today: number;
  passes_sold_today: number;
  credits_redeemed_today: number;
  topups_today_credits: number;
  active_alerts: number;
  on_time_percent: number;
}

export interface OperatorRoutePerf {
  route_id: string;
  route_code: string;
  route_name: string;
  color: string;
  kind: RouteKind;
  live_buses: number;
  passengers_today: number;
  credits_today: number;
  on_time_percent: number;
}

export interface OperatorFleetRow {
  trip_id: string;
  bus_id: string;
  bus_label: string;
  registration: string;
  driver_name: string;
  route_id: string;
  route_code: string;
  route_name: string;
  route_color: string;
  status: TripStatus;
  crowding: Crowding;
  onboard: number;
  capacity: number;
  occupancy_percent: number;
  next_stop_name: string | null;
  next_stop_eta_minutes: number | null;
  progress: number;
  lat: number;
  lng: number;
}

export interface OperatorActivity {
  id: string;
  kind: "pass" | "topup" | "alert" | "board";
  text: string;
  at: string;
}

export interface OperatorOverview {
  operator: Operator;
  generated_at: string;
  kpis: OperatorKpis;
  routes: OperatorRoutePerf[];
  fleet: OperatorFleetRow[];
  hourly_boardings: { hour: string; boardings: number }[];
  alerts: ServiceAlert[];
  recent_activity: OperatorActivity[];
}

export interface OperatorAlertRequest {
  route_id?: string | null;
  type: AlertType;
  title: string;
  message: string;
  expires_in_minutes?: number;
}

export interface OperatorTripRef {
  trip_id: string;
  bus_label: string;
  route_id: string;
  route_code: string;
  route_name: string;
}

export interface DriverAdmin extends DriverPublic {
  operator_id: string;
  access_code: string;
  status: DriverStatus;
  trip: OperatorTripRef | null;
  trips: OperatorTripRef[];
  created_at: string;
}

export interface DriverCreateRequest {
  name: string;
  experience_years: number;
  bio?: string;
  languages?: string[];
  trip_id?: string | null;
}

export interface DriverUpdateRequest {
  name?: string;
  experience_years?: number;
  bio?: string;
  languages?: string[];
  status?: DriverStatus;
}

/* ------------------------------------------------------------------ */
/* Admin / platform owner                                              */
/* ------------------------------------------------------------------ */
export interface AdminOperatorSummary extends Operator {
  access_code: string;
  routes_count: number;
  buses_count: number;
  drivers_count: number;
  passengers_today: number;
  passes_sold_today: number;
  credits_redeemed_today: number;
  open_reports: number;
  active_alerts: number;
  live: boolean;
}

export interface AdminKpis {
  operators_total: number;
  operators_active: number;
  routes: number;
  buses: number;
  active_trips: number;
  passengers_today: number;
  passes_sold_today: number;
  credits_redeemed_today: number;
  open_reports: number;
  active_alerts: number;
  active_ads: number;
  live_regions: number;
}

export interface AdminOverview {
  generated_at: string;
  kpis: AdminKpis;
  operators: AdminOperatorSummary[];
  regions: Region[];
  ads: Ad[];
  recent_reports: Report[];
  active_alerts: ServiceAlert[];
}

export interface AdminOperatorCreateRequest {
  name: string;
  tagline: string;
  kind: "local" | "long_distance";
  province: string;
  operating_area: string;
  color?: string;
  description: string;
  since?: number;
  rating?: number;
  starter_network?: "polokwane-metro" | "limpopo-coaches" | null;
}

export interface AdCreateRequest {
  advertiser: string;
  title: string;
  body: string;
  cta_label: string;
  cta_url: string;
  starts_at?: string | null;
  ends_at?: string | null;
}

export interface AdUpdateRequest {
  advertiser?: string;
  title?: string;
  body?: string;
  cta_label?: string;
  cta_url?: string;
  status?: AdStatus;
  starts_at?: string | null;
  ends_at?: string | null;
}

/* ------------------------------------------------------------------ */
/* Auth responses                                                      */
/* ------------------------------------------------------------------ */
export interface AdminLoginResponse {
  token: string;
  role: "admin";
  expires_at: string;
}

export interface OperatorLoginResponse {
  token: string;
  role: "operator";
  operator: Operator;
  expires_at: string;
}

export interface DriverLoginResponse {
  token: string;
  role: "driver";
  driver: DriverPublic;
  operator: Operator;
  expires_at: string;
}
