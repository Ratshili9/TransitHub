/**
 * TransitHub API types — mirrors docs/API.md (snake_case = wire format).
 * Keep in sync with the frozen contract; do not rename fields ad hoc.
 */

export type RouteKind = "local" | "long_distance";
export type Crowding = "seats" | "standing" | "full";
export type TripStatus = "scheduled" | "running" | "completed" | "suspended";
export type PassStatus = "active" | "boarded" | "completed" | "cancelled" | "expired";
export type AlertType = "breakdown" | "accident" | "delay" | "diversion" | "info";
export type AlertSeverity = "info" | "warning" | "critical";

export interface ApiErrorBody {
  error: { code: string; message: string };
}

export interface Operator {
  id: string;
  name: string;
  short_name: string;
  tagline: string;
  color: string;
  kind: "local" | "long_distance" | "mixed";
  description: string;
  operating_area: string;
}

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

export interface LiveStopRef {
  stop_id: string;
  name: string;
  eta_minutes?: number;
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
  operator_id: string;
  route_id: string | null;
  type: AlertType;
  title: string;
  message: string;
  expires_in_minutes?: number;
}

export interface DriverIncidentRequest {
  type: Exclude<AlertType, "info">;
  title?: string;
  message: string;
}
